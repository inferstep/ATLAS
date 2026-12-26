"""Compare Level 1 with the bare engine on the 900 stored runs of the evidence chain round. It prints totals only.

docs/reports/4.0/level-1-against-bare.md defines each term and holds the result. The analysis is exploratory.
The starting-test group comes from the private blind classifier, which runs pytest on each starting workspace.
So run this in the client image, with Python 3.13 and pytest.

Usage: python3 level_1_against_bare.py ROUND CLASSIFIER_FOLDER SUITE_FOLDER
ROUND holds the folders bare, level1, chain, bookings and v3, and the files endpoint-level1.log and endpoint-chain.log.
"""
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import pairwise, repeat
from math import log, sqrt
from multiprocessing import get_context
from pathlib import Path
from statistics import stdev

from evidence_chain_loss_classes import AT_ACTION, DELIVERED, ERROR, exchange, first_difference, loss_class, task_groups
from evidence_chain_round import LOG_FIELD, client_requests, from_v3, load_classifier
from phase0_compare import median_turn_time, number, read_jsonl, sign_test, table_header, table_row, turn_times, turns
from phase0_relay import reply_parts

ARMS = ["bare", "level1", "chain"]
SEEDS = [80, 81, 82, 83, 84]
DRAWS, RANDOM_SEED = 10_000, 1330  # The values of the registered calculation.
CAPTURE_LIMIT = 64 * 1024 * 1024
MASK_OUTCOMES = ("masked", "overflow_masked", "overflow_cut")  # The outcomes in which masking changed the request.
MASKING, CUT_REASONING, FORM_REPAIR, TITLE = "masking", "return of cut reasoning", "form repair", "title request"
CUT = "length"
MASKING_START = 16_384  # Prompt tokens. Masking starts here, or when the prompt is over its budget.

# The names of the numbers that more than one table uses.
DELIVERED_RUNS, GPU_SECONDS, GENERATED_TOKENS = "Delivered runs", "GPU seconds", "Generated tokens"
MODEL_CALLS, WALL_SECONDS, MEDIAN_TURN = "Model calls", "Wall seconds", "Median turn (s)"
PROMPT_TOKENS_READ, DELIVERED_BARE, DELIVERED_LEVEL1 = "Prompt tokens read", "Delivered bare", "Delivered level1"

# The numbers of docs/reports/4.0/integrated-round-evidence-chain.md. The prompt tokens read of `bare` are the
# published 4417702 and the 173495 of its title requests, which the published count leaves out.
PUBLISHED = {
    "bare": {DELIVERED_RUNS: "190", "Errors": "6", GPU_SECONDS: "72740.14", GENERATED_TOKENS: "3208308",
             MODEL_CALLS: "6854", WALL_SECONDS: "78024.9", MEDIAN_TURN: "4.373",
             PROMPT_TOKENS_READ: "4591197"},
    "level1": {DELIVERED_RUNS: "198", "Errors": "0", GPU_SECONDS: "67864.206", GENERATED_TOKENS: "2900197",
               MODEL_CALLS: "6814", WALL_SECONDS: "73986.7", MEDIAN_TURN: "4.441",
               PROMPT_TOKENS_READ: "7631102"},
}


@dataclass
class Call:
    """One call of the engine."""
    end: str             # how the reply ended: length, tool_calls, stop, no reply
    tools: bool          # false for a title or a summary of the session
    seconds: float       # as the harness measured it
    generate_s: float    # as the engine measured it
    read_s: float        # as the engine measured it
    generated: int       # generated tokens
    prompt: int          # prompt tokens
    read: int            # prompt tokens that the engine read and did not take from its cache
    actions: frozenset   # the Level 1 actions in the client request of this call


@dataclass
class Run:
    row: dict
    loss: str           # the loss class
    turn_times: list
    calls: list
    actions: Counter    # the number of client requests with each Level 1 action
    client_ends: list   # how each reply to a work request of the client ended
    exchanges: list     # the work requests and replies, as hashes, for the first difference of a pair
    acted: set          # the work requests with masking, a return of cut reasoning or a form repair
    used_v3: bool


