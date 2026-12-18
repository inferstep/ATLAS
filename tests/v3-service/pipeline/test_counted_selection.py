"""Which candidate a counted request delivers when its candidates differ.

A counted request is a V3 request with first_reply or turn. V3 counts its
model calls and does not call the lens. A hard first reply and a candidates
turn get 3 candidates. The selection removes each candidate that fails the
parse check ("not checked" is no failure) and takes the lowest index, the
order of creation.

The real V3 service and the fake engine of test_stage_switches.py. The
constraint sets of the fake PlanSearch are "read every line", "keep a running
total" and "print once at the end", in this order. The code request of each
plan holds its constraint set, so the fake engine chooses each reply from the
request text, not from the order of the calls. PlanSearch returns its
candidates in the order of the constraint sets: candidate 1 comes from the
first set.
"""
import test_stage_switches

FakeEngine = test_stage_switches.FakeEngine
post_generate = test_stage_switches.post_generate
# The flow fixture of test_stage_switches.py. Pytest finds a fixture by its name in this module.
flow = test_stage_switches.flow

NO_PARSE_PY = "total = = 1\n"


def allocated(frames):
    """The data of the phase2_allocated event of the stream."""
    [event] = [event for kind, event in frames if kind == "progress" and event["stage"] == "phase2_allocated"]
    return event["data"]


def test_a_hard_first_reply_delivers_the_first_new_candidate(flow, monkeypatch):
    body = {"file_path": "solution.py", "user_message": "Print the total.",
            "first_reply": {"code": NO_PARSE_PY, "gates_passed": True}}
    monkeypatch.setattr(FakeEngine, "code_for", {"read every line": "print(1)\n",
                                                 "keep a running total": "print(2)\n"})

    frames = post_generate(flow.url, body)
    kind, response = frames[-1]

    assert kind == "result"
    assert (allocated(frames)["k"], allocated(frames)["reason"]) == (3, "the first reply is hard")
    assert response["code"] == "print(1)\n"


def test_a_first_new_candidate_that_does_not_parse_is_passed_over(flow, monkeypatch):
    body = {"file_path": "solution.py", "user_message": "Print the total.",
            "first_reply": {"code": NO_PARSE_PY, "gates_passed": True}}
    monkeypatch.setattr(FakeEngine, "code_for", {"read every line": NO_PARSE_PY,
                                                 "keep a running total": "print(2)\n"})

    frames = post_generate(flow.url, body)
    kind, response = frames[-1]

    assert kind == "result"
    assert (allocated(frames)["k"], allocated(frames)["reason"]) == (3, "the first reply is hard")
    assert response["code"] == "print(2)\n"


def test_a_candidates_turn_delivers_the_first_new_candidate_as_not_checked(flow, monkeypatch):
    body = {"file_path": "app.js", "user_message": "Print 6.",
            "turn": {"start_stage": "candidates", "failures": [{"code": "console.log(5);\n", "error": "wrong"}]}}
    monkeypatch.setattr(FakeEngine, "code_for", {"read every line": "console.log(6);\n",
                                                 "keep a running total": "console.log(3 + 3);\n",
                                                 "print once at the end": "console.log(2 * 3);\n"})

    kind, response = post_generate(flow.url, body)[-1]

    assert kind == "result"
    assert response["code"] == "console.log(6);\n"
    assert response["verification_evidence"] == [
        {"verifier": "parse_check", "status": "not_checked", "executed": False, "stderr": ""}]

