"""A later turn through POST /v3/generate: the turn field, its checks and
the stage that each start runs.

The real V3 service and the fake engine of test_stage_switches.py. The
caller sends the failed attempts of the turn, oldest first. The shared
request file turn_request.json holds a refinement start with two failures;
the Go client test sends the same turn. The shared file
candidate_request.json holds the complete request that the Go package
candidates builds from a recorded client turn.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from graph.extract import available as graph_extraction_available
from stage_telemetry import STAGES
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

FIXTURE = Path(__file__).resolve().parents[3] / "services" / "v3-service" / "testdata" / "turn_request.json"
REQUEST = json.loads(FIXTURE.read_text())
FIRST, LAST = REQUEST["turn"]["failures"]
FIXED_PY = "import sys\nprint(sum(int(x) for x in sys.stdin.read().split()))\n"
# Python that does not parse: the parse check of V3 fails it.
NO_PARSE_PY = "total = = 1\n"
DIFFERENT_APPROACH = "Use a different approach than the failed attempts"
NO_RUN = "no code runs for a request with first_reply or turn"


def turn_request(start_stage, **fields):
    """The shared request with another start stage and more fields."""
    return {**REQUEST, "turn": {**REQUEST["turn"], "start_stage": start_stage}, **fields}


def engine_stages():
    return {r["stage"] for r in FakeEngine.requests}


def prompts_of(stage):
    return [r["user"] for r in FakeEngine.requests if r["stage"] == stage]


def stage_outcomes(frames):
    """Stage name to "ran" or the reason it was skipped, from the stream."""
    return {event["data"]["name"]: "ran" if event["stage"] == "stage_ran" else event["data"]["reason"]
            for kind, event in frames
            if kind == "progress" and event["stage"] in ("stage_ran", "stage_skipped")}


@pytest.mark.parametrize("repair_passes", [True, False], ids=["repair passes", "no repair passes"])
def test_a_pr_cot_turn_repairs_the_last_failure(flow, repair_passes):
    FakeEngine.code = FIXED_PY if repair_passes else NO_PARSE_PY

    frames = post_generate(flow.url, turn_request("pr_cot"))

    kind, response = frames[-1]
    assert kind == "result"
    assert engine_stages() == {"pr_cot"}
    failed_code_prompts = [p for p in prompts_of("pr_cot") if "Code that FAILED:" in p]
    assert failed_code_prompts
    for prompt in failed_code_prompts:
        assert LAST["code"] in prompt
        assert LAST["error"] in prompt
        assert FIRST["error"] not in prompt
    if repair_passes:
        assert (response["phase_solved"], response["passed"], response["code"]) == ("pr_cot", True, FIXED_PY)
    else:
        assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")


def test_the_shared_refinement_turn_gives_each_failure_to_the_refinement_loop(flow):
    # The file as it is. The refined code does not parse, so it does not pass.
    FakeEngine.code = NO_PARSE_PY

    frames = post_generate(flow.url, json.loads(FIXTURE.read_text()))

    kind, response = frames[-1]
    assert kind == "result"
    assert engine_stages() == {"refinement"}
    analysis_prompts = [p for p in prompts_of("refinement") if "Analyze these failures:" in p]
    assert analysis_prompts
    for prompt in analysis_prompts:
        assert prompt.index(FIRST["error"]) < prompt.index(LAST["error"])
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")


def test_the_candidate_request_of_the_proxy_runs_its_start_stage(flow):
    request = json.loads(FIXTURE.with_name("candidate_request.json").read_text())
    assert {"project_context", "turn", "limits"} <= set(request)
    assert request["turn"]["start_stage"] == "refinement"
    FakeEngine.code = NO_PARSE_PY

    frames = post_generate(flow.url, request)

    kind, response = frames[-1]
    assert kind == "result"
    assert engine_stages() == {"refinement"}
    analysis_prompts = [p for p in prompts_of("refinement") if "Analyze these failures:" in p]
    assert len(analysis_prompts) == request["limits"]["repairs"]
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")


def test_a_refinement_turn_that_passes_returns_the_refined_code(flow):
    FakeEngine.code = FIXED_PY

    frames = post_generate(flow.url, turn_request("refinement"))

    kind, response = frames[-1]
    assert kind == "result"
    assert engine_stages() == {"refinement"}
    assert (response["phase_solved"], response["passed"], response["code"]) == ("refinement", True, FIXED_PY)


@pytest.mark.parametrize("start_stage", ["pr_cot", "refinement"])
def test_a_repair_turn_records_each_stage_that_it_skips(flow, start_stage):
    frames = post_generate(flow.url, turn_request(start_stage, stages={"probe": False}))

    assert stage_outcomes(frames) == {
        **{name: "not the stage of the turn" for name in STAGES},
        "probe": "switched off", "self_tests": NO_RUN, start_stage: "ran"}


@pytest.mark.parametrize("stages, generator", [({}, "plansearch"), ({"plansearch": False}, "divsampling")],
                         ids=["plansearch", "divsampling"])
def test_a_candidates_turn_generates_3_new_candidates_away_from_the_failures(flow, stages, generator):
    FakeEngine.code = NO_PARSE_PY

    frames = post_generate(flow.url, turn_request("candidates", stages=stages))

    kind, response = frames[-1]
    assert kind == "result"
    assert response["candidates_tested"] == 3
    assert "probe" not in engine_stages()
    generator_prompts = prompts_of(generator)
    assert generator_prompts
    for prompt in generator_prompts:
        assert (prompt.index(FIRST["code"]) < prompt.index(FIRST["error"])
                < prompt.index(LAST["code"]) < prompt.index(LAST["error"]))
        assert DIFFERENT_APPROACH in prompt.splitlines()
    outcome = stage_outcomes(frames)
    assert [outcome[name] for name in ("probe", "early_exit", "allocation")] == ["not the stage of the turn"] * 3
    assert outcome["sandbox_selection"] == "ran"
    # The parse check fails each candidate, so repair runs, as in a first request.
    assert "pr_cot" in engine_stages()
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")


def test_a_turn_that_ends_on_the_old_bytes_gets_no_replacement(flow):
    # Each new candidate is the old file, and the old file passes.
    FakeEngine.code = FIXED_PY

    frames = post_generate(flow.url, turn_request("candidates", baseline_code=FIXED_PY))

    kind, response = frames[-1]
    assert kind == "result"
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")
    assert response["evidence"] is None
    assert "no_replacement" in response["evidence_unavailable_reason"]


GOOD = {"code": "x = 1\n", "error": "boom"}


@pytest.mark.parametrize("fields", [
    {"turn": "pr_cot"}, {"turn": []}, {"turn": None},
    {"turn": {"start_stage": "pr_cot", "failures": [GOOD], "note": "x"}},
    {"turn": {"failures": [GOOD]}},
    {"turn": {"start_stage": "probe", "failures": [GOOD]}},
    {"turn": {"start_stage": "pr_cot"}},
    {"turn": {"start_stage": "pr_cot", "failures": []}},
    {"turn": {"start_stage": "pr_cot", "failures": GOOD}},
    {"turn": {"start_stage": "pr_cot", "failures": ["boom"]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{**GOOD, "line": 3}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{"error": "boom"}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{**GOOD, "code": ""}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{**GOOD, "code": 1}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{"code": "x = 1\n"}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{**GOOD, "error": ""}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [{**GOOD, "error": None}]}},
    {"turn": {"start_stage": "pr_cot", "failures": [GOOD]},
     "first_reply": {"code": "x = 1\n", "gates_passed": False}},
], ids=["string", "list", "null", "unknown key", "start_stage missing", "start_stage other",
        "failures missing", "failures empty", "failures not a list", "failure not an object",
        "failure unknown key", "code missing", "code empty", "code not a string", "error missing",
        "error empty", "error not a string", "with first_reply"])
def test_a_bad_turn_is_refused(flow, fields):
    body = {"file_path": "solution.py", "user_message": REQUEST["user_message"], **fields}
    request = urllib.request.Request(flow.url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})

    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=30)

    assert refused.value.code == 400
    assert json.loads(refused.value.read())["error"].startswith("invalid turn: ")
    assert FakeEngine.requests == []


@pytest.mark.skipif(not graph_extraction_available(), reason="tree-sitter Python grammar not installed")
def test_a_refinement_turn_takes_the_call_chain_of_the_last_failure(flow):
    project = {"svc.py": "def read():\n    return load()\n\ndef load():\n    return []\n"}
    first = {"code": "print(read())\n",
             "error": ("Traceback (most recent call last):\n"
                       '  File "svc.py", line 2, in read\n'
                       "    return load()\n"
                       "TypeError: an error in read\n")}
    last = {"code": "print(load())\n",
            "error": ("Traceback (most recent call last):\n"
                      '  File "svc.py", line 5, in load\n'
                      "    return []\n"
                      "TypeError: an error in load\n")}
    request = {**REQUEST, "project_context": project,
               "turn": {"start_stage": "refinement", "failures": [first, last]}}

    frames = post_generate(flow.url, request)

    functions = [event["data"]["function"] for kind, event in frames
                 if kind == "progress" and event["stage"] == "call_chain_context"]
    assert functions == ["load"]
