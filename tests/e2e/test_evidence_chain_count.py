"""scripts/research/evidence_chain_count.py on made-up transcripts of one run. No test uses a model or a private record."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import evidence_chain_count as chain

EDIT = ("edit", {"path": "sky.py", "oldString": "red", "newString": "blue"}, "Edited sky.py (1 replacement)")


def shell(command, text):
    return "shell", {"command": command}, text


def requests_of(*steps):
    """Give the work requests of a run. A text is a user message that the final reply "Done." answers.
    Each (tool, arguments, result) after it is one tool call of the model, with the identifiers c0, c1 and so on."""
    requests, messages = [], []

    def send(message, finish_reason):
        reply = json.dumps({"choices": [{"message": message, "finish_reason": finish_reason}]})
        requests.append({"body": {"messages": list(messages)}, "reply": reply, "finish_reason": finish_reason})
        messages.append(message)

    calls = 0
    for step in steps:
        if isinstance(step, str):
            if messages:
                send({"role": "assistant", "content": "Done."}, "stop")
            messages.append({"role": "user", "content": step})
            continue
        tool, arguments, result = step
        call = {"id": f"c{calls}", "function": {"name": tool, "arguments": json.dumps(arguments)}}
        send({"role": "assistant", "tool_calls": [call]}, "tool_calls")
        messages.append({"role": "tool", "tool_call_id": f"c{calls}", "content": result})
        calls += 1
    send({"role": "assistant", "content": "Done."}, "stop")
    return requests


def test_claim_after_a_meaningful_result():
    requests = requests_of("Make the sky blue.", EDIT, shell("pytest -q", "1 passed in 0.01s"))

    counts = chain.count_run(chain.read_turns(requests, {"c1": "C2"}))

    assert counts["claims"] == 1
    assert counts["claims after a meaningful result"] == 1
    assert counts["claims after a collected test"] == 1
    assert counts["runs with a meaningful result before the first claim"] == 1
    assert counts["turns with a change, no test command after the last change"] == 0
    assert counts["runs with a failed check"] == 0


def test_claim_after_a_result_that_collected_no_test():
    requests = requests_of("Make the sky blue.", EDIT, shell("pytest -q", "no tests ran in 0.01s\nExit code: 5"))

    counts = chain.count_run(chain.read_turns(requests, {"c1": "C6"}))

    assert counts["claims"] == 1
    assert counts["claims after a collected test"] == 0
    assert counts["test results with no collected test"] == 1
    assert counts["turns with a change, no test command after the last change"] == 0
    assert counts["turns with a failed check"] == 0


def test_a_test_before_the_last_change_does_not_follow_the_work():
    requests = requests_of("Make the sky blue.", EDIT, shell("pytest -q", "1 passed in 0.01s"), EDIT)

    counts = chain.count_run(chain.read_turns(requests, {"c1": "C2"}))

    assert counts["claims"] == 1
    assert counts["claims after a meaningful result"] == 0
    assert counts["turns with a change, no test command after the last change"] == 1
    # The run still has a meaningful result before its first claim.
    assert counts["runs with a meaningful result before the first claim"] == 1


def test_turn_with_no_change_has_no_claim_and_no_failed_check():
    requests = requests_of("Run the tests.", shell("pytest -q", "1 failed in 0.01s\nExit code: 1"))

    counts = chain.count_run(chain.read_turns(requests, {"c0": "C1"}))

    assert counts["turns"] == 1
    assert counts["turns with a change"] == 0
    assert counts["claims"] == 0
    assert counts["runs with no completion claim"] == 1
    assert counts["turns with a failed check"] == 0


def test_failed_test_after_a_change_is_a_failed_check_of_its_turn_only():
    requests = requests_of("Make the sky blue.", EDIT, shell("pytest -q", "1 failed in 0.01s\nExit code: 1"),
                           "Make the sea green.", EDIT)

    counts = chain.count_run(chain.read_turns(requests, {"c1": "C1"}))

    assert counts["turns with a change"] == 2
    assert counts["turns with a failed check"] == 1
    assert counts["runs with a failed check"] == 1
    assert counts["claims after a collected test"] == 1
    assert counts["claims after a meaningful result"] == 0
    assert counts["turns with a change, no test command after the last change"] == 1


def test_rows_of_the_client_start_no_turn_and_a_summary_is_no_claim():
    edit = {"id": "c0", "function": {"name": "edit", "arguments": json.dumps(EDIT[1])}}
    after_edit = [
        {"role": "user", "content": "Make the sky blue."},
        {"role": "assistant", "tool_calls": [edit]},
        {"role": "tool", "tool_call_id": "c0", "content": EDIT[2]},
    ]
    reply = json.dumps({"choices": [{"message": {"content": "A text."}, "finish_reason": "stop"}]})

    def turns_after(row):
        messages = [*after_edit, {"role": "user", "content": row}]
        return chain.read_turns([
            {"body": {"messages": after_edit[:1]}, "reply": reply, "finish_reason": "length"},
            {"body": {"messages": messages}, "reply": reply, "finish_reason": "stop"}], {})

    assert [turn.claim for turn in turns_after("Your last response hit the output token limit.")] == [True]
    assert [turn.claim for turn in turns_after("<system-update>A file changed.")] == [True]
    assert [turn.claim for turn in turns_after("You MUST summarize the conversation.")] == [False]


@pytest.mark.parametrize(("command", "text", "failed"), [
    ("cd app; python3 -m pytest -q 2>&1", "1 failed\nExit code: 1", True),
    ("pytest -q && echo ok", "1 failed\nExit code: 1", True),
    ('python3 -c "import sky; assert sky.color() == 4"', "AssertionError\nExit code: 1", True),
    ("python3 - <<'EOF'\nimport sky\nassert sky.color() == 4\nEOF", "AssertionError\nExit code: 1", True),
    ("pytest -q | grep passed", "\nExit code: 1", False),
    ("pytest -q; ls missing", "1 passed\nExit code: 2", False),
    ("pytest -q", "1 failed", False),
    ("pytest -q", "1 passed\nExit code: 0", False),
])
def test_only_the_status_of_the_test_itself_makes_a_failure(command, text, failed):
    assert chain.read_test(command, text, "C2").failed is failed
