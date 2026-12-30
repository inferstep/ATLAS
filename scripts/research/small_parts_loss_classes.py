"""Search the integrated round with the small parts for parts that offset each other.

docs/reports/4.0/small-parts-loss-classes.md defines each rule, term and table.
It prints anonymous counts and task numbers only. No private task name or text is printed.

Usage: python3 small_parts_loss_classes.py ROUND [--integrated-replay FILE]
ROUND holds bare, level1, integrated, endpoint-integrated.log and counted/{level1,small-parts.jsonl,context-method.jsonl}.
Python 3.12 or later. It needs no network and no other program.
"""
from __future__ import annotations

import argparse
import copy
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in ("research", "eval"):
    path = str(ROOT / "scripts" / folder)
    if path not in sys.path:
        sys.path.insert(0, path)

from context_method_loss_classes import (
    GPU_SECONDS, NEVER, OTHER, PACKET, REPLY, TOOL_RESULT, TOOL_RESULT_DIGITS,
    messages_read, newest_results, packet_of, without_digits,
)
from evidence_chain_early_check import remove_variables
from evidence_chain_loss_classes import (
    DELIVERED, ERROR, FALSE_CLAIM, LIMIT_ON_CORRECT_WORK, LIMIT_ON_WRONG_WORK,
    LOSS_CLASSES, PAIRS, compare_pairs, exchange, loss_class, print_columns,
)
from evidence_chain_round import LOG_FIELD, client_requests
from level_1_against_bare import read_call
from phase0_compare import (
    measure, median_turn_time, number, read_jsonl, result_text, table_header, table_row,
)
from small_parts_count import join_runs, read_lines

ARMS = ("bare", "level1", "integrated")
SEEDS = (88, 89, 90, 91)  # Seed 92 is partial and is in no table.
MASK_FROM_TOKENS = 16384
KEPT_RESULTS = 3
KEPT_STEPS = 5
PLAN_QUESTION_START = "Write a short plan for the work that is left"
REMOVED_PREFIX = "[result removed: "

MASKING = "masking"
REPAIR = "repair of reply"
KINDS = (PACKET, MASKING, TOOL_RESULT, TOOL_RESULT_DIGITS, REPLY, REPAIR, OTHER, NEVER)

RUNS_FILE = "runs.jsonl"
PACKET_ACT = "a packet"
PART_COLUMN = "Part or group"

# The published totals of docs/reports/4.0/integrated-round-small-parts-results.md for seeds 88 to 91.
PUBLISHED = {
    ERROR: [7, 0, 1],
    DELIVERED: [153, 174, 179],
    LIMIT_ON_CORRECT_WORK: [0, 0, 0],
    FALSE_CLAIM: [52, 48, 36],
    LIMIT_ON_WRONG_WORK: [24, 14, 20],
    "level1 and integrated: harmed, recovered": [19, 24],
    GPU_SECONDS: [64151.466, 59511.154, 65691.788],
    "generated tokens": [2676688, 2404386, 2663425],
    "tasks with ShortToolView": [59],
    "tasks with a packet": [35],
    "tasks with PlanElement": [30],
    "tasks with ApplyGate": [17],
    "tasks with LoopChecks": [4],
}

# The parts and groups in the pair tables.
PART_KEYS = (
    (PACKET_ACT, "a packet (CompiledPrompt + context method + PlanElement)"),
    ("PlanElement", "PlanElement (inside a packet)"),
    ("SessionScope", "SessionScope (task cards or session rules)"),
    ("SessionRank", "SessionRank (old regions)"),
    ("SessionRecall", "SessionRecall (recalled regions)"),
    ("MaskingTuned", "MaskingTuned"),
    ("ApplyGate", "ApplyGate"),
    ("LoopChecks", "LoopChecks"),
    ("any_other", "any part other than ShortToolView"),
    ("ShortToolView", "ShortToolView"),
)
OTHER_PART_KEYS = (PACKET_ACT, "PlanElement", "SessionScope", "SessionRank", "SessionRecall",
                   "MaskingTuned", "ApplyGate", "LoopChecks")
