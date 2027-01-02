"""Give each stored run of two rounds one primary class and its overlap flags, and print the totals.

docs/reports/4.0/capability-gap-review.md holds the rules and the result. The data file has no text and no task name.

Usage:
  python3 capability_gap_review.py count ROUND FOLDER     print one JSON row for each run. ROUND is evidence or parts
  python3 capability_gap_review.py tables DATA.json       check the published totals and print the tables
  python3 capability_gap_review.py power DATA.json        print the power of a round that tests a line on unopened folders
DATA.json is one list with the rows of both rounds: jq -sc . evidence.jsonl parts.jsonl
"""
import json
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from client_results import reply_calls, user_kind
from evidence_chain_count import read_turns
from evidence_chain_early_check import remove_variables
from evidence_chain_loss_classes import (DELIVERED, ERROR, FALSE_CLAIM, LIMIT_ON_CORRECT_WORK, LIMIT_ON_WRONG_WORK,
                                         after_last_change, loss_class)
from evidence_chain_round import client_requests
from false_completion_rates import test_events, test_record
from level_1_against_bare import CUT, CUT_REASONING, FORM_REPAIR, MASKING, longest_cut_sequence, read_log
from phase0_compare import measure, read_jsonl, sign_test
from phase0_relay import REFUSAL_TEXT

ROUNDS = {"evidence": (("bare", "level1", "chain"), range(80, 85)),
          "parts": (("bare", "level1", "integrated"), range(88, 92))}

# error, delivered, correct work that a limit ended, false claim, limit on wrong work.
# The sources are evidence-chain-loss-classes.md and integrated-round-small-parts-results.md.
LOSS_ORDER = (ERROR, DELIVERED, LIMIT_ON_CORRECT_WORK, FALSE_CLAIM, LIMIT_ON_WRONG_WORK)
PUBLISHED = {
    ("evidence", "bare"): (6, 190, 0, 80, 24),
    ("evidence", "level1"): (0, 198, 0, 84, 18),
    ("evidence", "chain"): (1, 201, 0, 76, 22),
    ("parts", "bare"): (7, 153, 0, 52, 24),
    ("parts", "level1"): (0, 174, 0, 48, 14),
    ("parts", "integrated"): (1, 179, 0, 36, 20),
}
SAMPLE_SEED = 1711  # It draws the ten pairs of the independent challenge, and the shuffles of same_task_rates().
SHUFFLES = 2000
PARTS_TASKS = 59  # the tasks of the small-parts round
SMALLEST_GAIN = 0.03  # of all tasks, ADR 0027
PATH = re.compile(r"(?<![\w/.:-])[\w/.-]+[*{<]?")  # with the first character of a file pattern


def primary_class(loss, last_test, claimed):
    """Divide a false claim by the last test of the run, and a limit on wrong work by an earlier claim."""
    if loss == FALSE_CLAIM:
        return f"{loss}, last test: {last_test}"
    if loss == LIMIT_ON_WRONG_WORK:
        return f"{loss}, {'claim before' if claimed else 'no claim'}"
    return loss


def is_summary_request(request):
    last = request["body"]["messages"][-1]
    return last["role"] == "user" and user_kind(last["content"]) in ("summary request", "summary retry")


def named_folders(text):
    """Give each relative folder of two or more parts that ends the path or has a file pattern: a/b/ or a/b/*.csv"""
    paths = [path.rpartition("/") for path in PATH.findall(text)]
    return {folder for folder, _, file in paths
            if "/" in folder and all(folder.split("/")) and "." not in folder and (not file or file[-1] in "*{<")}


def has_unopened_folder(requests):
    """Tell if a Markdown file that the model read names a folder that is in no user message and in no tool call."""
    arguments, asked, documents = {}, set(), set()
    for message in (message for request in requests for message in request["body"]["messages"]):
        arguments |= {call["id"]: call["function"]["arguments"] for call in message.get("tool_calls") or ()}
        if message["role"] == "user" and user_kind(message["content"]) == "user":
            asked |= named_folders(message["content"])
        call = arguments.get(message.get("tool_call_id"), "")
        if len(call) < 400 and re.search(r"\.md\b", call):  # a longer call writes the file
            documents |= named_folders(message["content"].partition("\n")[2])
    last_calls = [call["arguments"] for call in reply_calls(requests[-1]["reply"])] if requests else []
    calls = "\n".join([*arguments.values(), *last_calls])
    return any(folder not in calls for folder in documents - asked)


