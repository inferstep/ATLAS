"""The counts that bound a request, through POST /v3/generate: model calls
and repairs, in place of a clock.

The real V3 service and the fake engine of test_stage_switches.py. A model
call is one request that the fake engine receives on its chat route. The
same request must send the same model calls to a fast and to a slow engine.

V3 runs no code of these requests: its check is the parse check. In the
`no_parse` flow the engine writes Python that does not parse, so no
repair passes.
"""
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import pytest

import adapters
import main
import test_stage_switches
from test_turn_stage import FIXED_PY, NO_PARSE_PY

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

FIXTURE = Path(__file__).resolve().parents[3] / "services" / "v3-service" / "testdata" / "turn_request.json"
TURN = json.loads(FIXTURE.read_text())
PR_COT = {**TURN, "turn": {**TURN["turn"], "start_stage": "pr_cot"}}
REFINEMENT = {**TURN, "turn": {**TURN["turn"], "start_stage": "refinement"}}


@pytest.fixture
def no_parse(flow):
    """The flow fixture, with an engine whose code does not parse."""
    FakeEngine.code = NO_PARSE_PY
    return flow


def calls_by_stage():
    return Counter(r["stage"] for r in FakeEngine.requests)


def events_named(frames, stage):
    """The data of each progress event of one stage, in stream order."""
    return [event.get("data") for kind, event in frames if kind == "progress" and event["stage"] == stage]


def skip_reasons(frames):
    return {data["name"]: data["reason"] for data in events_named(frames, "stage_skipped")}


def outcome(frames):
    kind, response = frames[-1]
    assert kind == "result"
    return {name: response[name] for name in ("phase_solved", "passed", "code", "candidates_tested")}


# --- the request field --------------------------------------------------------


@pytest.mark.parametrize("limits", [
    40, None, {"tokens": 5}, {"candidates": 3}, {"model_calls": 2.0}, {"repairs": "2"}, {"repairs": True},
    {"model_calls": -1}, {"repairs": -1},
], ids=["number", "null", "unknown key", "candidates", "float", "string", "boolean", "model_calls below 0",
        "repairs below 0"])
def test_bad_limits_are_refused(flow, limits):
    body = {**PR_COT, "limits": limits}
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert json.loads(refused.value.read())["error"].startswith("invalid limits: ")
    assert FakeEngine.requests == []


# --- the same counts at two engine speeds -------------------------------------


@pytest.mark.parametrize("body, expected", [
    (PR_COT, {"pr_cot": 4}),
    (REFINEMENT, {"refinement": 6}),
], ids=["pr_cot", "refinement"])
def test_engine_speed_does_not_change_the_calls(no_parse, body, expected):
    flow = no_parse
    # This budget_ms is short enough to stop a run that obeys it.
    body = {**body, "budget_ms": 21000}

    fast = outcome(post_generate(flow.url, body))
    fast_calls = calls_by_stage()
    FakeEngine.requests = []
    FakeEngine.delay = 0.25
    slow = outcome(post_generate(flow.url, body))
    slow_calls = calls_by_stage()

    print(f"fast={dict(fast_calls)} slow={dict(slow_calls)}")
    assert fast_calls == expected
    assert slow_calls == expected
    assert fast == slow
    assert fast["phase_solved"] == "no_replacement"


def test_engine_speed_does_not_change_a_passing_result(flow, monkeypatch):
    chat = FakeEngine.do_POST

    def write_code_that_parses_in_the_second_repair(handler):
        # One repair of the Refinement Loop is 3 calls.
        FakeEngine.code = FIXED_PY if len(FakeEngine.requests) >= 3 else NO_PARSE_PY
        chat(handler)

    monkeypatch.setattr(FakeEngine, "do_POST", write_code_that_parses_in_the_second_repair)

    fast = outcome(post_generate(flow.url, REFINEMENT))
    fast_calls = calls_by_stage()
    FakeEngine.requests = []
    FakeEngine.delay = 0.25
    slow = outcome(post_generate(flow.url, REFINEMENT))
    slow_calls = calls_by_stage()

    print(f"fast={dict(fast_calls)} slow={dict(slow_calls)} result={fast}")
    assert fast_calls == slow_calls == {"refinement": 6}
    assert fast == slow
    assert (fast["phase_solved"], fast["passed"], fast["code"]) == ("refinement", True, FIXED_PY)


# --- no clock -----------------------------------------------------------------


@pytest.mark.parametrize("body", [PR_COT, REFINEMENT], ids=["pr_cot", "refinement"])
def test_a_counted_request_has_no_clock(no_parse, monkeypatch, body):
    flow = no_parse
    post_generate(flow.url, body)
    calls_without_a_clock = calls_by_stage()
    FakeEngine.requests = []

    # Each clock of V3 is now too short for one more model call.
    monkeypatch.setenv("ATLAS_V3_TIMEOUT", "1")
    post_generate(flow.url, {**body, "budget_ms": 10000})

    assert calls_by_stage() == calls_without_a_clock


