"""The V3 candidates of an install: the endpoint sends a code write of the engine to the V3 service.

The job `Pipeline connections` starts the install with ATLAS_CANDIDATES=true. Only the engine is fake: see
tests/infrastructure/connections/fake_engine.py. Each test sets the replies of the engine with /_test/config,
sends a request and then reads the V3 model calls that the engine recorded.

The requests come from tests/conformance/opencode/2.2.7-failed-runs/17.json. In that session the client wrote
total.py again and again, and each run of the file failed. A shorter part of its 34 messages has fewer failed
runs, so the endpoint starts the V3 service at another stage (services/proxy/internal/candidates/turn.go).
"""
import json
from collections import Counter

import pytest

from atlas import compose as compose_config
from atlas import token
from tests.infrastructure.test_pipeline_connections import ROOT, client, compose

httpx = pytest.importorskip("httpx")

SESSION = json.loads((ROOT / "tests/conformance/opencode/2.2.7-failed-runs/17.json").read_text(encoding="utf-8"))
MESSAGES = SESSION["messages"]
FIRST_REPLY = ROOT / "services/v3-service/testdata/first_reply_request.json"
# The write of the engine for the client: line 3 does not close its bracket, so the file does not parse.
BROKEN_TOTAL = ('def read_numbers(path):\n    with open(path) as handle:\n        return [int(line) for line in handle\n'
                '\n\ndef main():\n    numbers = read_numbers("numbers.txt")\n    print(sum(numbers))\n\n\nmain()\n')
# The code of the V3 stages. It keeps the top-level name `numbers` of total.py at message 12, because the
# V3 service refuses a replacement that drops a name of the file.
FIXED_TOTAL = ('def read_numbers(path):\n    with open(path) as handle:\n        return [int(line) for line in handle]\n'
               '\n\nnumbers = read_numbers("numbers.txt")\n\n\ndef main():\n    print(sum(numbers))\n\n\nmain()\n')
WRITE_BROKEN_TOTAL = {"path": "total.py", "content": BROKEN_TOTAL}


def engine():
    """An HTTP client of the fake engine, with the service token of the install."""
    return httpx.Client(base_url=compose_config.service_url("llama", str(ROOT)), timeout=60, trust_env=False,
                        headers={"Authorization": f"Bearer {token.read_token(str(ROOT))}"})


def configure(**config):
    """Give the engine this config, and clear its list of V3 model calls."""
    with engine() as http:
        http.post("/_test/config", json={"reset_v3": True, **config}).raise_for_status()


def v3_calls():
    """The V3 model calls that the engine got since the last config, oldest first."""
    with engine() as http:
        return http.get("/_test/v3-requests").json()


def stream_parts(lines):
    """The reasoning, the text and the tool calls in the lines of an event stream. A tool call is (name, arguments)."""
    deltas = [choice["delta"] for line in lines if line.startswith("data: {")
              for choice in json.loads(line.removeprefix("data: "))["choices"]]
    reasoning = "".join(delta.get("reasoning_content") or "" for delta in deltas)
    text = "".join(delta.get("content") or "" for delta in deltas)
    calls = [(call["function"]["name"], json.loads(call["function"]["arguments"]))
             for delta in deltas for call in delta.get("tool_calls") or []]
    return reasoning, text, calls


def endpoint_log(request_id):
    """The lines of the endpoint log for one request."""
    log = compose("logs", "--no-log-prefix", "atlas-endpoint").splitlines()
    return [line for line in log if f"request_id={request_id}" in line]


@pytest.fixture(autouse=True)
def start_config():
    """Before the test, wait for the V3 service. After it, give the engine its start config and release a held call."""
    compose("up", "-d", "--no-build", "--wait", "v3-service")
    yield
    configure()


