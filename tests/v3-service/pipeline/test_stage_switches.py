"""Each V3 stage switch, in both positions, through POST /v3/generate.

The real V3 service runs on a local port. Its engine is a fake: an HTTP
server with fixed replies that keeps each request and the stage that sent
it. A test sends switches, reads the stage records from the stream and
compares each record with the engine requests of the stage. A stage that
reports "ran" but did no work fails the test.

The code of the engine does not parse, so each repair fails the parse check
of V3.
"""
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

import adapters
import main
import scoring
from stage_telemetry import STAGES

REQUEST_ID = "stage-switch-flow"
# Python that does not parse, and the first line of the error that the parse check gives for it.
NO_PARSE_PY = "total = = 1\n"
PARSE_ERROR_LINE = 'File "solution.py", line 1'
TASK = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin."}
FAILURE = {"code": NO_PARSE_PY, "error": PARSE_ERROR_LINE}
HYPOTHESIS = ("HYPOTHESIS 1:\nAPPROACH: count again\nRATIONALE: the total is wrong\n"
              "CONSTRAINTS:\n- read every line\n- NEW: print the total\n")


def stage_of(user):
    """The pipeline stage that sent an engine request, read from its prompt."""
    if any(m in user for m in ("Analyze these failures:", "REFINED constraint sets",
                               "Implement this solution as Python code:")):
        return "refinement"
    if any(m in user for m in ("Code that FAILED:", "Analysis of the failing code:")):
        return "pr_cot"
    return "unknown"


class FakeEngine(BaseHTTPRequestHandler):
    """The engine's chat route with fixed replies. It keeps each request,
    and in `paths` the path of each request on any route.
    `delay` is the seconds before each reply. The request with the number
    `refuse_number` gets HTTP 503; the first request has number 1. Each line of
    a `reasoning` text goes out as one reasoning delta before each reply, so a
    line stands for one thinking token. Each reply reports 10 generated tokens.
    With a threading.Event in `hold`, the engine waits for it after the
    reasoning. `code_for` maps a text of the request to the code of the reply;
    a code request that holds none of its texts gets `code`."""
    protocol_version = "HTTP/1.1"
    requests = []
    paths = []
    code = ""
    code_for = {}
    delay = 0.0
    refuse_number = None
    reasoning = ""
    hold = None

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        FakeEngine.paths.append(self.path)
        if self.path != "/v1/chat/completions":
            # The fake engine serves the chat route only.
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        system = "".join(m["content"] for m in body["messages"] if m["role"] == "system")
        user = "".join(m["content"] for m in body["messages"] if m["role"] == "user")
        stage = stage_of(user)
        FakeEngine.requests.append({
            "stage": stage, "system": system, "user": user, "body": body,
            "request_id": self.headers.get(adapters.REQUEST_ID_HEADER, ""),
            "invocation_id": self.headers.get(adapters.INVOCATION_ID_HEADER, ""),
        })
        time.sleep(FakeEngine.delay)
        if len(FakeEngine.requests) == FakeEngine.refuse_number:
            self.send_response(503)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if "REFINED constraint sets" in user:
            reply = HYPOTHESIS
        elif "Analyze these failures:" in user or "Code that FAILED:" in user:
            reply = "The code prints the wrong total."
        else:
            code = next((c for text, c in FakeEngine.code_for.items() if text in user), FakeEngine.code)
            reply = f"```\n{code}```"
        frame = "data: " + json.dumps({"choices": [{"delta": {"content": reply}}]}) + "\n\n"
        usage = "data: " + json.dumps({"choices": [], "usage": {"completion_tokens": 10}}) + "\n\n"
        stream = (frame + usage + "data: [DONE]\n\n").encode()
        thinking = "".join(
            "data: " + json.dumps({"choices": [{"delta": {"reasoning_content": line}}]}) + "\n\n"
            for line in FakeEngine.reasoning.splitlines(keepends=True)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(thinking) + len(stream)))
        self.end_headers()
        self.wfile.write(thinking)
        self.wfile.flush()
        if FakeEngine.hold is not None:
            FakeEngine.hold.wait()
        self.wfile.write(stream)


