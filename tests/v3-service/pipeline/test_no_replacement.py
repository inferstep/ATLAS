"""No replacement through POST /v3/generate: a request with first_reply
never gets the old file (baseline_code) back as its answer.

The real V3 service and the fake engine of test_stage_switches.py. Each
test seeds one check that passes the old file and fails the edit with a
known error text. The fake engine replies with the edit, so no generated
candidate passes. PR-CoT, the repair stage, must get that error text.
"""
import adapters
import scoring
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

TASK = "Print the total of the numbers on stdin."
ORIGINAL_PY = "import sys\nprint(sum(int(x) for x in sys.stdin.read().split()))\n"
EDIT_PY = "import sys\ntotal = sum(int(x) for x in sys.stdin.read().split())\nprint(totl)\n"
TRACEBACK = ('Traceback (most recent call last):\n  File "solution.py", line 3, in <module>\n'
             "    print(totl)\nNameError: name 'totl' is not defined\n")
ORIGINAL_CSS = "body { color: red; }\n"
EDIT_CSS = "body { color: red; \n"
CSS_ERROR = "theme.css:1: unclosed block: expected '}' before end of file"
# The edit, below its deliver threshold: it does not leave at once.
FIRST_REPLY_PY = {"code": EDIT_PY, "gates_passed": True, "score": -2.0, "deliver_threshold": -1.0}


class SeededSandbox:
    """Passes the old Python file and fails the edit with TRACEBACK."""

    def __init__(self, project_files=None):
        pass

    def __call__(self, code, test_input="", **_):
        if code == ORIGINAL_PY:
            return True, "6\n", ""
        if code == EDIT_PY:
            return False, "", TRACEBACK
        return False, "", "boom"


def pr_cot_prompts():
    """The user text of each PR-CoT request that shows a failing candidate."""
    return [r["user"] for r in FakeEngine.requests
            if r["stage"] == "pr_cot" and "Code that FAILED:" in r["user"]]


def test_an_early_incumbent_win_becomes_no_replacement(flow, monkeypatch):
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "interactive")
    monkeypatch.setattr(scoring, "smoke_compile_check",
                        lambda code, sandbox, language=None, filename="":
                        (True, "ok", "") if code == ORIGINAL_CSS else (False, "", CSS_ERROR))
    FakeEngine.code = EDIT_CSS
    first_reply = {"code": EDIT_CSS, "gates_passed": True, "score": -2.0, "deliver_threshold": -1.0}

    frames = post_generate(flow.url, {"file_path": "theme.css", "baseline_code": ORIGINAL_CSS,
                                      "user_message": "Make the text red.", "first_reply": first_reply})

    results = [frame for kind, frame in frames if kind == "result"]
    assert len(results) == 1
    response = results[0]
    assert response["phase_solved"] == "no_replacement"
    assert response["passed"] is False
    assert response["code"] == ""
    assert response["evidence"] is None
    assert "no_replacement" in response["evidence_unavailable_reason"]
    assert any(CSS_ERROR in prompt for prompt in pr_cot_prompts())


def test_a_final_pick_of_the_old_file_becomes_no_replacement(flow, monkeypatch):
    monkeypatch.setattr(adapters, "SandboxAdapter", SeededSandbox)
    FakeEngine.code = EDIT_PY

    frames = post_generate(flow.url, {"file_path": "solution.py", "baseline_code": ORIGINAL_PY,
                                      "user_message": TASK, "first_reply": FIRST_REPLY_PY})

    results = [frame for kind, frame in frames if kind == "result"]
    assert len(results) == 1
    response = results[0]
    assert response["phase_solved"] == "no_replacement"
    assert response["passed"] is False
    assert response["code"] == ""
    assert response["evidence"] is None
    assert "no_replacement" in response["evidence_unavailable_reason"]
    assert any(TRACEBACK in prompt for prompt in pr_cot_prompts())


def test_a_caller_without_first_reply_still_gets_the_old_file(flow, monkeypatch):
    monkeypatch.setattr(adapters, "SandboxAdapter", SeededSandbox)
    FakeEngine.code = EDIT_PY

    frames = post_generate(flow.url, {"file_path": "solution.py", "baseline_code": ORIGINAL_PY,
                                      "user_message": TASK})

    kind, response = frames[-1]
    assert kind == "result"
    # The values of the same request at the dev commit before this change.
    assert response["phase_solved"] == "incumbent"
    assert response["passed"] is True
    assert response["code"] == ORIGINAL_PY


def test_a_repair_that_restores_the_old_file_becomes_no_replacement(flow, monkeypatch):
    monkeypatch.setattr(adapters, "SandboxAdapter", SeededSandbox)
    # Only the first reply is a candidate before repair, and each repair gives the old bytes.
    FakeEngine.code = ORIGINAL_PY

    frames = post_generate(flow.url, {"file_path": "solution.py", "baseline_code": ORIGINAL_PY,
                                      "user_message": TASK, "first_reply": FIRST_REPLY_PY,
                                      "stages": {"plansearch": False, "divsampling": False}})

    kind, response = frames[-1]
    assert kind == "result"
    assert response["phase_solved"] == "no_replacement"
    assert response["passed"] is False
    assert response["code"] == ""
    # The repair passed, with the old bytes.
    assert "pr_cot_pass" in [event["stage"] for kind, event in frames if kind == "progress"]
    assert any(TRACEBACK in prompt for prompt in pr_cot_prompts())
