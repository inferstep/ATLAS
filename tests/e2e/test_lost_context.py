"""What masking, form repairs and client summaries leave out, on invented requests."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import lost_context
from pair_first_difference import REPAIR_START

TASK = {"role": "user", "content": "Repair the broken parser of the tool.\nKeep the public names as they are."}
FAILED_TEST = {"role": "tool", "content": "1 failed"}
REMOVED = {"role": "tool", "content": lost_context.REMOVED_RESULT + "test]"}


def thought(text):
    return {"role": "assistant", "content": "", "reasoning_content": text}


def request(*messages, **fields):
    return {"body": {"messages": list(messages)}, **fields}


def reply(text, prompt_ms=0, prompt_n=0):
    return json.dumps({
        "choices": [{"message": {"content": text}}],
        "timings": {"prompt_ms": prompt_ms, "prompt_n": prompt_n, "predicted_ms": 0},
    })


def test_masking_removes_the_newest_failed_test():
    client = request(TASK, thought("plan\nATLAS: generating, 15 s\n"), FAILED_TEST)
    engine = request(TASK, thought("plan"), REMOVED)

    found = lost_context.masking_losses(client, engine)

    assert found == {
        "masking: an earlier result is removed": 1,
        "masking: the newest test result is a failure, and it is removed": 1,
    }


def test_the_message_after_a_cut_reply_hides_the_reasoning():
    after_cut = {"role": "user", "content": "Your last response hit the output token limit. Continue."}

    assert sum(lost_context.cut_reply_losses([TASK, thought("plan"), after_cut]).values()) == 1
    assert sum(lost_context.cut_reply_losses([TASK, thought("plan"), FAILED_TEST]).values()) == 0


def test_a_client_summary_keeps_one_line_of_the_task():
    summarize = {"role": "user", "content": "You MUST summarize the conversation"}
    checkpoint = {
        "role": "user",
        "content": "<conversation-checkpoint>Keep the public names as they are.</conversation-checkpoint>",
    }

    found = lost_context.summary_losses([request(TASK, FAILED_TEST, summarize), request(checkpoint)])

    assert +found == {
        "summary: client summaries in use": 1,
        "summary: an earlier result is not in the next request": 1,
        "summary: the newest test result is a failure, and it is not in the next request": 1,
        "summary: the task message is not in the next request, and the summary has some lines of it": 1,
    }


def test_a_repair_hides_the_reasoning_of_the_open_turn():
    first = request(TASK, thought("plan"), FAILED_TEST, status=200, reply=reply(""))
    repair = request(
        TASK, thought("plan"), FAILED_TEST, {"role": "user", "content": REPAIR_START}, status=200, reply=reply("done")
    )
    client = request(TASK, thought("plan"), FAILED_TEST, status=200, reply=reply("done"))

    found = lost_context.repair_counts(client, [first, repair], ["empty"])

    assert +found == {
        "repair: calls": 1,
        "repair: reached the engine": 1,
        "repair: hides the reasoning of the open turn": 1,
        "repair: reached the engine and hides the reasoning of the open turn": 1,
        "repair: the client got the repaired reply": 1,
        "repair: failed check empty": 1,
    }


def test_reading_cost_of_a_masked_call():
    """The second call adds 100 new tokens, but the engine reads 500 tokens in 1 second."""
    first = request(
        TASK, status=200, finish_reason="tool_calls", prompt_tokens=20000, completion_tokens=50, reply=reply("")
    )
    second = request(TASK, FAILED_TEST, status=200, prompt_tokens=9000, reply=reply("", prompt_ms=1000, prompt_n=500))
    owner = request(TASK, FAILED_TEST, request_id="r2")

    found = lost_context.reading_costs(
        [(request(TASK), first), (owner, second)], {"r2": {"masked_results": "2", "original": "20150"}}
    )

    assert found["masked: matched", "new"] == 100
    assert found["masked: matched", "extra_ms"] == 800