LOG_TASK_ACTS = ("ShortToolView", PACKET_ACT, "PlanElement", "ApplyGate", "LoopChecks")
INPUT_ACT_KEYS = frozenset({PACKET_ACT, "PlanElement", "SessionScope", "SessionRank", "SessionRecall", "MaskingTuned"})
REPLY_ACT_KEYS = frozenset({"ApplyGate", "LoopChecks"})
SMALL_REPLAY_FIELDS = (
    ("ShortToolView", "short_tool_view"),
    ("PlanElement", "plan_element"),
    ("MaskingTuned", "masking_tuned_full"),
    ("ApplyGate", "apply_gate"),
    ("LoopChecks", "loop_checks"),
)
CONTEXT_REPLAY_FIELDS = (
    (PACKET_ACT, "packets"),
    ("SessionScope", "scopes"),
    ("SessionRank", "regions"),
    ("SessionRecall", "recalled"),
)


@dataclass
class Turn:
    request_id: str | None
    messages: list
    engine_reply: int
    work_reply: int
    work_messages: list


@dataclass
class RunData:
    row: dict
    measured: object
    loss: str
    turns: list
    costs: list
    request_ids: set
    plan_engine_calls: list
    refused_engine_calls: int


def is_plan_call(record):
    """Tell if an engine call is an extra plan call of PlanElement."""
    body = record.get("body") or {}
    if body.get("tool_choice") != "none":
        return False
    last_message = next(reversed(body.get("messages") or ()), None)
    return last_message is not None and result_text(last_message).startswith(PLAN_QUESTION_START)


def answered_turns(records):
    """Pair each client work request with its first admitted main engine call (skipping PlanElement calls)."""
    turns, waiting = [], None
    for record in records:
        if record["kind"] == "work":
            waiting = record
        elif (record["kind"] == "engine_call" and "call" in record and record["body"].get("tools")
              and not is_plan_call(record) and waiting is not None):
            turns.append(Turn(
                request_id=waiting.get("request_id"),
                messages=messages_read(record),
                engine_reply=exchange({"status": None} | record)[2],
                work_reply=exchange({"status": None} | waiting)[2],
                work_messages=waiting["body"]["messages"],
            ))
            waiting = None
    return turns


def read_run(row, records):
    """Read one run's loss class, turns, admitted engine costs and plan calls.

    Original records are preserved for comparing model inputs in turns.
    remove_variables runs on a copy before measure and loss_class analyze commands.
    """
    admitted_calls = [record for record in records if record["kind"] == "engine_call" and "call" in record]
    refused_calls = sum(1 for record in records if record["kind"] == "engine_call" and "call" not in record)
    request_ids = {record["request_id"] for record in records if "request_id" in record}
    turns = answered_turns(records)
    cleaned = copy.deepcopy(records)
    remove_variables(client_requests(cleaned))
    return RunData(
        row=row,
        measured=measure(row, cleaned),
        loss=loss_class(row, cleaned),
        turns=turns,
        costs=[read_call(call, ()) for call in admitted_calls],
        request_ids=request_ids,
        plan_engine_calls=[call for call in admitted_calls if is_plan_call(call)],
        refused_engine_calls=refused_calls,
    )


def load_arm_runs(folder, arm):
    """Load all runs of seeds 88 to 91 for one arm."""
    rows = read_jsonl(folder / arm / RUNS_FILE, f"{arm} runs file")
    runs = []
    for row in rows:
        if row["seed"] in SEEDS:
            records = read_jsonl(folder / arm / row["requests_file"], f"{arm} request file")
            runs.append(read_run(row, records))
    return runs


