"""scripts/research/evidence_chain_loss_classes.py on made-up records. No test uses a model or a private record."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import evidence_chain_count as chain
import evidence_chain_loss_classes as loss_classes
import evidence_chain_round as chain_round

TYPED = {"role": "user", "content": "Make the sky blue."}
EDIT = {"id": "c1", "function": {"name": "edit", "arguments": '{"path": "sky.py", "oldString": "red", "newString": "blue"}'}}
EDITED = {"role": "tool", "tool_call_id": "c1", "content": "Edited sky.py (1 replacement)"}
PYTEST = {"id": "c2", "function": {"name": "shell", "arguments": '{"command": "pytest -q"}'}}
PASSED = {"role": "tool", "tool_call_id": "c2", "content": "1 passed in 0.01s"}


def calls(*tool_calls):
    return {"role": "assistant", "content": "", "tool_calls": list(tool_calls)}


def run_with(*rows, finish_reason="stop"):
    """A run with one typed message. rows are its tool calls and results. The last reply is a claim when it stops
    after a change. The classifier gives the class C2 to the call c2."""
    reply = json.dumps({"choices": [{"message": {"content": "Done."}, "finish_reason": finish_reason}]})
    first = {"body": {"messages": [TYPED]}, "reply": reply, "finish_reason": "tool_calls"}
    last = {"body": {"messages": [TYPED, *rows]}, "reply": reply, "finish_reason": finish_reason}
    turns = chain.read_turns([first, last], {"c2": "C2"})
    return loss_classes.Summary({}, "false claim", turns, [], {}, False)


def test_a_check_after_the_change_counts_before_the_claim_and_after_the_change():
    run = run_with(calls(EDIT), EDITED, calls(PYTEST), PASSED)

    # Runs, runs with no claim, then started, collected and meaningful for the two places.
    assert loss_classes.check_cells([run]) == [1, 0, "1/1", "1/1", "1/1", "1/1", "1/1", "1/1"]
    assert loss_classes.last_check(run.turns) == "passed test, meaningful"


def test_a_change_after_the_last_check_leaves_no_check_after_the_last_change():
    run = run_with(calls(PYTEST), PASSED, calls(EDIT), EDITED)

    assert loss_classes.check_cells([run]) == [1, 0, "1/1", "1/1", "1/1", "0/1", "0/1", "0/1"]


def test_each_check_of_a_run_with_no_claim_counts_before_the_first_claim():
    run = run_with(calls(EDIT), EDITED, calls(PYTEST), PASSED, finish_reason="length")

    assert loss_classes.check_cells([run]) == [1, 1, "1/1", "1/1", "1/1", "1/1", "1/1", "1/1"]


def test_a_run_with_no_change_is_not_in_the_denominator_after_the_last_change():
    run = run_with()

    assert loss_classes.check_cells([run]) == [1, 1, "0/1", "0/1", "0/1", "0/0", "0/0", "0/0"]
    assert loss_classes.last_check(run.turns) == "none"


def test_a_replaced_repair_shows_the_hidden_check_before_and_after_the_request():
    run = chain_round.Run({"run": "sky-1"}, [], [])
    helped = {"observed": {"outcome": "fail"}, "grade": {"outcome": "pass"}}
    harmed = {"observed": {"outcome": "pass"}, "grade": {"outcome": "fail"}}
    joined = [(run, helped, {"stage": "repair", "outcome": "replaced", "request_id": "A"}),
              (run, harmed, {"stage": "repair", "outcome": "replaced", "request_id": "B"}),
              (run, harmed, {"stage": "repair", "outcome": "kept", "request_id": "C"}),
              (run, {}, {"stage": "work_state", "outcome": "over_budget", "request_id": "D"})]

    actions, acted, repairs = loss_classes.read_actions(joined)

    assert repairs == [("A", ["fail", "pass"]), ("B", ["pass", "fail"])]
    assert loss_classes.HIDDEN_CHECKS["fail", "pass"] == "failed to passed"
    assert loss_classes.HIDDEN_CHECKS["pass", "fail"] == "passed to failed"
    assert actions == {"sky-1": {"repair start", "replaced change"}}
    assert acted == {"A", "B"}


def test_the_first_difference_of_a_pair_is_at_an_action_only_when_the_reply_to_that_request_differs():
    # Each exchange is (request identifier, prompt, reply). The chain changed the request B.
    base = [("1", "p1", "r1"), ("2", "p2", "r2"), ("3", "p3", "r3")]

    def place(*on):
        return loss_classes.first_difference(base, on, acted={"B"})

    assert place(("A", "p1", "r1"), ("B", "p2", "other")) == "at an action of the chain"
    assert place(("A", "p1", "other"), ("B", "p2", "r2")) == "before each action"
    assert place(("A", "p1", "r1"), ("B", "other", "r2")) == "before each action"
    assert place(("A", "p1", "r1"), ("B", "p2", "r2"), ("C", "p3", "other")) == "not decided"


def test_the_form_of_a_test_result_names_the_sign_and_the_place_of_the_code():
    assert loss_classes.command_form('python3 -c "import sky; assert sky.color() == 4"', "") == "runner, inline code"
    assert loss_classes.command_form("pytest -q", "1 passed") == "runner, file or program"


def test_a_status_line_of_the_endpoint_is_no_difference_between_two_replies():
    def exchange(thinking):
        reply = json.dumps({"choices": [{"message": {"reasoning_content": thinking, "content": "Done."}}]})
        return loss_classes.exchange({"status": 200, "body": {"messages": [TYPED]}, "reply": reply})

    first = exchange("\nATLAS: generating (candidate 1), 10 s\nThe sky is red.")

    assert first == exchange("\nATLAS: generating (candidate 1)\nThe sky is red.")
    assert first != exchange("\nATLAS: generating (candidate 1)\nThe sky is green.")
