#!/usr/bin/env python3
"""The tables of the result of the verifier bench (experiment L3), from the private files of step B.

  verifier_bench_result.py LABELS OUT

LABELS is the label file of T3. OUT is the folder of the score files of verifier_bench_scores.py.
docs/reports/4.0/verifier-bench-result.md holds these tables and the text around them.
The script needs no model, no network and no GPU. It prints file hashes, counts and shares only.

Each interval is a 95 % bootstrap interval: DRAWS draws of whole tasks with replacement from SEED, as in
verifier_step_screen.py. Each value uses the same draws, so a difference to the control has its own interval.
The step B counts come from the decide command of verifier_bench_scores.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verifier_bench_rules as rules
import verifier_bench_scores as scores

SEED = 415   # the seed of the task draws of verifier_step_screen.py
DRAWS = 2000

CONTROL = "The control (the task text only)"
ARM_H = "arm h"  # the key of arm h in the output of step_b_outputs and decide in verifier_bench_scores.py
NO_VALUE = "no value"  # the table cell of a value that the data cannot give
# The rank key of each arm for the area under the curve (AUROC): a higher key ranks an output as better.
AUROC_ARMS = {
    "The free facts (a higher count ranks lower)": lambda v: -v["free-facts"],
    "The gate (a gated output ranks lower)": lambda v: not v["gate"],
    "Arm h (not gated, then the self-check with the text)":
        lambda v: (not v["gate"], rules.rank_key(v["self-check-text"])),
    "The self-check with the text": lambda v: rules.rank_key(v["self-check-text"]),
    "The self-check with the tool calls only": lambda v: rules.rank_key(v["self-check-calls"]),
    CONTROL: lambda v: rules.rank_key(v["control"]),
    "GLiDE-0.4B (arm k) with the text": lambda v: rules.rank_key(v["glide-text"]),
    "GLiDE-0.4B (arm k) with the tool calls only": lambda v: rules.rank_key(v["glide-calls"]),
}
KINDS = ("A text reply", "A write as the first step of the turn", "Another tool call as the first step of the turn")


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    print(report(Path(args[0]), Path(args[1])), end="")
    return 0


def report(labels: Path, out: Path) -> str:
    """Each table of the result document, in its order, with one blank line between two tables."""
    rows = read_rows(labels, out)
    draws = task_draws(sorted({row["item"]["task"] for row in rows}))
    step_b = scores.step_b_outputs(labels, out)
    decided = scores.decide(labels, out)
    middle = [row for row in rows if is_middle_step(row["item"])]
    results = [row for row in rows if not is_middle_step(row["item"])]
    tables = [inputs_table(labels, out), step_b_table(decided, step_b, draws),
              auroc_table("result outputs", results, draws), auroc_table("middle steps", middle, draws),
              verdict_table(decided[ARM_H]), kinds_table(step_b[ARM_H], draws)]
    return "\n\n".join(tables) + "\n"


def read_rows(labels: Path, out: Path) -> list:
    """One row for each line of the label file: the line as "item", "good", and the value of each score file."""
    values = {name: scores.score_values(out, name) for name in scores.ARMS}
    rows = []
    for line in labels.read_text().splitlines():
        item = json.loads(line)
        key = (item["run"], item["request"])
        rows.append({"item": item, "good": item["label"] == "pass",
                     "values": {name: values[name][key] for name in scores.ARMS}})
    return rows


def is_middle_step(item: dict) -> bool:
    return rules.statement(bool(item["tools"]), item["after_tool_result"]) == rules.STEP_STATEMENT


# The task draws.

def task_draws(tasks: list) -> list:
    """DRAWS draws from SEED: each draw takes len(tasks) tasks with replacement."""
    draw = random.Random(SEED)
    return [draw.choices(tasks, k=len(tasks)) for _ in range(DRAWS)]


def sampled(measure, outputs: list, draws: list) -> tuple:
    """measure(groups) on all tasks, and on each draw: (value, [the value of each draw]). groups holds the
    outputs of one task each, and a task that a draw takes two times gives two groups."""
    by_task = {}
    for output in outputs:
        by_task.setdefault(output["item"]["task"], []).append(output)
    value = measure(list(by_task.values()))
    return value, [measure([by_task.get(task, []) for task in draw]) for draw in draws]


def interval(values: list):
    """The 95 % interval of the draw values, or None if no draw has a value. A draw with no value is left out."""
    values = sorted(value for value in values if value is not None)
    if not values:
        return None
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


# Step B.

def step_b_lines(cut: float):
    """The measure of the step B shares on the outputs of a draw. The free facts keep the cut of all outputs."""
    def measure(groups: list) -> dict:
        outputs = [output for group in groups for output in group]
        lines = rules.route_decision(outputs)
        free_facts = rules.share([o["failure_signs"] >= cut for o in outputs if not o["good"]])
        advantage = None if None in (lines["bad_sent"], free_facts) else lines["bad_sent"] - free_facts
        return dict(lines, free_facts_bad_sent=free_facts, advantage=advantage)
    return measure


def step_b_table(decided: dict, step_b: dict, draws: list) -> str:
    """The lines of step B for each arm, from the decide command, with the interval of each share."""
    arm_h = step_b[ARM_H]
    cut = rules.free_facts_cut([o for o in arm_h if o["good"]], [o for o in arm_h if not o["good"]])
    rows = [("1: good outputs sent", f"at most {rules.GOOD_SENT_MAX:.2f}", "good_sent"),
            ("1: bad outputs sent", f"at least {rules.BAD_SENT_MIN:.2f}", "bad_sent"),
            ("2: bad outputs sent above the free facts", f"at least {rules.ADVANTAGE_MIN:.2f}", "advantage"),
            ("3: good share of the delivered outputs", f"at least {rules.DELIVERED_GOOD_MIN:.2f}", "delivered_good"),
            (f"The free facts at the cut of {cut_text(cut)}: bad outputs sent",
             f"sends at most {rules.GOOD_SENT_MAX:.2f} of the good outputs", "free_facts_bad_sent")]
    columns = {name: (decided[name], sampled(step_b_lines(cut), outputs, draws)[1])
               for name, outputs in step_b.items()}
    lines = ["| Line | Limit | Arm h | Self-check alone | Arm h, tool calls only (decides nothing) |",
             "|---|---|---:|---:|---:|"]
    for title, limit, name in rows:
        cells = [share_cell(result, name, [draw[name] for draw in drawn]) for result, drawn in columns.values()]
        lines.append(f"| {title} | {limit} | " + " | ".join(cells) + " |")
    lines.append("| Decision | | " + " | ".join(result["decision"] for result, _ in columns.values()) + " |")
    return "\n".join(lines)


def cut_text(cut: float) -> str:
    return "no count (it sends no output)" if math.isinf(cut) else f"{cut} failure signs"


def share_cell(result: dict, name: str, drawn: list) -> str:
    """The share, the count behind it and the interval, for one line of the output of decide."""
    if result[name] is None:
        return NO_VALUE
    counts = result["counts"]
    if name == "advantage":
        part = f"{counts['bad_sent'][0]} minus {counts['free_facts_bad_sent'][0]}"
        whole = counts["bad_sent"][1]
    else:
        part, whole = counts[name]
    return f"{result[name]:.3f} ({part} of {whole}) {interval_text(interval(drawn))}"


def interval_text(bounds, sign: str = "") -> str:
    return "[no value]" if bounds is None else f"[{bounds[0]:{sign}.3f}, {bounds[1]:{sign}.3f}]"


# The area under the curve.

def pair_counts(rows: list, key) -> tuple:
    """(wins, pairs) over the pairs of a good and a bad row: a win is a good row with the higher key, and a
    tie counts as one half."""
    wins, bad_below = 0.0, 0
    ranked = sorted(rows, key=lambda row: key(row["values"]))
    for _, tied in groupby(ranked, key=lambda row: key(row["values"])):
        good = [row["good"] for row in tied]
        wins += sum(good) * bad_below + sum(good) * (len(good) - sum(good)) / 2
        bad_below += len(good) - sum(good)
    good = sum(row["good"] for row in rows)
    return wins, good * (len(rows) - good)


def auroc(counts: list):
    """The share of the won pairs, from a list of (wins, pairs), or None if there is no pair."""
    pairs = sum(pair for _, pair in counts)
    return sum(win for win, _ in counts) / pairs if pairs else None


def aurocs(groups: list) -> dict:
    """The AUROC of each arm over all tasks, and inside one task: only the pairs of one group."""
    rows = [row for group in groups for row in group]
    result = {}
    for arm, key in AUROC_ARMS.items():
        result[arm, "all"] = auroc([pair_counts(rows, key)])
        result[arm, "inside"] = auroc([pair_counts(group, key) for group in groups])
    return result


def auroc_table(title: str, rows: list, draws: list) -> str:
    """The AUROC of each arm on one set of outputs, and its difference to the control, with intervals."""
    value, drawn = sampled(aurocs, rows, draws)
    by_task = {}
    for row in rows:
        by_task.setdefault(row["item"]["task"], []).append(row["good"])
    good = sum(row["good"] for row in rows)
    inside = sum(sum(labels) * (len(labels) - sum(labels)) for labels in by_task.values())
    both = sum(0 < sum(labels) < len(labels) for labels in by_task.values())
    lines = [f"| Arm, on the {len(rows):,} {title} | All tasks ({good * (len(rows) - good):,} pairs) "
             f"| Minus the control | Inside one task ({inside:,} pairs, {both} tasks with both labels) "
             "| Minus the control |",
             "|---|---:|---:|---:|---:|"]
    for arm in AUROC_ARMS:
        cells = []
        for where in ("all", "inside"):
            cells.append(auroc_cell(value[arm, where], [d[arm, where] for d in drawn]))
            cells.append("the control" if arm == CONTROL else difference_cell(
                value[arm, where], value[CONTROL, where],
                [difference(d[arm, where], d[CONTROL, where]) for d in drawn]))
        lines.append(f"| {arm} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def difference(value, control):
    return None if None in (value, control) else value - control


def auroc_cell(value, drawn: list) -> str:
    return NO_VALUE if value is None else f"{value:.3f} {interval_text(interval(drawn))}"


def difference_cell(value, control, drawn: list) -> str:
    """The difference to the control and its interval. "above 0" marks an interval that is above 0."""
    if None in (value, control):
        return NO_VALUE
    bounds = interval(drawn)
    above = " above 0" if bounds is not None and bounds[0] > 0 else ""
    return f"{value - control:+.3f} {interval_text(bounds, '+')}{above}"


# The verdicts and the kinds of output.

def verdict_table(arm_h: dict) -> str:
    """One row for each decision of experiment L3. No decision has a T4 value, so a decision whose lines hold
    gets no verdict, and the transfer has no value."""
    holds = rules.lines_hold(arm_h)

    def verdict(*numbers):
        return rules.NO_VERDICT if all(holds[number] for number in numbers) else rules.FAIL

    rows = [("Selection", f"arm h closes at least {rules.GAP_CLOSED_MIN:.2f} of the gap above the best of arms b, c "
                          f"and d, and T4 keeps at least {rules.TRANSFER_KEPT_MIN:.2f} of that gain",
             NO_VALUE, rules.selection_decision(None, None)),
            ("Route (lines 1 and 2)",
             f"good outputs sent at most {rules.GOOD_SENT_MAX:.2f}, bad outputs sent at least "
             f"{rules.BAD_SENT_MIN:.2f}, and at least {rules.ADVANTAGE_MIN:.2f} above the free facts",
             f"{arm_h['good_sent']:.3f}, {arm_h['bad_sent']:.3f} and {arm_h['advantage']:.3f}", verdict(1, 2)),
            ("End of a turn (line 3)", f"good share of the delivered outputs at least {rules.DELIVERED_GOOD_MIN:.2f}",
             f"{arm_h['delivered_good']:.3f}", verdict(3)),
            ("Transfer (line 4)", f"T4 keeps at least {rules.TRANSFER_KEPT_MIN:.2f} of the line 2 advantage",
             NO_VALUE, rules.NO_VERDICT)]
    lines = ["| Decision | Threshold | Value of arm h | Verdict |", "|---|---|---|---|"]
    lines.extend(f"| {decision} | {threshold} | {value} | {verdict_} |" for decision, threshold, value, verdict_ in rows)
    return "\n".join(lines)


def kind_of(item: dict) -> str:
    """The kind of a result output: a text reply, or a tool call that is the first step of the turn."""
    if not item["tools"]:
        return KINDS[0]
    return KINDS[1] if item["write"] else KINDS[2]


def kinds_table(arm_h: list, draws: list) -> str:
    """Lines 1 and 3 of arm h for each kind of result output, and the outputs whose label is the grade before."""
    header = ("| Kind of result output (decides nothing) | Outputs (good, bad) | 1: good outputs sent "
              "| 1: bad outputs sent | 3: good share of the delivered outputs | Label equals the grade before |")
    lines = [header, "|---|---:|---:|---:|---:|---:|"]
    for kind in KINDS:
        outputs = [o for o in arm_h if kind_of(o["item"]) == kind]
        result = scores.with_counts(outputs)
        drawn = sampled(lambda groups: rules.route_decision([o for group in groups for o in group]), outputs, draws)[1]
        good = sum(o["good"] for o in outputs)
        same = sum(o["item"]["label"] == o["item"]["before"] for o in outputs)
        cells = [share_cell(result, name, [d[name] for d in drawn]) for name in ("good_sent", "bad_sent", "delivered_good")]
        lines.append(f"| {kind} | {len(outputs)} ({good}, {len(outputs) - good}) | " + " | ".join(cells)
                     + f" | {same} of {len(outputs)} |")
    return "\n".join(lines)


def inputs_table(labels: Path, out: Path) -> str:
    """The lines and the SHA-256 of the label file and of each score file."""
    files = [("Labels of T3", labels)] + [(f"`{name}.jsonl`", out / f"{name}.jsonl") for name in scores.ARMS]
    lines = ["| File | Lines | SHA-256 |", "|---|---:|---|"]
    for title, path in files:
        data = path.read_bytes()
        count = data.count(b"\n")
        lines.append(f"| {title} | {count:,} | `{hashlib.sha256(data).hexdigest()}` |")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
