"""Each V3 stage switch, in both positions, through POST /v3/generate.

The real V3 service runs on a local port. Its engine is a fake: an HTTP
server with fixed replies that keeps each request and the stage that sent
it. A test sends switches, reads the stage records from the stream and
compares each record with the work the stage did: engine requests, or
calls to the allocation gate and to the sandbox selection. A stage that
reports "ran" but did no work fails the test.

The sandbox always fails, so no candidate can pass in a Python task and
the delivery checks decide each result. The stylesheet task is the one
task whose probe passes and closes, so it is the early-exit case.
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
from stages import cxgx_gate

REQUEST_ID = "stage-switch-flow"
# Only the system prompt of Budget Forcing holds this sentence.
THINK = "Think step by step about the problem before writing code."
PLAIN_CSS = "body { color: red; }\n"
CONSTRAINTS = (
    "CONSTRAINT SET 1:\n- Constraint: read every line\n- Implies: scan\n"
    "CONSTRAINT SET 2:\n- Constraint: keep a running total\n- Implies: fold\n"
    "CONSTRAINT SET 3:\n- Constraint: print once at the end\n- Implies: sink\n"
)
PLAN = "Algorithm: linear scan\nData structures: list\n1. read\n2. total\n3. print\n"
HYPOTHESIS = ("HYPOTHESIS 1:\nAPPROACH: count again\nRATIONALE: the total is wrong\n"
              "CONSTRAINTS:\n- read every line\n- NEW: print the total\n")
TEST_CASES = "TEST CASE 1:\nDESCRIPTION: one line\nINPUT: 1\nOUTPUT: 1\n"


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
    """The engine's chat route with fixed replies. It keeps each request.
    `delay` is the seconds before each reply. With `refuse_first`, the first
    request gets HTTP 503. A `reasoning` text goes out as one reasoning delta
    before each reply. With a threading.Event in `hold`, the engine waits for
    it after the reasoning delta. `code_for` maps a text of the request to the
    code of the reply; a code request that holds none of its texts gets `code`."""
    protocol_version = "HTTP/1.1"
    requests = []
    code = ""
    code_for = {}
    test_cases = ""
    delay = 0.0
    refuse_first = False
    reasoning = ""
    hold = None

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if self.path != "/v1/chat/completions":
            # The embeddings route: the service works on without vectors.
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        system = "".join(m["content"] for m in body["messages"] if m["role"] == "system")
        user = "".join(m["content"] for m in body["messages"] if m["role"] == "user")
        stage = stage_of(user, body["temperature"])
        FakeEngine.requests.append({
            "stage": stage, "system": system, "user": user,
            "request_id": self.headers.get(adapters.REQUEST_ID_HEADER, ""),
            "invocation_id": self.headers.get(adapters.INVOCATION_ID_HEADER, ""),
        })
        time.sleep(FakeEngine.delay)
        if FakeEngine.refuse_first and len(FakeEngine.requests) == 1:
            self.send_response(503)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if stage == "self_tests":
            reply = FakeEngine.test_cases
        elif "distinct CONSTRAINTS" in user:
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
        stream = (frame + "data: [DONE]\n\n").encode()
        thinking = b""
        if FakeEngine.reasoning:
            delta = {"reasoning_content": FakeEngine.reasoning}
            thinking = ("data: " + json.dumps({"choices": [{"delta": delta}]}) + "\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(thinking) + len(stream)))
        self.end_headers()
        self.wfile.write(thinking)
        self.wfile.flush()
        if FakeEngine.hold is not None:
            FakeEngine.hold.wait()
        self.wfile.write(stream)


class FailingSandbox:
    """Every run fails, so only a delivery check can pass a Python candidate."""

    def __init__(self, project_files=None):
        pass

    def __call__(self, code, test_input="", **_):
        return False, "", "boom"


@pytest.fixture
def flow(monkeypatch):
    """The real V3 service and the fake engine, on local ports. The
    lens, structural and smoke checks give fixed answers. Spies count
    the calls of the allocation gate and of the sandbox selection."""
    FakeEngine.requests = []
    FakeEngine.code = 'print("total")\n'
    FakeEngine.code_for = {}
    FakeEngine.test_cases = TEST_CASES
    FakeEngine.delay = 0.0
    FakeEngine.refuse_first = False
    FakeEngine.reasoning = ""
    FakeEngine.hold = None
    engine = ThreadingHTTPServer(("127.0.0.1", 0), FakeEngine)
    threading.Thread(target=engine.serve_forever, daemon=True).start()
    monkeypatch.setattr(adapters, "INFERENCE_URL", f"http://127.0.0.1:{engine.server_address[1]}")
    monkeypatch.setattr(adapters, "SERVICE_TOKEN", "")
    monkeypatch.setattr(adapters, "SandboxAdapter", FailingSandbox)
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")
    monkeypatch.setattr(scoring, "score_candidate", lambda code: (1.0, 0.1, False))
    monkeypatch.setattr(scoring, "score_candidate_combined",
                        lambda code: dict(scoring.NEUTRAL_COMBINED))
    monkeypatch.setattr(scoring, "score_candidate_per_step",
                        lambda code: {"gx_score_min": 0.9, "gx_score_mean": 0.9,
                                      "cx_norm_max": 0.1, "first_off_rails_idx": -1,
                                      "n_tokens": 10, "thresholds": {"severe": 0.30}})
    monkeypatch.setattr(scoring, "smoke_compile_check",
                        lambda code, sandbox, language=None, filename="": (True, "ok", ""))
    monkeypatch.setattr(symbols, "structural_score", lambda project_symbols, code: {"ok": False})

    spied = {"allocation": 0, "sandbox_selection": 0}
    allocate, test_pool = cxgx_gate.allocate, run_steps._test_pool

    def counted_allocate(**kwargs):
        spied["allocation"] += 1
        return allocate(**kwargs)

    def counted_test_pool(*args, **kwargs):
        spied["sandbox_selection"] += 1
        return test_pool(*args, **kwargs)

    monkeypatch.setattr(cxgx_gate, "allocate", counted_allocate)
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


def stage_work(flow, response):
    """The work each stage did in one run, as the test can see it."""
    requests = FakeEngine.requests
    by_stage = {name: sum(r["stage"] == name for r in requests) for name in STAGES}
    return {
        "probe": by_stage["probe"],
        "budget_forcing": sum(THINK in r["system"] for r in requests),
        "self_tests": by_stage["self_tests"],
        "early_exit": int(response["phase_solved"] == "probe"),
        "allocation": flow.spied["allocation"],
        "plansearch": by_stage["plansearch"],
        "divsampling": by_stage["divsampling"],
        "sandbox_selection": flow.spied["sandbox_selection"],
        "pr_cot": by_stage["pr_cot"],
        "refinement": by_stage["refinement"],
    }


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("stage", STAGES)
def test_stage_switch(flow, monkeypatch, stage, on):
    # The early exit needs a probe that passes and closes: a stylesheet.
    stylesheet = stage == "early_exit"
    if stylesheet:
        monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "interactive")
        FakeEngine.code = PLAIN_CSS
    switches = {stage: on}
    if stage == "divsampling":
        switches["plansearch"] = False  # else PlanSearch fills every open slot
    body = {"file_path": "theme.css" if stylesheet else "solution.py",
            "user_message": "Print the total of the numbers on stdin.",
            "stages": switches}

    frames = post_generate(flow.url, body)

    kind, response = frames[-1]
    assert kind == "result"
    records = [event for kind, event in frames
               if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]
    outcome = {event["data"]["name"]:
               "ran" if event["stage"] == "stage_ran" else event["data"]["reason"]
               for event in records}
    work = stage_work(flow, response)
    print(f"{stage} {'on' if on else 'off'}: work={work} records={outcome}")

    if on:
        assert outcome[stage] == "ran"
        assert work[stage] > 0
    else:
        assert outcome[stage] == "switched off"
        assert work[stage] == 0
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
    # The delivery checks stay in force: no Python candidate passed its check.
    if not stylesheet:
        assert response["passed"] is False


def test_all_stages_on_run_in_order(flow):
    frames = post_generate(flow.url, {"file_path": "solution.py",
                                      "user_message": "Print the total of the numbers on stdin.",
                                      "stages": {}})

    records = [(event["data"]["name"], event["stage"]) for kind, event in frames
               if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]
    print(f"all on: work={stage_work(flow, frames[-1][1])} records={records}")
    assert [name for name, _ in records] == list(STAGES)
    assert [name for name, kind in records if kind == "stage_skipped"] == ["early_exit", "divsampling"]
    assert frames[-1][0] == "result"
    # The repair makes self-tests too, so only the order shows the first call.
    engine_stages = [r["stage"] for r in FakeEngine.requests]
    assert engine_stages.index("self_tests") < engine_stages.index("plansearch")


def test_caller_without_switches_gets_the_old_stream(flow, monkeypatch, tmp_path):
    monkeypatch.setattr(main.pipeline, "telemetry_dir", tmp_path)
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin."}

    frames = post_generate(flow.url, body)
    work_without_switches = stage_work(flow, frames[-1][1])
    FakeEngine.requests = []
    flow.spied.update(allocation=0, sandbox_selection=0)
    work_all_on = stage_work(flow, post_generate(flow.url, {**body, "stages": {}})[-1][1])

    assert not [event for kind, event in frames
                if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")]
    assert work_without_switches == work_all_on
    summaries = [json.loads(line) for line in
                 (tmp_path / "pipeline_summary.jsonl").read_text().splitlines()]
    assert sorted(summaries[0]["stages"]) == sorted(STAGES)


@pytest.mark.parametrize("stages", [{"lens": False}, {"probe": "no"}, ["probe"]])
def test_bad_switches_are_refused(flow, stages):
    body = {"file_path": "solution.py", "user_message": "Print one.", "stages": stages}
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert "invalid stages" in json.loads(refused.value.read())["error"]
    assert FakeEngine.requests == []


@pytest.mark.parametrize("stages", [{}, {"sandbox_selection": False},
                                    {"sandbox_selection": False, "probe": False}],
                         ids=["all-on", "sandbox-off", "sandbox-and-probe-off"])
def test_repair_prompts_carry_the_check_error(flow, stages):
    # Every failing candidate that repair sees has the error its check gave.
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "stages": stages}

    post_generate(flow.url, body)

    repair_prompts = [r["user"] for r in FakeEngine.requests if r["stage"] in ("pr_cot", "refinement")]
    errors = [text for prompt in repair_prompts
              for text in re.findall(r"^Error(?: output)?: (.*)$", prompt, re.MULTILINE)]
    assert all(text == "boom" for text in errors)


def test_sandbox_selection_off_without_probe_repairs_nothing(flow):
    # No candidate was checked and the probe is off, so repair has nothing to fix.
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "stages": {"sandbox_selection": False, "probe": False}}

    frames = post_generate(flow.url, body)

    skipped = {event["data"]["name"]: event["data"]["reason"] for kind, event in frames
               if kind == "progress" and event["stage"] == "stage_skipped"}
    phase3 = [event["data"] for kind, event in frames if kind == "progress" and event["stage"] == "phase3"]
    assert skipped["pr_cot"] == "no failing candidate"
    assert skipped["refinement"] == "no failing candidate"
    assert [r for r in FakeEngine.requests if r["stage"] in ("pr_cot", "refinement")] == []
    assert phase3 == [{"failing": 0}]


@pytest.mark.parametrize("stages, self_test_requests", [
    ({}, 2),
    ({"sandbox_selection": False, "probe": False}, 1),
], ids=["a-candidate-failed", "no-failing-candidate"])
def test_repair_makes_new_self_tests_only_for_a_failing_candidate(flow, stages, self_test_requests):
    # Phase 0 gets no test cases, so repair may ask again,
    # but only when it has a failing candidate to repair.
    FakeEngine.test_cases = "No test cases."
    body = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin.",
            "stages": stages}

    post_generate(flow.url, body)

    assert [r["stage"] for r in FakeEngine.requests].count("self_tests") == self_test_requests


def test_sandbox_selection_on_does_not_deliver_a_candidate_that_does_not_parse(flow):
    # A request with a turn: the check of the stage is the parse check of V3.
    FakeEngine.code = "total = = 1\n"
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
    FakeEngine.code = "total = = 1\n"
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