# The reading of the records.

def read_log(path):
    """Give the Level 1 actions of each client request in the log of an endpoint."""
    actions = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = dict(LOG_FIELD.findall(line))
        stage = fields.get("stage")
        if stage == "mask" and fields["outcome"] in MASK_OUTCOMES:
            action = MASKING
        elif stage == "cut_reasoning":
            action = CUT_REASONING
        elif stage == "title":
            action = TITLE
        elif " form repair " in line:
            action = FORM_REPAIR
        else:
            continue
        actions.setdefault(fields["request_id"], set()).add(action)
    return actions


def read_call(record, actions):
    """Give one engine call. A call that the engine refused has no timings, so all its time is in the rest."""
    timings = next((part["timings"] for part in reversed(reply_parts(record.get("reply", ""))) if "timings" in part),
                   {"predicted_ms": 0, "prompt_ms": 0, "prompt_n": 0})
    return Call(end=record.get("finish_reason") or "no reply", tools=bool(record["body"].get("tools")),
                seconds=record.get("elapsed_s", 0), generate_s=timings["predicted_ms"] / 1000,
                read_s=timings["prompt_ms"] / 1000, generated=record.get("completion_tokens") or 0,
                prompt=record.get("prompt_tokens") or 0, read=timings["prompt_n"], actions=frozenset(actions))


def client_request_of(call, requests):
    """Give the client request that caused an engine call of the endpoint: the last one that started before the call."""
    return max((request for request in requests if request["calls_before"] < call["call"]),
               key=lambda request: request["calls_before"])


def read_run(row, records, log_actions):
    """Keep the measures of one run. log_actions is empty for the arm with no endpoint."""
    requests = [record for record in records if "calls_before" in record]  # The client requests of an endpoint arm.
    calls = []
    for record in records:
        if "call" in record:
            actions = log_actions.get(client_request_of(record, requests).get("request_id"), ()) if requests else ()
            calls.append(read_call(record, actions))
    return Run(
        row=row, loss=loss_class(row, records), turn_times=turn_times(turns(records)), calls=calls,
        actions=Counter(action for request in requests for action in log_actions.get(request.get("request_id"), ())),
        client_ends=[record["finish_reason"] for record in turns(records) if "finish_reason" in record],
        exchanges=[exchange(request) for request in client_requests(records)],
        acted={request["request_id"] for request in requests if log_actions.get(request.get("request_id"), set()) - {TITLE}},
        used_v3=any(map(from_v3, records)))


def read_arm(round_folder, arm):
    """Give the runs of one arm by (task, seed), in the order of the sorted tasks."""
    log_actions = {} if arm == "bare" else read_log(round_folder / f"endpoint-{arm}.log")
    runs = {}
    for row in read_jsonl(round_folder / arm / "runs.jsonl", f"{arm} runs file"):
        records = read_jsonl(round_folder / arm / row["requests_file"], f"{arm} request file")
        runs[row["task"], row["seed"]] = read_run(row, records, log_actions)
    return dict(sorted(runs.items()))


# The totals and the statistics.

def engine_time(runs):
    """Split the GPU seconds. The rest is, for example, the way to the engine and the start of the reply."""
    calls = [call for run in runs for call in run.calls]
    total = sum(call.seconds for call in calls)
    generate_s = sum(call.generate_s for call in calls)
    read_s = sum(call.read_s for call in calls)
    return {"generate": generate_s, "read": read_s, "rest": total - generate_s - read_s, "total": total}


def totals(runs):
    """Give the sums of some runs. The turn time is their median turn."""
    return {
        "runs": len(runs), "delivered": sum(run.loss == DELIVERED for run in runs),
        "gpu_s": sum(run.row["gpu_s"] for run in runs), "wall_s": sum(run.row["wall_s"] for run in runs),
        "generated": sum(run.row["generated_tokens"] for run in runs), "turn_s": float(median_turn_time(runs)),
    }


