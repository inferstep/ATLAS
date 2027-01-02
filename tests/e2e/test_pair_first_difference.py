"""The first difference of two runs of a pair, on invented requests."""

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "research"))
import pair_first_difference as pairs

TASK = {"role": "user", "content": "Repair the file."}


def call(*messages, text="done"):
    """One call of the engine with the text of its reply."""
    reply = '{"choices": [{"message": {"content": "%s"}}]}' % text
    return {"status": 200, "reply": reply, "body": {"messages": [TASK, *messages]}}


def thought(text):
    return {"role": "assistant", "content": "", "reasoning_content": text}


def result(text):
    return {"role": "tool", "tool_call_id": "1", "content": text}


@pytest.mark.parametrize(
    ("base", "new", "kind"),
    [
        (call(), call(), "no difference"),
        (call(), call(text="other"), "reply, the requests differ in: nothing"),
        (
            call(thought("plan\n")),
            call(thought("plan"), text="other"),
            "reply, the requests differ in: end white space of returned reasoning",
        ),
        (call(thought("plan\n")), call(thought("plan")), "no difference"),
        (call(thought("plan")), call(thought("another plan")), "request: returned reasoning"),
        (call(result("passed in 1.2 s")), call(result("passed in 1.3 s")), "request: tool result, only digits differ"),
        (call(result("a b")), call(result("b a")), "request: tool result"),
        (call(result("a")), call(result(pairs.REMOVED_RESULT + "a]")), "request: old result removed by masking"),
        (call(TASK), call({"role": "user", "content": pairs.CUT_REASONING}), "request: returned reasoning of a cut reply"),
        (call(), call({"role": "user", "content": pairs.REPAIR_START}), "form repair in one run only"),
    ],
)
def test_first_difference(base, new, kind):
    assert pairs.first_difference([base], [new]) == (kind, 1 if kind == "no difference" else 0)


def test_the_call_identifier_is_no_difference():
    base, new = result("a"), {**result("a"), "tool_call_id": "2"}

    assert pairs.message_difference([base], [new]) is None


def test_seed_correlation():
    equal_pairs = [("t1", True, True), ("t1", False, False)]
    opposite_pairs = [("t2", True, False), ("t2", False, True)]

    assert pairs.seed_correlation(equal_pairs) == 1
    assert pairs.seed_correlation(equal_pairs + opposite_pairs) == 0


def test_slot_and_title_of_a_pair_with_another_first_reply(tmp_path):
    def write_run(name, text, **fields):
        title = {"kind": "call", "call": 1, **call(text="A title")}
        first = {"kind": "call", "call": 2, "prompt_tokens": 9, **call(text=text)}
        first["reply"] = first["reply"][:-1] + ', "timings": {"prompt_n": 9, "prompt_ms": 1, "predicted_ms": 1}}'
        first["body"].update(tools=["read"], **fields)
        path = tmp_path / name
        path.write_text(json.dumps(title) + "\n" + json.dumps(first) + "\n", encoding="utf-8")
        return path

    (kind, position), fields = pairs.compare((write_run("base", "one"), write_run("new", "two", id_slot=1)))

    assert (kind, position) == ("reply, the requests differ in: nothing", 0)
    assert fields[kind, "slot", "none", 1] == 1
    assert fields[kind, "title reply", "", "equal"] == 1
    assert fields["first call", "reused prompt tokens", 0, 0] == 1
