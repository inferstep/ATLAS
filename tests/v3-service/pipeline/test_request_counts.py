"""The counts that bound a request with first_reply or turn, through POST
/v3/generate: model calls, candidates and repairs, in place of a clock.

The real V3 service and the fake engine of test_stage_switches.py. A model
call is one request that the fake engine receives on its chat route. The
same request must send the same model calls to a fast and to a slow engine.

V3 runs no code of these requests: its check is the parse check. In the
`no_parse` flow the engine writes Python that does not parse, so no
generated candidate passes.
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
import pipeline
import test_stage_switches
from test_turn_stage import FIXED_PY, NO_PARSE_PY

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

FIXTURE = Path(__file__).resolve().parents[3] / "services" / "v3-service" / "testdata" / "turn_request.json"
TURN = json.loads(FIXTURE.read_text())
TASK = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin."}
# The first reply does not parse, so the parse check fails it.
FIRST_CODE = "first = = 1\n"
PARSE_ERROR = 'File "solution.py", line 1\nSyntaxError: invalid syntax'
# The gates refused this reply, so the run does not leave early with it.
FIRST_REPLY = {**TASK, "first_reply": {"code": FIRST_CODE, "gates_passed": False}}
PR_COT = {**TURN, "turn": {**TURN["turn"], "start_stage": "pr_cot"}}
REFINEMENT = {**TURN, "turn": {**TURN["turn"], "start_stage": "refinement"}}
CANDIDATES = {**TURN, "turn": {**TURN["turn"], "start_stage": "candidates"}}
DIFFERENT_APPROACH = "Use a different approach than the failed attempts"
MODEL_STAGES = ("plansearch", "divsampling", "pr_cot", "refinement")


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


@pytest.mark.parametrize("body", [
    {**FIRST_REPLY, "limits": 40},
    {**FIRST_REPLY, "limits": None},
    {**FIRST_REPLY, "limits": {"tokens": 5}},
    {**FIRST_REPLY, "limits": {"model_calls": 2.0}},
    {**FIRST_REPLY, "limits": {"repairs": "2"}},
    {**FIRST_REPLY, "limits": {"repairs": True}},
    {**FIRST_REPLY, "limits": {"model_calls": -1}},
    {**FIRST_REPLY, "limits": {"candidates": 0}},
    {**FIRST_REPLY, "limits": {"repairs": -1}},
    {**TASK, "limits": {"model_calls": 5}},
], ids=["number", "null", "unknown key", "float", "string", "boolean", "model_calls below 0",
        "candidates below 1", "repairs below 0", "no first_reply and no turn"])
def test_bad_limits_are_refused(flow, body):
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert json.loads(refused.value.read())["error"].startswith("invalid limits: ")
    assert FakeEngine.requests == []


# --- the same counts at two engine speeds -------------------------------------


@pytest.mark.parametrize("body, expected", [
    (FIRST_REPLY, {"plansearch": 12, "pr_cot": 4}),
    ({**FIRST_REPLY, "limits": {"candidates": 3}}, {"plansearch": 5, "pr_cot": 4}),
    (PR_COT, {"pr_cot": 4}),
    (REFINEMENT, {"refinement": 6}),
    (CANDIDATES, {"plansearch": 7, "pr_cot": 4}),
], ids=["first_reply", "first_reply, 3 candidates", "pr_cot", "refinement", "candidates"])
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


@pytest.mark.parametrize("marker, phase_solved", [
    (DIFFERENT_APPROACH, "phase1"),
    ("Code that FAILED:", "pr_cot"),
], ids=["a round 2 candidate passes", "a PR-CoT repair passes"])
def test_engine_speed_does_not_change_a_passing_result(flow, monkeypatch, marker, phase_solved):
    chat = FakeEngine.do_POST

    def write_code_that_parses_after_the_marker(handler):
        seen = any(marker in r["user"] for r in FakeEngine.requests)
        FakeEngine.code = FIXED_PY if seen else NO_PARSE_PY
        chat(handler)

    monkeypatch.setattr(FakeEngine, "do_POST", write_code_that_parses_after_the_marker)

    fast = outcome(post_generate(flow.url, FIRST_REPLY))
    fast_calls = calls_by_stage()
    FakeEngine.requests = []
    FakeEngine.delay = 0.25
    slow = outcome(post_generate(flow.url, FIRST_REPLY))
    slow_calls = calls_by_stage()

    print(f"fast={dict(fast_calls)} slow={dict(slow_calls)} result={fast}")
    assert fast_calls == slow_calls
    assert fast == slow
    assert (fast["phase_solved"], fast["passed"], fast["code"]) == (phase_solved, True, FIXED_PY)


# --- no clock -----------------------------------------------------------------


@pytest.mark.parametrize("body", [FIRST_REPLY, CANDIDATES, REFINEMENT],
                         ids=["first_reply", "candidates", "refinement"])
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


@pytest.mark.parametrize("body", [FIRST_REPLY, REFINEMENT], ids=["first_reply", "refinement"])
@pytest.mark.parametrize("model_calls", [0, 1, 2, 4, 7, 11, 16, 40])
def test_all_stages_share_one_count(no_parse, body, model_calls):
    flow = no_parse
    frames = post_generate(flow.url, {**body, "limits": {"model_calls": model_calls}})

    print(f"model_calls={model_calls} received={dict(calls_by_stage())}")
    assert len(FakeEngine.requests) <= model_calls
    assert outcome(frames)["phase_solved"] == "no_replacement"


def test_a_retry_counts(flow):
    FakeEngine.refuse_number = 1

    post_generate(flow.url, {**FIRST_REPLY, "limits": {"model_calls": 2}})

    # The refused attempt of the first PlanSearch call and its retry.
    assert [r["stage"] for r in FakeEngine.requests] == ["plansearch", "plansearch"]


def test_no_model_call_ends_with_no_replacement(flow):
    frames = post_generate(flow.url, {**FIRST_REPLY, "stages": {}, "limits": {"model_calls": 0}})

    assert FakeEngine.requests == []
    assert outcome(frames) == {"phase_solved": "no_replacement", "passed": False, "code": "",
                               "candidates_tested": 1}
    reasons = skip_reasons(frames)
    assert [reasons[name] for name in MODEL_STAGES] == ["no model call left"] * 4


def test_no_model_call_still_delivers_a_first_reply_that_passes(flow):
    first_reply = {"code": FIXED_PY, "gates_passed": False}

    frames = post_generate(flow.url, {**TASK, "first_reply": first_reply, "limits": {"model_calls": 0}})

    assert FakeEngine.requests == []
    result = outcome(frames)
    assert (result["passed"], result["code"]) == (True, FIXED_PY)


@pytest.mark.parametrize("delay", [0.0, 0.25])
def test_the_last_call_goes_to_the_first_plan(flow, delay):
    FakeEngine.delay = delay

    # One call for the constraints. Then 3 plans need a call each.
    post_generate(flow.url, {**CANDIDATES, "limits": {"model_calls": 2}})

    plan_prompts = [r["user"] for r in FakeEngine.requests if "Based on these constraints" in r["user"]]
    assert len(FakeEngine.requests) == 2
    assert len(plan_prompts) == 1
    # The first constraint set of the fake engine.
    assert "read every line" in plan_prompts[0]


# --- the second call of Budget Forcing ----------------------------------------

# One generated candidate, from DivSampling, and no repair. The fake engine sends one thinking token for each line.
ONE_CANDIDATE = {**FIRST_REPLY, "stages": {"plansearch": False, "pr_cot": False, "refinement": False},
                 "limits": {"candidates": 2}}
SECOND_PY = "print('second reply')\n"


def test_a_short_thinking_text_gets_one_more_call(flow, monkeypatch):
    FakeEngine.reasoning = "read\nadd\n"
    chat = FakeEngine.do_POST

    def write_other_code_in_the_second_reply(handler):
        FakeEngine.code = SECOND_PY if FakeEngine.requests else FIXED_PY
        chat(handler)

    monkeypatch.setattr(FakeEngine, "do_POST", write_other_code_in_the_second_reply)

    frames = post_generate(flow.url, ONE_CANDIDATE)

    first, second = [r["body"] for r in FakeEngine.requests]
    # The limit stays the same: the engine counts the given thinking text against it.
    assert second == {
        **first,
        "messages": [*first["messages"],
                     {"role": "assistant", "content": "", "reasoning_content": "read\nadd\n\n\nWait,"}],
        "continue_final_message": "reasoning_content",
        "add_generation_prompt": False,
    }
    assert outcome(frames)["code"] == SECOND_PY
    assert frames[-1][1]["total_tokens"] == 20  # 10 for each reply


@pytest.mark.parametrize("thinking_tokens, calls", [(511, 2), (512, 1)], ids=["below", "at the threshold"])
def test_the_threshold_decides_on_the_second_call(no_parse, thinking_tokens, calls):
    FakeEngine.reasoning = "think\n" * thinking_tokens

    post_generate(no_parse.url, ONE_CANDIDATE)

    assert calls_by_stage() == {"divsampling": calls}


def test_a_tier_with_no_threshold_gets_no_second_call(no_parse, monkeypatch):
    FakeEngine.reasoning = "think\n"
    allocate = pipeline._allocate

    def allocate_light(ctx, probe, diagnostic_total_candidates):
        k, budget_tier, _ = allocate(ctx, probe, diagnostic_total_candidates)
        return k, budget_tier, "light"

    monkeypatch.setattr(pipeline, "_allocate", allocate_light)

    post_generate(no_parse.url, ONE_CANDIDATE)

    [request] = FakeEngine.requests
    assert request["body"]["reasoning_budget_tokens"] == 1024


def test_no_model_call_left_keeps_the_first_reply(flow):
    FakeEngine.reasoning = "think\n"
    FakeEngine.code = FIXED_PY

    frames = post_generate(flow.url, {**ONE_CANDIDATE, "limits": {"candidates": 2, "model_calls": 1}})

    assert calls_by_stage() == {"divsampling": 1}
    assert outcome(frames)["code"] == FIXED_PY
    assert events_named(frames, "divsampling_error") == []


def test_a_second_call_that_fails_keeps_the_first_reply(flow):
    FakeEngine.reasoning = "think\n"
    FakeEngine.code = FIXED_PY
    FakeEngine.refuse_number = 2

    # The refused call is the last one of the run, so there is no retry.
    frames = post_generate(flow.url, {**ONE_CANDIDATE, "limits": {"candidates": 2, "model_calls": 2}})

    assert calls_by_stage() == {"divsampling": 2}
    assert outcome(frames)["code"] == FIXED_PY
    assert len(events_named(frames, "divsampling_error")) == 1


# --- candidates and rounds ----------------------------------------------------


@pytest.mark.parametrize("body, candidates_tested, rounds", [
    (FIRST_REPLY, 6, [1, 2]),
    ({**FIRST_REPLY, "limits": {"candidates": 3}}, 3, [1]),
    ({**FIRST_REPLY, "stages": {"sandbox_selection": False}}, 3, [1]),
    (CANDIDATES, 3, [1]),
], ids=["start values", "3 candidates", "sandbox_selection off", "candidates turn"])
def test_a_round_has_at_most_3_candidates(no_parse, monkeypatch, body, candidates_tested, rounds):
    flow = no_parse
    allocate = pipeline._allocate

    def allocate_8(ctx, probe, diagnostic_total_candidates):
        k, budget_tier, bf_tier = allocate(ctx, probe, diagnostic_total_candidates)
        return 8, budget_tier, bf_tier

    monkeypatch.setattr(pipeline, "_allocate", allocate_8)

    frames = post_generate(flow.url, body)

    assert outcome(frames)["candidates_tested"] == candidates_tested
    assert [data["round"] for data in events_named(frames, "phase1")] == rounds


@pytest.mark.parametrize("stages, generator", [({}, "plansearch"), ({"plansearch": False}, "divsampling")],
                         ids=["plansearch", "divsampling"])
def test_round_2_shows_the_failed_candidates_of_round_1(no_parse, stages, generator):
    flow = no_parse
    frames = post_generate(flow.url, {**FIRST_REPLY, "stages": stages})

    # Round 1 ends with the PR-CoT repairs, so round 2 is each later request.
    stage_order = [r["stage"] for r in FakeEngine.requests]
    last_repair = len(stage_order) - 1 - stage_order[::-1].index("pr_cot")
    round_2 = FakeEngine.requests[last_repair + 1:]
    assert round_2
    assert {r["stage"] for r in round_2} == {generator}
    for prompt in [r["user"] for r in round_2]:
        assert FIRST_CODE in prompt
        assert prompt.count(FakeEngine.code) == 2
        assert prompt.count("Error:\n" + PARSE_ERROR) == 3
        assert DIFFERENT_APPROACH in prompt.splitlines()
    # Round 2 tests its own 3 candidates only, and the run falls back one time.
    assert events_named(frames, "sandbox_test")[-1]["candidates"] == 3
    assert len(events_named(frames, "fallback_unverified")) == 1


# --- repairs ------------------------------------------------------------------


@pytest.mark.parametrize("body, pr_cot_calls, refinement_calls, refinement_reason", [
    (FIRST_REPLY, 4, 0, "no repair left"),
    ({**FIRST_REPLY, "limits": {"repairs": 0}}, 0, 0, "no repair left"),
    ({**FIRST_REPLY, "limits": {"repairs": 1}}, 2, 0, "no repair left"),
    # PR-CoT has 4 perspectives of 2 calls. One iteration of 3 calls gets the last repair.
    ({**FIRST_REPLY, "limits": {"repairs": 5}}, 8, 3, None),
    ({**FIRST_REPLY, "stages": {"pr_cot": False}}, 0, 6, None),
    ({**REFINEMENT, "limits": {"repairs": 0}}, 0, 0, "no repair left"),
    ({**PR_COT, "limits": {"repairs": 0}}, 0, 0, "not the stage of the turn"),
], ids=["start values", "0 repairs", "1 repair", "5 repairs", "pr_cot off", "refinement turn, 0 repairs",
        "pr_cot turn, 0 repairs"])
def test_both_repair_stages_share_the_repairs(no_parse, body, pr_cot_calls, refinement_calls, refinement_reason):
    flow = no_parse
    frames = post_generate(flow.url, {"stages": {}, **body})

    calls = calls_by_stage()
    assert (calls["pr_cot"], calls["refinement"]) == (pr_cot_calls, refinement_calls)
    assert skip_reasons(frames).get("refinement") == refinement_reason


# --- one count for each request -----------------------------------------------


def test_a_closed_connection_stops_the_calls_of_its_run_only(no_parse):
    flow = no_parse
    FakeEngine.delay = 1.0
    host, port = flow.url.removeprefix("http://").removesuffix("/v3/generate").split(":")
    body = json.dumps(FIRST_REPLY).encode()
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
    post_generate(flow.url, FIRST_REPLY)
    assert len(FakeEngine.requests) == 16


def test_two_requests_at_the_same_time_do_not_share_a_count(no_parse):
    flow = no_parse
    FakeEngine.delay = 0.05
    # Just enough calls for one run.
    body = {**FIRST_REPLY, "limits": {"model_calls": 16}}
    clients = [threading.Thread(target=post_generate, args=(flow.url, body)) for _ in range(2)]

    for client in clients:
        client.start()
    for client in clients:
        client.join()

    calls_of_each_run = Counter(r["invocation_id"] for r in FakeEngine.requests)
    assert sorted(calls_of_each_run.values()) == [16, 16]