def read_run(row, records, log_actions):
    """Give the data row of one run. log_actions is empty for the arm with no endpoint."""
    requests = client_requests(records)
    remove_variables(requests)
    for request in requests:
        if REFUSAL_TEXT in request["reply"]:  # the harness wrote this text at the token limit, so it is no claim
            request["finish_reason"] = "refused"
    turns = read_turns(requests, {})
    last_test = test_record(test_events(requests))
    claimed = any(turn.claim for turn in turns)
    loss = loss_class(row, records)
    measured = measure(row, records)
    actions = Counter(action for request in requests for action in log_actions.get(request.get("request_id"), ()))
    ends = [request.get("finish_reason") for request in requests]
    summaries = [request for request in requests if is_summary_request(request)]
    return {
        "seed": row["seed"], "stratum": row["stratum"], "session_script": row["messages"] > 1,
        "delivered": loss == DELIVERED, "loss": loss, "class": primary_class(loss, last_test, claimed),
        "last_test": last_test, "no_claim": not claimed, "token_limit": row["stop"] == "token_limit",
        "no_test_after_last_change": any(turn.changed for turn in turns) and not after_last_change(turns),
        "cut_replies": ends.count(CUT), "longest_cut_sequence": longest_cut_sequence(ends),
        "repeated_calls": measured.repeats, "repeated_failures": measured.repeated_failures,
        "client_summaries": len(summaries),
        "masked_summaries": sum(MASKING in log_actions.get(request.get("request_id"), ()) for request in summaries),
        "masked_requests": actions[MASKING], "returns_of_cut_reasoning": actions[CUT_REASONING],
        "form_repairs": actions[FORM_REPAIR], "unopened_folder": has_unopened_folder(requests),
        "gpu_s": round(row["gpu_s"], 1), "generated_tokens": row["generated_tokens"],
    }


def read_stored_run(job):
    folder, row, log_actions = job
    return read_run(row, read_jsonl(folder / row["requests_file"], "request file"), log_actions)


def count(name, folder):
    """Print the rows of one round. A task number is the place of the task in the sorted names of its round."""
    arms, seeds = ROUNDS[name]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for arm in arms:
            log_actions = {} if arm == "bare" else read_log(folder / f"endpoint-{arm}.log")
            rows = [row for row in read_jsonl(folder / arm / "runs.jsonl", "runs file") if row["seed"] in seeds]
            rows.sort(key=lambda row: (row["task"], row["seed"]))
            numbers = {task: number for number, task in enumerate(sorted({row["task"] for row in rows}), 1)}
            for row, run in zip(rows, pool.map(read_stored_run, [(folder / arm, row, log_actions) for row in rows])):
                print(json.dumps({"round": name, "arm": arm, "task": numbers[row["task"]]} | run))


# The tables. They need the data file only.

def check_published(arms):
    for key, expected in PUBLISHED.items():
        losses = Counter(run["loss"] for run in arms[key])
        found = tuple(losses[loss] for loss in LOSS_ORDER)
        if found != expected:
            raise SystemExit(f"{key}: {found} is not the published {expected}")


def changed_pairs(arms, name, base, other):
    """Give (base run, other run) of each pair in which only one arm delivers, by task number and seed."""
    runs = {(run["task"], run["seed"]): run for run in arms[name, base]}
    pairs = [(runs[run["task"], run["seed"]], run) for run in arms[name, other]]
    return [pair for pair in pairs if pair[0]["delivered"] != pair[1]["delivered"]]


def verification_sample(runs):
    """Give for each task the run with the lowest seed that failed after its last test passed."""
    sample = {}
    for run in sorted(runs, key=lambda run: run["seed"]):
        if not run["delivered"] and run["last_test"] == "passed":
            sample.setdefault(run["task"], run)
    return [sample[task] for task in sorted(sample)]


