"""Read the stored OpenCode sessions of one model. Read only.

A session is a list of events in the order of the transcript:
    ("user", text)
    ("turn", [call, ...])      one output of the model
A call is a dict: tool, input (dict), output (text), failed (bool).
A turn with no tool call has one call with tool "text".

OpenCode has two stores: files (older versions) and one SQLite database (2.x).
"""
import glob
import json
import os
import sqlite3
from collections import defaultdict

HOME = os.path.expanduser("~/.local/share/opencode")
PROVIDER, MODEL = "inferstep", "personal-model"


def call_from_part(tool, state):
    # The file store has the result in "output". The database has it in "content", as a list of text parts.
    output = state.get("output") or state.get("error") or ""
    for part in state.get("content") or []:
        output += part.get("text") or ""
    exit_code = (state.get("metadata") or {}).get("exit")
    return {
        "tool": tool,
        "input": state.get("input") or {},
        "output": str(output),
        "failed": state.get("status") == "error" or exit_code not in (None, 0),
    }


def text_call(text):
    return {"tool": "text", "input": {"text": text}, "output": "", "failed": False}


def sessions_from_files():
    by_session = defaultdict(list)
    for path in glob.glob(HOME + "/storage/message/*/*.json"):
        message = json.load(open(path))
        by_session[message["sessionID"]].append(message)
    for session_id, messages in by_session.items():
        messages.sort(key=lambda m: m["id"])
        ours = any(m.get("providerID") == PROVIDER and m.get("modelID") == MODEL for m in messages)
        if not ours:
            continue
        events = []
        for message in messages:
            parts = [json.load(open(p)) for p in sorted(glob.glob(f"{HOME}/storage/part/{message['id']}/*.json"))]
            texts = [p["text"] for p in parts if p["type"] == "text" and not p.get("synthetic")]
            if message["role"] == "user":
                if texts:
                    events.append(("user", "\n".join(texts)))
                continue
            calls = [call_from_part(p["tool"], p["state"]) for p in parts if p["type"] == "tool"]
            if not calls and texts:
                calls = [text_call("\n".join(texts))]
            if calls:
                events.append(("turn", calls))
        yield session_id, events


def sessions_from_database():
    db = sqlite3.connect(f"file:{HOME}/opencode.db?mode=ro", uri=True)
    rows = db.execute("select session_id, type, data from session_message order by session_id, seq")
    by_session = defaultdict(list)
    for session_id, kind, data in rows:
        by_session[session_id].append((kind, json.loads(data)))
    for session_id, messages in by_session.items():
        ours = any(d.get("model", {}).get("id") == MODEL for kind, d in messages if kind == "assistant")
        if not ours:
            continue
        events = []
        for kind, data in messages:
            if kind == "user":
                events.append(("user", data["text"]))
            if kind != "assistant":
                continue
            parts = data.get("content", [])
            calls = [call_from_part(p["name"], p["state"]) for p in parts if p["type"] == "tool"]
            texts = [p["text"] for p in parts if p["type"] == "text"]
            if not calls and texts:
                calls = [text_call("\n".join(texts))]
            if calls:
                events.append(("turn", calls))
        yield session_id, events


def all_sessions():
    yield from sessions_from_files()
    yield from sessions_from_database()


if __name__ == "__main__":
    from collections import Counter
    tools = Counter()
    print("session  users  turns  calls  characters")
    for session_id, events in all_sessions():
        users = sum(1 for kind, _ in events if kind == "user")
        turns = [calls for kind, calls in events if kind == "turn"]
        calls = [c for t in turns for c in t]
        size = sum(len(json.dumps(c["input"])) + len(c["output"]) for c in calls)
        tools.update(c["tool"] for c in calls)
        print(session_id[-6:], users, len(turns), len(calls), size)
    print(tools.most_common())