def rate(total):
    """Give the delivered runs for each GPU hour."""
    return total["delivered"] * 3600 / total["gpu_s"]


# Each measure compares the totals of a base arm with the totals of a new arm.
RATE = "Delivered runs / GPU hour, change"
MEASURES = {
    "Delivery rate, difference": lambda base, new: new["delivered"] / new["runs"] - base["delivered"] / base["runs"],
    "GPU seconds, change": lambda base, new: new["gpu_s"] / base["gpu_s"] - 1,
    RATE: lambda base, new: rate(new) / rate(base) - 1,
    "Wall time, change": lambda base, new: new["wall_s"] / base["wall_s"] - 1,
    "Turn time, change": lambda base, new: new["turn_s"] / base["turn_s"] - 1,
    "Generated tokens, change": lambda base, new: new["generated"] / base["generated"] - 1,
}


def task_totals(base, new, keys):
    """Give (totals in the base arm, totals in the new arm) of each task. keys holds the pairs (task, seed) to use."""
    seeds = {}
    for task, seed in keys:
        seeds.setdefault(task, []).append(seed)
    return [(totals([base[task, seed] for seed in seeds[task]]), totals([new[task, seed] for seed in seeds[task]]))
            for task in sorted(seeds)]


def add_tasks(tasks):
    """Add the totals of tasks for each arm. The turn time becomes the sum of the task medians."""
    return [{name: sum(total[name] for total in arm) for name in arm[0]} for arm in zip(*tasks)]


def bootstrap(tasks, measures, seed=RANDOM_SEED):
    """Give the values of each measure over the draws. A draw takes tasks with replacement, each with both arms and
    all its seeds."""
    draw = random.Random(seed)
    values = {name: [] for name in measures}
    for _ in range(DRAWS):
        base, new = add_tasks(draw.choices(tasks, k=len(tasks)))
        for name in measures:
            values[name].append(MEASURES[name](base, new))
    return values


def middle_95(values):
    values = sorted(values)
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def percent(value):
    return f"{100 * value:+.1f} %"


def interval(values):
    return " to ".join(map(percent, middle_95(values)))


# The tables for Level 1 against bare.

def arm_totals(runs):
    total = totals(runs)
    return {
        "Runs": len(runs), DELIVERED_RUNS: total["delivered"], "Errors": sum(run.loss == ERROR for run in runs),
        GPU_SECONDS: number(total["gpu_s"]), "Delivered runs / GPU hour": number(rate(total)),
        WALL_SECONDS: number(total["wall_s"]), "Wall seconds / run": number(total["wall_s"] / len(runs)),
        MEDIAN_TURN: number(total["turn_s"]), GENERATED_TOKENS: sum(call.generated for run in runs for call in run.calls),
        MODEL_CALLS: sum(len(run.calls) for run in runs),
        PROMPT_TOKENS_READ: sum(call.read for run in runs for call in run.calls),
    }


def check_published(columns):
    """Stop when a total is not the published one."""
    for arm, published in PUBLISHED.items():
        for name, value in published.items():
            if str(columns[arm][name]) != value:
                sys.exit(f"{arm}, {name}: {columns[arm][name]} differs from the published {value}")


def print_columns(title, columns):
    """Print a table. columns gives for each column title the values by row title."""
    print(f"\n### {title}\n")
    table_header(["", *columns])
    for row in next(iter(columns.values())):
        table_row([row, *(column[row] for column in columns.values())])


def print_changes(title, base, new, keys):
    """Print each measure with its interval."""
    tasks = task_totals(base, new, keys)
    values = bootstrap(tasks, MEASURES)
    print(f"\n### {title}: {len(keys)} pairs, {len(tasks)} tasks\n")
    table_header(["Measure", "Value", "95 % interval"])
    for name, measure in MEASURES.items():
        table_row([name, percent(measure(*add_tasks(tasks))), interval(values[name])])
    return values


