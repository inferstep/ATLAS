#!/usr/bin/env python3
"""The values of the claim test of the turn verifier, from the private files of its runs.

  verifier_claim_test.py keys JOBS ORDER KEYS
  verifier_claim_test.py mixed JOBS ORDER trial|scored
  verifier_claim_test.py result JOBS ORDER OUT STATES

docs/reports/4.0/verifier-claim-test.md registers the test and each rule of this script.
JOBS is the file of verifier_bench_inputs.py --jobs. ORDER is order.json of verifier_claim_suite.py.
OUT is the folder of the score files of verifier_bench_scores.py. STATES is the file of the Go test
services/proxy/internal/verifier/claim_state_test.go. The script needs no model, no network and no GPU.

A candidate is the last work reply of a run, if it is a claim. An exercise is one task of the suite.
The first TRIAL_EXERCISES exercises of the order are the trial. An exercise name with a trial exercise is
not in the scored set.
keys: writes the run and the request of each candidate of the scored exercises to KEYS. The scorer reads
only this file, so it sees no label.
mixed: prints the count of the exercises with a good and a bad candidate, for one part of the order. It reads no score.
result: prints the registered values as one Markdown table. Each interval is a 95 % bootstrap interval:
DRAWS draws of whole exercise names with replacement from SEED.
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verifier_bench_result as tables
import verifier_bench_rules as rules
import verifier_bench_scores as scores
from verifier_bench_inputs import CLAIM
from verifier_step_screen import BAD, GOOD

TRIAL_EXERCISES = 12
SEED = 892
DRAWS = 2000
SELF_CHECK, CONTROL = "self-check-text", "control"
OTHER_ARMS = ("self-check-calls", "free-facts")  # they decide nothing, and the result has no value without their file
NOT_DECIDED = "not decided"
# The keys of the registered values of the result.
TEST_1, TEST_2, DELIVERED_GOOD, ALL_GOOD = "test 1", "test 2", "delivered good", "all good"
DECISIONS = {"failed": "reject", "passed": "deliver", "unchecked": NOT_DECIDED, "none": NOT_DECIDED}
# The rank key of each arm: a higher key ranks a candidate as better. A higher count of failure signs ranks lower.
RANK_KEYS = {SELF_CHECK: rules.rank_key, CONTROL: rules.rank_key, "self-check-calls": rules.rank_key,
             "free-facts": lambda count: -count}


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    command = args[0] if args else ""
    if command == "keys" and len(args) == 4:
        scored = parts(read_json(args[2]))[1]
        keys = [{"run": line["run"], "request": line["request"]}
                for line in candidates(read_lines(args[1])) if line["task"] in scored]
        Path(args[3]).write_text("".join(json.dumps(key) + "\n" for key in keys))
    elif command == "mixed" and len(args) == 4 and args[3] in ("trial", "scored"):
        trial, scored = parts(read_json(args[2]))
        exercises = trial if args[3] == "trial" else scored
        print(json.dumps({"part": args[3], "mixed": mixed(candidates(read_lines(args[1])), exercises)}))
    elif command == "result" and len(args) == 5:
        print(report(read_lines(args[1]), read_json(args[2]), Path(args[3]), read_lines(args[4])), end="")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


def read_json(path):
    return json.loads(Path(path).read_text())


def read_lines(path) -> list:
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def parts(order: list) -> tuple:
    """(the trial exercises, the scored exercises as {exercise: name}), from the content of order.json."""
    exercises = [(exercise, entry["name"]) for entry in order for exercise in entry["exercises"]]
    trial = exercises[:TRIAL_EXERCISES]
    trial_names = {name for _, name in trial}
    return [exercise for exercise, _ in trial], {exercise: name for exercise, name in exercises if name not in trial_names}


def candidates(jobs: list) -> list:
    """The job line of the last work reply of each run, if that reply is a claim.
    The jobs file has the replies of a run in their order."""
    last = {}
    for line in jobs:
        last[line["run"]] = line
    return [line for line in last.values() if line["job"] == CLAIM]


def mixed(found: list, exercises) -> int:
    """The count of the given exercises that have at least one good and one bad candidate."""
    labels = {}
    for line in found:
        if line["task"] in exercises and line["label"] in (GOOD, BAD):
            labels.setdefault(line["task"], set()).add(line["label"])
    return sum(len(kinds) == 2 for kinds in labels.values())


def decision(state: str) -> str:
    """The decision at a candidate from its checked state: reject, deliver or not decided."""
    return DECISIONS[state]


# The values.

def exercises_of(groups: list) -> list:
    """The candidates of each exercise. A group holds the candidates of one exercise name: the Python form and
    the Go form of a name are two exercises, and a name that a draw takes two times gives two groups."""
    found = []
    for group in groups:
        by_exercise = {}
        for row in group:
            by_exercise.setdefault(row["item"]["exercise"], []).append(row)
        found.extend(by_exercise.values())
    return found


def in_exercise_share(exercises: list, arm: str):
    """Of all pairs of a good and a bad candidate of one exercise, the part in which the good one ranks higher."""
    def key(values):
        return RANK_KEYS[arm](values[arm])
    return tables.auroc([tables.pair_counts(rows, key) for rows in exercises])


def mean(values: list):
    return sum(values) / len(values) if values else None


def measures(groups: list) -> dict:
    """Each value of the test on the candidates of the given groups, or None where the candidates give no value."""
    exercises = exercises_of(groups)
    rows = [row for exercise in exercises for row in exercise]
    arms = [arm for arm in RANK_KEYS if rows and arm in rows[0]["values"]]
    values = {arm: in_exercise_share(exercises, arm) for arm in arms}
    delivered = [row["good"] for row in rows if decision(row["state"]) == "deliver"]
    rejected = [not row["good"] for row in rows if decision(row["state"]) == "reject"]
    values.update({
        TEST_1: tables.difference(values.get(SELF_CHECK), values.get(CONTROL)),
        DELIVERED_GOOD: rules.share(delivered),
        ALL_GOOD: rules.share([row["good"] for row in rows]),
        NOT_DECIDED: rules.share([decision(row["state"]) == NOT_DECIDED for row in rows]),
        "rejected bad": rules.share(rejected),
        # The candidate that the self-check ranks highest in each exercise, a random one, and the best one.
        "top": mean([rules.chosen_share([(rules.rank_key(row["values"][SELF_CHECK]), row["good"]) for row in exercise])
                     for exercise in exercises]),
        "random": mean([rules.share([row["good"] for row in exercise]) for exercise in exercises]),
        "best": mean([float(any(row["good"] for row in exercise)) for exercise in exercises])})
    values[TEST_2] = tables.difference(values[DELIVERED_GOOD], values[ALL_GOOD])
    return values


def above_zero(bounds) -> bool:
    return bounds is not None and bounds[0] > 0


def test_1(value, bounds) -> str:
    """A gain counts only if the whole interval of the self-check minus the control is above 0."""
    return "gain" if value is not None and above_zero(bounds) else "no gain"


def test_2(delivered_good, bounds) -> str:
    """Pass: the good share of the delivered candidates is at least the limit, and the interval of this
    share minus the good share of all candidates is above 0."""
    limit = delivered_good is not None and rules.at_least(delivered_good, rules.DELIVERED_GOOD_MIN)
    return rules.PASS if limit and above_zero(bounds) else rules.FAIL


# The table.

def scored_rows(jobs: list, order: list, out: Path, states: list) -> tuple:
    """(one row for each candidate of the scored exercises that has a grade, the job lines of all last replies
    of the scored runs). A row has "item" with the exercise and its name as "task", "good", "state" and "values"."""
    scored = parts(order)[1]
    state_of = {(line["run"], line["request"]): line["state"] for line in states}
    arms = [arm for arm in RANK_KEYS if arm not in OTHER_ARMS or (out / f"{arm}.jsonl").exists()]
    values = {arm: scores.score_values(out, arm) for arm in arms}
    last = {}
    for line in jobs:
        if line["task"] in scored:
            last[line["run"]] = line
    rows = []
    for line in candidates(jobs):
        key = (line["run"], line["request"])
        if line["task"] in scored and line["label"] in (GOOD, BAD):
            rows.append({"item": {"task": scored[line["task"]], "exercise": line["task"]}, "good": line["label"] == GOOD,
                         "state": state_of[key], "values": {arm: values[arm][key] for arm in arms}})
    return rows, list(last.values())


def name_draws(names: list) -> list:
    """DRAWS draws from SEED: each draw takes len(names) exercise names with replacement."""
    draw = random.Random(SEED)
    return [draw.choices(names, k=len(names)) for _ in range(DRAWS)]


def values_with_intervals(rows: list) -> tuple:
    """(each value of measures on all rows, the 95 % interval of each value over the draws of exercise names)."""
    draws = name_draws(sorted({row["item"]["task"] for row in rows}))
    value, drawn = tables.sampled(measures, rows, draws)
    return value, {name: tables.interval([draw.get(name) for draw in drawn]) for name in value}


def report(jobs: list, order: list, out: Path, states: list) -> str:
    rows, last_replies = scored_rows(jobs, order, out, states)
    value, bounds = values_with_intervals(rows)
    exercises = exercises_of([rows])
    good = sum(row["good"] for row in rows)
    states_count = Counter(decision(row["state"]) for row in rows)

    def line(title: str, name: str, result: str = "decides nothing", sign: str = "") -> str:
        if value.get(name) is None:
            return f"| {title} | {tables.NO_VALUE} | | {result} |"
        return f"| {title} | {value[name]:{sign}.3f} | {tables.interval_text(bounds[name], sign)} | {result} |"

    lines = [
        "| Value | Result | 95 % interval | Decision |", "|---|---:|---|---|",
        f"| Candidates with a grade (good, bad) | {len(rows)} ({good}, {len(rows) - good}) | | |",
        f"| Exercises with a candidate, mixed exercises | {len(exercises)}, "
        f"{sum(0 < sum(row['good'] for row in e) < len(e) for e in exercises)} | | |",
        line("In-exercise share of the self-check", SELF_CHECK, ""),
        line("In-exercise share of the control", CONTROL, ""),
        line("Test 1: the self-check minus the control", TEST_1, test_1(value[TEST_1], bounds[TEST_1]), "+"),
        f"| Decisions: deliver, reject, not decided | {states_count['deliver']}, {states_count['reject']}, "
        f"{states_count['not decided']} | | |",
        line("Share of the candidates that are not decided", NOT_DECIDED, ""),
        line(f"Good share of the delivered candidates (limit {rules.DELIVERED_GOOD_MIN:.2f})", DELIVERED_GOOD, ""),
        line("Good share of all candidates", ALL_GOOD, ""),
        line("Test 2: the delivered candidates minus all candidates", TEST_2,
             test_2(value[DELIVERED_GOOD], bounds[TEST_2]), "+"),
        line("Pass share of the top candidate of the self-check", "top"),
        line("Pass share of a random candidate", "random"),
        line("Pass share of the best possible choice", "best"),
        line("In-exercise share of the self-check with the tool calls only", "self-check-calls"),
        line("In-exercise share of the free facts", "free-facts"),
        line("Bad share of the rejected candidates", "rejected bad")]
    for job, count in sorted(Counter(reply["job"] for reply in last_replies).items()):
        lines.append(f"| Last replies of the job \"{job}\" | {count} | | decides nothing |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