def other_provider_sample(arms):
    """Draw five harmed and five recovered pairs of level1 and integrated."""
    pairs = changed_pairs(arms, "parts", "level1", "integrated")
    draw = random.Random(SAMPLE_SEED)
    groups = {"harmed": [base for base, _ in pairs if base["delivered"]],
              "recovered": [base for base, _ in pairs if not base["delivered"]]}
    return {name: sorted((run["task"], run["seed"]) for run in draw.sample(runs, 5)) for name, runs in groups.items()}


FLAGS = {
    "no claim": lambda run: run["no_claim"],
    "token limit": lambda run: run["token_limit"],
    "last test passed": lambda run: run["last_test"] == "passed",
    "last test failed": lambda run: run["last_test"] == "failed",
    "no test": lambda run: run["last_test"] == "no record",
    "no test after the last change": lambda run: run["no_test_after_last_change"],
    "cut reply": lambda run: run["cut_replies"] > 0,
    "two or more cut replies in sequence": lambda run: run["longest_cut_sequence"] > 1,
    "repeated call": lambda run: run["repeated_calls"] > 0,
    "repeated failure": lambda run: run["repeated_failures"] > 0,
    "client summary": lambda run: run["client_summaries"] > 0,
    "masked client summary": lambda run: run["masked_summaries"] > 0,
    "masking": lambda run: run["masked_requests"] > 0,
    "return of cut reasoning": lambda run: run["returns_of_cut_reasoning"] > 0,
    "form repair": lambda run: run["form_repairs"] > 0,
    "unopened folder": lambda run: run["unopened_folder"],  # added after the first count, see the report
}


def same_task_rates(runs, holds):
    """Compare the rate of a flag in failed and delivered runs of the same tasks, so that hard tasks do not decide.

    Only a task with both outcomes counts. Each shuffle deals the outcomes of a task to its runs again. The last value
    is the share of shuffles that are at least as far from the expected number of failed runs with the flag.
    """
    tasks = defaultdict(list)
    for run in runs:
        tasks[run["round"], run["task"]].append((bool(holds(run)), run["delivered"]))
    mixed = [task for task in tasks.values() if len({delivered for _, delivered in task}) == 2]
    flagged = [[flag for flag, _ in task] for task in mixed]
    failures = [sum(not delivered for _, delivered in task) for task in mixed]
    expected = sum(number * sum(flags) / len(flags) for flags, number in zip(flagged, failures))
    in_failed = sum(flag and not delivered for task in mixed for flag, delivered in task)
    in_delivered = sum(flag and delivered for task in mixed for flag, delivered in task)
    draw = random.Random(SAMPLE_SEED)
    shuffled = [sum(sum(draw.sample(flags, number)) for flags, number in zip(flagged, failures))
                for _ in range(SHUFFLES)]
    as_far = sum(abs(number - expected) >= abs(in_failed - expected) - 1e-9 for number in shuffled) / SHUFFLES
    delivered_runs = sum(map(len, mixed)) - sum(failures)
    return f"{in_failed}/{sum(failures)}", f"{in_delivered}/{delivered_runs}", as_far


def print_tables(arms):
    for (name, arm), runs in arms.items():
        failed = [run for run in runs if not run["delivered"]]
        print(f"\n## {name}, {arm}: {len(runs)} runs, {len(failed)} failed\n\n| Class | Runs |\n| --- | ---: |")
        for label, number in sorted(Counter(run["class"] for run in failed).items()):
            print(f"| {label} | {number} |")
        print("\n| Flag | Failed runs | Delivered runs |\n| --- | ---: | ---: |")
        for label, holds in FLAGS.items():
            print(f"| {label} | {sum(map(holds, failed))} | {sum(map(holds, runs)) - sum(map(holds, failed))} |")
        seeds = Counter(run["task"] for run in runs if run["delivered"])
        spread = Counter(seeds[task] for task in {run["task"] for run in runs})
        print("\nTasks by number of delivered seeds:", dict(sorted(spread.items())))
    level1 = {name: arms[name, "level1"] for name in ROUNDS}
    for title, runs in {"both rounds": level1["evidence"] + level1["parts"], **level1}.items():
        print(f"\n## Level 1, {title}, tasks with both outcomes\n\n| Flag | Failed runs | Delivered runs | Chance |")
        print("| --- | ---: | ---: | ---: |")
        for label, holds in FLAGS.items():
            print("| " + " | ".join(map(str, (label, *same_task_rates(runs, holds)))) + " |")
    for name in ROUNDS:
        ends = {(run["task"], run["seed"]): run["loss"] for run in arms[name, "bare"]}
        changes = Counter((ends[run["task"], run["seed"]], run["loss"]) for run in level1[name])
        print(f"\nPairs of bare and level1, {name}:", *(f"{a} -> {b}: {n}" for (a, b), n in sorted(changes.items())), sep="\n- ")
        sample = verification_sample(arms[name, "level1"])
        print(f"\nVerification sample, {name}:", [(run["task"], run["seed"]) for run in sample])
    print("\nChallenge sample:", other_provider_sample(arms))


