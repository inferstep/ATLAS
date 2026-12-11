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


TASK_IDS = [f"task{n:02}" for n in range(12)]


def write_rows(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def engine_record(run, request, call, body, message, tokens):
    raw = {"choices": [{"message": message, "finish_reason": "stop"}], "usage": {"prompt_tokens": tokens,
           "completion_tokens": 3, "total_tokens": tokens + 3}}
    return {"run": run, "request": request, "call": call, "kind": "engine_call", "body": body, "status": 200,
            "reply": json.dumps(raw), "finish_reason": "stop", "usage_valid": True, "prompt_tokens": tokens}


def make_tasks(sizes):
    tasks = {}
    for n, (size, messages) in enumerate(sizes):
        name = f"task{n:02}"
        tasks[name] = SimpleNamespace(id=name, metadata={"stratum": size}, message_count=messages,
                                      limit_calls=9, limit_tokens=75000)
    return tasks


def registered_schedule():
    """The 48 runs in registered order: per task, seed 12 off then on, then seed 13 on then off."""
    return [(task, seed, enabled) for task in TASK_IDS
            for seed, enabled in ((12, False), (12, True), (13, True), (13, False))]


def write_round(tmp_path, schedule):
    """Write both arms. Each run starts one minute after the run before it in the schedule."""
    tasks = make_tasks([("short", 1)] * 4 + [("medium", 1)] * 4 + [("long", 3), ("long", 1)] * 2)
    folders = {"off": tmp_path / "off", "on": tmp_path / "on"}
    rows = {"off": [], "on": []}
    notes = {"off": [], "on": []}
    for folder in folders.values():
        (folder / "requests").mkdir(parents=True)
    for slot, (task, seed, enabled) in enumerate(schedule):
        label = "on" if enabled else "off"
        row, note, records = synthetic_run(tasks[task], seed, enabled, f"2026-12-10T10:{slot:02}:00Z")
        rows[label].append(row)
        notes[label].append(note)
        write_rows(folders[label] / row["requests_file"], records)
    for label, folder in folders.items():
        write_rows(folder / "runs.jsonl", rows[label])
        write_rows(folder / "masking.jsonl", notes[label])
    return tasks, folders["off"], folders["on"]


@pytest.fixture
def round_data(tmp_path):
    return write_round(tmp_path, registered_schedule())



def synthetic_run(task, seed, enabled, started):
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
    row = {"task": task.id, "seed": seed, "run": run, "started_utc": started,
           "stratum": task.metadata["stratum"], "messages": task.message_count,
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


def test_two_message_long_task_takes_a_place_among_the_other_long_tasks():
    sizes = [("short", 1)] * 4 + [("medium", 1)] * 4
    sizes += [("long", 2), ("long", 3), ("long", 3), ("long", 1), ("long", 1)]
    selected = screen.selected_tasks(make_tasks(sizes).values())
    # task08 has two messages and sorts first among the other long tasks. task12 is the third, so it stays out.
    assert list(selected) == TASK_IDS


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


def test_refused_client_request_is_not_an_error(round_data):
    tasks, off, on = round_data
    rows = [json.loads(line) for line in (on / "runs.jsonl").read_text().splitlines()]
    row = next(r for r in rows if r["run"] == "task00-B-s12")
    path = on / row["requests_file"]
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records.append({"run": row["run"], "request": 5, "kind": "side", "refused": "call_limit"})
    row["requests"] += 1
    write_rows(on / "runs.jsonl", rows)
    write_rows(path, records)

    assert screen.compare(tasks, off, on) == "WITHIN THE NO-HARM MARGIN"


def test_unfinished_queued_request_is_named(round_data):
    tasks, off, on = round_data
    path = on / "requests/task00-B-s12.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    del records[1]["calls_before"]  # not admitted yet, so it has no call count
    records[1]["unfinished"] = True
    write_rows(path, records)

    with pytest.raises(screen.InputError, match="unfinished"):
        screen.compare(tasks, off, on)


def test_unfinished_engine_call_is_named(round_data):
    tasks, off, on = round_data
    path = on / "requests/task00-B-s12.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    del records[2]["status"]  # in flight when the client broke, so it has no reply
    records[2]["unfinished"] = True
    write_rows(path, records)

    with pytest.raises(screen.InputError, match="unfinished"):
        screen.compare(tasks, off, on)


def test_refused_engine_call_is_named(round_data):
    tasks, off, on = round_data
    path = on / "requests/task00-B-s12.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[3] = {"run": records[3]["run"], "request": 4, "kind": "engine_call", "refused": "call_limit"}
    write_rows(path, records)

    with pytest.raises(screen.InputError, match="refused an engine call"):
        screen.compare(tasks, off, on)


def test_main_prints_the_refusal_cause_and_exits_two(round_data, monkeypatch, capsys):
    tasks, off, on = round_data
    path = on / "requests/task00-B-s12.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()]
    records[3] = {"run": records[3]["run"], "request": 4, "kind": "engine_call", "refused": "call_limit"}
    write_rows(path, records)
    monkeypatch.setattr(screen, "suite_digest", lambda suite: screen.SUITE)
    monkeypatch.setattr(screen, "load_suite", lambda suite: list(tasks.values()))
    monkeypatch.setattr(sys, "argv", ["masking_screen.py", "suite.json", str(off), str(on)])

    assert screen.main() == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "INCONCLUSIVE: the relay refused an engine call at a run limit\n"


def test_line_order_within_an_arm_keeps_the_result(round_data, capsys):
    tasks, off, on = round_data
    assert screen.compare(tasks, off, on) == "WITHIN THE NO-HARM MARGIN"
    first_output = capsys.readouterr().out
    path = on / "runs.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    write_rows(path, rows[::-1])

    assert screen.compare(tasks, off, on) == "WITHIN THE NO-HARM MARGIN"
    assert capsys.readouterr().out == first_output


@pytest.mark.parametrize("order", [
    pytest.param((1, 0, 2, 3), id="seed-12-pair-reversed"),
    pytest.param((0, 1, 3, 2), id="seed-13-pair-reversed"),
    pytest.param((2, 3, 0, 1), id="seed-pairs-exchanged"),
])
def test_wrong_run_order_within_a_task_raises_before_the_table(tmp_path, capsys, order):
    schedule = registered_schedule()
    schedule[:4] = [schedule[i] for i in order]  # the four runs of task00
    tasks, off, on = write_round(tmp_path, schedule)

    with pytest.raises(screen.InputError, match="registered order"):
        screen.compare(tasks, off, on)
    assert capsys.readouterr().out == ""


def test_interleaved_tasks_raise_before_the_table(tmp_path, capsys):
    schedule = registered_schedule()
    schedule[1], schedule[4] = schedule[4], schedule[1]  # a run of task01 now starts inside task00
    tasks, off, on = write_round(tmp_path, schedule)

    with pytest.raises(screen.InputError, match="registered order"):
        screen.compare(tasks, off, on)
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(("change", "cause"), [
    pytest.param(lambda rows: rows[0].pop("started_utc"), "no start time", id="missing"),
    pytest.param(lambda rows: rows[0].update(started_utc="2026-12-10 10:00:00"), "invalid start time", id="malformed"),
    pytest.param(lambda rows: rows[1].update(started_utc=rows[0]["started_utc"]), "same start time", id="tied"),
])
def test_bad_start_time_makes_the_comparison_inconclusive(round_data, change, cause):
    tasks, off, on = round_data
    path = on / "runs.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    change(rows)
    write_rows(path, rows)

    with pytest.raises(screen.InputError, match=cause):
        screen.compare(tasks, off, on)
