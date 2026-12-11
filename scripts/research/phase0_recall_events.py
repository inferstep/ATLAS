"""Read Phase 0 work requests as user and turn events for the context replay, and count the needs.

Usage: python3 phase0_recall_events.py --self-check
       python3 phase0_recall_events.py --count RECORD_FOLDER
"""
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys

from client_results import add_calls, arguments, reply_calls, reply_messages, user_kind, work_requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import failed_call, result_text

CALLS_WITH_NO_RESULT = "calls with no result"
CUT_LAST_REPLIES = "cut last replies with no event"


def user_messages(messages, seen):
    """Count each task once, even when the client repeats or compacts history."""
    visible = Counter()
    for message in messages:
        if message["role"] != "user":
            continue
        text = result_text(message)
        if user_kind(text) != "user":
            continue
        visible[text] += 1
        if visible[text] > seen[text]:
            yield "user", text
    seen |= visible


def checkpoints(messages):
    """The checkpoint texts of one work request. A client that compacts its history starts from one."""
    texts = [result_text(m) for m in messages if m["role"] == "user"]
    return {text for text in texts if user_kind(text) == "checkpoint"}


def tool_result(messages, call_id):
    """The text of the result of a call in these messages, or None when they hold no result for it."""
    for message in messages:
        if message["role"] == "tool" and message["tool_call_id"] == call_id:
            return result_text(message)
    return None


def call_output(call_id, sent, later, gaps):
    """The result of a delivered tool call. `sent` holds the messages of the request that got the call;
    `later` holds the messages of each later work request, nearest first."""
    if not call_id or not later:
        raise ValueError("A delivered tool call has no matching result in the next work request")
    text = tool_result(later[0], call_id)
    if text is not None:
        return text
    calls = [call for message in later[0] for call in message.get("tool_calls") or []]
    # A missing result is compaction only if the next request omits the call and has a checkpoint
    # that the request of the call did not have. Otherwise the log dropped the result.
    if any(call.get("id") == call_id for call in calls) or not checkpoints(later[0]) - checkpoints(sent):
        raise ValueError("A delivered tool call has no matching result in the next work request")
    for messages in later[1:]:
        text = tool_result(messages, call_id)
        if text is not None:
            return text
    # The client compacted the history after the call: no request shows the call with its result.
    gaps[CALLS_WITH_NO_RESULT] += 1
    return ""


def turn_calls(reply, sent, later, gaps):
    chunks = []
    calls = {}
    for choice, message in reply_messages(reply):
        if choice != 0:
            raise ValueError("Expected one model output per work request")
        chunks.append(result_text(message))
        add_calls(choice, message, calls)
    if not calls:
        text = "".join(chunks)
        if not text:
            return []
        return [{"tool": "text", "input": {"text": text}, "output": "", "failed": False}]
    turn = []
    for key in sorted(calls):
        call = calls[key]
        tool = call["function"]["name"]
        output = call_output(call["id"], sent, later, gaps)
        turn.append({"tool": tool, "input": arguments(call), "output": output, "failed": failed_call(tool, output)})
    return turn


def session_events(work, messages_sent):
    """The events of one session, and how many times each gap of the records occurred."""
    if not work or len({r["session"] for r in work}) != 1 or not work[0]["session"]:
        raise ValueError("Expected work requests from one client session")
    seen = Counter()
    events = []
    gaps = Counter()
    for i, request in enumerate(work):
        events.extend(user_messages(request["body"]["messages"], seen))
        if request.get("refused") or request.get("withheld") or request.get("unfinished"):
            continue
        later = [later_request["body"]["messages"] for later_request in work[i + 1:]]
        if not later and request.get("finish_reason") == "length" and reply_calls(request["reply"]):
            # The length limit cut the last reply inside a tool call. The call is not complete and has no result.
            gaps[CUT_LAST_REPLIES] += 1
            continue
        calls = turn_calls(request["reply"], request["body"]["messages"], later, gaps)
        if calls:
            events.append(("turn", calls))
    if sum(seen.values()) != messages_sent:
        raise ValueError("The recorded user tasks differ from the number of messages the harness sent")
    return events, gaps


def load_runs(folder):
    seen = set()
    with (folder / "runs.jsonl").open(encoding="utf-8") as rows:
        for line in rows:
            row = json.loads(line)
            run = row["run"]
            path = Path("requests") / f"{run}.jsonl"
            if not run or Path(run).name != run or path != Path(row["requests_file"]):
                raise ValueError("Unexpected request file for this run")
            if run in seen:
                raise ValueError("Duplicate run in the record set")
            seen.add(run)
            events, gaps = session_events(work_requests(folder / path), row["messages_sent"])
            yield row, events, gaps


def names_in(text):
    """The identifiers with structure: 6 characters or more, in camelCase or snake_case."""
    found = set()
    for word in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text):
        if len(word) >= 6 and ("_" in word.strip("_") or re.search(r"[a-z][A-Z]", word)):
            found.add(word)
    return found


def make_item(call):
    given = call["input"]
    path = given.get("path") or given.get("filePath") or ""
    new_text = given.get("content") or given.get("newString") or ""
    other = " ".join(str(given.get(key, "")) for key in ("command", "pattern", "oldString", "url", "query", "text"))
    return {
        "tool": call["tool"], "path": path,
        "used": f"{path}\n{new_text}\n{other}",                       # what the model wrote in this call
        "text": f"{call['tool']} {path}\n{other}\n{new_text}\n{call['output']}",
    }


