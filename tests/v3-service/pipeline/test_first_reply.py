"""The first reply through POST /v3/generate: its exit, its checks and
candidate 1.

The real V3 service and the fake engine of test_stage_switches.py. Before
the V3 call, the caller sends its own two requests to the fake engine: the
first reply and one self-check. The test counts them apart from the
requests that arrive during the V3 call. Here the fake engine also records
the embeddings route, and spies count the lens calls.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import adapters
import scoring
import symbols
from stage_telemetry import STAGES
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

FIXTURE = Path(__file__).resolve().parents[3] / "services" / "v3-service" / "testdata" / "first_reply_request.json"
TASK = "Print the total of the numbers on stdin."
# Python that does not parse. The gates and the score of a reply below pass it.
NO_PARSE_PY = "total = = 1\n"
# The flow fixture replaces this check. A test of the name checks puts it back.
REAL_STRUCTURAL_SCORE = symbols.structural_score


@pytest.fixture
def recorded(flow, monkeypatch):
    """The flow fixture, with each engine request recorded, the embeddings
    route included, and each lens call counted as (function, code)."""
    chat = FakeEngine.do_POST

    def record_every_route(handler):
        if handler.path != "/v1/chat/completions":
            FakeEngine.requests.append({"stage": "embeddings"})
        chat(handler)

    monkeypatch.setattr(FakeEngine, "do_POST", record_every_route)
    flow.lens_calls = []
    for name in ("score_candidate", "score_candidate_combined", "score_candidate_per_step"):
        fake = getattr(scoring, name)

        def counted(code, name=name, fake=fake):
            flow.lens_calls.append((name, code))
            return fake(code)

        monkeypatch.setattr(scoring, name, counted)
    return flow


def ask_engine(user):
    """One request of the caller to the fake engine. Returns the reply text."""
    body = {"messages": [{"role": "user", "content": user}], "temperature": 0.0}
    request = urllib.request.Request(adapters.INFERENCE_URL + "/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        first_frame = response.read().decode().split("\n\n")[0]
    return json.loads(first_frame.removeprefix("data: "))["choices"][0]["delta"]["content"]


def stage_outcomes(frames):
    """Stage name to "ran" or the reason it was skipped, from the stream."""
    return {event["data"]["name"]: "ran" if event["stage"] == "stage_ran" else event["data"]["reason"]
            for kind, event in frames
            if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")}


def test_a_passing_first_reply_leaves_with_no_v3_model_call(recorded):
    first_reply = json.loads(FIXTURE.read_text())
    assert first_reply["score"] == first_reply["deliver_threshold"] < 0
    FakeEngine.code = first_reply["code"]
    reply = ask_engine(TASK)
    ask_engine(f"Check this reply:\n{reply}")
    caller_requests = len(FakeEngine.requests)

    frames = post_generate(recorded.url, {"file_path": "solution.py", "user_message": TASK,
                                          "stages": {}, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert reply == f"```\n{first_reply['code']}```"
    assert caller_requests == 2
    assert FakeEngine.requests[caller_requests:] == []
    assert recorded.lens_calls == []
    assert response["code"] == first_reply["code"]
    assert response["passed"] is True
    assert response["phase_solved"] == "first_reply"
    assert response["candidates_tested"] == 1
    # V3 only parsed the reply, so it sends no record that a V3 verifier accepted the bytes.
    assert response["evidence"] is None
    assert response["evidence_unavailable_reason"] == "the first-reply exit delivered the reply and made no evidence record"
    assert stage_outcomes(frames) == {
        **{name: "not reached" for name in STAGES},
        "probe": "the first reply was supplied", "early_exit": "ran"}


def test_an_empty_first_reply_that_leaves_stays_empty(flow):
    first_reply = {"code": "", "gates_passed": True, "score": 1, "deliver_threshold": 0}

    frames = post_generate(flow.url, {"file_path": "solution.py", "baseline_code": "print(2)\n",
                                      "user_message": TASK, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert response["code"] == ""
    assert response["passed"] is True
    assert response["phase_solved"] == "first_reply"
    assert response["evidence"] is None
    assert response["evidence_unavailable_reason"] == "the first-reply exit delivered the reply and made no evidence record"


@pytest.mark.parametrize("stages", [{}, {"early_exit": False}], ids=["early exit on", "early exit off"])
def test_a_python_first_reply_that_does_not_parse_does_not_leave(flow, stages):
    # The gates pass and the score is at the threshold, so only the parse check can stop the exit.
    FakeEngine.code = 'print("total")\n'
    first_reply = {"code": NO_PARSE_PY, "gates_passed": True, "score": 1, "deliver_threshold": 0}

    frames = post_generate(flow.url, {"file_path": "solution.py", "user_message": TASK,
                                      "stages": stages, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert response["phase_solved"] != "first_reply"
    assert response["passed"] is True
    assert response["code"] != NO_PARSE_PY
    # The replacement is Python that the built-in compile accepts.
    compile(response["code"], "solution.py", "exec")


def test_the_same_text_in_a_javascript_file_leaves_as_the_first_reply(flow):
    # The parse check reads Python only, so the same text leaves unchanged.
    first_reply = {"code": NO_PARSE_PY, "gates_passed": True, "score": 1, "deliver_threshold": 0}

    kind, response = post_generate(flow.url, {"file_path": "solution.js", "user_message": TASK,
                                              "first_reply": first_reply})[-1]

    assert kind == "result"
    assert response["phase_solved"] == "first_reply"
    assert response["code"] == NO_PARSE_PY


@pytest.mark.parametrize("change, stages, probe_record, early_exit_record", [
    ({"score": -2.0}, {}, "the first reply was supplied", "the probe did not pass and close"),
    ({"score": None, "deliver_threshold": None}, {}, "the first reply was supplied",
     "the probe did not pass and close"),
    ({}, {"early_exit": False}, "the first reply was supplied", "switched off"),
    ({"score": -2.0}, {"probe": False}, "switched off", "the probe did not pass and close"),
    # The failing control: the same code and score as the exit, but the gates failed.
    ({"gates_passed": False}, {}, "the first reply was supplied", "the probe did not pass and close"),
], ids=["score below the threshold", "no score", "early exit off", "probe off", "gates failed"])
def test_a_first_reply_that_does_not_leave_is_candidate_1(recorded, change, stages, probe_record,
                                                          early_exit_record):
    first_reply = {key: value for key, value in {**json.loads(FIXTURE.read_text()), **change}.items()
                   if value is not None}
    FakeEngine.code = 'print("generated")\n'

    frames = post_generate(recorded.url, {"file_path": "solution.py", "user_message": TASK,
                                          "stages": stages, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert response["phase_solved"] != "first_reply"
    outcome = stage_outcomes(frames)
    assert outcome["probe"] == probe_record
    assert outcome["early_exit"] == early_exit_record
    engine_stages = [r["stage"] for r in FakeEngine.requests]
    assert "probe" not in engine_stages
    # V3 runs no code of the request: it makes no self-tests, and the parse check passes the candidates.
    assert "self_tests" not in engine_stages
    assert response["passed"] is True
    # V3 does not call the lens for a request with first_reply.
    assert recorded.lens_calls == []
    # The supplied code is candidate 1: index 0 of the pool. No candidate has a score,
    # so the lowest index is selected, and the response gives the supplied code.
    [selected] = [event for kind, event in frames if kind == "progress" and event["stage"] == "selected"]
    assert selected["data"]["index"] == 0
    assert response["code"] == first_reply["code"] != FakeEngine.code


@pytest.mark.parametrize("first_reply", [
    "print(1)", [], None,
    {"gates_passed": True},
    {"code": 1, "gates_passed": True},
    {"code": "x"},
    {"code": "x", "gates_passed": 1},
    {"code": "x", "gates_passed": True, "score": True, "deliver_threshold": 0},
    {"code": "x", "gates_passed": True, "score": float("nan"), "deliver_threshold": 0},
    {"code": "x", "gates_passed": True, "score": float("inf"), "deliver_threshold": 0},
    {"code": "x", "gates_passed": True, "score": "1", "deliver_threshold": 0},
    {"code": "x", "gates_passed": True, "score": 0, "deliver_threshold": False},
    {"code": "x", "gates_passed": True, "score": 0, "deliver_threshold": float("nan")},
    {"code": "x", "gates_passed": True, "score": 0, "deliver_threshold": float("-inf")},
    {"code": "x", "gates_passed": True, "score": 0, "deliver_threshold": "0"},
    {"code": "x", "gates_passed": True, "score": 0},
    {"code": "x", "gates_passed": True, "verdict": "ok"},
    {"code": "x", "gates_passed": True, "score": 10**400, "deliver_threshold": 0},
], ids=["string", "list", "null", "code missing", "code not a string", "gates_passed missing",
        "gates_passed not a boolean", "score boolean", "score NaN", "score Infinity",
        "score string", "threshold boolean", "threshold NaN", "threshold -Infinity",
        "threshold string", "score without threshold", "unknown key",
        "score too large for a float"])
def test_a_bad_first_reply_is_refused(recorded, first_reply):
    # json.dumps writes NaN and Infinity as bare words, which json.loads reads back.
    body = {"file_path": "solution.py", "user_message": TASK, "first_reply": first_reply}
    request = urllib.request.Request(recorded.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert "invalid first_reply" in json.loads(refused.value.read())["error"]
    assert FakeEngine.requests == []
    assert recorded.lens_calls == []


def test_a_request_with_no_first_reply_and_no_turn_is_refused(recorded):
    body = {"file_path": "solution.py", "user_message": TASK}
    request = urllib.request.Request(recorded.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert json.loads(refused.value.read()) == {"error": "first_reply or turn required"}
    assert FakeEngine.requests == []
    assert recorded.lens_calls == []


def allocated_k(frames):
    """The k of the phase2_allocated event of the stream."""
    [allocated] = [event for kind, event in frames if kind == "progress" and event["stage"] == "phase2_allocated"]
    return allocated["data"]["k"]


@pytest.mark.parametrize("file_path, first_reply, stages, parse_status", [
    ("solution.py", {"code": 'print("total")\n', "gates_passed": True}, {}, "passed"),
    ("solution.py", json.loads(FIXTURE.read_text()), {"early_exit": False}, "passed"),
    ("solution.go", {"code": 'package main\n\nfunc main() {}\n', "gates_passed": True}, {}, "not_checked"),
], ids=["no score", "score at the threshold, early exit off", "no parser for the language"])
def test_a_first_reply_that_is_not_hard_gets_no_model_call(flow, file_path, first_reply, stages, parse_status):
    FakeEngine.code = 'print("generated")\n'

    frames = post_generate(flow.url, {"file_path": file_path, "user_message": TASK,
                                      "stages": stages, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert FakeEngine.requests == []
    assert allocated_k(frames) == 1
    assert response["code"] == first_reply["code"]
    assert response["passed"] is True
    assert response["phase_solved"] not in ("first_reply", "no_replacement")
    assert response["candidates_tested"] == 1
    [evidence] = response["verification_evidence"]
    assert (evidence["verifier"], evidence["status"]) == ("parse_check", parse_status)


@pytest.mark.parametrize("first_reply, expected_code", [
    ({"code": 'print("total")\n', "gates_passed": True, "score": -2.0, "deliver_threshold": -1.5},
     'print("total")\n'),
    ({"code": 'print("total")\n', "gates_passed": False}, 'print("total")\n'),
    ({"code": NO_PARSE_PY, "gates_passed": True}, 'print("generated")\n'),
], ids=["score below the threshold", "gates failed", "does not parse"])
def test_a_hard_first_reply_keeps_the_allocation_and_its_candidates(flow, first_reply, expected_code):
    FakeEngine.code = 'print("generated")\n'

    frames = post_generate(flow.url, {"file_path": "solution.py", "user_message": TASK,
                                      "stages": {}, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert allocated_k(frames) == 3
    assert any(r["stage"] in ("plansearch", "divsampling") for r in FakeEngine.requests)
    assert response["code"] == expected_code
    assert response["passed"] is True


def test_with_the_allocation_off_a_first_reply_that_is_not_hard_gets_candidates(flow):
    FakeEngine.code = 'print("generated")\n'
    first_reply = {"code": 'print("total")\n', "gates_passed": True}

    frames = post_generate(flow.url, {"file_path": "solution.py", "user_message": TASK,
                                      "stages": {"allocation": False}, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert stage_outcomes(frames)["allocation"] == "switched off"
    assert allocated_k(frames) == 3
    assert any(r["stage"] in ("plansearch", "divsampling") for r in FakeEngine.requests)


def test_a_first_reply_that_calls_an_undefined_name_gets_candidates(flow, monkeypatch):
    monkeypatch.setattr(symbols, "structural_score", REAL_STRUCTURAL_SCORE)
    FakeEngine.code = 'print("generated")\n'
    first_reply = {"code": "print(total_of([1, 2]))\n", "gates_passed": True}

    frames = post_generate(flow.url, {"file_path": "solution.py", "user_message": TASK,
                                      "stages": {}, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert allocated_k(frames) == 3
    assert any(r["stage"] in ("plansearch", "divsampling") for r in FakeEngine.requests)
    assert response["code"] == FakeEngine.code
    assert response["passed"] is True


def test_a_first_reply_that_calls_a_name_its_project_lacks_gets_candidates(flow, monkeypatch):
    # The wildcard import satisfies the structural check. Only the call graph sees that helpers.py has no total_of.
    monkeypatch.setattr(symbols, "structural_score", REAL_STRUCTURAL_SCORE)
    FakeEngine.code = 'print("generated")\n'
    first_reply = {"code": "from helpers import *\nprint(total_of([1, 2]))\n", "gates_passed": True}

    frames = post_generate(flow.url, {"file_path": "solution.py", "user_message": TASK,
                                      "project_context": {"helpers.py": "def add(a, b):\n    return a + b\n"},
                                      "stages": {}, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert allocated_k(frames) == 3
    assert any(r["stage"] in ("plansearch", "divsampling") for r in FakeEngine.requests)
    assert response["code"] == FakeEngine.code
    assert response["passed"] is True


def test_a_first_reply_that_calls_a_name_of_its_project_gets_no_model_call(flow, monkeypatch):
    # The control of the two tests above: the same files, and a call that resolves.
    monkeypatch.setattr(symbols, "structural_score", REAL_STRUCTURAL_SCORE)
    first_reply = {"code": "from helpers import *\nprint(add(1, 2))\n", "gates_passed": True}

    frames = post_generate(flow.url, {"file_path": "solution.py", "user_message": TASK,
                                      "project_context": {"helpers.py": "def add(a, b):\n    return a + b\n"},
                                      "stages": {}, "first_reply": first_reply})

    kind, response = frames[-1]
    assert kind == "result"
    assert FakeEngine.requests == []
    assert response["code"] == first_reply["code"]
    assert response["passed"] is True