def test_a_correct_first_reply_costs_zero_v3_model_calls():
    """The endpoint sends no score with a first reply yet, so it cannot take this exit of the V3 service.
    The test sends the request of the exit to the V3 service itself."""
    first_reply = json.loads(FIRST_REPLY.read_text(encoding="utf-8"))
    configure()

    with httpx.Client(base_url=compose_config.service_url("v3", str(ROOT)), timeout=60, trust_env=False,
                      headers={"Authorization": f"Bearer {token.read_token(str(ROOT))}"}) as http:
        response = http.post("/v3/generate", json={"file_path": "total.py", "user_message": "Print the total.",
                                                   "stages": {}, "first_reply": first_reply})

    blocks = response.text.split("\n\n")
    (result,) = [json.loads(block.removeprefix("event: result\ndata: ")) for block in blocks
                 if block.startswith("event: result\ndata: ")]
    events = [json.loads(block.removeprefix("data: ")) for block in blocks if block.startswith("data: {")]
    ran = [event["data"]["name"] for event in events if event["stage"] == "stage_ran"]
    skipped = {event["data"]["name"]: event["data"]["reason"] for event in events if event["stage"] == "stage_skipped"}
    assert first_reply["gates_passed"] is True
    assert first_reply["score"] == first_reply["deliver_threshold"]
    assert response.status_code == 200, response.text
    assert result["phase_solved"] == "first_reply"
    assert result["passed"] is True
    assert result["code"] == first_reply["code"]
    assert result["candidates_tested"] == 1
    assert ran == ["early_exit"]
    assert skipped["probe"] == "the first reply was supplied"
    assert v3_calls() == []


def test_first_request_parse_defect_streams_live_reasoning_and_replaces_the_file():
    marker = "the bracket of line 3 is not closed (live reasoning 5f1c)"
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=FIXED_TOTAL, v3_reasoning=marker, hold=True)

    # The engine holds the first V3 model call after its reasoning. The client reads the stream up to that point.
    with client() as http, http.stream("POST", "/chat/completions", json=SESSION) as response:
        lines = response.iter_lines()
        while_held = []
        for line in lines:
            while_held.append(line)
            if marker in line:
                break
        with engine() as held_engine:
            held_engine.post("/_test/release").raise_for_status()
        after_release = list(lines)
    request_id = response.headers["X-Request-ID"]

    reasoning, text, calls = stream_parts(while_held)
    assert "ATLAS: plansearch (candidate 2)" in reasoning
    assert marker in reasoning
    assert text == ""
    assert calls == []
    reasoning, text, calls = stream_parts(while_held + after_release)
    assert "data: [DONE]" in after_release
    assert "ATLAS: selected (candidate 1)" in reasoning
    assert calls == [("write", {"path": "total.py", "content": FIXED_TOTAL})]
    compile(calls[0][1]["content"], "total.py", "exec")
    assert marker not in text + json.dumps(calls)
    assert {call["request_id"] for call in v3_calls() if call["stage"] == "plansearch"} == {request_id}
    log = endpoint_log(request_id)
    assert any("stage=candidates" in line and "outcome=replaced" in line for line in log), log
    assert not any("level_down" in line for line in log), log


def test_parse_defect_that_fails_plansearch_reaches_pr_cot_and_replaces_the_file():
    # The plansearch code does not parse either. PR-CoT shows the failed code, and then the engine fixes it.
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=BROKEN_TOTAL,
              v3_code_after_marker={"marker": "Code that FAILED:", "code": FIXED_TOTAL})

    with client() as http:
        response = http.post("/chat/completions", json=SESSION)

    reasoning, _, calls = stream_parts(response.text.splitlines())
    recorded = v3_calls()
    assert {call["stage"] for call in recorded} == {"plansearch", "pr_cot"}
    assert any("SyntaxError" in call["user"] for call in recorded if call["stage"] == "pr_cot")
    assert "ATLAS: plansearch (candidate" in reasoning
    assert "ATLAS: pr_cot (candidate" in reasoning
    assert calls == [("write", {"path": "total.py", "content": FIXED_TOTAL})]