def print_task_test(base, new):
    differences = [on["delivered"] - off["delivered"] for off, on in task_totals(base, new, base)]
    print(f"\nTasks with more delivered runs: {sum(d > 0 for d in differences)}, "
          f"with fewer: {sum(d < 0 for d in differences)}, with the same number: {differences.count(0)}")
    print(f"Sign test over tasks: p above {float(sign_test(differences)):.4f}, "
          f"p below {float(sign_test([-d for d in differences])):.4f}")


def print_seeds(base, new):
    print("\n### Level 1 against bare for each seed\n")
    table_header(["Seed", DELIVERED_BARE, DELIVERED_LEVEL1, "GPU seconds bare", "GPU seconds level1", RATE])
    for seed in SEEDS:
        off, on = (totals([run for key, run in arm.items() if key[1] == seed]) for arm in (base, new))
        table_row([seed, off["delivered"], on["delivered"], number(off["gpu_s"]), number(on["gpu_s"]),
                   percent(MEASURES[RATE](off, on))])
    tasks = task_totals(base, new, base)
    changes = [MEASURES[RATE](*add_tasks(tasks[:i] + tasks[i + 1:])) for i in range(len(tasks))]
    print(f"\n{RATE}, with one task left out: {percent(min(changes))} to {percent(max(changes))}")


# The tables for the reason of the change.

def print_factors(base, new):
    """Split the change of the rate into its two factors."""
    off, on = totals(list(base.values())), totals(list(new.values()))
    delivered, gpu = on["delivered"] / off["delivered"], off["gpu_s"] / on["gpu_s"]
    print("\n### Factors of the change\n")
    table_header(["Factor", "Value", "Share of the change, on a log scale"])
    for name, factor in ((DELIVERED_RUNS, delivered), ("GPU seconds, bare / level1", gpu)):
        table_row([name, f"{factor:.4f}", f"{100 * log(factor) / log(delivered * gpu):.0f} %"])
    table_row(["Product", f"{delivered * gpu:.4f}", "100 %"])


def print_engine_time(arms):
    columns = {}
    for arm, runs in arms.items():
        parts = engine_time(runs.values())
        calls = [call for run in runs.values() for call in run.calls]
        generated, read = sum(call.generated for call in calls), sum(call.read for call in calls)
        columns[arm] = {
            "Seconds to generate text": number(parts["generate"]), "Seconds to read prompts": number(parts["read"]),
            "Rest": number(parts["rest"]), GPU_SECONDS: number(parts["total"]),
            "Milliseconds / generated token": f"{1000 * parts['generate'] / generated:.3f}",
            "Milliseconds / prompt token read": f"{1000 * parts['read'] / read:.3f}",
            "Generated tokens / model call": f"{generated / len(calls):.1f}",
        }
    print_columns("Parts of the GPU seconds", columns)


def print_reply_ends(arms):
    kinds = sorted({(call.tools, call.end) for runs in arms.values() for run in runs.values() for call in run.calls})
    print("\n### Model calls by the end of the reply\n")
    table_header(["End of the reply", *(f"{arm} {name}" for arm in arms for name in ("calls", "generated tokens"))])
    for tools, end in kinds:
        cells = []
        for runs in arms.values():
            tokens = [call.generated for run in runs.values() for call in run.calls
                      if (call.tools, call.end) == (tools, end)]
            cells += [len(tokens), sum(tokens)]
        table_row([end if tools else f"{end}, call with no tools", *cells])


def print_run_ends(arms):
    counts = {arm: Counter(run.row["stop"] for run in runs.values()) for arm, runs in arms.items()}
    ends = sorted(set().union(*counts.values()))
    print_columns("Runs by their end", {arm: {end: count[end] for end in ends} for arm, count in counts.items()})


