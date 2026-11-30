"""Flow test of flow.py with a scripted engine. Each case puts one known defect into a reply of the "model"
and checks the signal: the gate fires, the next model call holds the exact error, and the correct reply is delivered.

Run: python3 flow_check.py
"""
import json

import flow

TOOLS = [{"type": "function", "function": {"name": name, "parameters": {"type": "object", "required": required}}}
         for name, required in (("read", ["path"]), ("write", ["path", "content"]),
                                ("edit", ["path", "oldString", "newString"]), ("shell", ["command"]))]


def call(call_id, name, **arguments):
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


def reply(*calls):
    return {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": list(calls)}}]}


def engine(*scripted):
    """An engine that gives the scripted replies in order, and keeps each request that it gets."""
    replies, requests = list(scripted), []

    def call_engine(request):
        requests.append(request)
        return replies.pop(0)
    return call_engine, requests


# The transcript: the model read a.py. The client returned the complete file.
REQUEST = {"tools": TOOLS, "messages": [
    {"role": "user", "content": "fix the bug"},
    {"role": "assistant", "content": "", "tool_calls": [call("c1", "read", path="a.py")]},
    {"role": "tool", "tool_call_id": "c1", "content": "Read file /w/a.py, lines 1-2\n1: def add(a, b):\n2:     return a - b"},
]}
assert flow.known_files(REQUEST["messages"]) == {"a.py": "def add(a, b):\n    return a - b"}

good = reply(call("g", "edit", path="a.py", oldString="a - b", newString="a + b"))
wrong_anchor = reply(call("w", "edit", path="a.py", oldString="a  -  b", newString="a + b"))
syntax_error = reply(call("s", "write", path="b.py", content="def f(:\n    pass\n"))

# 1. A correct edit: no more model call, and the reply is delivered as it is.
call_engine, requests = engine()
delivered, record = flow.run_turn(REQUEST, good, call_engine)
assert delivered is good and requests == [] and record["model_calls"] == 1 and record["errors"] == [[]]

# 2. An edit with a wrong anchor: the gate fires, the repair request holds the exact error, the repaired reply is delivered.
call_engine, requests = engine(good)
delivered, record = flow.run_turn(REQUEST, wrong_anchor, call_engine)
assert delivered is good and record["delivered"] == 1 and record["model_calls"] == 2
assert "oldString does not occur in a.py" in record["errors"][0][0][1]
assert requests[0]["messages"][-2]["tool_calls"][0]["id"] == "w"
assert requests[0]["messages"][-1] == {"role": "tool", "tool_call_id": "w", "content": "Not run. " + record["errors"][0][0][1]}

# 3. A Python file with a syntax error, and each repair has the same error: 2 repairs, then the first reply is delivered.
call_engine, requests = engine(syntax_error, syntax_error)
delivered, record = flow.run_turn(REQUEST, syntax_error, call_engine)
assert delivered is syntax_error and record["delivered"] == 0 and record["model_calls"] == 3 and len(requests) == 2
assert "b.py has a syntax error in line 1" in record["errors"][0][0][1]

# 4. A tool that does not exist, a missing argument, and arguments that are not JSON.
assert 'The tool "patch" does not exist' in flow.check_call(call("x", "patch", path="a.py"), TOOLS, {})
assert flow.check_call(call("x", "edit", path="a.py", oldString="a"), TOOLS, {}) == 'The argument "newString" of the tool "edit" is missing.'
broken = {"id": "x", "type": "function", "function": {"name": "read", "arguments": '{"path": "a.py"'}}
assert flow.check_call(broken, TOOLS, {}).startswith("The arguments are not valid JSON")

# 5. Two calls in one reply: the second call is checked against the file text after the first call.
two = reply(call("t1", "write", path="c.py", content="x = 1\n"), call("t2", "edit", path="c.py", oldString="x = 1", newString="x = 2"))
assert flow.check_reply(two, TOOLS, {}) == []
stale = reply(call("t1", "write", path="c.py", content="x = 1\n"), call("t2", "edit", path="c.py", oldString="y = 1", newString="y = 2"))
assert [call_id for call_id, _ in flow.check_reply(stale, TOOLS, {})] == ["t2"]

# 6. An anchor that occurs two times fails. With replaceAll it passes.
twice = {"d.py": "a = 1\na = 1\n"}
assert "occurs 2 times" in flow.check_call(call("x", "edit", path="d.py", oldString="a = 1", newString="b = 1"), TOOLS, dict(twice))
assert flow.check_call(call("x", "edit", path="d.py", oldString="a = 1", newString="b = 1", replaceAll=True), TOOLS, dict(twice)) is None

# 7. A file that the transcript does not show: the edit gate does not fire.
assert flow.check_call(call("x", "edit", path="unknown.py", oldString="a", newString="b"), TOOLS, {}) is None

# 8. A file that an edit without a match touched is not known after that: no gate fires on a guess.
after_bad_edit = REQUEST["messages"] + [
    {"role": "assistant", "content": "", "tool_calls": [call("c2", "edit", path="a.py", oldString="zzz", newString="y")]},
    {"role": "tool", "tool_call_id": "c2", "content": "Edited a.py (1 replacement)"}]
assert flow.known_files(after_bad_edit) == {}

# 9. A reply with text and no tool call passes.
text_only = {"choices": [{"message": {"role": "assistant", "content": "Done."}}]}
assert flow.run_turn(REQUEST, text_only, engine()[0])[1]["errors"] == [[]]

print("flow_check: 9 cases pass")
