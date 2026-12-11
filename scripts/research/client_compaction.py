"""Recognize the client's own compaction in recorded requests (Phase 0, experiment P0-7).

  client_compaction.py RECORDS_FOLDER              the tables of the report
  client_compaction.py --calibration RUN_FOLDER    counts on recorded runs of a real model
  client_compaction.py --calibration RUN_FOLDER --trigger 16747
  client_compaction.py --tool-result RECORDS_FOLDER   the 4 sessions of the tool result check
  client_compaction.py --recent-context RECORDS_FOLDER   counts of the recent-context part
  client_compaction.py --self-check

RECORDS_FOLDER holds one JSON-lines file for each group of scripted sessions. One
line is one client session: its case, its requests, what the user saw and the
client's own export of the session. The records stay off the repository.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from client_results import SECOND_SUMMARY_PREFIX, record_files, user_kind

SUMMARY, AFTER, OTHER = "summary request", "request after a summary", "other"
SESSION_HEADER = "x-opencode-session-id"
# The scripted endpoint writes this mark, with the request number, into each reply.
MARK = re.compile(r"mark-\S+?-r(\d+)")
# The calibration runs used the context limit 32,768. A reading of the client program
# gives the buffer 16,000 for a context limit from 32,000 to 106,673.
CALIBRATION_TRIGGER = 32768 - 16000
# The part of a checkpoint row after the summary, and the markers that start its entry lines.
RECENT_START, RECENT_END, USER_ENTRY = "<recent-context>", "</recent-context>", "[User]: "
ENTRY_MARKERS = ("[User]: ", "[Assistant]: ", "[Assistant tool call]: ", "[Tool result]: ", "[Tool error]: ",
                 "[Synthetic context]: ", "[Shell]: ", "[Skill activated: ", "[Attached ")


def recognize(headers, body, checkpoints):
    """Name one request with only what an endpoint sees: its headers and its body.

    `checkpoints` is the state. It maps a session to the checkpoint row that the
    session last showed. A request is the request after a summary when it starts
    with a checkpoint row that its session did not show before.
    """
    rows = body.get("messages") or []
    last = rows[-1] if rows else {}
    end = last.get("content") if last.get("role") == "user" else None
    if isinstance(end, str) and user_kind(end) == SUMMARY:
        return SUMMARY
    texts = [row["content"] for row in rows if row.get("role") == "user" and isinstance(row.get("content"), str)]
    session = session_of(headers)
    if texts and user_kind(texts[0]) == "checkpoint" and checkpoints.get(session) != texts[0]:
        checkpoints[session] = texts[0]
        return AFTER
    return OTHER


def session_of(headers):
    for name, value in headers.items():
        if name.lower() == SESSION_HEADER:
            return value
    return ""


def marks(requests):
    """The label of each request of one record, by request number."""
    checkpoints = {}
    return {number: recognize(r["headers"], r["body"], checkpoints) for number, r in enumerate(requests, 1)}


def client_truth(export):
    """Read the client's own record. Give (the numbers of the summary requests,
    the numbers of the requests after a summary)."""
    summaries, after = [], []
    for session in export.values():
        waits = False  # a summary waits for the reply to the request after it
        for message in session.get("messages", []):
            kind, number = message["type"], mark_number(message)
            if kind == "compaction" and number:
                summaries.append(number)
            if kind == "assistant" and waits and number:
                after.append(number)
            if kind in ("compaction", "assistant"):
                waits = kind == "compaction" and bool(number)
    return summaries, after


def mark_number(message):
    """The number of the request whose reply made this message of the client's record."""
    parts = [part.get("text", "") for part in message.get("content", []) if part["type"] == "text"]
    found = MARK.search(message.get("summary") or "".join(parts))
    return int(found[1]) if found else None


def read_group(folder, group):
    path = folder / f"{group}.jsonl"
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def compacted(record):
    return bool(client_truth(record["export"])[0])


def trigger_table(folder):
    print("context limit | output limit | largest total without a summary request | smallest total with one")
    totals = defaultdict(lambda: {True: [], False: []})
    for record in read_group(folder, "trigger"):
        totals[record["context"], record["output"]][compacted(record)].append(record["probe"][2])
    for (context, output), found in sorted(totals.items()):
        print(context, output, max(found[False]), min(found[True]), sep=" | ")


def probe_table(folder, group):
    print(f"{group}: case | context limit | output limit | prompt | completion | total | summary request")
    for record in read_group(folder, group):
        print(record["run"], record["context"], record["output"], *record["probe"],
              "yes" if compacted(record) else "no", sep=" | ")


def compare(record):
    """Give (the client's numbers, the recognizer's numbers) of one session, for the two labels."""
    truth = dict(zip((SUMMARY, AFTER), client_truth(record["export"])))
    found = marks(record["requests"])
    marked = {label: [number for number, mark in found.items() if mark == label] for label in truth}
    return truth, marked