@pytest.fixture
def flow(monkeypatch):
    """The real V3 service and the fake engine, on local ports."""
    FakeEngine.requests = []
    FakeEngine.paths = []
    FakeEngine.code = NO_PARSE_PY
    FakeEngine.code_for = {}
    FakeEngine.delay = 0.0
    FakeEngine.refuse_number = None
    FakeEngine.reasoning = ""
    FakeEngine.hold = None
    engine = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    monkeypatch.setattr(adapters, "INFERENCE_URL", f"http://127.0.0.1:{engine.server_address[1]}")
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "")
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")

    service = ThreadingHTTPServer(("127.0.0.1", 0), main.V3Handler)
    threading.Thread(target=service.serve_forever, daemon=True).start()
    try:
        yield SimpleNamespace(url=f"http://127.0.0.1:{service.server_address[1]}/v3/generate")
    finally:
        service.shutdown()
        service.server_close()
        engine.shutdown()
        engine.server_close()


def post_generate(url, body):
    """POST the body with the request id. Returns the stream's frames:
    ("progress", event) or ("result", response), in arrival order."""
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", adapters.REQUEST_ID_HEADER: REQUEST_ID})
    with urllib.request.urlopen(request, timeout=120) as response:
        stream = response.read().decode()
    frames = []
    for block in stream.split("\n\n"):
        if block.startswith("event: result\ndata: "):
            frames.append(("result", json.loads(block.removeprefix("event: result\ndata: "))))
        elif block.startswith("data: {"):
            frames.append(("progress", json.loads(block.removeprefix("data: "))))
    return frames


def stage_records(frames):
    """Stage name to "ran" or the reason it was skipped, one pair for each record of the stream."""
    return [(event["data"]["name"], "ran" if event["stage"] == "stage_ran" else event["data"]["reason"])
            for kind, event in frames
            if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("stage", STAGES)
def test_stage_switch(flow, stage, on):
    body = {**TASK, "turn": {"start_stage": stage, "failures": [FAILURE]}, "stages": {stage: on}}

    frames = post_generate(flow.url, body)

    kind, response = frames[-1]
    assert kind == "result"
    # One record for each stage. The other stage is not the one that the turn starts.
    assert sorted(stage_records(frames)) == sorted(
        (name, "not the stage of the turn" if name != stage else "ran" if on else "switched off")
        for name in STAGES)
    assert {r["stage"] for r in FakeEngine.requests} == ({stage} if on else set())
    # No repair passed its parse check.
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")


@pytest.mark.parametrize("stage", STAGES)
def test_each_model_call_carries_the_request_id_and_one_invocation_id(flow, stage):
    post_generate(flow.url, {**TASK, "turn": {"start_stage": stage, "failures": [FAILURE]}})

    assert len(FakeEngine.requests) > 1
    assert {r["request_id"] for r in FakeEngine.requests} == {REQUEST_ID}
    [invocation] = {r["invocation_id"] for r in FakeEngine.requests}
    assert invocation != ""


def test_a_caller_without_switches_gets_no_stage_records(flow, monkeypatch, tmp_path):
    monkeypatch.setattr(main.pipeline, "telemetry_dir", tmp_path)
    body = {**TASK, "turn": {"start_stage": "pr_cot", "failures": [FAILURE]}}

    frames = post_generate(flow.url, body)
    calls_without_switches = len(FakeEngine.requests)
    post_generate(flow.url, {**body, "stages": {}})

    assert stage_records(frames) == []
    assert len(FakeEngine.requests) == 2 * calls_without_switches > 0
    summaries = [json.loads(line) for line in
                 (tmp_path / "pipeline_summary.jsonl").read_text().splitlines()]
    assert sorted(summaries[0]["stages"]) == sorted(STAGES)


@pytest.mark.parametrize("stages", [{"no_such_stage": False}, {"probe": False}, {"pr_cot": "no"}, ["pr_cot"]],
                         ids=["unknown", "removed stage", "not a boolean", "a list"])
def test_bad_switches_are_refused(flow, stages):
    body = {**TASK, "turn": {"start_stage": "pr_cot", "failures": [FAILURE]}, "stages": stages}
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert "invalid stages" in json.loads(refused.value.read())["error"]
    assert FakeEngine.requests == []


def test_a_turn_with_the_refinement_loop_sends_only_chat_requests(flow):
    post_generate(flow.url, {**TASK, "turn": {"start_stage": "refinement", "failures": [FAILURE]}})

    assert FakeEngine.requests
    assert set(FakeEngine.paths) == {"/v1/chat/completions"}


def test_the_second_refinement_carries_the_check_error_of_the_first(flow):
    body = {**TASK, "turn": {"start_stage": "refinement", "failures": [{"code": "print(1)\n", "error": "wrong"}]}}

    post_generate(flow.url, body)

    errors = [text for r in FakeEngine.requests
              for text in re.findall(r"^Error(?: output)?: (.*)$", r["user"], re.MULTILINE)]
    assert "wrong" in errors
    assert PARSE_ERROR_LINE in errors
