"""Count damaged write and edit calls in the model's recorded replies."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from client_results import record_files, reply_calls, work_requests


INVALID_JSON = "invalid JSON"
DOUBLE_ESCAPE = "double escape"
WITHOUT_DEFECT = "without defect"


def defect(call, finish):
    # A cut can also leave invalid arguments. Charge the call to the cut first.
    if finish == "length":
        return "length"
    try:
        args = json.loads(call["arguments"])
    except ValueError:
        return INVALID_JSON
    field = "content" if call["name"] == "write" else "newString"
    body = args.get(field) if isinstance(args, dict) else None
    if isinstance(body, str) and "\n" not in body and body.count(r"\n") >= 2:
        return DOUBLE_ESCAPE
    return WITHOUT_DEFECT


def count_requests(requests):
    counts = Counter()
    for row in requests:
        if not row.get("reply"):
            continue
        for call in reply_calls(row["reply"]):
            if call["name"] in ("write", "edit"):
                counts[call["name"]] += 1
                counts[defect(call, row["finish_reason"])] += 1
    return counts


def self_check():
    parts = [
        [{"index": 0, "function": {"name": "write", "arguments": '{"con'}},
         {"index": 1, "function": {"name": "edit", "arguments": "{"}}],
        [{"index": 0, "function": {"arguments": 'tent":"ok"}'}}],
    ]
    reply = "\n".join("data: " + json.dumps({"choices": [{"delta": {"tool_calls": calls}}]}) for calls in parts)
    counts = count_requests([{"reply": reply, "finish_reason": "tool_calls"}])
    assert counts == {"write": 1, "edit": 1, WITHOUT_DEFECT: 1, INVALID_JSON: 1}
    cuts = count_requests([{"reply": reply, "finish_reason": "length", "withheld": True}])
    assert cuts == {"write": 1, "edit": 1, "length": 2}
    for field, tool in (("content", "write"), ("newString", "edit")):
        for text, expected in ((r"a\nb\nc", DOUBLE_ESCAPE), ("a\nb\nc", WITHOUT_DEFECT)):
            assert defect({"name": tool, "arguments": json.dumps({field: text})}, "stop") == expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    if not args.folder:
        parser.error("give a record folder")
    counts = Counter()
    work = 0
    files = record_files(args.folder)
    for path in files:
        requests = work_requests(path)
        work += len(requests)
        counts.update(count_requests(requests))
    total = counts["write"] + counts["edit"]
    damaged = total - counts[WITHOUT_DEFECT]
    print("sessions", len(files), "work requests", work)
    for kind in ("write", "edit", "length", INVALID_JSON, DOUBLE_ESCAPE):
        print(kind, counts[kind])
    print(f"defects: {damaged} of {total} ({damaged / total:.2%})")
    for path in files:
        print(hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