def read_endpoint_log(path):
    """Read the fields of each log line that names a request."""
    lines = []
    for text in path.read_text(encoding="utf-8").splitlines():
        fields = {name: value.strip('"') for name, value in LOG_FIELD.findall(text)}
        if "request_id" in fields:
            lines.append(fields)
    return lines


def results_before_steps(messages, results, steps):
    """Mirror mask.go resultsBeforeSteps: tool results older than the newest steps."""
    older = list(results)
    for _ in range(steps):
        if not older:
            break
        call = older[-1]
        while call >= 0 and not messages[call].get("tool_calls"):
            call -= 1
        while older and older[-1] > call:
            older.pop()
    return older


def masking_tuned_changed_request(messages, mask_line, sent_packet):
    """Tell if MaskingTuned changed the request body compared to Level 1 Masking."""
    if sent_packet or not mask_line:
        return False
    original = int(mask_line.get("original", 0))
    budget = int(mask_line.get("budget", 0))
    kept_steps = int(mask_line.get("kept_steps", 0))
    over = original > budget
    if not over and original < MASK_FROM_TOKENS:
        return False
    if over and kept_steps == 0:
        return False
    results = [idx for idx, msg in enumerate(messages) if msg.get("role") == "tool"]
    older_level1 = results[:max(len(results) - KEPT_RESULTS, 0)]
    older_tuned = results_before_steps(messages, results, KEPT_STEPS)
    return older_level1 != older_tuned


def packet_sub_acts(line):
    """Extract packet and context-method sub-acts from a compiled_prompt outcome=sent log line."""
    acts = {PACKET_ACT}
    if int(line.get("cards", 0)) + int(line.get("rules", 0)) > 0:
        acts.add("SessionScope")
    if int(line.get("regions", 0)) > 0:
        acts.add("SessionRank")
    if int(line.get("regions_recalled", 0)) > 0:
        acts.add("SessionRecall")
    return acts


def acts_from_log_lines(lines):
    """Extract the set of acting part keys from the log lines of one request."""
    acts = set()
    for line in lines:
        stage, outcome, check = line.get("stage"), line.get("outcome"), line.get("check")
        if stage == "tool_view" and outcome == "short":
            acts.add("ShortToolView")
        elif stage == "compiled_prompt" and outcome == "sent":
            acts.update(packet_sub_acts(line))
        elif stage == "plan_element" and outcome in ("made", "reused"):
            acts.add("PlanElement")
        elif check == "apply":
            acts.add("ApplyGate")
        elif check == "loop":
            acts.add("LoopChecks")
    return acts


def index_integrated_log(runs, log_lines):
    """Join endpoint-integrated.log lines to counted integrated runs by request_id."""
    run_of = {req_id: (run.row["task"], run.row["seed"]) for run in runs for req_id in run.request_ids}
    by_request = {}
    by_run = {(run.row["task"], run.row["seed"]): [] for run in runs}
    for line in log_lines:
        req_id = line["request_id"]
        if req_id in run_of:
            by_request.setdefault(req_id, []).append(line)
            by_run[run_of[req_id]].append(line)
    return by_request, by_run


def integrated_acts_by_run(runs, by_run, replay_by_pair=None):
    """Give the set of acting parts for each counted integrated run.

    When replay_by_pair is provided, MaskingTuned comes from TestSmallPartsReplay (masking_tuned_full > 0).
    Otherwise, MaskingTuned uses log lines with kept_steps != 0 as an upper limit.
    """
    result = {}
    kept_steps_runs = set()
    for run in runs:
        key = (run.row["task"], run.row["seed"])
        lines = by_run[key]
        acts = acts_from_log_lines(lines)
        has_kept_steps = any(line.get("stage") == "mask" and line.get("kept_steps", "0") != "0" for line in lines)
        if has_kept_steps:
            kept_steps_runs.add(key)
        if replay_by_pair is not None:
            if replay_by_pair[key]["masking_tuned_full"] > 0:
                acts.add("MaskingTuned")
        elif has_kept_steps:
            acts.add("MaskingTuned")
        if any(part in acts for part in OTHER_PART_KEYS):
            acts.add("any_other")
        result[key] = acts
    return result, kept_steps_runs