def print_token_difference(base, new):
    """Show where the difference of the generated tokens is."""
    classes = {}
    for key in base:
        classes.setdefault((base[key].loss, new[key].loss), []).append(key)
    print("\n### Generated tokens by loss class of the pair\n")
    table_header(["Class in bare", "Class in level1", "Pairs", "Generated tokens, level1 - bare", "GPU seconds, level1 - bare"])
    for (off, on), keys in sorted(classes.items()):
        table_row([off, on, len(keys),
                   sum(new[key].row["generated_tokens"] - base[key].row["generated_tokens"] for key in keys),
                   number(sum(new[key].row["gpu_s"] - base[key].row["gpu_s"] for key in keys))])

    differences = sorted(on["generated"] - off["generated"] for off, on in task_totals(base, new, base))
    fewer, more = [d for d in differences if d < 0], [d for d in differences if d > 0]
    print(f"\nGenerated tokens by task, level1 - bare: {sum(differences)} in total. "
          f"{len(fewer)} tasks have fewer ({sum(fewer)}), and {len(more)} tasks have more ({sum(more)}).")
    print(f"The five tasks with the largest decrease: {differences[:5]}, sum {sum(differences[:5])}")
    print(f"The five tasks with the largest increase: {differences[-5:]}, sum {sum(differences[-5:])}")


def print_actions(base, new):
    """Compare the pairs with and without each Level 1 action. This is an association, not an effect."""
    print("\n### Level 1 actions in the runs of level1\n")
    table_header(["Action", "Client requests", "Pairs", DELIVERED_BARE, DELIVERED_LEVEL1,
                  "Generated tokens, change", "GPU seconds, change"])
    rows = []
    for action in (MASKING, CUT_REASONING, FORM_REPAIR):
        requests = sum(run.actions[action] for run in new.values())
        rows += [(action, requests, [key for key, run in new.items() if run.actions[action]]),
                 (f"no {action}", 0, [key for key, run in new.items() if not run.actions[action]])]
    rows += [("one of the three actions or more", "", [key for key, run in new.items() if run.acted]),
             ("none of the three actions", 0, [key for key, run in new.items() if not run.acted])]
    for name, count, keys in rows:
        off, on = totals([base[key] for key in keys]), totals([new[key] for key in keys])
        table_row([name, count, len(keys), off["delivered"], on["delivered"],
                   percent(on["generated"] / off["generated"] - 1), percent(on["gpu_s"] / off["gpu_s"] - 1)])
    print(f"\nTitle requests: {sum(run.actions[TITLE] for run in new.values())}, "
          f"in {sum(run.actions[TITLE] > 0 for run in new.values())} runs")


def place_of_difference(off, on):
    """Tell where the run `on` first differs from its pair `off`: at a Level 1 action, before each action, or not decided.
    Also tell if the request differs, or only the reply to an equal request."""
    request_differs = [one[1] != other[1] for one, other in zip(off.exchanges, on.exchanges) if one[1:] != other[1:]]
    if not request_differs:
        return "no difference in the common requests"
    place = first_difference(off.exchanges, on.exchanges, on.acted)
    place = "at an action of Level 1" if place == AT_ACTION else place
    return f"{place}, " + ("in the text of the client" if request_differs[0] else "in the reply to an equal request")


def print_first_differences(base, new):
    places = {}
    for key in base:
        places.setdefault(place_of_difference(base[key], new[key]), []).append(key)
    print("\n### The first difference of a pair\n")
    table_header(["Place", "Pairs", DELIVERED_BARE, DELIVERED_LEVEL1, "Recovered pairs", "Harmed pairs",
                  "Generated tokens, level1 - bare", "GPU seconds, level1 - bare"])
    for place, keys in sorted(places.items()):
        off, on = totals([base[key] for key in keys]), totals([new[key] for key in keys])
        pairs = Counter((base[key].loss == DELIVERED, new[key].loss == DELIVERED) for key in keys)
        table_row([place, len(keys), off["delivered"], on["delivered"], pairs[False, True], pairs[True, False],
                   on["generated"] - off["generated"], number(on["gpu_s"] - off["gpu_s"])])
    first = sum(old.exchanges[0][1:] != run.exchanges[0][1:] for old, run in zip(base.values(), new.values()))
    print(f"\nPairs that differ in the first request or its reply: {first}")