@pytest.mark.parametrize("calls_left, read_timeout", [(1, None), (None, 600)], ids=["counted", "not counted"])
def test_only_a_counted_call_has_no_read_timeout(calls_left, read_timeout):
    timeouts = []

    class ClosedScope:
        """Keeps the timeout of the connection and refuses to open it."""

        def register(self, conn):
            timeouts.append(conn.timeout)
            return False

    llm = adapters.LLMAdapter()
    llm.calls_left = calls_left
    llm.cancel_scope = ClosedScope()

    with pytest.raises(adapters.Cancelled), llm._open_inference(b"{}"):
        pass

    assert timeouts == [read_timeout]


# --- the count of model calls -------------------------------------------------


@pytest.mark.parametrize("body", [PR_COT, REFINEMENT], ids=["pr_cot", "refinement"])
@pytest.mark.parametrize("model_calls", [0, 1, 2, 4, 40])
def test_a_run_makes_no_more_calls_than_its_count(no_parse, body, model_calls):
    flow = no_parse
    frames = post_generate(flow.url, {**body, "limits": {"model_calls": model_calls}})

    print(f"model_calls={model_calls} received={dict(calls_by_stage())}")
    assert len(FakeEngine.requests) <= model_calls
    assert outcome(frames)["phase_solved"] == "no_replacement"


def test_a_retry_counts(flow):
    FakeEngine.refuse_number = 1

    post_generate(flow.url, {**REFINEMENT, "limits": {"model_calls": 2}})

    # The refused attempt of the first call and its retry use the count.
    first, retry = FakeEngine.requests
    assert first["body"] == retry["body"]


@pytest.mark.parametrize("body, stage", [(PR_COT, "pr_cot"), (REFINEMENT, "refinement")],
                         ids=["pr_cot", "refinement"])
def test_no_model_call_ends_with_no_replacement(flow, body, stage):
    frames = post_generate(flow.url, {**body, "stages": {}, "limits": {"model_calls": 0}})

    assert FakeEngine.requests == []
    assert outcome(frames) == {"phase_solved": "no_replacement", "passed": False, "code": "",
                               "candidates_tested": 0}
    assert skip_reasons(frames)[stage] == "no model call left"


# --- repairs ------------------------------------------------------------------


@pytest.mark.parametrize("body, repairs, calls", [
    (PR_COT, 0, 0), (PR_COT, 1, 2), (PR_COT, 2, 4),
    # PR-CoT has 4 perspectives of 2 calls.
    (PR_COT, 5, 8),
    (REFINEMENT, 0, 0), (REFINEMENT, 1, 3), (REFINEMENT, 2, 6),
], ids=["pr_cot, 0", "pr_cot, 1", "pr_cot, 2", "pr_cot, 5", "refinement, 0", "refinement, 1", "refinement, 2"])
def test_the_limit_bounds_the_repairs(no_parse, body, repairs, calls):
    frames = post_generate(no_parse.url, {**body, "stages": {}, "limits": {"repairs": repairs}})

    assert len(FakeEngine.requests) == calls
    if repairs == 0:
        assert skip_reasons(frames)[body["turn"]["start_stage"]] == "no repair left"


# --- one count for each request -----------------------------------------------


def test_a_closed_connection_stops_the_calls_of_its_run_only(no_parse):
    flow = no_parse
    FakeEngine.delay = 1.0
    host, port = flow.url.removeprefix("http://").removesuffix("/v3/generate").split(":")
    body = json.dumps(REFINEMENT).encode()
    client = socket.create_connection((host, int(port)))
    client.sendall(b"POST /v3/generate HTTP/1.1\r\nHost: v3\r\nContent-Type: application/json\r\n"
                   + f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    for _ in range(1000):
        if FakeEngine.requests:
            break
        time.sleep(0.01)

    client.close()
    # Long enough for two more requests of this run.
    time.sleep(2.5)

    assert len(FakeEngine.requests) == 1
    FakeEngine.requests = []
    FakeEngine.delay = 0.0
    post_generate(flow.url, REFINEMENT)
    assert len(FakeEngine.requests) == 6


def test_two_requests_at_the_same_time_do_not_share_a_count(no_parse):
    flow = no_parse
    FakeEngine.delay = 0.05
    # Just enough calls for one run.
    body = {**REFINEMENT, "limits": {"model_calls": 6}}
    clients = [threading.Thread(target=post_generate, args=(flow.url, body)) for _ in range(2)]

    for client in clients:
        client.start()
    for client in clients:
        client.join()

    calls_of_each_run = Counter(r["invocation_id"] for r in FakeEngine.requests)
    assert sorted(calls_of_each_run.values()) == [6, 6]