def read_replay_map(replay_path, rows_path, folder_name):
    """Join a replay JSONL file with its runs.jsonl and index by (task, seed) for seeds 88 to 91."""
    joined = join_runs(read_lines(replay_path), read_lines(rows_path), folder_name)
    return {(row["task"], row["seed"]): line for row, line in joined if row["seed"] in SEEDS}


def level1_predicted_acts(folder):
    """Read predicted acts in level1 from counted/{small-parts,context-method}.jsonl."""
    base = folder / "counted" if (folder / "counted" / "level1" / RUNS_FILE).exists() else folder
    rows_path = base / "level1" / RUNS_FILE
    small = read_replay_map(base / "small-parts.jsonl", rows_path, "level1")
    context = read_replay_map(base / "context-method.jsonl", rows_path, "level1")
    result = {}
    for key, s_line in small.items():
        c_line = context[key]
        acts = {name for name, field in SMALL_REPLAY_FIELDS if s_line[field] > 0}
        acts.update(name for name, field in CONTEXT_REPLAY_FIELDS if c_line[field] > 0)
        if any(part in acts for part in OTHER_PART_KEYS):
            acts.add("any_other")
        result[key] = acts
    return result


def turn_acts(turn, log_by_request):
    """Give the set of non-ShortToolView parts that acted on this integrated turn."""
    lines = log_by_request.get(turn.request_id, [])
    acts = acts_from_log_lines(lines) - {"ShortToolView"}
    mask_line = next((line for line in lines if line.get("stage") == "mask"), None)
    if masking_tuned_changed_request(turn.work_messages, mask_line, PACKET_ACT in acts):
        acts.add("MaskingTuned")
    return acts


def masking_differs(off_messages, on_messages):
    """Tell if two equal-length message lists differ only in masked tool results."""
    if len(off_messages) != len(on_messages):
        return False
    saw_mask_diff = False
    for off_msg, on_msg in zip(off_messages, on_messages):
        if off_msg == on_msg:
            continue
        if off_msg[0] != "tool" or on_msg[0] != "tool":
            return False
        if not (off_msg[1].startswith(REMOVED_PREFIX) or on_msg[1].startswith(REMOVED_PREFIX)):
            return False
        saw_mask_diff = True
    return saw_mask_diff


def turn_difference(off_t, on_t, prior_act, acts):
    """Compare one aligned turn pair. Give (kind, before_other_act) or None if equal."""
    off_res, on_res = newest_results(off_t.messages), newest_results(on_t.messages)
    if off_res != on_res:
        kind = TOOL_RESULT_DIGITS if without_digits(off_res) == without_digits(on_res) else TOOL_RESULT
        return kind, not prior_act
    input_act = bool(acts & INPUT_ACT_KEYS)
    if off_t.messages != on_t.messages:
        if packet_of(on_t.messages):
            return PACKET, False
        if masking_differs(off_t.messages, on_t.messages):
            return MASKING, False
        return OTHER, not prior_act and not input_act
    if off_t.engine_reply != on_t.engine_reply:
        return REPLY, not prior_act and not input_act
    if off_t.work_reply != on_t.work_reply:
        any_act = bool(acts & (INPUT_ACT_KEYS | REPLY_ACT_KEYS))
        return REPAIR, not prior_act and not any_act
    return None


def first_difference_pair(off_turns, on_turns, log_by_request):
    """Name the first difference of a pair and tell if it came before each act other than ShortToolView."""
    prior_act = False
    for idx, (off_t, on_t) in enumerate(zip(off_turns, on_turns)):
        acts = turn_acts(on_t, log_by_request)
        diff = turn_difference(off_t, on_t, prior_act, acts)
        if diff is not None:
            return diff[0], idx, diff[1]
        prior_act |= bool(acts & (INPUT_ACT_KEYS | REPLY_ACT_KEYS))
    if len(off_turns) == len(on_turns):
        return NEVER, None, not prior_act
    return OTHER, min(len(off_turns), len(on_turns)), not prior_act


