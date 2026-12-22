"""scripts/research/evidence_chain_early_check.py on made-up transcripts. No test uses a model or a private record."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "research" / "evidence_chain_early_check.py"
sys.path.insert(0, str(SCRIPT.parent))

import evidence_chain_early_check as check


def records_of(command, result):
    """Give the records of a run with one typed message, one edit, one shell command and a last reply."""
    edit = {"id": "c0", "function": {"name": "edit", "arguments": json.dumps({"path": "sky.py"})}}
    shell = {"id": "c1", "function": {"name": "shell", "arguments": json.dumps({"command": command})}}
    messages = [
        {"role": "user", "content": "Make the sky blue."},
        {"role": "assistant", "tool_calls": [edit]},
        {"role": "tool", "tool_call_id": "c0", "content": "Edited sky.py (1 replacement)"},
        {"role": "assistant", "tool_calls": [shell]},
        {"role": "tool", "tool_call_id": "c1", "content": result},
    ]
    client_reply = json.dumps({"choices": [{"message": {"content": "Done."}, "finish_reason": "stop"}]})
    engine_reply = 'data: {"choices":[]}\n\ndata: {"choices":[],"timings":{"prompt_n":30,"cache_n":900}}\n\ndata: [DONE]\n\n'
    title_reply = json.dumps({"choices": [], "timings": {"prompt_n": 7}})
    return [
        {"kind": "side", "body": {"messages": []}, "status": 200, "reply": "{}"},
        {"kind": "engine_call", "body": {"messages": []}, "status": 200, "reply": title_reply},
        {"kind": "work", "body": {"messages": messages[:1]}, "status": 200, "reply": client_reply, "finish_reason": "tool_calls"},
        {"kind": "engine_call", "body": {"tools": [{}]}, "status": 200, "reply": engine_reply},
        {"kind": "work", "body": {"messages": messages}, "status": 200, "reply": client_reply, "finish_reason": "stop"},
        {"kind": "engine_call", "body": {"tools": [{}]}, "status": 200, "reply": engine_reply},
        {"kind": "work", "body": {"messages": messages}},  # The harness refused this request.
    ]


def test_a_test_with_a_variable_before_it_is_a_test_after_the_change():
    counts = check.count_records(records_of("PYTHONPATH=. pytest -q", "1 failed in 0.01s\nExit code: 1"))

    assert counts[check.CHANGED] == 1
    assert counts[check.TESTED] == 1
    assert counts["turns with a failed check"] == 1
    assert counts["runs with a failed check"] == 1


def test_a_call_that_collected_no_test_is_not_a_test_after_the_change():
    counts = check.count_records(records_of("pytest -q", "no tests ran in 0.01s\nExit code: 5"))

    assert counts[check.CHANGED] == 1
    assert counts[check.TESTED] == 0
    assert counts["test results with no collected test"] == 1


def test_the_prompt_tokens_come_from_the_engine_requests_with_tools():
    counts = check.count_records(records_of("ls", "sky.py"))

    assert counts["engine requests"] == 2
    assert counts["prompt tokens read, not from the cache"] == 60


@pytest.mark.parametrize(("off", "on", "result"), [
    ((1, 4), (2, 4), True),    # exactly 50 %
    ((1, 4), (49, 100), False),
    ((3, 4), (2, 3), False),   # over 50 %, but lower than off
    ((2, 3), (4, 6), True),    # equal shares
    ((0, 0), (2, 3), True),
    ((1, 4), (0, 0), False),
])
def test_fixed_rule(off, on, result):
    def counts(share):
        return {check.TESTED: share[0], check.CHANGED: share[1]}

    assert check.passes(counts(off), counts(on)) is result


def write_run(folder, name, records):
    (folder / "requests").mkdir(parents=True)
    (folder / "requests" / "run.jsonl").write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")
    row = {"run": name, "requests_file": "requests/run.jsonl", "generated_tokens": 500, "grade": "not for a reader"}
    (folder / "runs.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")


def test_the_command_prints_the_counts_of_both_positions_and_no_grade(tmp_path):
    write_run(tmp_path / "off", "sky-1", records_of("ls", "sky.py"))
    write_run(tmp_path / "on", "sky-1", records_of("pytest -q", "1 passed in 0.01s"))

    done = subprocess.run([sys.executable, SCRIPT, tmp_path / "off", tmp_path / "on"], capture_output=True, text=True, check=True)

    assert f"{check.TESTED}: off 0, on 1\n" in done.stdout
    assert "generated tokens: off 500, on 500\n" in done.stdout
    assert done.stdout.endswith("the check passes\n")
    assert "not for a reader" not in done.stdout


def test_the_command_refuses_folders_with_different_runs(tmp_path):
    write_run(tmp_path / "off", "sky-1", records_of("ls", "sky.py"))
    write_run(tmp_path / "on", "sky-2", records_of("ls", "sky.py"))

    done = subprocess.run([sys.executable, SCRIPT, tmp_path / "off", tmp_path / "on"], capture_output=True, text=True)

    assert done.returncode == 1
    assert "the same runs" in done.stderr
