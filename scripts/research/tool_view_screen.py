"""Make the tables of the harm screen of the short tool view (experiment P0-2 of the ATLAS 4.0 plan).

docs/reports/4.0/short-tool-view-screen.md has the registration and the definition of each measure.
A variant folder has the rows of scripts/eval/phase0.py (runs.jsonl), the records of the slot relay
(requests/) and the records of the prototype endpoint (endpoint/<run>.jsonl).

Usage: python3 tool_view_screen.py --self-check
       python3 tool_view_screen.py VARIANT_1_FOLDER VARIANT_2_FOLDER VARIANT_3_FOLDER
"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import (STRATA, InputError, check_settings, delivered, median_or_none, number,
                            prompt_tokens, read_jsonl, table_header, table_row)

VIEWS = ("client", "short", "short-hidden")   # the tool view of variants 1, 2 and 3
# The kinds of flag of the reply check of the prototype, with the start of their texts.
FLAGS = (("Empty reply", "The reply is empty"), ("Cut tool call", "The output limit cut"),
         ("Unknown tool name", "No tool has the name"), ("Arguments", "The arguments of the call"))


def first_flag(record: dict) -> str:
    """The flag of the reply check on the first model reply of a work request, or an empty text."""
    if record.get("repairs"):
        return record["repairs"][0]["error"]
    return record.get("gate_error") or ""


def rejected_prompts(record: dict) -> int:
    """The compiled prompts of a work request that the endpoint did not send because of the token cap."""
    whole_request = "transformations" in record and "engine_messages" not in record
    return int(whole_request) + int("repair_over_cap" in record)


def read_variant(folder: Path, view: str, reference: dict) -> list:
    """(row, relay records, endpoint records) of each run of one variant."""
    runs, seen = [], set()
    for row in read_jsonl(folder / "runs.jsonl", f"{view} runs file"):
        check_settings(row, "C", reference)
        if (row["task"], row["seed"]) in seen:
            raise InputError(f"{view} has a duplicate task and seed")
        seen.add((row["task"], row["seed"]))
        relay = read_jsonl(folder / row["requests_file"], f"{view} request file")
        endpoint = read_jsonl(folder / "endpoint" / f"{row['run']}.jsonl", f"{view} endpoint file")
        if any(record["tool_view"] != view for record in endpoint):
            raise InputError(f"{view} has an endpoint record of another tool view")
        runs.append((row, relay, endpoint))
    return runs


def work_requests(runs: list) -> list:
    return [record for _, _, endpoint in runs for record in endpoint if record["kind"] == "work"]


def delivered_of(rows: list) -> str:
    return f"{sum(delivered(row) for row in rows)} of {len(rows)}"


def tables(folders: list) -> None:
    reference = {}   # each row of each variant must have the settings of the first row
    variants = [read_variant(Path(folder), view, reference) for folder, view in zip(folders, VIEWS)]

    table_header(["Variant", "Tool view", "Invalid tool calls", "Calls to a tool that does not exist",
                  "Calls to a hidden tool", "Delivered runs", "Median prompt tokens", "Median wall time (s)",
                  "Rejected compiled requests"])
    for variant, (view, runs) in enumerate(zip(VIEWS, variants), 1):
        rows = [row for row, _, _ in runs]
        work = work_requests(runs)
        outside = [call for record in work for call in record.get("calls_outside_view", [])]
        # The engine calls with tool definitions: the first call of each work request and each repair call.
        engine_calls = [record for _, relay, _ in runs for record in relay
                        if (record.get("body") or {}).get("tools")]
        hidden = sum(call["client_tool"] for call in outside) if view == "short-hidden" else None
        table_row([variant, view,
                   sum(bool(first_flag(record)) for record in work),
                   sum(not call["client_tool"] for call in outside),
                   number(hidden),
                   delivered_of(rows),
                   number(median_or_none(prompt_tokens(engine_calls, "C"))),
                   number(median_or_none([row["wall_s"] for row in rows])),
                   sum(rejected_prompts(record) for record in work)])

    print()
    table_header(["Variant", *STRATA])
    for variant, runs in enumerate(variants, 1):
        rows = [row for row, _, _ in runs]
        table_row([variant] + [delivered_of([row for row in rows if row["stratum"] == stratum])
                               for stratum in STRATA])

    print()
    table_header(["Variant", *(kind for kind, _ in FLAGS)])
    for variant, runs in enumerate(variants, 1):
        flags = [first_flag(record) for record in work_requests(runs)]
        if any(flag and not flag.startswith(tuple(start for _, start in FLAGS)) for flag in flags):
            raise InputError(f"variant {variant} has a flag of an unknown kind")
        table_row([variant] + [sum(flag.startswith(start) for flag in flags) for _, start in FLAGS])


def self_check() -> None:
    """Make three small variant folders with made-up records and compare the printed tables."""
    settings = {"arm": "C", "driver": {"commit": "abc", "dirty": False}, "suite_sha256": "s", "model": "m",
                "context_tokens": 32768, "output_tokens": 4096, "grader_image": "g", "client_image": "c",
                "status": "ok", "messages": 1}
    tools = [{"type": "function", "function": {"name": "read"}}]

    def write_run(folder, run, row, relay, endpoint):
        (folder / "requests").mkdir(parents=True, exist_ok=True)
        (folder / "endpoint").mkdir(exist_ok=True)
        row = dict(settings, run=run, task=run[:2], seed=12, requests_file=f"requests/{run}.jsonl", **row)
        with (folder / "runs.jsonl").open("a") as file:
            file.write(json.dumps(row) + "\n")
        (folder / row["requests_file"]).write_text("".join(json.dumps(r) + "\n" for r in relay))
        (folder / "endpoint" / f"{run}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in endpoint))

    with tempfile.TemporaryDirectory() as tmp:
        v1, v2, v3 = (Path(tmp) / name for name in ("v1", "v2", "v3"))
        # Variant 1: one repaired reply that called a tool of no client. The side call has no tools.
        write_run(v1, "t1-s12", {"stratum": "short", "grade": "pass", "wall_s": 10}, [
            {"kind": "engine_call", "body": {"tools": tools}, "prompt_tokens": 100},
            {"kind": "engine_call", "body": {"tools": tools}, "prompt_tokens": 120},
            {"kind": "engine_call", "body": {}, "prompt_tokens": 5},
        ], [
            {"kind": "work", "tool_view": "client", "transformations": [], "engine_messages": 3,
             "repairs": [{"error": 'No tool has the name "nosuchtool".'}], "gate_error": None,
             "calls_outside_view": [{"name": "nosuchtool", "client_tool": False}]},
            {"kind": "side", "tool_view": "client"},
        ])
        # Variant 2: a reply that the output limit cut, and one work request over the cap.
        write_run(v2, "t1-s12", {"stratum": "short", "grade": "fail", "wall_s": 20}, [
            {"kind": "engine_call", "body": {"tools": tools}, "prompt_tokens": 50},
        ], [
            {"kind": "work", "tool_view": "short", "transformations": [], "engine_messages": 2,
             "repairs": [], "gate_error": "The output limit cut the reply in a tool call.",
             "calls_outside_view": []},
            {"kind": "work", "tool_view": "short", "transformations": ["over_cap"], "repairs": [],
             "calls_outside_view": []},
        ])
        # Variant 3: a call to a hidden tool, and an empty reply whose repair prompt was over the cap.
        write_run(v3, "t1-s12", {"stratum": "short", "grade": "pass", "wall_s": 30}, [
            {"kind": "engine_call", "body": {"tools": tools}, "prompt_tokens": 70},
        ], [
            {"kind": "work", "tool_view": "short-hidden", "transformations": [], "engine_messages": 2,
             "repairs": [], "gate_error": None, "calls_outside_view": [{"name": "websearch", "client_tool": True}]},
        ])
        write_run(v3, "t2-s12", {"stratum": "long", "grade": "pass", "wall_s": 50}, [
            {"kind": "engine_call", "body": {"tools": tools}, "prompt_tokens": 90},
        ], [
            {"kind": "work", "tool_view": "short-hidden", "transformations": [], "engine_messages": 2,
             "repairs": [], "gate_error": "The reply is empty.", "repair_over_cap": {"error": "The reply is empty."},
             "calls_outside_view": []},
        ])

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            tables([v1, v2, v3])
        lines = printed.getvalue().splitlines()
        assert lines[2] == "| 1 | client | 1 | 1 | n/a | 1 of 1 | 110 | 10 | 0 |", lines[2]
        assert lines[3] == "| 2 | short | 1 | 0 | n/a | 0 of 1 | 50 | 20 | 1 |", lines[3]
        assert lines[4] == "| 3 | short-hidden | 1 | 0 | 1 | 2 of 2 | 80 | 40 | 1 |", lines[4]
        assert lines[8:11] == ["| 1 | 1 of 1 | 0 of 0 | 0 of 0 |",
                               "| 2 | 0 of 1 | 0 of 0 | 0 of 0 |",
                               "| 3 | 1 of 1 | 0 of 0 | 1 of 1 |"], lines[8:11]
        assert lines[14:] == ["| 1 | 0 | 0 | 1 | 0 |",
                              "| 2 | 0 | 1 | 0 | 0 |",
                              "| 3 | 1 | 0 | 0 | 0 |"], lines[14:]

        # The folders in the wrong order: a record of another tool view stops the tables.
        try:
            tables([v2, v1, v3])
        except InputError as error:
            assert "another tool view" in str(error)
        else:
            raise AssertionError("a record of another tool view was accepted")


def main(argv: list) -> int:
    if argv == ["--self-check"]:
        self_check()
        print("Tool view screen self-check passed")
        return 0
    if len(argv) != 3:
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
