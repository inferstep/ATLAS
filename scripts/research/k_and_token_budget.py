"""Make the tables of K and the token budget (experiment P0-4 of the ATLAS 4.0 plan).

docs/reports/4.0/k-and-token-budget.md has the registration, the decision rule and the definition of each measure.
A cell folder has the rows of scripts/eval/phase0.py (runs.jsonl), the records of the slot relay
(requests/) and the records of the prototype endpoint (endpoint/<run>.jsonl).

Usage: python3 k_and_token_budget.py --self-check
       python3 k_and_token_budget.py CELL_1_FOLDER CELL_2_FOLDER ... CELL_6_FOLDER
"""
import contextlib
from fractions import Fraction
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import (SIGNIFICANCE, InputError, check_settings, measure, median_or_none, number,
                            prompt_tokens, read_jsonl, sign_test, table_header, table_row)

CELLS = {"1": (3, 16384), "2": (5, 16384), "3": (10, 16384),   # cell: (K, budget), as registered in part b
         "4": (3, 24576), "5": (5, 24576), "6": (10, 24576)}
LARGEST = "6"
CHOICE_ORDER = ("1", "4", "2", "5", "3", "6")   # the smallest K first, then the smallest budget
GROUPS = ("medium", "long")


def refused_prompts(record: dict) -> int:
    """The compiled prompts of a work request that the endpoint did not send because of the token cap."""
    whole_request = "transformations" in record and "engine_messages" not in record
    return int(whole_request) + int("repair_over_cap" in record)


def read_cell(folder: Path, cell: str, recent_steps: int, cap: int, reference: dict) -> list:
    """(row, measured run, relay records, endpoint records) of each run of one cell."""
    runs, seen = [], set()
    for row in read_jsonl(folder / "runs.jsonl", f"cell {cell} runs file"):
        check_settings(row, "C", reference)
        if (row["task"], row["seed"]) in seen:
            raise InputError(f"cell {cell} has a duplicate task and seed")
        seen.add((row["task"], row["seed"]))
        relay = read_jsonl(folder / row["requests_file"], f"cell {cell} request file")
        endpoint = read_jsonl(folder / "endpoint" / f"{row['run']}.jsonl", f"cell {cell} endpoint file")
        options = {(record["tool_view"], record["recent_steps"], record["token_cap"]) for record in endpoint}
        if options - {("client", recent_steps, cap)}:
            raise InputError(f"cell {cell} has an endpoint record with other options")
        runs.append((row, measure(row, relay), relay, endpoint))
    return runs


def reads_by_task(runs: list) -> dict:
    """The repeated reads of each task: the sum over its seeds."""
    sums = {}
    for row, run, _, _ in runs:
        sums[row["task"]] = sums.get(row["task"], 0) + run.reads
    return sums


def test_against_largest(sums: dict, largest: dict) -> tuple:
    """(the differences that are not zero, p) of the one-sided test "is the cell above the largest cell?"."""
    differences = [sums[task] - largest[task] for task in sorted(largest)]
    return sum(1 for difference in differences if difference), sign_test(differences)


def result(p: Fraction) -> str:
    return "higher" if p <= SIGNIFICANCE else "passes"


def choose(results: dict) -> str:
    """The first cell in the choice order that passes. The largest cell always passes."""
    return next(cell for cell in CHOICE_ORDER if cell == LARGEST or results[cell] == "passes")


def delivered_of(runs: list) -> str:
    return f"{sum(run.delivered for _, run, _, _ in runs)} of {len(runs)}"