def forced_table(folder):
    """The decision rule: each compaction of the client's record has its two marks."""
    hits, shapes = Counter(), Counter()
    for record in read_group(folder, "forced"):
        truth, marked = compare(record)
        for label in truth:
            hits[label] += hit(truth[label], marked[label])
        print(record["run"], record["shape"], record["context"], truth, marked, sep=" | ")
        for number in truth[AFTER]:
            shapes.update(after_shape(record["requests"], number, max(s for s in truth[SUMMARY] if s < number)))
    for label in (SUMMARY, AFTER):
        print(f"{label}: {hits[label]} of 20, {'holds' if hits[label] == 20 else 'does not hold'}")
    for fact, count in sorted(shapes.items()):
        print(f"after a summary: {fact}: {count}")
    for group in ("forced", "control"):
        false_marks(folder, group)


def hit(truth, marked):
    """A case counts for one label when the client's record names a request and each one has its mark."""
    return bool(truth) and set(truth) <= set(marked)


def false_marks(folder, group):
    """A false mark is a mark on a request that the client's record does not name."""
    records = read_group(folder, group)
    count = 0
    for record in records:
        truth, marked = compare(record)
        count += sum(len(set(marked[label]) - set(truth[label])) for label in truth)
    requests = sum(len(record["requests"]) for record in records)
    print(f"{group}: {len(records)} sessions, {requests} requests, {count} false marks")


def after_shape(requests, number, summary_number):
    """Facts about one request after a summary, against the request before the summary request."""
    body, before = requests[number - 1]["body"], requests[summary_number - 2]["body"]
    first = body["messages"][1]["content"]
    summary_text = MARK.search(requests[summary_number - 1]["reply"])[0]
    same_session = session_of(requests[number - 1]["headers"]) == session_of(requests[summary_number - 2]["headers"])
    return ["rows " + ",".join(row["role"] for row in body["messages"]),
            f"summary text in the first user row: {summary_text in first}",
            f"recent context in the first user row: {'<recent-context>' in first}",
            f"system row unchanged: {body['messages'][0] == before['messages'][0]}",
            f"tool definitions unchanged: {body.get('tools') == before.get('tools')}",
            f"session header unchanged: {same_session}"]


def after_error(requests):
    """Give (the client sent a summary request after the error reply,
    the client sent a work request after that summary request)."""
    labels = marks(requests)
    error = next(number for number, request in enumerate(requests, 1) if request["answer"] == "raw")
    summaries = [number for number, label in labels.items() if number > error and label == SUMMARY]
    if not summaries:
        return False, False
    # After a context error the client sends its summary request without tool definitions.
    work = any(request["kind"] == "work" and labels[number] != SUMMARY
               for number, request in enumerate(requests, 1) if number > summaries[0])
    return True, work


def error_table(folder):
    """A session recovers when, after the error reply, the client sends a summary
    request and then a work request, and the message ends with exit code 0."""
    recovered = 0
    records = read_group(folder, "error")
    print("case | point | summary request after the error | work request after it | exit codes | user sees")
    for record in records:
        summary, work = after_error(record["requests"])
        exits = [message["exit"] for message in record["user_sees"]]
        recovered += summary and work and set(exits) == {0}
        seen = [line for message in record["user_sees"] for line in message["stderr"].splitlines() if "rror" in line]
        print(record["run"], record["shape"], summary, work, exits, seen[-1:] or "", sep=" | ")
    print(f"recovers in {recovered} of {len(records)}")


def reply_usage(reply):
    """The usage numbers that one recorded stream reply reports."""
    frames = [json.loads(line[5:]) for line in reply.splitlines() if line.startswith("data: {")]
    return next(frame["usage"] for frame in reversed(frames) if frame.get("usage"))


def is_second_prompt(body):
    """True when the final message is the client's second summary prompt."""
    return body["messages"][-1]["content"].startswith(SECOND_SUMMARY_PREFIX)


def calibration_counts(folder, trigger):
    """Counts only: the records of the calibration runs are private."""
    counts = Counter()
    totals, sums = defaultdict(list), defaultdict(list)  # by summary prompt
    files = record_files(folder)
    for path in files:
        with path.open(encoding="utf-8") as stream:
            requests = [json.loads(line) for line in stream]
        labels = marks(requests)
        counts.update(labels.values())
        for number in (number for number, label in labels.items() if label == SUMMARY):
            prompt = "second" if is_second_prompt(requests[number - 1]["body"]) else "first"
            usage = reply_usage(requests[number - 2]["reply"])
            totals[prompt].append(usage["total_tokens"])
            sums[prompt].append(usage["prompt_tokens"] + usage["completion_tokens"])
    print("runs", len(files), dict(counts))
    for prompt in sorted(totals):
        reached = sum(value >= trigger for value in sums[prompt])
        print(f"{prompt} summary prompt: {len(totals[prompt])} requests, reported total before: "
              f"{lowest_and_others(totals[prompt])}, sum at or above {trigger}: {reached}")