def check_published(arms, integrated_acts):
    """Stop with an error when any total differs from the published results page."""
    totals = {loss: [sum(run.loss == loss for run in arms[arm]) for arm in ARMS] for loss in LOSS_CLASSES}
    pair_names = [name for name, _, _ in compare_pairs(arms["level1"], arms["integrated"])]
    totals["level1 and integrated: harmed, recovered"] = [pair_names.count("harmed"), pair_names.count("recovered")]
    totals[GPU_SECONDS] = [round(sum(run.row["gpu_s"] for run in arms[arm]), 3) for arm in ARMS]
    totals["generated tokens"] = [sum(run.row["generated_tokens"] for run in arms[arm]) for arm in ARMS]
    for part in LOG_TASK_ACTS:
        tasks = {task for (task, _), acts in integrated_acts.items() if part in acts}
        totals[f"tasks with {part}"] = [len(tasks)]
    print_columns("Published totals check (bare, level1, integrated)", totals,
                  {"This count": totals, "Published": PUBLISHED})
    if totals != PUBLISHED:
        sys.exit("a total differs from the published one")


def print_efficiency(arms):
    """Print the efficiency table for bare, level1 and integrated."""
    print("\n### Efficiency of each arm (seeds 88 to 91)\n")
    table_header(["Measure", *ARMS])
    stats = {}
    for arm in ARMS:
        runs = arms[arm]
        gpu_s = sum(run.row["gpu_s"] for run in runs)
        generated = sum(run.row["generated_tokens"] for run in runs)
        won = [run for run in runs if run.loss == DELIVERED]
        tasks = len({run.row["task"] for run in won})
        stats[arm] = {
            "Delivered runs, of 236": len(won),
            "Delivery rate": f"{len(won) / len(runs):.4f}",
            "Delivered tasks, of 59": tasks,
            "Delivered tasks / GPU hour": number(tasks * 3600 / gpu_s),
            "Delivered runs / GPU hour": number(len(won) * 3600 / gpu_s),
            "Generated tokens / delivered task": number(generated / tasks if tasks else None),
            "Median turn (s)": number(median_turn_time(run.measured for run in runs)),
            GPU_SECONDS: number(gpu_s),
            "Generated tokens": generated,
        }
    for measure_name in stats["bare"]:
        table_row([measure_name, *(stats[arm][measure_name] for arm in ARMS)])


def rule_b_holds(with_pairs, without_pairs):
    """Evaluate the four points of Rule B on one view."""
    with_harmed = [pair for pair in with_pairs if pair[0] == "harmed"]
    with_recovered = [pair for pair in with_pairs if pair[0] == "recovered"]
    without_harmed = [pair for pair in without_pairs if pair[0] == "harmed"]
    without_recovered = [pair for pair in without_pairs if pair[0] == "recovered"]
    harmed_tasks = len({pair[2].row["task"] for pair in with_harmed})
    holds = (
        len(with_harmed) > len(with_recovered)
        and harmed_tasks >= 4
        and len(without_recovered) > len(without_harmed)
        and len(without_pairs) > 0
    )
    return holds, harmed_tasks


