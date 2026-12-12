"""The reasoning of each model call, live on the stream of POST /v3/generate.

The real V3 service and the fake engine of test_stage_switches.py. The fake
engine sends MARKER as one reasoning delta before each reply. A request with
first_reply or turn gets it as a `reasoning_token` event when it arrives.
The text goes to the caller only: not to the result, the telemetry files or
the service log.
"""
import json
import threading
import urllib.request

import adapters
import main
import test_stage_switches
from test_turn_stage import FIXED_PY, FixedSandbox

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

MARKER = "zq-reasoning-marker-7141"
TASK = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin."}
# The gates refused this reply, so the run does not leave early with it.
FIRST_REPLY = {**TASK, "first_reply": {"code": "print(first)\n", "gates_passed": False}}


def events_named(frames, stage):
    return [event for kind, event in frames if kind == "progress" and event["stage"] == stage]


def test_the_reasoning_arrives_while_the_engine_still_waits(flow):
    FakeEngine.reasoning = MARKER
    FakeEngine.hold = threading.Event()
    # One model call: the self-tests.
    body = {**FIRST_REPLY, "limits": {"model_calls": 1}}
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    stages_of_the_call = []

    try:
        # A read that gets no line in 10 seconds fails the test.
        with urllib.request.urlopen(request, timeout=10) as stream:
            for line in stream:
                if not line.startswith(b"data: {"):
                    continue
                event = json.loads(line.removeprefix(b"data: "))
                if event.get("data", {}).get("call") is not None:
                    stages_of_the_call.append(event["stage"])
                # The result frame has no stage.
                if event.get("stage") == "reasoning_token":
                    # The engine has not sent its reply: it waits for this release.
                    assert not FakeEngine.hold.is_set()
                    assert event == {"stage": "reasoning_token", "detail": MARKER,
                                     "data": {"call": event["data"]["call"]}}
                    FakeEngine.hold.set()
    finally:
        FakeEngine.hold.set()

    assert len(FakeEngine.requests) == 1
    assert stages_of_the_call == ["llm_start", "reasoning_token", "token", "llm_end"]


def test_the_reasoning_changes_no_token_and_no_code(flow, monkeypatch):
    monkeypatch.setattr(adapters, "SandboxAdapter", FixedSandbox)
    FakeEngine.code = FIXED_PY

    without_reasoning = post_generate(flow.url, FIRST_REPLY)
    FakeEngine.reasoning = MARKER
    with_reasoning = post_generate(flow.url, FIRST_REPLY)

    # Some model calls run at the same time, so the order on the stream can change.
    tokens = sorted(event["detail"] for event in events_named(with_reasoning, "token"))
    assert tokens == sorted(event["detail"] for event in events_named(without_reasoning, "token"))
    assert with_reasoning[-1][1]["code"] == without_reasoning[-1][1]["code"] == FIXED_PY
    # One reasoning event for each model call, with the call number of its tokens.
    reasoning = events_named(with_reasoning, "reasoning_token")
    assert [event["detail"] for event in reasoning] == [MARKER] * len(tokens)
    assert (sorted(event["data"]["call"] for event in reasoning)
            == sorted(event["data"]["call"] for event in events_named(with_reasoning, "token")))
    assert events_named(without_reasoning, "reasoning_token") == []


def test_a_request_with_no_first_reply_and_no_turn_gets_no_reasoning_event(flow):
    FakeEngine.reasoning = MARKER

    frames = post_generate(flow.url, TASK)

    assert FakeEngine.requests
    assert events_named(frames, "token")
    assert events_named(frames, "reasoning_token") == []


def test_the_reasoning_stays_out_of_the_records(flow, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(main.pipeline, "telemetry_dir", tmp_path)
    write_summary = main.pipeline._write_pipeline_summary
    stored = []

    def keep_stored_events(task_id, result, error, start):
        stored.extend(result["events"])
        write_summary(task_id, result, error, start)

    monkeypatch.setattr(main.pipeline, "_write_pipeline_summary", keep_stored_events)
    FakeEngine.reasoning = MARKER

    frames = post_generate(flow.url, FIRST_REPLY)

    # The caller got the text, so the run had it.
    assert events_named(frames, "reasoning_token")
    kind, result = frames[-1]
    assert kind == "result"
    stored_stages = [event["stage"] for event in stored]
    assert "llm_start" in stored_stages
    assert "reasoning_token" not in stored_stages
    assert MARKER not in json.dumps(stored)
    assert MARKER not in json.dumps(result)
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert files
    for path in files:
        assert MARKER not in path.read_text()
    output = capsys.readouterr()
    assert "[SSE] reasoning_token: <" in output.out
    assert MARKER not in output.out + output.err