def tables(folders: list) -> None:
    reference = {}   # each row of each cell must have the settings of the first row
    cells = {cell: read_cell(Path(folder), cell, recent_steps, cap, reference)
             for folder, (cell, (recent_steps, cap)) in zip(folders, CELLS.items())}
    runs_of_largest = {(row["task"], row["seed"]) for row, _, _, _ in cells[LARGEST]}
    if any({(row["task"], row["seed"]) for row, _, _, _ in runs} != runs_of_largest for runs in cells.values()):
        raise InputError("the cells do not have the same tasks and seeds")

    table_header(["Cell", "K", "Budget", "Repeated reads", "Repeated identical calls", "Delivered runs",
                  "Median wall time (s)", "Median prompt tokens", "Refused compiled requests"])
    for cell, (recent_steps, cap) in CELLS.items():
        runs = cells[cell]
        # The engine calls with tool definitions: the first call of each work request and each repair call.
        engine_calls = [record for _, _, relay, _ in runs for record in relay
                        if (record.get("body") or {}).get("tools")]
        work = [record for _, _, _, endpoint in runs for record in endpoint if record["kind"] == "work"]
        table_row([cell, recent_steps, cap,
                   sum(run.reads for _, run, _, _ in runs),
                   sum(run.repeats for _, run, _, _ in runs),
                   delivered_of(runs),
                   number(median_or_none([run.wall_s for _, run, _, _ in runs])),
                   number(median_or_none(prompt_tokens(engine_calls, "C"))),
                   sum(refused_prompts(record) for record in work)])

    print()
    table_header(["Cell", "K", "Budget", "Differences that are not zero", "p", "p (decimal)", "Result"])
    largest = reads_by_task(cells[LARGEST])
    results = {}
    for cell, (recent_steps, cap) in CELLS.items():
        if cell == LARGEST:
            continue
        not_zero, p = test_against_largest(reads_by_task(cells[cell]), largest)
        results[cell] = result(p)
        table_row([cell, recent_steps, cap, not_zero, str(p), number(p), results[cell]])
    chosen = choose(results)
    print(f"\nChosen cell: {chosen} (K {CELLS[chosen][0]}, budget {CELLS[chosen][1]})")

    print()
    table_header(["Cell", *(f"Delivered runs, {group}" for group in GROUPS),
                  *(f"Repeated reads, {group}" for group in GROUPS)])
    for cell in CELLS:
        groups = [[entry for entry in cells[cell] if entry[0]["stratum"] == group] for group in GROUPS]
        table_row([cell, *(delivered_of(runs) for runs in groups),
                   *(sum(run.reads for _, run, _, _ in runs) for runs in groups)])


