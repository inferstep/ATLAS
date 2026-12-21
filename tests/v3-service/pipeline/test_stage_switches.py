"""Each V3 stage switch, in both positions, through POST /v3/generate.

The real V3 service runs on a local port. Its engine is a fake: an HTTP
server with fixed replies that keeps each request and the stage that sent
it. A test sends switches, reads the stage records from the stream and
compares each record with the work the stage did: engine requests, the
allocation event of the stream, or calls to the sandbox selection. A stage
that reports "ran" but did no work fails the test.

Each request has a first reply or a turn: V3 refuses a request with neither.
The first reply and the code of the engine do not parse, so each candidate
fails the parse check of V3 and the repair stages run.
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
import run_steps
import scoring
import symbols
from stage_telemetry import STAGES
from stages.budget_forcing import get_system_prompt

REQUEST_ID = "stage-switch-flow"
# Only the system prompt of Budget Forcing holds this sentence.
THINK = "Think step by step about the problem before writing code."
# Python that does not parse, and the first line of the error that the parse check gives for it.
NO_PARSE_PY = "total = = 1\n"
PARSE_ERROR_LINE = 'File "solution.py", line 1'
# The gates refused this reply, so the run does not leave early with it.
FIRST_REPLY = {"code": NO_PARSE_PY, "gates_passed": False}
# The first reply takes the place of the probe. V3 runs no code. It makes no
# self-tests, and a parse check does not close a run at the probe.
NO_WORK = {"probe": "the first reply was supplied", "self_tests": "V3 runs no code",
           "early_exit": "the probe did not pass and close"}
CONSTRAINTS = (
    "CONSTRAINT SET 1:\n- Constraint: read every line\n- Implies: scan\n"
    "CONSTRAINT SET 2:\n- Constraint: keep a running total\n- Implies: fold\n"
    "CONSTRAINT SET 3:\n- Constraint: print once at the end\n- Implies: sink\n"
)
PLAN = "Algorithm: linear scan\nData structures: list\n1. read\n2. total\n3. print\n"
HYPOTHESIS = ("HYPOTHESIS 1:\nAPPROACH: count again\nRATIONALE: the total is wrong\n"
              "CONSTRAINTS:\n- read every line\n- NEW: print the total\n")


def stage_of(user, temperature):
    """The pipeline stage that sent an engine request, read from its prompt."""
    if "test cases to verify" in user:
        return "self_tests"
    if any(m in user for m in ("distinct CONSTRAINTS", "Based on these constraints",
                               "Implement this plan")):
        return "plansearch"
    if any(m in user for m in ("Analyze these failures:", "REFINED constraint sets",
                               "Implement this solution as Python code:")):
        return "refinement"
    if any(m in user for m in ("Code that FAILED:", "Analysis of the failing code:")):
        return "pr_cot"
    if temperature == 0.8:
        return "divsampling"
    if temperature == 0.6:
        return "probe"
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
    a code request that holds none of its texts gets `code`.
    A request for self-tests gets no fixed reply: the test fails on it."""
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
        stage = stage_of(user, body["temperature"])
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
        if "distinct CONSTRAINTS" in user:
            reply = CONSTRAINTS
        elif "Based on these constraints" in user:
            reply = PLAN
        elif "REFINED constraint sets" in user:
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
    """The real V3 service and the fake engine, on local ports. The
    structural check gives a fixed answer. A spy counts
    the calls of the sandbox selection."""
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
    monkeypatch.setattr(symbols, "structural_score", lambda project_symbols, code: {"ok": False})

    spied = {"sandbox_selection": 0}
    test_pool = run_steps._test_pool

    def counted_test_pool(*args, **kwargs):
        spied["sandbox_selection"] += 1
        return test_pool(*args, **kwargs)

    monkeypatch.setattr(run_steps, "_test_pool", counted_test_pool)

    service = ThreadingHTTPServer(("127.0.0.1", 0), main.V3Handler)
    threading.Thread(target=service.serve_forever, daemon=True).start()
    try:
        yield SimpleNamespace(url=f"http://127.0.0.1:{service.server_address[1]}/v3/generate",
                              spied=spied)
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


