"""scripts/research/context_method_loss_classes.py on made-up records. No test uses a model or a private record."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import context_method_loss_classes as loss_classes

TYPED = ("user", "Make the sky blue.", [])
PACKET = loss_classes.PACKET_START + '\n\nText of the file "sky.py":\n```\nred = 1\nblue = 2\n```\n'


def test_the_first_difference_names_what_differs_first():
    looked = ("assistant", "", [{"name": "shell", "arguments": "{}"}])
    before = ([TYPED], "look")
    off = [before, ([TYPED, looked, ("tool", "sky.py 13:35", [])], "done")]

    def kind(*layer1):
        return loss_classes.first_difference(off, list(layer1))

    assert kind(*off) == "never"
    assert kind(([TYPED], "write")) == "reply to an equal input"
    assert kind(before, ([TYPED, looked, ("tool", "sky.py 13:36", [])], "done")) == "tool result, only digits differ"
    assert kind(before, ([TYPED, looked, ("tool", "no file", [])], "done")) == "tool result"
    assert kind(before, ([("user", PACKET, []), looked, ("tool", "sky.py 13:35", [])], "done")) == "packet"
    assert kind(before, ([("user", "Other", []), looked, ("tool", "sky.py 13:35", [])], "done")) == "other"
    assert kind(before) == "other"


@pytest.mark.parametrize(("result", "newer_calls", "state"), [
    ("Read file sky.py, lines 1-2\n1: red = 1\n2: blue = 2", [], "equal, all lines"),
    ("Read file sky.py, lines 2-2\n2: blue = 2", [], "equal, only some lines read"),
    ("Read file sky.py, lines 1-2\n1: red = 1\n2: blue = 3", [], "not equal, no newer change"),
    ("Read file sky.py, lines 1-2\n1: red = 1\n2: blue = 3",
     [{"name": "edit", "arguments": '{"path": "sky.py"}'}], "not equal, a newer step changed the file"),
    ("Error: no such file", [], "not known"),
])
def test_a_file_read_again_is_compared_with_its_copy_in_the_packet(result, newer_calls, state):
    read = {"id": "c1", "function": {"name": "read", "arguments": '{"path": "/workspace/sky.py"}'}}
    asked = {"kind": "work", "body": {"messages": [{"role": "user", "content": "Go."}]},
             "reply": json.dumps({"choices": [{"message": {"tool_calls": [read]}}]})}
    engine_call = {"kind": "engine_call", "body": {"tools": ["read"], "messages": [
        {"role": "user", "content": PACKET},
        {"role": "assistant", "content": "", "tool_calls": [{"function": call} for call in newer_calls]}]}}
    answered = {"kind": "work", "body": {"messages": [{"role": "tool", "tool_call_id": "c1", "content": result}]}}

    states = loss_classes.files_read_again([asked, engine_call, answered, engine_call])

    assert states == {state: 1}


def test_the_script_stops_when_a_total_is_not_the_published_one():
    with pytest.raises(SystemExit, match="differs from the published one"):
        loss_classes.check_published({"off": [], "layer1": []})