def self_check() -> None:
    """Make six small cell folders with made-up records and compare the printed tables."""
    settings = {"arm": "C", "driver": {"commit": "abc", "dirty": False}, "suite_sha256": "s", "model": "m",
                "context_tokens": 32768, "output_tokens": 4096, "grader_image": "g", "client_image": "c",
                "messages": 1, "obligations": 0, "check": "pass", "stop": "client_ended"}
    tools = [{"type": "function", "function": {"name": "read"}}]

    def reads_of_one_file(count):
        """A transcript that reads the same file count + 1 times: count repeated reads and repeated calls."""
        messages = [{"role": "user", "content": "Fix it."}]
        for index in range(count + 1):
            call = {"id": f"c{index}", "function": {"name": "read", "arguments": '{"path": "a.py"}'}}
            messages += [{"role": "assistant", "tool_calls": [call]},
                         {"role": "tool", "tool_call_id": call["id"], "content": "1: x = 1"}]
        return messages

    def write_run(folder, task, seed, stratum, reads, delivered, wall_s, endpoint):
        run = f"{task}-s{seed}"
        (folder / "requests").mkdir(parents=True, exist_ok=True)
        (folder / "endpoint").mkdir(exist_ok=True)
        row = dict(settings, run=run, task=task, seed=seed, stratum=stratum, wall_s=wall_s,
                   status="ok", grade="pass" if delivered else "fail", requests_file=f"requests/{run}.jsonl")
        relay = [{"kind": "work", "session": "s", "body": {"messages": reads_of_one_file(reads)}},
                 {"kind": "engine_call", "body": {"tools": tools}, "prompt_tokens": 100 + reads},
                 {"kind": "engine_call", "body": {}, "prompt_tokens": 5}]
        with (folder / "runs.jsonl").open("a") as file:
            file.write(json.dumps(row) + "\n")
        (folder / row["requests_file"]).write_text("".join(json.dumps(r) + "\n" for r in relay))
        (folder / "endpoint" / f"{run}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in endpoint))

    # The repeated reads of each run, in the order t1 seed 14, t1 seed 15, t2 seed 14, ... t4 seed 15.
    # t1 and t2 are medium tasks, t3 and t4 are long tasks.
    reads = {"1": [1, 1, 1, 1, 1, 1, 1, 1],   # differences 2, 1, 2, 2: p = 1/16, higher
             "2": [0, 0, 1, 0, 0, 0, 0, 0],   # the same as cell 6: all differences zero, passes
             "3": [2, 0, 0, 1, 1, 0, 0, 0],   # differences 2, 0, 1, 0: p = 1/4, passes
             "4": [0, 0, 0, 0, 0, 0, 0, 0],   # differences 0, -1, 0, 0: p = 1, passes, and the first in the order
             "5": [1, 0, 1, 0, 0, 0, 0, 0],   # differences 1, 0, 0, 0: p = 1/2, passes
             "6": [0, 0, 1, 0, 0, 0, 0, 0]}
    with tempfile.TemporaryDirectory() as tmp:
        folders = [Path(tmp) / f"c{cell}" for cell in CELLS]
        for folder, (cell, (recent_steps, cap)) in zip(folders, CELLS.items()):
            options = {"tool_view": "client", "recent_steps": recent_steps, "token_cap": cap}
            work = dict(options, kind="work", transformations=[], engine_messages=3)
            refused = dict(options, kind="work", transformations=[{"kind": "over_cap"}])
            runs = [(task, seed) for task in ("t1", "t2", "t3", "t4") for seed in (14, 15)]
            for (task, seed), count in zip(runs, reads[cell]):
                # Cell 1 has one refused work request in t1 seed 14; each other run has one sent work request.
                endpoint = [refused if (cell, task, seed) == ("1", "t1", 14) else work, dict(options, kind="side")]
                write_run(folder, task, seed, "medium" if task in ("t1", "t2") else "long", count,
                          delivered=(task == "t1"), wall_s=10 * seed, endpoint=endpoint)

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            tables(folders)
        lines = printed.getvalue().splitlines()
        assert lines[2] == "| 1 | 3 | 16384 | 8 | 8 | 2 of 8 | 145 | 101 | 1 |", lines[2]
        assert lines[3] == "| 2 | 5 | 16384 | 1 | 1 | 2 of 8 | 145 | 100 | 0 |", lines[3]
        assert lines[7] == "| 6 | 10 | 24576 | 1 | 1 | 2 of 8 | 145 | 100 | 0 |", lines[7]
        assert lines[11:16] == ["| 1 | 3 | 16384 | 4 | 1/16 | 0.0625 | higher |",
                                "| 2 | 5 | 16384 | 0 | 1 | 1 | passes |",
                                "| 3 | 10 | 16384 | 2 | 1/4 | 0.25 | passes |",
                                "| 4 | 3 | 24576 | 1 | 1 | 1 | passes |",
                                "| 5 | 5 | 24576 | 1 | 1/2 | 0.5 | passes |"], lines[11:16]
        assert lines[17] == "Chosen cell: 4 (K 3, budget 24576)", lines[17]
        assert lines[21] == "| 1 | 2 of 4 | 0 of 4 | 4 | 4 |", lines[21]
        assert lines[23] == "| 3 | 2 of 4 | 0 of 4 | 3 | 1 |", lines[23]

        # The choice order: cell 4 before cell 2, and cell 6 when no other cell passes.
        assert choose({"1": "higher", "2": "passes", "3": "passes", "4": "higher", "5": "passes"}) == "2"
        assert choose(dict.fromkeys("12345", "higher")) == "6"

        # The folders in the wrong order: an endpoint record with other options stops the tables.
        try:
            tables(folders[1:] + folders[:1])
        except InputError as error:
            assert "other options" in str(error)
        else:
            raise AssertionError("an endpoint record with other options was accepted")


def main(argv: list) -> int:
    if argv == ["--self-check"]:
        self_check()
        print("K and token budget self-check passed")
        return 0
    if len(argv) != len(CELLS):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        tables(argv)
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
