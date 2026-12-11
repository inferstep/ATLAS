"""Registered product masking comparisons on synthetic Phase 0 recordings."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import masking_screen as screen

TOOLS = [{"type": "function", "function": {"name": "read", "parameters": {
    "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"],
}}}]


def write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def engine_record(run, request, call, body, message, tokens):
    raw = {"choices": [{"message": message, "finish_reason": "stop"}], "usage": {"prompt_tokens": tokens,
           "completion_tokens": 3, "total_tokens": tokens + 3}}
    return {"run": run, "request": request, "call": call, "kind": "engine_call", "body": body, "status": 200,
            "reply": json.dumps(raw), "finish_reason": "stop", "usage_valid": True, "prompt_tokens": tokens}


@pytest.fixture
def round_data(tmp_path):
    tasks = {}
    for size, messages in [("short", 1)] * 4 + [("medium", 1)] * 4 + [("long", 3), ("long", 1)] * 2:
        name = f"task{len(tasks):02}"
        tasks[name] = SimpleNamespace(id=name, metadata={"stratum": size}, message_count=messages,
                                      limit_calls=9, limit_tokens=75000)
    for label in ("off", "on"):
        folder = tmp_path / label
        (folder / "requests").mkdir(parents=True)
        rows, notes = [], []
        for task in tasks.values():
            for seed in (12, 13):
                row, note, records = synthetic_run(task, seed, label == "on")
                rows.append(row)
                notes.append(note)
                write_rows(folder / row["requests_file"], records)
        write_rows(folder / "runs.jsonl", rows)
        write_rows(folder / "masking.jsonl", notes)
    return tasks, tmp_path / "off", tmp_path / "on"


def synthetic_run(task, seed, enabled):
    run = f"{task.id}-B-s{seed}"
    history = [{"role": "tool", "tool_call_id": str(i), "content": "original result"} for i in range(4)]
    work = {"tools": TOOLS, "messages": history}
    side = {"messages": [{"role": "user", "content": "title"}]}
    sent = dict(work, messages=[dict(history[0], content="[removed]"), *history[1:]]) if enabled else work
    unknown = {"function": {"name": "missing", "arguments": "{}"}}
    message = {"tool_calls": [unknown, unknown]} if seed == 13 else {"content": "done"}
    records = [
        {"run": run, "request": 1, "kind": "work", "calls_before": 0, "body": work},
        {"run": run, "request": 2, "kind": "side", "calls_before": 1, "body": side},
        engine_record(run, 3, 1, sent, message, 18000 if enabled else 20000),
        engine_record(run, 4, 2, side, {"content": "a title"}, 100),
    ]
    row = {"task": task.id, "seed": seed, "run": run, "stratum": task.metadata["stratum"], "messages": task.message_count,
           "limit_calls": task.limit_calls, "limit_tokens": task.limit_tokens, "arm": "B", "model": "default",
           "context_tokens": 32768, "output_tokens": 4096, "suite_sha256": screen.SUITE,
           "client_image": {"id": screen.CLIENT}, "grader_image": {"id": screen.GRADER},
           "driver": {"commit": screen.DRIVER, "dirty": False}, "requests_file": f"requests/{run}.jsonl",
           "calls": 2, "engine_calls": 2, "requests": 4, "wall_s": 10 * (seed - 11) + 2 * enabled,
           "grade": "pass", "status": "ok", "check": "pass", "grader_state": "PASS", "grader_errors": 0}
    note = {"run": run, "eligible_requests": [1], "masking": enabled, "product_commit": "a" * 40}
    if task.id == "task00" and seed == 13:
        row.update(grade="unverified", status="infra_error")
        note["review"] = "The client stopped after two continuations."
    return row, note, records


def test_original_selection_uses_order_within_each_group():
    tasks = []
    for size in ("short", "medium", "long"):
        for n in range(8):
            messages = 3 if size == "long" and n >= 4 else 1
            tasks.append(SimpleNamespace(id=f"{size}-{n}", metadata={"stratum": size}, message_count=messages))
    assert list(screen.selected_tasks(reversed(tasks))) == [
        "long-0", "long-1", "long-4", "long-5", "medium-0", "medium-1", "medium-2", "medium-3",
        "short-0", "short-1", "short-2", "short-3",
    ]


@pytest.mark.parametrize(("loss", "verdict"), [(2, "WITHIN THE NO-HARM MARGIN"), (3, "HARM")])
def test_delivery_boundary_and_known_totals(round_data, capsys, loss, verdict):
    tasks, off, on = round_data
    path = on / "runs.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    for row in rows[2:2 + loss]:
        row.update(grade="fail", check="fail", grader_state="FAIL")
    write_rows(path, rows)

    assert screen.compare(tasks, off, on) == verdict
    output = capsys.readouterr().out
    assert "| off | 12 | 24 | 23 | 23 | 1 | 24 | 0 | 480000 | 20000 | 15 |" in output
    assert f"| on | 12 | 24 | 23 | {23 - loss} | 1 | 24 | 24 | 432000 | 18000 | 17 |" in output
    assert f"Delivered in both {23 - loss}, off only {loss}, on only 0, neither 1." in output


def test_one_more_invalid_first_reply_fails(round_data):
    tasks, off, on = round_data
    path = on / "requests/task00-B-s12.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    raw = json.loads(records[2]["reply"])
    raw["choices"][0]["message"] = {"reasoning_content": "thinking", "content": ""}
    records[2]["reply"] = json.dumps(raw)
    write_rows(path, records)
    assert screen.compare(tasks, off, on) == "HARM"


def test_streamed_parallel_calls_and_cut_replies():
    first = {"tool_calls": [{"index": 0, "function": {"name": "re", "arguments": '{"pa'}},
                            {"index": 1, "function": {"name": "read", "arguments": '{"path":5}'}}]}
    second = {"tool_calls": [{"index": 0, "function": {"name": "ad", "arguments": 'th":"x"}'}}]}
    stream = "\n".join("data: " + json.dumps({"choices": [{"delta": delta}]}) for delta in (first, second))
    assert screen.reply_counts(stream, "tool_calls", TOOLS) == (True, 0)
    first["tool_calls"].pop()
    stream = "\n".join("data: " + json.dumps({"choices": [{"delta": delta}]}) for delta in (first, second))
    assert screen.reply_counts(stream, "tool_calls", TOOLS) == (False, 0)
    assert screen.reply_counts(stream, "length", TOOLS) == (True, 0)
    text = json.dumps({"choices": [{"message": {"content": "part of a sentence"}}]})
    assert screen.reply_counts(text, "length", TOOLS) == (False, 0)


@pytest.mark.parametrize("missing", ["runs.jsonl", "masking.jsonl", "requests/task00-B-s12.jsonl"])
def test_missing_record_cannot_pass(round_data, missing):
    tasks, off, on = round_data
    path = on / missing
    write_rows(path, [json.loads(line) for line in path.read_text().splitlines()[:-1]])
    with pytest.raises(screen.InputError):
        screen.compare(tasks, off, on)


def test_zero_exposure_is_inconclusive(round_data):
    tasks, off, on = round_data
    for path in (on / "requests").iterdir():
        path.write_bytes((off / "requests" / path.name).read_bytes())
    assert screen.compare(tasks, off, on) == "INCONCLUSIVE (zero masking exposure)"


def test_recorded_pre_engine_refusal_has_no_first_reply(round_data):
    tasks, off, on = round_data
    rows = [json.loads(line) for line in (on / "runs.jsonl").read_text().splitlines()]
    row = rows[1]
    assert row["grade"] == "unverified"
    path = on / row["requests_file"]
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records.append({"run": row["run"], "request": 5, "kind": "work", "calls_before": 2, "status": 400, "withheld": True,
                    "reply": json.dumps({"error": {"message": "Context limit exceeded"}}), "body": records[0]["body"]})
    row["requests"] += 1
    write_rows(on / "runs.jsonl", rows)
    write_rows(path, records)
    assert screen.compare(tasks, off, on) == "WITHIN THE NO-HARM MARGIN"


def test_reviewed_engine_context_refusal_counts_as_undelivered(round_data, capsys):
    tasks, off, on = round_data
    run = "task08-B-s12"
    rows = screen.read_jsonl(off / "runs.jsonl", "test runs")
    row = next(r for r in rows if r["run"] == run)
    row.update(status="infra_error", grade="unverified", stop="usage_unknown", requests=2, calls=1, engine_calls=1)
    write_rows(off / "runs.jsonl", rows)
    notes = screen.read_jsonl(off / "masking.jsonl", "test notes")
    note = next(n for n in notes if n["run"] == run)
    note["review"] = "Engine call 1 exceeded the context window."
    write_rows(off / "masking.jsonl", notes)
    path = off / row["requests_file"]
    work, _, engine, _ = screen.read_jsonl(path, "test requests")
    refusal = {"error": {"type": "exceed_context_size_error", "code": 400, "message": "private detail"}}
    engine.update(request=2, status=400, withheld=True, reply=json.dumps(refusal),
                  finish_reason="", prompt_tokens=None, usage_valid=False)
    write_rows(path, [work, engine])

    assert screen.compare(tasks, off, on) == "WITHIN THE NO-HARM MARGIN"
    output = capsys.readouterr().out
    assert "| off | 12 | 24 | 22 | 22 | 2 | 24 | 0 | 460000 | 20000 | 15 | 1 |" in output
    assert "| HTTP 400 / exceed_context_size_error | 1 | 0 |" in output
    assert "private detail" not in output

    note["review"] = ""
    write_rows(off / "masking.jsonl", notes)
    with pytest.raises(screen.InputError, match="review"):
        screen.compare(tasks, off, on)


@pytest.mark.parametrize(("grade", "reply", "expected"), [
    ("pass", {"error": {"type": "exceed_context_size_error"}}, "unverified run"),
    ("unverified", {"error": {}}, "recorded error"),
])
def test_engine_refusal_requires_matching_evidence(grade, reply, expected):
    engine = {"status": 400, "reply": json.dumps(reply)}
    with pytest.raises(screen.InputError, match=expected):
        screen.engine_error_cause(engine, {"grade": grade})