def stage_work(flow, frames):
    """The work each stage did in one run, as the test can see it."""
    requests = FakeEngine.requests
    response = frames[-1][1]
    allocations = [event["data"]["reason"] for kind, event in frames
                   if kind == "progress" and event["stage"] == "phase2_allocated"]
    by_stage = {name: sum(r["stage"] == name for r in requests) for name in STAGES}
    return {
        "probe": by_stage["probe"],
        "budget_forcing": sum(THINK in r["system"] for r in requests),
        "self_tests": by_stage["self_tests"],
        "early_exit": int(response["phase_solved"] == "probe"),
        "allocation": sum(reason != "switched off" for reason in allocations),
        "plansearch": by_stage["plansearch"],
        "divsampling": by_stage["divsampling"],
        "sandbox_selection": flow.spied["sandbox_selection"],
        "pr_cot": by_stage["pr_cot"],
        "refinement": by_stage["refinement"],
    }


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("stage", STAGES)
def test_stage_switch(flow, stage, on):
    switches = {stage: on}
    if stage in ("divsampling", "budget_forcing"):
        switches["plansearch"] = False  # else PlanSearch fills every open slot
    if stage == "refinement":
        switches["pr_cot"] = False  # else PR-CoT uses each repair
    body = {"file_path": "solution.py",
            "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY, "stages": switches}

    frames = post_generate(flow.url, body)

    kind, response = frames[-1]
    assert kind == "result"
    records = [event for kind, event in frames
               if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]
    outcome = {event["data"]["name"]:
               "ran" if event["stage"] == "stage_ran" else event["data"]["reason"]
               for event in records}
    work = stage_work(flow, frames)
    print(f"{stage} {'on' if on else 'off'}: work={work} records={outcome}")

    if not on:
        assert outcome[stage] == "switched off"
        assert work[stage] == 0
    elif stage in NO_WORK:
        assert outcome[stage] == NO_WORK[stage]
        assert work[stage] == 0
    else:
        assert outcome[stage] == "ran"
        assert work[stage] > 0
    # One record for each stage, and "ran" exactly when the stage did work.
    assert sorted(event["data"]["name"] for event in records) == sorted(STAGES)
    for name in STAGES:
        assert (outcome[name] == "ran") == (work[name] > 0), (name, outcome, work)
    # Each engine request carries the caller's request id and one invocation id.
    assert FakeEngine.requests
    assert {r["stage"] for r in FakeEngine.requests} <= set(STAGES)
    assert {r["request_id"] for r in FakeEngine.requests} == {REQUEST_ID}
    invocations = {r["invocation_id"] for r in FakeEngine.requests}
    assert len(invocations) == 1
    assert "" not in invocations
    # No candidate passed its parse check.
    assert response["passed"] is False


def test_all_stages_on_give_one_record_each_and_six_are_skipped(flow):
    frames = post_generate(flow.url, {"file_path": "solution.py",
                                      "user_message": "Print the total of the numbers on stdin.",
                                      "first_reply": FIRST_REPLY, "stages": {}})

    records = [(event["data"]["name"], event["stage"]) for kind, event in frames
               if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]
    print(f"all on: work={stage_work(flow, frames)} records={records}")
    assert sorted(name for name, _ in records) == sorted(STAGES)
    assert [name for name, kind in records if kind == "stage_skipped"] == [
        "probe", "self_tests", "early_exit", "divsampling", "refinement", "budget_forcing"]
    assert frames[-1][0] == "result"


def test_caller_without_switches_gets_the_old_stream(flow, monkeypatch, tmp_path):
    monkeypatch.setattr(main.pipeline, "telemetry_dir", tmp_path)
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY}

    frames = post_generate(flow.url, body)
    work_without_switches = stage_work(flow, frames)
    FakeEngine.requests = []
    flow.spied["sandbox_selection"] = 0
    work_all_on = stage_work(flow, post_generate(flow.url, {**body, "stages": {}}))

    assert not [event for kind, event in frames
                if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]
    assert work_without_switches == work_all_on
    summaries = [json.loads(line) for line in
                 (tmp_path / "pipeline_summary.jsonl").read_text().splitlines()]
    assert sorted(summaries[0]["stages"]) == sorted(STAGES)


@pytest.mark.parametrize("stages", [{"no_such_stage": False}, {"probe": "no"}, ["probe"]])
def test_bad_switches_are_refused(flow, stages):
    body = {"file_path": "solution.py", "user_message": "Print one.",
            "first_reply": FIRST_REPLY, "stages": stages}
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert "invalid stages" in json.loads(refused.value.read())["error"]
    assert FakeEngine.requests == []


def test_a_turn_with_the_refinement_loop_sends_only_chat_requests(flow):
    # PR-CoT is off, so the Refinement Loop gets the repairs.
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY, "stages": {"pr_cot": False}}

    post_generate(flow.url, body)

    assert "refinement" in [r["stage"] for r in FakeEngine.requests]
    assert set(FakeEngine.paths) == {"/v1/chat/completions"}