def tool_estimate(requests, number):
    """A quarter of the character count of the tool rows that follow reply `number` in the next request."""
    before = len(requests[number - 1]["body"]["messages"])
    rows = requests[number]["body"]["messages"][before + 1:]
    return sum(len(row["content"]) for row in rows if row["role"] == "tool" and isinstance(row["content"], str)) // 4


def estimate_counts(folder):
    """Counts only. Each work reply that has a next request: its prompt count plus its
    completion count plus the estimate of the tool rows after it, against the corrected trigger."""
    reached = {True: [], False: []}  # by: the next request is a summary request
    for path in record_files(folder):
        with path.open(encoding="utf-8") as stream:
            requests = [json.loads(line) for line in stream]
        labels = marks(requests)
        for number, request in enumerate(requests[:-1], 1):
            if request["kind"] == "work" and labels[number] != SUMMARY:
                usage = reply_usage(request["reply"])
                total = usage["prompt_tokens"] + usage["completion_tokens"] + tool_estimate(requests, number)
                reached[labels[number + 1] == SUMMARY].append(total >= CALIBRATION_TRIGGER)
    print(f"with a quarter of the characters of the tool rows added, sum at or above {CALIBRATION_TRIGGER}: "
          f"{sum(reached[True])} of {len(reached[True])} replies before a summary request, "
          f"{sum(reached[False])} of {len(reached[False])} other work replies")


def tool_result_table(folder):
    """The 4 sessions of the tool result check. The probe is the first work reply."""
    print("case | prompt | completion | sum | characters of the tool row in the next request | summary request")
    for record in read_group(folder, "estimate"):
        requests = record["requests"]
        probe = next(number for number, request in enumerate(requests, 1) if request["kind"] == "work")
        rows = [row for row in requests[probe]["body"]["messages"] if row["role"] == "tool"]
        prompt, completion, _ = record["probe"]
        summary = marks(requests)[probe + 1] == SUMMARY
        assert summary == compacted(record)
        print(record["run"], prompt, completion, prompt + completion, len(rows[-1]["content"]),
              "yes" if summary else "no", sep=" | ")


def recent_part(body):
    """The recent-context part of the first user row when that row is a checkpoint, else None."""
    texts = [row["content"] for row in body.get("messages") or [] if row.get("role") == "user"]
    if not texts or not isinstance(texts[0], str) or user_kind(texts[0]) != "checkpoint":
        return None
    _, found, rest = texts[0].partition("</summary>")
    _, start, rest = rest.partition(RECENT_START)
    part, end, _ = rest.partition(RECENT_END)
    return part if found and start and end else None


def user_entries(part):
    """The texts of the user entries. An entry ends before the next line that starts with a marker."""
    entries, in_user_entry = [], False
    for line in part.split("\n"):
        if line.startswith(ENTRY_MARKERS):
            in_user_entry = line.startswith(USER_ENTRY)
            if in_user_entry:
                entries.append(line[len(USER_ENTRY):])
        elif in_user_entry:
            entries[-1] += "\n" + line
    return [text for entry in entries if (text := entry.strip())]


def recent_context_row(records):
    """Five counts: sessions with the part, requests with the part, requests whose part holds exactly
    one user entry that equals a typed message, requests whose part holds other entry lines, and
    requests in which a typed message of a part is also a user row of its own."""
    sessions = requests = single = others = own_rows = 0
    for record in records:
        typed = {message.strip() for message in record["messages"]}
        bodies = [request["body"] for request in record["requests"]]
        parts = [part for body in bodies if (part := recent_part(body)) is not None]
        if not parts:
            continue
        sessions += 1
        requests += len(parts)
        held = set()
        for part in parts:
            entries = user_entries(part)
            single += len(entries) == 1 and entries[0] in typed
            others += any(line.startswith(ENTRY_MARKERS) and not line.startswith(USER_ENTRY) for line in part.split("\n"))
            held.update(entry for entry in entries if entry in typed)
        own_rows += sum(any(row.get("role") == "user" and isinstance(row.get("content"), str) and row["content"].strip() in held
                            for row in body.get("messages") or []) for body in bodies)
    return sessions, requests, single, others, own_rows


def recent_context_counts(folder):
    """Counts only: the records are private."""
    print("group | sessions with the part | requests with the part | one user entry equal to a typed message"
          " | other entry lines | typed message also a row of its own")
    for group in ("forced", "error"):
        print(group, *recent_context_row(read_group(folder, group)), sep=" | ")