def print_part_outcomes(pairs, view_acts, title):
    """Print all 236 pairs by outcome for each part or group, with and without its act."""
    print(f"\n### Pair outcomes by part or group ({title})\n")
    table_header([PART_COLUMN, "Act", "Harmed", "Recovered", "Delivered in both", "In no arm",
                  "All", "Harmed tasks", "Rule B in view"])
    rule_b = {}
    for key, label in PART_KEYS:
        with_p = [pair for pair in pairs if key in view_acts[(pair[2].row["task"], pair[2].row["seed"])]]
        without_p = [pair for pair in pairs if key not in view_acts[(pair[2].row["task"], pair[2].row["seed"])]]
        holds, harmed_tasks = rule_b_holds(with_p, without_p)
        rule_b[key] = holds
        for status, group, h_tasks, flag in (
            ("with act", with_p, harmed_tasks, "yes" if holds else "no"),
            ("without act", without_p, len({pair[2].row["task"] for pair in without_p if pair[0] == "harmed"}), "-"),
        ):
            counts = Counter(pair[0] for pair in group)
            table_row([label, status, counts["harmed"], counts["recovered"],
                       counts["delivered in both"], counts["in no arm"], len(group), h_tasks, flag])
    return rule_b


def print_loss_classes_by_part(pairs, view_acts, title):
    """Print the loss class in each arm of harmed and recovered pairs for each part or group."""
    print(f"\n### Loss classes of harmed and recovered pairs ({title})\n")
    table_header([
        PART_COLUMN, "Act",
        "Harmed: false claim", "Harmed: limit on wrong work", "Harmed: error", "Harmed: all",
        "Recovered: false claim", "Recovered: limit on wrong work", "Recovered: error", "Recovered: all",
    ])
    for key, label in PART_KEYS:
        with_p = [pair for pair in pairs if key in view_acts[(pair[2].row["task"], pair[2].row["seed"])]]
        without_p = [pair for pair in pairs if key not in view_acts[(pair[2].row["task"], pair[2].row["seed"])]]
        for status, group in (("with act", with_p), ("without act", without_p)):
            harmed = Counter(on.loss for name, _, on in group if name == "harmed")
            recovered = Counter(off.loss for name, off, _ in group if name == "recovered")
            table_row([
                label, status,
                harmed[FALSE_CLAIM], harmed[LIMIT_ON_WRONG_WORK], harmed[ERROR], harmed.total(),
                recovered[FALSE_CLAIM], recovered[LIMIT_ON_WRONG_WORK], recovered[ERROR], recovered.total(),
            ])


def print_first_differences(pairs, log_by_request):
    """Print the first difference of all pairs and of the 43 changed pairs, with timing before other acts."""
    by_outcome = {name: Counter() for name in PAIRS.values()}
    changed_before = Counter()
    changed_total = Counter()
    reply_turns_all = Counter()
    reply_turns_changed = Counter()
    for name, off, on in pairs:
        kind, index, before = first_difference_pair(off.turns, on.turns, log_by_request)
        by_outcome[name][kind] += 1
        if kind == REPLY:
            reply_turns_all[index] += 1
        if name in ("harmed", "recovered"):
            changed_total[name] += 1
            if kind == REPLY:
                reply_turns_changed[index] += 1
            if before:
                changed_before[name] += 1
                changed_before[f"kind:{kind}"] += 1
    print_columns("First difference of all 236 pairs", KINDS,
                  by_outcome | {"all": sum(by_outcome.values(), Counter())})
    all_turns = ", ".join(f"turn {idx}={count}" for idx, count in sorted(reply_turns_all.items()))
    chg_turns = ", ".join(f"turn {idx}={count}" for idx, count in sorted(reply_turns_changed.items()))
    print(f"\nTurn index of '{REPLY}' pairs: all ({all_turns}); changed ({chg_turns})")
    print("\n### First difference before each act other than ShortToolView (43 changed pairs)\n")
    table_header(["Group", "Changed pairs", "Before each act other than ShortToolView"])
    table_row(["harmed", changed_total["harmed"], changed_before["harmed"]])
    table_row(["recovered", changed_total["recovered"], changed_before["recovered"]])
    table_row(["all changed", changed_total["harmed"] + changed_total["recovered"],
               changed_before["harmed"] + changed_before["recovered"]])


