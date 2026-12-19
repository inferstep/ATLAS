"""V3 runs no code and connects to no sandbox.

The real V3 service and the fake engine of test_stage_switches.py. The
service runs in the process of the test. The fixture `connections` keeps the
address of each connection that this process opens, so a test sees a
connection to each address that is not the service or the engine.

The check of V3 is the parse check: a Python candidate must parse, and a
candidate in another language is not checked.
"""
import socket
from urllib.parse import urlsplit

import adapters
import pytest
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

TASK = {"file_path": "solution.py", "user_message": "Print the total of the numbers on stdin."}
FIXED_PY = "import sys\nprint(sum(int(x) for x in sys.stdin.read().split()))\n"
# Python that does not parse, and the error text that the parse check gives for it.
NO_PARSE_PY = "total = = 1\n"
PARSE_ERROR = 'File "solution.py", line 1\nSyntaxError: invalid syntax'
# The gates refused this reply and it does not parse, so V3 must replace it.
FIRST_REPLY = {**TASK, "first_reply": {"code": NO_PARSE_PY, "gates_passed": False}}
FAILURE = {"code": "import sys\nprint(totl)\n", "error": "NameError: name 'totl' is not defined\n"}
REFINEMENT_TURN = {**TASK, "turn": {"start_stage": "refinement", "failures": [FAILURE]}}
JS = "console.log(6);\n"
NO_RUN = "V3 runs no code"


@pytest.fixture
def connections(flow, monkeypatch):
    """The "host:port" of each connection that this process opens in the test."""
    opened = []
    connect = socket.socket.connect

    def keep_and_connect(sock, address):
        opened.append(f"{address[0]}:{address[1]}")
        return connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", keep_and_connect)
    return opened


def service_and_engine(flow):
    """The two addresses of a request: the test calls the service, and the service calls the engine."""
    return {urlsplit(flow.url).netloc, urlsplit(adapters.INFERENCE_URL).netloc}


def assert_is_a_replacement(response, old_codes):
    """The response gives new code that passed. `old_codes` are the first
    reply and the file before the edit."""
    assert response["passed"] is True
    assert response["code"]
    assert response["code"] not in old_codes
    assert response["phase_solved"] not in ("first_reply", "no_replacement")


def test_a_first_reply_request_gets_a_replacement_with_no_other_connection(flow, connections):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, FIRST_REPLY)[-1]

    assert kind == "result"
    assert_is_a_replacement(response, old_codes=[NO_PARSE_PY, ""])
    assert response["code"] == FIXED_PY
    assert set(connections) == service_and_engine(flow)


def test_a_refinement_turn_gets_a_replacement_with_no_other_connection(flow, connections):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, REFINEMENT_TURN)[-1]

    assert kind == "result"
    assert_is_a_replacement(response, old_codes=[FAILURE["code"], ""])
    assert response["phase_solved"] == "refinement"
    assert set(connections) == service_and_engine(flow)


def test_a_request_with_no_first_reply_and_no_turn_gets_the_parse_check_and_no_other_connection(flow, connections):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, TASK)[-1]

    assert kind == "result"
    assert (response["passed"], response["code"]) == (True, FIXED_PY)
    assert response["verification_evidence"] == [
        {"verifier": "parse_check", "status": "passed", "executed": False, "stderr": ""}]
    assert set(connections) == service_and_engine(flow)


def test_a_candidate_that_does_not_parse_is_not_delivered_and_repair_gets_the_error(flow, connections):
    FakeEngine.code = FIXED_PY
    # No new candidates, so the first reply is the one candidate that goes to the repair.
    body = {**FIRST_REPLY, "stages": {"plansearch": False, "divsampling": False}}

    kind, response = post_generate(flow.url, body)[-1]

    assert kind == "result"
    assert response["code"] != NO_PARSE_PY
    assert_is_a_replacement(response, old_codes=[NO_PARSE_PY, ""])
    repair_prompts = [r["user"] for r in FakeEngine.requests if r["stage"] in ("pr_cot", "refinement")]
    assert repair_prompts
    assert PARSE_ERROR in repair_prompts[0]
    assert set(connections) == service_and_engine(flow)


def test_no_candidate_that_parses_ends_with_no_replacement(flow, connections):
    FakeEngine.code = NO_PARSE_PY

    kind, response = post_generate(flow.url, FIRST_REPLY)[-1]

    assert kind == "result"
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")
    assert set(connections) == service_and_engine(flow)


def test_a_file_in_another_language_is_delivered_as_not_checked(flow, connections):
    FakeEngine.code = JS
    body = {"file_path": "app.js", "user_message": "Print 6.",
            "turn": {"start_stage": "candidates", "failures": [{"code": "console.log(5);\n", "error": "wrong"}]}}

    kind, response = post_generate(flow.url, body)[-1]

    assert kind == "result"
    assert_is_a_replacement(response, old_codes=["console.log(5);\n", ""])
    assert response["code"] == JS
    assert response["verification_evidence"] == [
        {"verifier": "parse_check", "status": "not_checked", "executed": False, "stderr": ""}]
    # The contract record: no adapter checked the candidate.
    assert response["evidence"]["identity"]["adapter_id"] == "unsupported"
    evaluation = response["evidence"]["evaluation"]
    assert (evaluation["supported"], evaluation["execution_status"]) == (False, "skipped")
    assert evaluation["closure_eligible"] is False
    assert response["evidence"]["coverage"]["demonstrated"] == []
    assert set(connections) == service_and_engine(flow)


def test_a_build_command_is_not_run(flow, connections):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, {**FIRST_REPLY, "build_command": "make test"})[-1]

    # post_generate raises on an HTTP error, so the request got no HTTP 400.
    assert kind == "result"
    assert_is_a_replacement(response, old_codes=[NO_PARSE_PY, ""])
    assert {"verifier": "build_command", "command": "make test",
            "status": "not_run"} in response["verification_evidence"]
    assert set(connections) == service_and_engine(flow)


def test_the_evidence_of_python_that_parses_says_parsed_and_not_run(flow, connections):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, FIRST_REPLY)[-1]

    assert kind == "result"
    # The one piece of evidence is the parse check. No entry is a run or a test.
    assert response["verification_evidence"] == [
        {"verifier": "parse_check", "status": "passed", "executed": False, "stderr": ""}]
    assert response["evidence"]["identity"]["adapter_id"] == "python_compile"
    assert response["evidence"]["evaluation"]["evidence_strength"] == "syntax"
    assert response["evidence"]["evaluation"]["closure_eligible"] is False
    assert response["evidence"]["coverage"]["demonstrated"] == ["parses"]


@pytest.mark.parametrize("body", [FIRST_REPLY, REFINEMENT_TURN, TASK],
                         ids=["first_reply", "turn", "no first_reply and no turn"])
def test_no_self_tests_are_made(flow, connections, body):
    # Code that does not parse, so the repair stages run. They also make no self-tests.
    FakeEngine.code = NO_PARSE_PY

    frames = post_generate(flow.url, {**body, "stages": {}})

    assert FakeEngine.requests
    assert "self_tests" not in {r["stage"] for r in FakeEngine.requests}
    skipped = {event["data"]["name"]: event["data"]["reason"] for kind, event in frames
               if kind == "progress" and event["stage"] == "stage_skipped"}
    assert skipped["self_tests"] == NO_RUN
    assert set(connections) == service_and_engine(flow)