def print_prompt_reading(arms):
    """Split the prompt tokens read by the action of masking in the client request, and by the length of the prompt."""
    print("\n### Prompt tokens that the engine read\n")
    table_header(["Arm", "Kind of call", "Calls", PROMPT_TOKENS_READ, "Read / call", "Seconds to read"])
    for arm, runs in arms.items():
        calls = [call for run in runs.values() for call in run.calls]
        others = [call for call in calls if call.tools and MASKING not in call.actions]
        for name, part in (("masking changed the request", [c for c in calls if c.tools and MASKING in c.actions]),
                           (f"others, {MASKING_START} prompt tokens or more", [c for c in others if c.prompt >= MASKING_START]),
                           ("others, shorter prompts", [c for c in others if c.prompt < MASKING_START]),
                           ("no tools", [c for c in calls if not c.tools])):
            if part:
                read = sum(call.read for call in part)
                table_row([arm, name, len(part), read, f"{read / len(part):.0f}", number(sum(c.read_s for c in part))])


# The tables for errors and correctness.

def error_pairs(base):
    """Give the pairs in which the base arm has an error, and the other pairs."""
    errors = [key for key, run in base.items() if run.loss == ERROR]
    return errors, [key for key in base if key not in errors]


def print_error_pairs(base, new):
    errors, others = error_pairs(base)
    columns = {}
    for name, keys in (("pairs with a bare error", errors), ("other pairs", others)):
        pairs = Counter((base[key].loss == DELIVERED, new[key].loss == DELIVERED) for key in keys)
        columns[name] = {
            "Pairs": len(keys), "Tasks": len({task for task, _ in keys}),
            DELIVERED_BARE: pairs[True, True] + pairs[True, False],
            DELIVERED_LEVEL1: pairs[True, True] + pairs[False, True],
            "Recovered pairs": pairs[False, True], "Harmed pairs": pairs[True, False],
            "Pairs with 3 or more cut replies in sequence in bare": sum(
                longest_cut_sequence(base[key].client_ends) >= 3 for key in keys),
            "Pairs with a return of cut reasoning or a form repair in level1": sum(
                bool(new[key].actions[CUT_REASONING] or new[key].actions[FORM_REPAIR]) for key in keys),
            "GPU seconds bare": number(sum(base[key].row["gpu_s"] for key in keys)),
            "GPU seconds level1": number(sum(new[key].row["gpu_s"] for key in keys)),
        }
    print_columns("Errors and correctness", columns)
    return others


def longest_cut_sequence(ends):
    """Give the largest number of cut replies in sequence."""
    longest = current = 0
    for end in ends:
        current = current + 1 if end == CUT else 0
        longest = max(longest, current)
    return longest


def print_cut_sequences(arms):
    """Compare what the engine sent with what the client got. A form repair can replace a cut reply before the client."""
    columns = {}
    for arm, runs in arms.items():
        of_engine = [[call.end for call in run.calls if call.tools] for run in runs.values()]
        of_client = [run.client_ends for run in runs.values()]
        for name, ends in ((f"{arm}, engine", of_engine), (f"{arm}, client", of_client)):
            longest = Counter(min(longest_cut_sequence(run_ends), 3) for run_ends in ends)
            columns[name] = {"Cut replies": sum(run_ends.count(CUT) for run_ends in ends),
                             "Cut replies directly after a cut reply": sum(
                                 pair == (CUT, CUT) for run_ends in ends for pair in pairwise(run_ends)),
                             "Runs, longest sequence 0": longest[0], "Runs, longest sequence 1": longest[1],
                             "Runs, longest sequence 2": longest[2], "Runs, longest sequence 3 or more": longest[3]}
    print_columns("Cut replies in sequence", columns)


# The table for the groups.