def print_cost_split(pairs, integrated_acts, by_run):
    """Split GPU seconds and generated tokens by packet presence, and summarize PlanElement extra calls."""
    groups = {
        "with a packet in integrated": [pair for pair in pairs if PACKET_ACT in integrated_acts[(pair[2].row["task"], pair[2].row["seed"])]],
        "without a packet in integrated": [pair for pair in pairs if PACKET_ACT not in integrated_acts[(pair[2].row["task"], pair[2].row["seed"])]],
        "all pairs": list(pairs),
    }
    print("\n### Cost of integrated against level1 by packet\n")
    table_header(["Pairs", "Number", "GPU s, level1", "GPU s, integrated", "Extra GPU s",
                  "Generated tokens, level1", "Generated tokens, integrated", "Extra tokens",
                  "Engine calls, level1", "Engine calls, integrated",
                  "Gen s, level1", "Gen s, integrated", "Prompt s, level1", "Prompt s, integrated"])
    for name, group in groups.items():
        off_runs = [off for _, off, _ in group]
        on_runs = [on for _, _, on in group]
        off_gpu = sum(run.row["gpu_s"] for run in off_runs)
        on_gpu = sum(run.row["gpu_s"] for run in on_runs)
        off_tok = sum(run.row["generated_tokens"] for run in off_runs)
        on_tok = sum(run.row["generated_tokens"] for run in on_runs)
        off_costs = [cost for run in off_runs for cost in run.costs]
        on_costs = [cost for run in on_runs for cost in run.costs]
        table_row([
            name, len(group),
            f"{off_gpu:.3f}", f"{on_gpu:.3f}", f"{on_gpu - off_gpu:+.3f}",
            off_tok, on_tok, f"{on_tok - off_tok:+d}",
            len(off_costs), len(on_costs),
            f"{sum(c.generate_s for c in off_costs):.1f}", f"{sum(c.generate_s for c in on_costs):.1f}",
            f"{sum(c.read_s for c in off_costs):.1f}", f"{sum(c.read_s for c in on_costs):.1f}",
        ])
    off_refused = sum(off.refused_engine_calls for _, off, _ in pairs)
    on_refused = sum(on.refused_engine_calls for _, _, on in pairs)
    print(f"\nRefused engine requests (no call number, excluded above): level1={off_refused}, integrated={on_refused}")

    plan_log = [line for lines in by_run.values() for line in lines
                if line.get("stage") == "plan_element" and int(line.get("calls", 0)) > 0]
    outcomes = Counter(line.get("outcome", "") for line in plan_log)
    plan_calls = sum(int(line["calls"]) for line in plan_log)
    plan_tokens = sum(int(line.get("generated", 0)) for line in plan_log)
    plan_wall_s = sum(int(line.get("duration_ms", 0)) for line in plan_log) / 1000.0
    plan_engine = [call for _, _, on in pairs for call in on.plan_engine_calls]
    plan_engine_costs = [read_call(call, ()) for call in plan_engine]
    plan_engine_tok = sum(call.get("completion_tokens") or 0 for call in plan_engine)
    plan_engine_gpu_s = sum(cost.generate_s + cost.read_s for cost in plan_engine_costs)
    print("\n### Extra calls of PlanElement\n")
    table_header(["Source", "Calls", "Generated tokens", "Time (s)", "Note"])
    table_row(["endpoint log (stage=plan_element, calls > 0)", plan_calls, plan_tokens, f"{plan_wall_s:.3f}",
               "endpoint wall clock, different clock from engine GPU seconds; outcomes: "
               + ", ".join(f"{k}={v}" for k, v in sorted(outcomes.items()))])
    table_row(["engine call records (tool_choice=none, plan prompt)", len(plan_engine), plan_engine_tok,
               f"{plan_engine_gpu_s:.3f}", "engine timing sum (prompt + generation), included in integrated GPU seconds"])