@pytest.mark.parametrize("stages", [{}, {"sandbox_selection": False},
                                    {"sandbox_selection": False, "probe": False}],
                         ids=["all-on", "sandbox-off", "sandbox-and-probe-off"])
def test_repair_prompts_carry_the_check_error(flow, stages):
    # Every failing candidate that repair sees has the error its check gave.
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY, "stages": stages}

    post_generate(flow.url, body)

    repair_prompts = [r["user"] for r in FakeEngine.requests if r["stage"] in ("pr_cot", "refinement")]
    errors = [text for prompt in repair_prompts
              for text in re.findall(r"^Error(?: output)?: (.*)$", prompt, re.MULTILINE)]
    assert errors
    assert all(text == PARSE_ERROR_LINE for text in errors)


def test_budget_forcing_on_limits_the_thinking_of_a_divsampling_call(flow):
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY, "stages": {"plansearch": False}, "limits": {"model_calls": 1}}

    post_generate(flow.url, body)

    [request] = FakeEngine.requests
    assert request["stage"] == "divsampling"
    assert request["body"]["chat_template_kwargs"] == {"enable_thinking": True}
    assert request["body"]["reasoning_budget_tokens"] == 2048  # the limit of the tier "standard"
    assert "continue_final_message" not in request["body"]


def test_budget_forcing_off_sends_a_divsampling_call_with_no_thinking_field(flow, monkeypatch):
    monkeypatch.setenv("ATLAS_MODEL_NAME", "test-model")
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY, "stages": {"plansearch": False, "budget_forcing": False},
            "limits": {"model_calls": 1}}

    post_generate(flow.url, body)

    [request] = FakeEngine.requests
    assert request["body"] == {
        "model": "test-model",
        "messages": [
            {"role": "system", "content": get_system_prompt("nothink")},
            {"role": "user", "content": "You are a systems engineer who prioritizes clean, readable, and maintainable "
                                        "code with clear variable names.\n\n## The request\n\n"
                                        "Print the total of the numbers on stdin.\n\nCreate the file `solution.py`."},
        ],
        "max_tokens": 4096,
        "temperature": 0.8,
        "stream": True,
        "chat_template_kwargs": {"enable_thinking": False},
        "stream_options": {"include_usage": True},
        "seed": 43,
    }


@pytest.mark.parametrize("stages", [{}, {"pr_cot": False}], ids=["plansearch and pr_cot", "plansearch and refinement"])
def test_budget_forcing_does_not_change_the_calls_of_the_other_stages(flow, stages):
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "first_reply": FIRST_REPLY}

    post_generate(flow.url, {**body, "stages": {**stages, "budget_forcing": True}})
    calls_on = sorted(json.dumps(r["body"]) for r in FakeEngine.requests)
    FakeEngine.requests = []
    post_generate(flow.url, {**body, "stages": {**stages, "budget_forcing": False}})
    calls_off = sorted(json.dumps(r["body"]) for r in FakeEngine.requests)

    assert calls_on == calls_off
    assert all("reasoning_budget_tokens" not in call for call in calls_on)


def test_sandbox_selection_on_does_not_deliver_a_candidate_that_does_not_parse(flow):
    # A request with a turn: the check of the stage is the parse check of V3.
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "turn": {"start_stage": "candidates", "failures": [{"code": "print(totl)\n", "error": "NameError"}]},
            "stages": {"sandbox_selection": True, "pr_cot": False, "refinement": False}}

    frames = post_generate(flow.url, body)

    kind, response = frames[-1]
    assert kind == "result"
    parse_checks = [event["detail"] for kind, event in frames
                    if kind == "progress" and event["stage"] == "smoke_check"]
    assert parse_checks
    assert set(parse_checks) == {"parse check: failed"}
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")


def test_sandbox_selection_off_makes_no_parse_check(flow):
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "turn": {"start_stage": "candidates", "failures": [{"code": "print(totl)\n", "error": "NameError"}]},
            "stages": {"sandbox_selection": False, "pr_cot": False, "refinement": False}}

    frames = post_generate(flow.url, body)

    kind, response = frames[-1]
    assert kind == "result"
    assert [event for kind, event in frames
            if kind == "progress" and event["stage"] == "smoke_check"] == []
    # No candidate was checked, so no candidate failed a check. V3 delivers no candidate without a check.
    phase3 = [event["data"] for kind, event in frames if kind == "progress" and event["stage"] == "phase3"]
    assert phase3 == [{"failing": 0}]
    assert response["phase_solved"] == "no_replacement"
