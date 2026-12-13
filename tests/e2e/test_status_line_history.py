"""Counts of endpoint status lines on a made-up round."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import status_line_history


def reply(reasoning):
    return json.dumps({"choices": [{"message": {"reasoning_content": reasoning}, "finish_reason": "stop"}]})


def write_arm(folder):
    """Write one run with three replies: with a status line, without one, and with a line that the engine wrote."""
    with_line = "\nATLAS: waiting for engine, 15 s\nfirst made-up thought"
    copied = "a made-up thought with ATLAS: waiting for engine, 15 s"
    user = {"role": "user", "content": "task"}
    first = {"role": "assistant", "reasoning_content": with_line}
    second = {"role": "assistant", "reasoning_content": "second made-up thought"}
    records = [
        {"request": 1, "kind": "work", "calls_before": 0, "body": {"messages": [user]}, "reply": reply(with_line)},
        {"request": 2, "kind": "engine_call", "call": 1, "elapsed_s": 16.0, "reply": reply("first made-up thought")},
        {"request": 3, "kind": "work", "calls_before": 1, "body": {"messages": [user, first]},
         "reply": reply("second made-up thought")},
        {"request": 4, "kind": "engine_call", "call": 2, "elapsed_s": 3.0, "reply": reply("second made-up thought")},
        {"request": 5, "kind": "work", "calls_before": 2, "body": {"messages": [user, first, second]},
         "reply": reply(copied)},
        {"request": 6, "kind": "engine_call", "call": 3, "elapsed_s": 4.0, "reply": reply(copied)},
    ]
    for record in records:
        record.update(run="task-B-s12", session="session-1")
    (folder / "requests").mkdir(parents=True)
    (folder / "requests" / "task-B-s12.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    row = {"run": "task-B-s12", "requests_file": "requests/task-B-s12.jsonl", "requests": 6, "calls": 3,
           "engine_calls": 3, "grade": "pass"}
    (folder / "runs.jsonl").write_text(json.dumps(row) + "\n")


def test_counts_of_a_round_with_one_status_line(tmp_path, monkeypatch, capsys):
    write_arm(tmp_path / "off")
    write_arm(tmp_path / "on")

    assert status_line_history.count_arm(tmp_path / "off") == {
        "engine replies": 3,
        "client replies with reasoning that differs from the engine reasoning": 1,
        "of these, with an engine time of 15 s or more": 1,
        "of these, equal after removal of the status lines": 1,
        "status lines": 1,
        "status lines of the form 'waiting for engine, N s'": 1,
        "sent-back assistant reasoning texts": 2,
        "of these, equal to an endpoint reply": 2,
        "engine replies that hold a status line in the reasoning of the engine": 1,
    }

    monkeypatch.setattr(sys, "argv", ["status_line_history.py", str(tmp_path / "off"), str(tmp_path / "on")])
    assert status_line_history.main() == 0
    printed = capsys.readouterr().out
    assert printed.count("  status lines: 1\n") == 2
    assert "ATLAS" not in printed
    assert "made-up thought" not in printed
