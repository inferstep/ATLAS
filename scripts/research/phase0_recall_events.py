"""Read Phase 0 work requests as user and turn events for the context replay."""
from collections import Counter
import json
from pathlib import Path
import sys

from client_results import add_calls, arguments, reply_messages, user_kind, work_requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import failed_call, result_text


def user_messages(messages, seen):
    """Count each task once, even when the client repeats or compacts history."""
    visible = Counter()
    for message in messages:
        if message["role"] != "user":
            continue
        text = result_text(message)
        if user_kind(text) != "user" or text.startswith("Update the existing checkpoint in the conversation above"):
            continue
        visible[text] += 1
        if visible[text] > seen[text]:
            yield "user", text
    seen |= visible


def turn_calls(reply, next_messages):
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
    results = {m["tool_call_id"]: result_text(m) for m in next_messages if m["role"] == "tool"}
    turn = []
    for key in sorted(calls):
        call = calls[key]
        if not call["id"] or call["id"] not in results:
            raise ValueError("A delivered tool call has no matching result in the next work request")
        tool = call["function"]["name"]
        output = results[call["id"]]
        turn.append({"tool": tool, "input": arguments(call), "output": output, "failed": failed_call(tool, output)})
    return turn


def session_events(work, messages_sent):
    if not work or len({r["session"] for r in work}) != 1 or not work[0]["session"]:
        raise ValueError("Expected work requests from one client session")
    seen = Counter()
    events = []
    for i, request in enumerate(work):
        events.extend(user_messages(request["body"]["messages"], seen))
        if request.get("refused") or request.get("withheld") or request.get("unfinished"):
            continue
        next_messages = work[i + 1]["body"]["messages"] if i + 1 < len(work) else []
        calls = turn_calls(request["reply"], next_messages)
        if calls:
            events.append(("turn", calls))
    if sum(seen.values()) != messages_sent:
        raise ValueError("The recorded user tasks differ from the number of messages the harness sent")
    return events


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
            yield row, session_events(work_requests(folder / path), row["messages_sent"])


def self_check():
    user = {"role": "user", "content": "Read the sample."}
    call = {"id": "read-1", "function": {"name": "read", "arguments": '{"path":"sample"}'}}
    first = {"session": "one", "body": {"messages": [user]},
             "reply": json.dumps({"choices": [{"message": {"tool_calls": [call]}}]})}
    history = [user, {"role": "assistant", "tool_calls": [call]},
               {"role": "tool", "tool_call_id": "read-1", "content": "blue"},
               {"role": "user", "content": "Your last response hit the output token limit."},
               {"role": "user", "content": "Give its color."}]
    second = {"session": "one", "body": {"messages": history},
              "reply": 'data: {"choices":[{"delta":{"content":"Bl"}}]}\n'
                       'data: {"choices":[{"delta":{"content":"ue."}}]}\ndata: [DONE]'}
    assert session_events([first, second], 2) == [
        ("user", "Read the sample."),
        ("turn", [{"tool": "read", "input": {"path": "sample"}, "output": "blue", "failed": False}]),
        ("user", "Give its color."),
        ("turn", [{"tool": "text", "input": {"text": "Blue."}, "output": "", "failed": False}]),
    ]
    assert session_events([first, dict(second, withheld=True)], 2)[-1] == ("user", "Give its color.")


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-check"]:
        sys.exit("Usage: python3 phase0_recall_events.py --self-check")
    self_check()
    print("Phase 0 recall loader self-check passed")