def print_changed_pairs_index(pairs, integrated_acts, level1_acts, log_by_request, task_numbers):
    """Print an anonymous index of the 43 changed pairs by task number and seed."""
    print("\n### Anonymous index of the 43 changed pairs\n")
    table_header(["Task #", "Seed", "Outcome", "Class in level1", "Class in integrated",
                  "First difference", "Before other act", "Acts in integrated", "Predicted acts in level1"])
    for name, off, on in pairs:
        if name not in ("harmed", "recovered"):
            continue
        key = (on.row["task"], on.row["seed"])
        kind, _, before = first_difference_pair(off.turns, on.turns, log_by_request)
        on_list = ", ".join(sorted(integrated_acts[key] - {"ShortToolView", "any_other"})) or "only ShortToolView"
        off_list = ", ".join(sorted(level1_acts[key] - {"ShortToolView", "any_other"})) or "only ShortToolView"
        table_row([task_numbers[on.row["task"]], on.row["seed"], name, off.loss, on.loss,
                   kind, "yes" if before else "no", on_list, off_list])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("round", type=Path, help="Private round folder")
    parser.add_argument("--integrated-replay", type=Path, default=None,
                        help="Output JSONL of TestSmallPartsReplay on the counted integrated runs")
    args = parser.parse_args(argv)

    arms = {arm: load_arm_runs(args.round, arm) for arm in ARMS}
    log_path = args.round / "final-view" / "endpoint-integrated.log"
    if not log_path.exists():
        log_path = args.round / "endpoint-integrated.log"
    by_request, by_run = index_integrated_log(arms["integrated"], read_endpoint_log(log_path))

    replay_by_pair = None
    if args.integrated_replay is not None:
        counted_rows = [run.row for run in arms["integrated"]]
        joined = join_runs(read_lines(args.integrated_replay), counted_rows, "integrated")
        replay_by_pair = {(row["task"], row["seed"]): line for row, line in joined}

    integrated_acts, kept_steps_runs = integrated_acts_by_run(arms["integrated"], by_run, replay_by_pair)
    level1_acts = level1_predicted_acts(args.round)
    check_published(arms, integrated_acts)

    mask_source = "TestSmallPartsReplay on integrated runs" if replay_by_pair is not None else "log kept_steps != 0 (upper limit)"
    print(f"\nMaskingTuned source in integrated view: {mask_source} "
          f"(log kept_steps != 0 runs: {len(kept_steps_runs)} of {len(arms['integrated'])})")
    print_efficiency(arms)

    pairs = sorted(compare_pairs(arms["level1"], arms["integrated"]),
                   key=lambda pair: (pair[2].row["task"], pair[2].row["seed"]))
    task_numbers = {task: idx for idx, task in enumerate(sorted({run.row["task"] for run in arms["level1"]}), 1)}

    rule_b_integrated = print_part_outcomes(pairs, integrated_acts, "view 1: act in integrated run")
    rule_b_level1 = print_part_outcomes(pairs, level1_acts, "view 2: replay prediction on level1 run")

    print("\n### Rule B summary across both views\n")
    table_header([PART_COLUMN, "View 1 (integrated)", "View 2 (level1 replay)", "Rule B met in both views"])
    for key, label in PART_KEYS:
        both = rule_b_integrated[key] and rule_b_level1[key]
        table_row([label, "yes" if rule_b_integrated[key] else "no",
                   "yes" if rule_b_level1[key] else "no", "yes" if both else "no"])

    print_loss_classes_by_part(pairs, integrated_acts, "view 1: act in integrated run")
    print_loss_classes_by_part(pairs, level1_acts, "view 2: replay prediction on level1 run")
    print_first_differences(pairs, by_request)
    print_cost_split(pairs, integrated_acts, by_run)
    print_changed_pairs_index(pairs, integrated_acts, level1_acts, by_request, task_numbers)


if __name__ == "__main__":
    main()