def needs(events):
    """The need rule of the context replay. For each turn: the names in its tool calls that occur earlier in the transcript."""
    history = ""
    for kind, payload in events:
        if kind == "user":
            history += "\n" + payload
            continue
        items = [make_item(call) for call in payload]
        used = set()
        for item in items:
            if item["tool"] != "text":
                used |= names_in(item["used"])
                used |= {os.path.basename(item["path"])} - {""}
        yield {name for name in used if name in history}
        history += "\n" + "\n".join(item["text"] for item in items)


def count(folder):
    """The numbers of a record folder that the reports of the context replay give."""
    totals = dict.fromkeys((
        "runs", "sessions with 3 or more observed tasks", "sessions with a delivered reply to task 3",
        "observed tasks", "needs", CUT_LAST_REPLIES, CALLS_WITH_NO_RESULT), 0)
    for _, events, gaps in load_runs(folder):
        tasks = [position for position, (kind, _) in enumerate(events) if kind == "user"]
        totals["runs"] += 1
        totals["sessions with 3 or more observed tasks"] += len(tasks) >= 3
        after_task_3 = tasks[2] + 1 if len(tasks) >= 3 else len(events)
        totals["sessions with a delivered reply to task 3"] += after_task_3 < len(events) and events[after_task_3][0] == "turn"
        totals["observed tasks"] += len(tasks)
        totals["needs"] += sum(len(names) for names in needs(events))
        for gap, times in gaps.items():
            totals[gap] += times
    return totals


def self_check():
    follow_up = "Give its color."
    first_task = "Read the sample."
    user = {"role": "user", "content": first_task}
    call = {"id": "read-1", "function": {"name": "read", "arguments": '{"path":"sample"}'}}
    first = {"session": "one", "body": {"messages": [user]},
             "reply": json.dumps({"choices": [{"message": {"tool_calls": [call]}}]})}
    history = [user, {"role": "assistant", "tool_calls": [call]},
               {"role": "tool", "tool_call_id": "read-1", "content": "blue"},
               {"role": "user", "content": "Your last response hit the output token limit."},
               {"role": "user", "content": follow_up}]
    second = {"session": "one", "body": {"messages": history},
              "reply": 'data: {"choices":[{"delta":{"content":"Bl"}}]}\n'
                       'data: {"choices":[{"delta":{"content":"ue."}}]}\ndata: [DONE]'}
    read_turn = ("turn", [{"tool": "read", "input": {"path": "sample"}, "output": "blue", "failed": False}])
    assert session_events([first, second], 2) == ([
        ("user", first_task),
        read_turn,
        ("user", follow_up),
        ("turn", [{"tool": "text", "input": {"text": "Blue."}, "output": "", "failed": False}]),
    ], Counter())
    assert session_events([first, dict(second, withheld=True)], 2)[0][-1] == ("user", follow_up)

    # (a) The length limit cut the last reply inside a tool call: no turn event, no error.
    cut = dict(first, finish_reason="length")
    assert session_events([cut], 1) == ([("user", first_task)], Counter({CUT_LAST_REPLIES: 1}))

    # (b) The client compacted the history after the call: the next request holds no call and no result.
    checkpoint = {"role": "user", "content": "<conversation-checkpoint>The sample was read."}
    compacted = dict(second, body={"messages": [checkpoint]})
    no_result = ("turn", [dict(read_turn[1][0], output="")])
    events, gaps = session_events([first, compacted], 1)
    assert events[1] == no_result
    assert gaps == Counter({CALLS_WITH_NO_RESULT: 1})
    # A later request has the result: the turn keeps it.
    events, gaps = session_events([first, compacted, second], 2)
    assert events[1] == read_turn
    assert not gaps

    # (c) Each other delivered call with no result is an error: the last reply is complete,
    # or the next request holds the call with no result, or it has no new checkpoint.
    call_only = dict(second, body={"messages": [user, history[1]]})
    no_checkpoint = dict(second, body={"messages": [user]})
    old_checkpoint_call = dict(first, body={"messages": [checkpoint]})
    old_checkpoint_next = dict(second, body={"messages": [checkpoint]})
    for work in (
        [first],
        [first, call_only],
        [first, no_checkpoint],
        [old_checkpoint_call, old_checkpoint_next],
    ):
        try:
            session_events(work, 1)
        except ValueError as error:
            assert "no matching result" in str(error)
        else:
            raise AssertionError("A delivered call with no result must stop the loader")

    # The need rule: a name in a tool call is a need when it occurs earlier in the transcript.
    assert names_in("call getUserName(x) in text_utils and ok") == {"getUserName", "text_utils"}
    shell = {"tool": "shell", "input": {"command": "grep parse_row notes.txt"}, "output": "", "failed": False}
    read = {"tool": "read", "input": {"path": "src/notes.txt"}, "output": "", "failed": False}
    session = [("user", "Fix parse_row."), ("turn", [shell]), ("turn", [read]), ("turn", [dict(shell, tool="text")])]
    assert list(needs(session)) == [{"parse_row"}, {"notes.txt"}, set()]


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        self_check()
        print("Phase 0 recall loader self-check passed")
    elif len(sys.argv) == 3 and sys.argv[1] == "--count":
        for name, number in count(Path(sys.argv[2])).items():
            print(f"{name}: {number}")
    else:
        sys.exit(__doc__)