def lowest_and_others(values):
    """The lowest value alone, then the range of the other values when there are some."""
    ordered = sorted(values)
    if len(ordered) == 1:
        return f"lowest {ordered[0]}"
    return f"lowest {ordered[0]}, the others {ordered[1]} to {ordered[-1]}"


def self_check():
    summary = {"role": "user", "content": "You MUST summarize the conversation above into a summary."}
    update = {"role": "user", "content": "Update the existing checkpoint in the conversation above into one consolidated summary."}
    checkpoint = {"role": "user", "content": "<conversation-checkpoint>\n<summary>one</summary>"}
    recovery = {"role": "user", "content": "Your last response hit the output token limit (stop reason: length)."}
    task, system = {"role": "user", "content": "Read the notes."}, {"role": "system", "content": "You are an agent."}
    answer = {"role": "assistant", "content": "The notes."}
    work = {"messages": [system, task, answer, recovery], "tools": [{}]}
    side = {"messages": [{"role": "system", "content": "You name conversations."}, task]}
    after = {"messages": [system, checkpoint], "tools": [{}]}
    bodies = [side, work, {"messages": [system, task, summary]}, after,
              {"messages": [system, checkpoint, answer, task]}, {"messages": [system, checkpoint, update]}]
    headers = {"X-OpenCode-Session-Id": "one"}
    requests = [{"headers": headers, "body": body} for body in bodies]
    assert list(marks(requests).values()) == [OTHER, OTHER, SUMMARY, AFTER, OTHER, SUMMARY]
    assert not is_second_prompt({"messages": [system, task, summary]})
    # A quoted checkpoint tag in the history does not make the final prompt the second one.
    assert not is_second_prompt({"messages": [system, checkpoint, summary]})
    assert is_second_prompt({"messages": [system, checkpoint, update]})
    checkpoints = {}
    assert recognize(headers, after, checkpoints) == AFTER
    assert recognize({}, after, checkpoints) == AFTER
    assert recognize(headers, {}, checkpoints) == OTHER
    export = {"one": {"messages": [{"type": "user"}, {"type": "compaction", "summary": "## Objective\n- mark-a-r4 x"},
                                   {"type": "assistant", "content": [{"type": "text", "text": "mark-a-r5"}]},
                                   {"type": "assistant", "content": [{"type": "text", "text": "mark-a-r6"}]}]}}
    assert client_truth(export) == ([4], [5])
    # A missing request after a summary does not cancel the mark of the summary request.
    assert hit([4], [4])
    assert not hit([], [5])
    assert not hit([4, 8], [4])
    error, tool = {"answer": "raw", "kind": "work"}, {"answer": "tool", "kind": "work"}
    ask = {"answer": "summary", "kind": "side", "body": {"messages": [system, task, summary]}}
    steps = [dict(step, headers=headers, body=step.get("body", work)) for step in (tool, error, tool, ask, tool)]
    assert after_error(steps) == (True, True)
    assert lowest_and_others([7]) == "lowest 7"
    assert lowest_and_others([9, 7, 8]) == "lowest 7, the others 8 to 9"
    grown = {"body": {"messages": [system, task, answer, {"role": "tool", "content": "x" * 82}, summary]}}
    assert tool_estimate([{"body": {"messages": [system, task]}}, grown], 1) == 20
    # Work before the summary request does not count.
    assert after_error(steps[:4]) == (True, False)
    assert after_error(steps[:3]) == (False, False)
    part = "<recent-context>\n[User]: Fix it.\n\nNow.\n\n[Assistant]: Done.\n</recent-context>"
    recent = {"role": "user", "content": "<conversation-checkpoint>\n<summary>one</summary>\n" + part}
    session = {"messages": ["Fix it.\n\nNow.", "Read the notes."],
               "requests": [{"body": {"messages": [system, {"role": "user", "content": "Fix it.\n\nNow."}]}},
                            {"body": {"messages": [system, recent]}}]}
    assert recent_context_row([session]) == (1, 1, 1, 1, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--calibration", type=Path)
    parser.add_argument("--trigger", type=int, default=16747, help="the sum that starts a compaction")
    parser.add_argument("--tool-result", type=Path)
    parser.add_argument("--recent-context", type=Path)
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
    if args.calibration:
        calibration_counts(args.calibration, args.trigger)
        estimate_counts(args.calibration)
    if args.tool_result:
        tool_result_table(args.tool_result)
    if args.recent_context:
        recent_context_counts(args.recent_context)
    if args.folder:
        trigger_table(args.folder)
        for group in ("reads", "cut", "sum"):
            probe_table(args.folder, group)
        forced_table(args.folder)
        error_table(args.folder)
        for path in sorted(args.folder.glob("*.jsonl")):
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)


if __name__ == "__main__":
    main()