# The power of a round that tests a line on unopened folders.

def reminder_power(tasks, seeds, conversion, success, rounds=1000):
    """Give the share of simulated rounds with p <= 0.05, the share that also has the smallest gain, and the mean gain.

    p comes from a paired test that changes the sign of each task by chance.
    The gain counts all tasks of the round, and the line changes only `tasks`.

    tasks holds (delivered runs, failed runs with an unopened folder, runs) of Level 1. In the arm with the line, the
    part `conversion` of these failures opens the folder, and the part `success` of the opened ones is delivered.
    """
    draw = random.Random(SAMPLE_SEED)
    passed = useful = total = 0
    for _ in range(rounds):
        gains = []
        for delivered, unopened, runs in tasks:
            base = (delivered + 0.5) / (runs + 1)  # four runs give no certain 0 or 1
            other = min(1, base + unopened / runs * conversion * success)
            gains.append(sum((draw.random() < other) - (draw.random() < base) for _ in range(seeds)))
        significant, gain = sign_test(gains) <= 0.05, sum(gains) / (seeds * PARTS_TASKS)
        passed += significant
        useful += significant and gain >= SMALLEST_GAIN
        total += gain
    return passed / rounds, useful / rounds, total / rounds


def print_power(arms):
    """Use the tasks in which a run of any arm of the small-parts round has an unopened folder."""
    named = {run["task"] for (name, _), runs in arms.items() if name == "parts" for run in runs if run["unopened_folder"]}
    tasks, opened, seconds = [], [], []
    for task in sorted(named):
        runs = [run for run in arms["parts", "level1"] if run["task"] == task]
        unopened = sum(run["unopened_folder"] and not run["delivered"] for run in runs)
        tasks.append((sum(run["delivered"] for run in runs), unopened, len(runs)))
        seconds += [run["gpu_s"] for run in runs]
        if unopened:  # the success after the folder is open comes from the tasks that the line can change
            opened += [run["delivered"] for run in runs if not run["unopened_folder"]]
    success = sum(opened) / len(opened)
    print(f"{len(tasks)} tasks, {sum(seconds) / len(seconds):.0f} GPU s for each run.")
    print(f"Delivered runs of the runs that opened the folder: {sum(opened)} of {len(opened)}")
    print("\n| Failures that the line turns | Seeds | p alone | p and gain | Mean gain |\n| ---: | ---: | ---: | ---: | ---: |")
    for conversion in (0.25, 0.5, 0.75, 1):
        for seeds in (6, 10, 16):
            power, useful, gain = reminder_power(tasks, seeds, conversion, success)
            print(f"| {conversion:.0%} | {seeds} | {power:.2f} | {useful:.2f} | {gain:+.1%} |")


def main(arguments):
    if len(arguments) == 3 and arguments[0] == "count" and arguments[1] in ROUNDS:
        count(arguments[1], Path(arguments[2]))
    elif len(arguments) == 2 and arguments[0] in ("tables", "power"):
        arms = defaultdict(list)
        for run in json.loads(Path(arguments[1]).read_text(encoding="utf-8")):
            arms[run["round"], run["arm"]].append(run)
        check_published(arms)
        (print_tables if arguments[0] == "tables" else print_power)(arms)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