@pytest.mark.parametrize("count, stages, prompt_texts", [
    # One failed run: PR-CoT repairs the file.
    (12, {"pr_cot"}, [MESSAGES[7]["content"]]),
    # Two failed runs: refinement learns from both errors.
    (16, {"refinement"}, [MESSAGES[7]["content"], MESSAGES[15]["content"]]),
    # Three failed runs: new candidates with another approach.
    (20, {"plansearch", "divsampling"}, [MESSAGES[7]["content"], MESSAGES[15]["content"], MESSAGES[19]["content"],
                                         "Use a different approach than the failed attempts"]),
], ids=["pr_cot", "refinement", "candidates"])
def test_recorded_turn_defects_reach_their_stage(count, stages, prompt_texts):
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=FIXED_TOTAL)

    with client() as http:
        response = http.post("/chat/completions", json={**SESSION, "messages": MESSAGES[:count]})

    reasoning, _, calls = stream_parts(response.text.splitlines())
    recorded = v3_calls()
    assert {call["stage"] for call in recorded} == stages
    first_prompt = recorded[0]["user"]
    positions = [first_prompt.index(text) for text in prompt_texts]
    assert positions == sorted(positions)
    assert f"ATLAS: {recorded[0]['stage']} (candidate" in reasoning
    assert calls == [("write", {"path": "total.py", "content": FIXED_TOTAL})]


def test_six_failed_checks_stop_the_turn_with_no_v3_call():
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=FIXED_TOTAL)

    with client() as http:
        response = http.post("/chat/completions", json={**SESSION, "messages": MESSAGES[:32]})

    _, _, calls = stream_parts(response.text.splitlines())
    assert v3_calls() == []
    assert calls == [("write", WRITE_BROKEN_TOTAL)]
    log = endpoint_log(response.headers["X-Request-ID"])
    assert any("stage=candidates" in line and "outcome=stop" in line for line in log), log


def test_without_the_v3_service_the_client_still_gets_the_first_reply():
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=FIXED_TOTAL)

    with client() as http:
        compose("stop", "--timeout", "1", "v3-service")
        try:
            without_v3 = http.post("/chat/completions", json=SESSION)
        finally:
            compose("up", "-d", "--no-deps", "--no-build", "--wait", "v3-service")
        with_v3 = http.post("/chat/completions", json=SESSION)

    assert without_v3.status_code == 200
    assert stream_parts(without_v3.text.splitlines())[2] == [("write", WRITE_BROKEN_TOTAL)]
    log = endpoint_log(without_v3.headers["X-Request-ID"])
    assert any("candidate service failed" in line for line in log), log
    assert any("level_down" in line for line in log), log
    assert stream_parts(with_v3.text.splitlines())[2] == [("write", {"path": "total.py", "content": FIXED_TOTAL})]


@pytest.mark.parametrize("count, calls_by_stage", [
    # The engine sends no thinking text, so Budget Forcing makes a second DivSampling call.
    (34, {"plansearch": 10, "pr_cot": 4, "divsampling": 2}),
    (16, {"refinement": 6}),
], ids=["first request", "refinement turn"])
def test_engine_speed_does_not_change_the_number_of_v3_model_calls(count, calls_by_stage):
    # No V3 code parses, so each stage uses all of its model calls, and the client gets the first reply.
    request = {**SESSION, "messages": MESSAGES[:count]}
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=BROKEN_TOTAL, delay=0.0)
    with client() as http:
        fast = http.post("/chat/completions", json=request)
    fast_calls = Counter(call["stage"] for call in v3_calls())
    configure(endpoint_write=WRITE_BROKEN_TOTAL, v3_code=BROKEN_TOTAL, delay=0.25)
    with client() as http:
        slow = http.post("/chat/completions", json=request)
    slow_calls = Counter(call["stage"] for call in v3_calls())

    assert fast_calls == calls_by_stage
    assert slow_calls == calls_by_stage
    # 40 is the default of ATLAS_V3_MODEL_CALLS.
    assert sum(calls_by_stage.values()) <= 40
    assert stream_parts(fast.text.splitlines())[2] == [("write", WRITE_BROKEN_TOTAL)]
    assert stream_parts(slow.text.splitlines())[2] == [("write", WRITE_BROKEN_TOTAL)]
