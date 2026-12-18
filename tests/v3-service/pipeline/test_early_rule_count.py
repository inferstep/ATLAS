"""The count of the early rule (scripts/research/early_rule_count.py), on invented records."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "research"))

import early_rule_count as count


@pytest.mark.parametrize("path, before, user_message, code, group, reason", [
    ("total.py", "def total():\n    return 1\n", "", "def other():\n    return 1\n", count.FIRES, count.LOST_NAME),
    ("total.py", "", "", "total = = 1\n", count.FIRES, count.PARSE),
    ("snake.py", "", "Write a snake game for the terminal.",
     "import sys\nwhile True:\n    key = sys.stdin.read(1)\n", count.FIRES, count.KNOWN_ERROR),
    ("total.py", "", "", "print(total_of([1, 2]))\n", count.FIRES, count.NAME_CHECK),
    ("total.py", "", "", "print(sum([1, 2]))\n", count.NOT_HARD, None),
    ("total.js", "", "", "total = = 1\n", count.NOT_PYTHON, None),
])
def test_the_service_decides_the_group_and_the_reason(path, before, user_message, code, group, reason):
    request = {"file_path": path, "baseline_code": before, "user_message": user_message,
               "first_reply": {"code": code, "gates_passed": True}}

    assert count.early_rule(request) == (group, reason)


def test_rule_stops_when_the_model_calls_do_not_agree_with_the_reason(monkeypatch):
    events = [("smoke_check", "parse check: passed", {}),
              ("phase2_allocated", "", {"reason": "the first reply is not hard"}), ("llm_start", "", {})]
    monkeypatch.setattr(count, "service_events", lambda _request: events)

    with pytest.raises(count.CountError, match="do not agree"):
        count.early_rule({})


def test_rule_writes_groups_without_text_of_a_record(tmp_path):
    common = {"input": "level1", "run": 1}
    hard = {"file_path": "private.py", "baseline_code": "", "first_reply": {"code": "a = = 1\n", "gates_passed": True}}
    changes = tmp_path / "changes.jsonl"
    changes.write_text("".join(json.dumps(change) + "\n" for change in [
        {**common, "request": 2, "first": True, "v3_request": hard},
        {**common, "request": 5, "first": False, "v3_request": {"file_path": "private.py", "turn": {}}},
        {**common, "request": 7, "first": False, "v3_request": None},
    ]))

    count.write_rule_result(changes, tmp_path / "result.jsonl")

    rows = [json.loads(line) for line in (tmp_path / "result.jsonl").read_text().splitlines()]
    assert rows == [
        {**common, "request": 2, "first": True, "group": count.FIRES, "reason": count.PARSE},
        {**common, "request": 5, "first": False, "group": count.TURN, "reason": None},
        {**common, "request": 7, "first": False, "group": count.NO_REQUEST, "reason": None},
    ]


def test_states_prints_totals_and_no_private_name(tmp_path, monkeypatch, capsys):
    # Each input has one lost run. In "level1" the rule fires on its first change, and its second change is
    # wrong only by the check of all messages.
    changes = []
    for name in count.INPUTS:
        folder = tmp_path / name
        folder.mkdir()
        run = {"task": f"private-{name}", "status": "ok", "grade": "fail", "check": "fail",
               "grader_state": "FAIL", "requests_file": "requests.jsonl"}
        (folder / "runs.jsonl").write_text(json.dumps(run) + "\n")
        (folder / "requests.jsonl").write_text("".join(json.dumps(record) + "\n" for record in [
            {"kind": "side", "request": 1},
            {"kind": "work", "request": 2, "grade": {"outcome": "fail", "check": "fail", "reason": "private-reason"}},
            {"kind": "work", "request": 3, "grade": {"outcome": "pass", "check": "fail", "reason": "private-reason"}},
            {"kind": "work", "request": 4, "grade": {"outcome": "grader_error", "check": "grader_error"}},
        ]))
        monkeypatch.setitem(count.INPUTS, name, hashlib.sha256((folder / "runs.jsonl").read_bytes()).hexdigest())
        fires = name == "level1"
        changes += [
            {"input": name, "run": 1, "request": 2, "first": True,
             "group": count.FIRES if fires else count.NOT_HARD, "reason": count.PARSE if fires else None},
            {"input": name, "run": 1, "request": 3, "first": False, "group": count.TURN, "reason": None},
            {"input": name, "run": 1, "request": 4, "first": False, "group": count.NO_REQUEST, "reason": None},
        ]
    result = tmp_path / "result.jsonl"
    result.write_text("".join(json.dumps(change) + "\n" for change in changes))

    count.print_states_result(result, [tmp_path / name for name in count.INPUTS])

    printed = capsys.readouterr().out
    level1 = printed.split("## masking_on")[0]
    by_outcome, by_check = level1.split("State by `check`")
    assert "1 runs of 1 tasks: 0 delivered, 1 lost, 1 lost with failed hidden tests at the end." in level1
    assert "| Sum of a to e | 1 (1, 1) | 2 (1, 1) | 3 (1, 1) |" in level1
    assert "| Wrong, of all changes (baseline) | 1 of 1 | 0 of 1 | 1 of 2 |" in by_outcome
    assert "| Wrong, of all changes (baseline) | 1 of 1 | 1 of 1 | 2 of 2 |" in by_check
    assert "| The rule fires, of all wrong changes | 1 of 1 | 0 of 1 | 1 of 2 |" in by_check
    assert "| No conclusive state | 0 (0, 0) | 1 (1, 1) | 1 (1, 1) |" in by_outcome
    assert "| N: the rule fires in a lost run with failed hidden tests | 1 | 1 |" in printed
    assert "| The rule fires in any lost run | 1 | 1 |" in printed
    assert "| Group b or group e in any lost run | 2 | 4 |" in printed
    assert "private" not in printed


def test_states_stops_at_another_file(tmp_path):
    (tmp_path / "runs.jsonl").write_text("{}\n")

    with pytest.raises(count.CountError, match="not the registered file"):
        count.add_states([], "level1", tmp_path, "0" * 64)