def print_groups(base, new, groups):
    """Compare each group with all tasks outside it."""
    print(f"\n### {RATE}, by task group\n")
    table_header(["Group", "Tasks", DELIVERED_BARE, DELIVERED_LEVEL1, "Change", "95 % interval",
                  "Change - change of the tasks outside", "95 % interval of this difference"])
    for name, tasks in groups.items():
        inside = task_totals(base, new, [key for key in base if key[0] in tasks])
        outside = task_totals(base, new, [key for key in base if key[0] not in tasks])
        in_total, out_total = add_tasks(inside), add_tasks(outside)
        in_values = bootstrap(inside, [RATE])[RATE]
        out_values = bootstrap(outside, [RATE], RANDOM_SEED + 1)[RATE]  # Another seed, so the draws are independent.
        change, other_change = MEASURES[RATE](*in_total), MEASURES[RATE](*out_total)
        table_row([name, len(tasks), in_total[0]["delivered"], in_total[1]["delivered"], percent(change),
                   interval(in_values), percent(change - other_change),
                   interval([a - b for a, b in zip(in_values, out_values)])])


# The scheduling deviation. This code does not use the order check of the registered calculation.

def started(row):
    return datetime.strptime(row["started_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def planned_position(arm, row, tasks):
    """Give the place of a run in the registered order, from 0. The first arm of a triple rotates."""
    task, seed = tasks.index(row["task"]), SEEDS.index(row["seed"])
    place_in_triple = (ARMS.index(arm) - task - seed) % 3
    return 3 * (seed * len(tasks) + task) + place_in_triple


def order_faults(rows, tasks):
    """Give each run that started at a wrong place, or before the end of the run before it. rows holds (arm, row)."""
    rows = sorted(rows, key=lambda item: started(item[1]))
    faults = [f"place {place}: a run of a different place" for place, (arm, row) in enumerate(rows)
              if planned_position(arm, row, tasks) != place]
    # started_utc has no parts of a second, so a run can start up to one second after it.
    faults += [f"place {place}: an overlap with the run before it" for place, ((_, before), (_, row))
               in enumerate(pairwise(rows), 1) if started(row) + 1 <= started(before) + before["wall_s"]]
    return faults


def read_blocks(round_folder, rows):
    """Give the runs of each block from its start and end. Stop when its folder names other runs."""
    blocks = {}
    for folder in sorted((round_folder / "bookings").iterdir()):
        start, end = (int((folder / name).read_text(encoding="utf-8")) for name in ("start", "end"))
        inside = [(arm, row) for arm, row in rows if start <= started(row) < end]
        if {f"{arm}-{row['run']}" for arm, row in inside} != {attempt.name for attempt in (folder / "attempts").iterdir()}:
            sys.exit(f"{folder.name}: the times and the folder give different runs")
        blocks[int(folder.name.removeprefix("b"))] = inside
    return blocks


def print_schedule(round_folder, arms):
    """Print the blocks and the checks. Give the pairs (task, seed) of the blocks with two seeds."""
    rows = [(arm, run.row) for arm, runs in arms.items() for run in runs.values()]
    blocks = read_blocks(round_folder, rows)
    print("\n### Blocks of runs\n")
    table_header(["Block", "Runs", "Runs of each seed", "Incomplete triples",
                  "Milliseconds / generated token, bare", "level1"])
    for number_of_block, inside in blocks.items():
        seeds = Counter(row["seed"] for _, row in inside)
        triples = Counter((row["task"], row["seed"]) for _, row in inside)
        speeds = []
        for arm in ("bare", "level1"):
            runs = [arms[arm][row["task"], row["seed"]] for name, row in inside if name == arm]
            generated = sum(run.row["generated_tokens"] for run in runs)
            speeds.append(f"{1000 * engine_time(runs)['generate'] / generated:.3f}")
        table_row([number_of_block, len(inside), ", ".join(f"{count} of seed {seed}" for seed, count in sorted(seeds.items())),
                   sum(count != 3 for count in triples.values()), *speeds])

    faults = order_faults(rows, sorted({row["task"] for _, row in rows}))
    sizes = [path.stat().st_size for path in (round_folder / "v3").glob("capture-*.jsonl")]
    print(f"\nRuns: {len(rows)}. Runs in a block: {sum(map(len, blocks.values()))}. "
          f"Faults of the order or overlaps: {faults or 'none'}")
    print(f"Capture files: {len(sizes)}. Largest: {max(sizes)} bytes. "
          f"Files at or above the limit: {sum(size >= CAPTURE_LIMIT for size in sizes)}")
    print("Runs with a call of V3: " + ", ".join(
        f"{arm} {sum(run.used_v3 for run in runs.values())}" for arm, runs in arms.items()))
    return {(row["task"], row["seed"]) for inside in blocks.values() if len({row["seed"] for _, row in inside}) > 1
            for _, row in inside}


def print_without_blocks(arms, two_seeds):
    """Give the main numbers without the blocks with two seeds. This is a sensitivity check only."""
    print("\n### With and without the blocks with two seeds\n")
    table_header(["Comparison", "Pairs", "Delivery rate, difference", RATE])
    for base, new in (("level1", "chain"), ("bare", "chain"), ("bare", "level1")):
        for name, keys in (("all blocks", list(arms[base])),
                           ("without them", [key for key in arms[base] if key not in two_seeds])):
            off, on = add_tasks(task_totals(arms[base], arms[new], keys))
            table_row([f"{new} against {base}, {name}", len(keys),
                       f"{MEASURES['Delivery rate, difference'](off, on):+.4f}", percent(MEASURES[RATE](off, on))])


# The size of a new comparison.

def tasks_for_power(changes, tasks, effect):
    """Give the number of tasks for 80 % power with a two-sided test at 5 %, by the normal approximation.
    changes holds the bootstrap changes of the rate for this number of tasks."""
    deviation_of_one_task = stdev(log(1 + change) for change in changes) * sqrt(tasks)
    return ((1.960 + 0.842) * deviation_of_one_task / log(1 + effect)) ** 2


def print_power(base, new, changes):
    tasks = len({task for task, _ in base})
    gpu_hours = sum(run.row["gpu_s"] for arm in (base, new) for run in arm.values()) / 3600
    print("\n### Size of a new comparison for 80 % power, with two arms and five seeds\n")
    table_header(["True change", "Tasks", "Runs", "GPU hours"])
    for effect in (0.05, 0.10, 0.117, 0.20):
        needed = tasks_for_power(changes, tasks, effect)
        table_row([percent(effect), f"{needed:.0f}", f"{needed * 2 * len(SEEDS):.0f}", f"{needed * gpu_hours / tasks:.0f}"])


def main():
    round_folder, classifier_folder, suite = (Path(folder) for folder in sys.argv[1:4])
    # exchange() uses hash(), which gives equal values only in processes with the same start. "fork" keeps that.
    with ProcessPoolExecutor(len(ARMS), mp_context=get_context("fork")) as pool:
        arms = dict(zip(ARMS, pool.map(read_arm, repeat(round_folder), ARMS)))
    bare, level1 = arms["bare"], arms["level1"]
    columns = {arm: arm_totals(list(runs.values())) for arm, runs in arms.items()}
    check_published(columns)
    print("Exploratory analysis. The totals of bare and level1 are the published ones.")

    print_columns("Totals", columns)
    values = print_changes("level1 against bare", bare, level1, list(bare))
    print_task_test(bare, level1)
    print(f"Tasks with an error of bare: {len({task for (task, _), run in bare.items() if run.loss == ERROR})}")
    print_seeds(bare, level1)
    print_changes("chain against bare", bare, arms["chain"], list(bare))

    print_factors(bare, level1)
    print_engine_time(arms)
    print_reply_ends(arms)
    print_run_ends(arms)
    print_token_difference(bare, level1)
    print_actions(bare, level1)
    print_first_differences(bare, level1)
    print_prompt_reading(arms)

    others = print_error_pairs(bare, level1)
    print_changes("level1 against bare, without the pairs with a bare error", bare, level1, others)
    print_cut_sequences(arms)

    classifier, specs = load_classifier(classifier_folder, suite)
    groups = task_groups(bare.values(), classifier, specs)
    groups["not session scripts"] = {task for task, _ in bare} - groups["session scripts"]
    print_groups(bare, level1, groups)
    print_without_blocks(arms, print_schedule(round_folder, arms))
    print_power(bare, level1, values[RATE])


if __name__ == "__main__":
    main()
