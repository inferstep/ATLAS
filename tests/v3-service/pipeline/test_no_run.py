"""A request with first_reply or turn runs no code and calls no sandbox.

The real V3 service and the fake engine of test_stage_switches.py. The
sandbox adapter is the real class. Its address is a local HTTP server that
counts each request, so a test sees each call that V3 sends to the sandbox.

For such a request the check of V3 is the parse check: a Python candidate
must parse, and a candidate in another language is not checked.
"""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import adapters
import pytest
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

# The class of the service. The flow fixture puts a fake in its place.
REAL_SANDBOX_ADAPTER = adapters.SandboxAdapter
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
NO_RUN = "no code runs for a request with first_reply or turn"


class CountingSandbox(BaseHTTPRequestHandler):
    """Stands at the address of the sandbox. It keeps the path of each request."""
    paths = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        CountingSandbox.paths.append(self.path)
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST


@pytest.fixture
def sandbox(flow, monkeypatch):
    """The real sandbox adapter, with the counting server at the address of the sandbox."""
    CountingSandbox.paths = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), CountingSandbox)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(adapters, "SandboxAdapter", REAL_SANDBOX_ADAPTER)
    monkeypatch.setattr(adapters, "SANDBOX_URL", f"http://127.0.0.1:{server.server_address[1]}")
    yield CountingSandbox
    server.shutdown()
    server.server_close()


def assert_is_a_replacement(response, old_codes):
    """The response gives new code that passed. `old_codes` are the first
    reply and the file before the edit."""
    assert response["passed"] is True
    assert response["code"]
    assert response["code"] not in old_codes
    assert response["phase_solved"] not in ("first_reply", "no_replacement")


def test_a_first_reply_request_gets_a_replacement_with_no_sandbox_call(flow, sandbox):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, FIRST_REPLY)[-1]

    assert kind == "result"
    assert_is_a_replacement(response, old_codes=[NO_PARSE_PY, ""])
    assert response["code"] == FIXED_PY
    assert sandbox.paths == []


def test_a_refinement_turn_gets_a_replacement_with_no_sandbox_call(flow, sandbox):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, REFINEMENT_TURN)[-1]

    assert kind == "result"
    assert_is_a_replacement(response, old_codes=[FAILURE["code"], ""])
    assert response["phase_solved"] == "refinement"
    assert sandbox.paths == []


def test_the_same_request_with_no_first_reply_and_no_turn_calls_the_sandbox(flow, sandbox):
    FakeEngine.code = FIXED_PY

    kind, _ = post_generate(flow.url, TASK)[-1]

    assert kind == "result"
    assert len(sandbox.paths) >= 1
    assert set(sandbox.paths) <= {"/execute", "/syntax-check"}


def test_a_candidate_that_does_not_parse_is_not_delivered_and_repair_gets_the_error(flow, sandbox):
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
    assert sandbox.paths == []


def test_no_candidate_that_parses_ends_with_no_replacement(flow, sandbox):
    FakeEngine.code = NO_PARSE_PY

    kind, response = post_generate(flow.url, FIRST_REPLY)[-1]

    assert kind == "result"
    assert (response["phase_solved"], response["passed"], response["code"]) == ("no_replacement", False, "")
    assert sandbox.paths == []


def test_a_file_in_another_language_is_delivered_as_not_checked(flow, sandbox):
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
    assert sandbox.paths == []


def test_a_build_command_is_not_run(flow, sandbox):
    FakeEngine.code = FIXED_PY

    kind, response = post_generate(flow.url, {**FIRST_REPLY, "build_command": "make test"})[-1]

    # post_generate raises on an HTTP error, so the request got no HTTP 400.
    assert kind == "result"
    assert_is_a_replacement(response, old_codes=[NO_PARSE_PY, ""])
    assert {"verifier": "build_command", "command": "make test",
            "status": "not_run"} in response["verification_evidence"]
    assert sandbox.paths == []


def test_the_evidence_of_python_that_parses_says_parsed_and_not_run(flow, sandbox):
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


@pytest.mark.parametrize("body", [FIRST_REPLY, REFINEMENT_TURN], ids=["first_reply", "turn"])
def test_no_self_tests_are_made(flow, sandbox, body):
    # Code that does not parse, so the repair stages run. They also make no self-tests.
    FakeEngine.code = NO_PARSE_PY

    frames = post_generate(flow.url, {**body, "stages": {}})

    assert FakeEngine.requests
    assert "self_tests" not in {r["stage"] for r in FakeEngine.requests}
    skipped = {event["data"]["name"]: event["data"]["reason"] for kind, event in frames
               if kind == "progress" and event["stage"] == "stage_skipped"}
    assert skipped["self_tests"] == NO_RUN
    assert sandbox.paths == []
