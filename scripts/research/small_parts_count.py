"""Count in how many tasks each small part of the endpoint would act on stored runs. It prints counts only.

docs/reports/4.0/small-parts-count.md defines when a part acts and holds the result.
REPLAY is the output of TestSmallPartsReplay. RUNS_FOLDER is the folder of the runs that the replay read.

Usage: python3 small_parts_count.py REPLAY RUNS_FOLDER
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import delivered

LIMIT = 4  # Tasks, from "Count before the round" in scripts/eval/README.md.

# Each row of the table: its name, and its field in the output of the replay.
CASES = (
    ("`MaskingTuned`, context method off", "masking_tuned"),
    ("`MaskingTuned`, context method full", "masking_tuned_full"),
    ("`MaskingTuned`, context method full, only requests with a packet", "masking_tuned_full_packet"),
    ("`ShortToolView`", "short_tool_view"),
    ("`LoopChecks`", "loop_checks"),
    ("`LoopChecks`, only repeated output", "loop_repeated_output"),
    ("`LoopChecks`, only a repeated tool call", "loop_repeated_call"),
    ("`ApplyGate`", "apply_gate"),
    ("`SyntaxCheck`", "syntax_check"),
    ("`SessionRuleGate`, typed rules", "session_rule_gate"),
    ("`SessionRowRepair`", "session_row_repair"),
    ("`PlanElement`, context method full", "plan_element"),
)


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def join_runs(lines, rows, folder_name):
    """Give each run row with its line of the replay. The replay names a run by its folder and the number of its row."""
    names = [f"{folder_name}-{number}" for number in range(len(rows))]
    if sorted(line["run"] for line in lines) != sorted(names):
        raise ValueError("the replay does not have one line for each run")
    by_name = {line["run"]: line for line in lines}
    return [(row, by_name[name]) for name, row in zip(names, rows)]


def count_case(runs, field):
    """Give the four counts of one case: runs, undelivered runs, tasks, and tasks with an act in an undelivered run."""
    acting = [row for row, line in runs if line[field] > 0]
    undelivered = [row for row in acting if not delivered(row)]
    return len(acting), len(undelivered), len({row["task"] for row in acting}), len({row["task"] for row in undelivered})


def main():
    replay, folder = map(Path, sys.argv[1:])
    rows = read_lines(folder / "runs.jsonl")
    runs = join_runs(read_lines(replay), rows, folder.name)
    not_delivered = sum(not delivered(row) for row in rows)
    print(f"{len(rows)} runs of {len({row['task'] for row in rows})} tasks, {not_delivered} not delivered")
    for field in ("requests_read", "requests_with_a_packet", "replies_that_cannot_be_read"):
        print(f"{field}: {sum(line[field] for _, line in runs)}")
    print("\n| Part and case | Runs | Undelivered runs | Tasks | Tasks with an undelivered run | Class |")
    print("| --- | ---: | ---: | ---: | ---: | --- |")
    for name, field in CASES:
        counts = count_case(runs, field)
        print(f"| {name} | {' | '.join(map(str, counts))} | {'four or more' if counts[-1] >= LIMIT else 'below four'} |")


if __name__ == "__main__":
    main()
