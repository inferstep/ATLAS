"""Prototype of the response gates of ATLAS 4.0 (plan Part 3, section 3.10). Throwaway experiment code.

The gates run on each reply, before and after the V3 pipeline. v3_turn.py sends a write turn through V3.

For one reply of the model:
1. Check each tool call, in order (the gates below).
2. If a check fails, ask the model again: the model gets its reply and the exact error.
3. Deliver the first reply that passes each check. If none passes, deliver the reply with the fewest errors.
   The client then runs the tool, and its real result decides.

The gates never block a call. They only cause one more model call.
"""
import ast
import json
import re

# The client profile: the names that this client uses. No other code in this file names a client.
PROFILE = {
    "read": "read", "write": "write", "edit": "edit",
    "path": "path", "content": "content", "old": "oldString", "new": "newString", "replace_all": "replaceAll",
    "read_result": re.compile(r"^Read file .*, lines 1-\d+\n"),      # a complete read starts at line 1
    "line_number": re.compile(r"^\d+: ", re.MULTILINE),
}


def arguments_of(call):
    try:
        arguments = json.loads(call["function"]["arguments"] or "{}")
    except ValueError as error:
        return None, f"The arguments are not valid JSON: {error}"
    if not isinstance(arguments, dict):
        return None, "The arguments must be one JSON object."
    return arguments, None


def known_files(messages):
    """The text of each file that the transcript shows completely: path -> text.

    shortcut: a shell command can change a file, and this function does not see that.
    The product marks such a file as stale (plan Part 3, section 3.6).
    """
    files, calls = {}, {}
    for message in messages:
        for call in message.get("tool_calls") or []:
            calls[call["id"]] = call
        if message.get("role") != "tool" or message.get("tool_call_id") not in calls:
            continue
        call = calls[message["tool_call_id"]]
        arguments, error = arguments_of(call)
        if error or PROFILE["path"] not in arguments:
            continue
        name, path, result = call["function"]["name"], arguments[PROFILE["path"]], str(message.get("content"))
        if name == PROFILE["read"] and "offset" not in arguments and PROFILE["read_result"].match(result):
            files[path] = PROFILE["line_number"].sub("", result.split("\n", 1)[1])
        elif name in (PROFILE["write"], PROFILE["edit"]):
            text, error = text_after(name, arguments, files)
            if error or text is None:
                files.pop(path, None)                # the transcript does not show the file text any more
            else:
                files[path] = text
    return files


def text_after(name, arguments, files):
    """The file text after a write or an edit: (text, error). The text is None when the file is not known."""
    path = arguments[PROFILE["path"]]
    if name == PROFILE["write"]:
        return arguments[PROFILE["content"]], None
    if path not in files:
        return None, None
    old, count = arguments[PROFILE["old"]], files[path].count(arguments[PROFILE["old"]])
    if count == 0:
        return None, f"{PROFILE['old']} does not occur in {path}. Copy the text from the file exactly, or read the file again."
    if count > 1 and not arguments.get(PROFILE["replace_all"]):
        return None, f"{PROFILE['old']} occurs {count} times in {path}. Give more lines around it, so that it occurs one time."
    return files[path].replace(old, arguments[PROFILE["new"]]), None


def check_call(call, tools, files):
    """One tool call: the error text, or None. A write or an edit that passes changes `files`."""
    name = call["function"]["name"]
    schema = next((tool["function"] for tool in tools if tool["function"]["name"] == name), None)
    if schema is None:
        return f'The tool "{name}" does not exist. The tools are: {", ".join(tool["function"]["name"] for tool in tools)}.'
    arguments, error = arguments_of(call)
    if error:
        return error
    for required in schema.get("parameters", {}).get("required", []):
        if required not in arguments:
            return f'The argument "{required}" of the tool "{name}" is missing.'
    if name not in (PROFILE["write"], PROFILE["edit"]):
        return None
    text, error = text_after(name, arguments, files)
    if error:
        return error
    if text is None:
        return None
    path = arguments[PROFILE["path"]]
    if path.endswith(".py"):
        # shortcut: Python only, with the parser of this process. The product uses the route /syntax-check of the sandbox.
        try:
            ast.parse(text)
        except SyntaxError as syntax:
            return f"After this call, {path} has a syntax error in line {syntax.lineno}: {syntax.msg}."
    files[path] = text
    return None


def check_reply(answer, tools, files):
    """Each call of one reply, in order: [(call id, error)] for the calls that fail. Call n + 1 sees the text after call n."""
    files = dict(files)
    message = answer["choices"][0]["message"]
    checked = [(call["id"], check_call(call, tools, files)) for call in message.get("tool_calls") or []]
    return [(call_id, error) for call_id, error in checked if error]


def repair_request(request, answer, errors):
    """The request, with the failed reply and one tool result for each call. A failed call gets its exact error."""
    message = answer["choices"][0]["message"]
    reasons = dict(errors)
    results = [{"role": "tool", "tool_call_id": call["id"],
                "content": ("Not run. " + reasons[call["id"]]) if call["id"] in reasons
                else "Not run, because another call of this reply has an error. Send it again."}
               for call in message["tool_calls"]]
    reply = {"role": "assistant", "content": message.get("content") or "", "tool_calls": message["tool_calls"]}
    return dict(request, messages=request["messages"] + [reply] + results)


def run_turn(request, answer, call_engine, repairs=2):
    """Check the first reply. On an error, ask for a repair. Return (the reply to deliver, the record of the turn)."""
    files = known_files(request["messages"])
    tools = request.get("tools") or []
    replies, errors = [answer], [check_reply(answer, tools, files)]
    while errors[-1] and len(replies) <= repairs:
        replies.append(call_engine(repair_request(request, replies[-1], errors[-1])))
        errors.append(check_reply(replies[-1], tools, files))
    delivered = min(range(len(replies)), key=lambda index: len(errors[index]))     # the first of the best
    record = {"known_files": sorted(files), "errors": errors, "model_calls": len(replies), "delivered": delivered}
    return replies[delivered], record
