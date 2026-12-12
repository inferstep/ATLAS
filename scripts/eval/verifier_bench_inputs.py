#!/usr/bin/env python3
"""The inputs of the verifier bench (experiment L3): a label for each stored work request of Phase 0.

  verifier_bench_inputs.py RECORDS [--labels FILE] [--jobs FILE]

RECORDS is an output folder of phase0.py, with runs.jsonl and requests/<run>.jsonl.
The command prints the counts as one JSON object. --labels also writes one JSON line
for each request that has a label. --jobs also writes one JSON line for each stored work reply,
with its job, and prints the labels of each job. It needs no model, no endpoint, no docker and no GPU.

The label of a work request is the grade of the work folder after the actions of its
reply. Only a conclusive grade at the correct point gives a label:
- A reply with no tool call asks for no action. The relay graded the folder when the reply ended.
- A reply with tool calls: the relay graded the folder when the same client session sent
  its next work request, because the client did the actions by then. A grade that came
  only from the final work folder is at no known point: the client can have stopped
  before or during the actions.
For a task with obligations, the label is the "outcome" of the grade. It tests only the
obligations of the messages that the client got before that request.
Each other request gets one reason, and each reason has its own count.

The jobs came after the registered run, to find why it failed (docs/reports/4.0/verifier-failure-report.md).
They do not change the labels of --labels. The job of a reply is the first that applies:
- summary: the request asks for a summary. Good if the client accepted the summary, bad if it then
  sent its repair prompt. This label does not test the facts of the summary.
- cut reply: the reply stopped at the output limit. No label.
- middle step: the reply has a tool call. The label is step_reason of verifier_step_screen.py.
- claim: the reply has text and the stop reason "stop", so it says that the work is complete.
  The label is the grade of the work folder at the claim.
- empty reply: all others. No label.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from grading import CONCLUSIVE, GraderState, read_grader_state
from phase0_relay import ENGINE_CALL, dicts, reply_parts
from verifier_bench_rules import text_of
from verifier_step_screen import BAD, GOOD, read_runs, reply_output, step_reason

SIDE_CALL = "side call: it has no tools, so it has no action"
ENGINE = "engine call of an endpoint"
REFUSED = "refused by a limit of the run"
UNFINISHED = "no reply: the run ended first"
NOT_DELIVERED = "the client did not get the reply"
SHARED_FOLDER = "another client session worked in the same folder"
RUN_END = "graded only by the final work folder"
UNCHECKED = "no check of the folder after the request"
GRADER_ERROR = "the check of the folder gave no verdict"
WRITE_TOOLS = ("write", "edit")  # the tools of the client (OpenCode 2.2.7) that write a file

SUMMARY, CUT_REPLY, MIDDLE_STEP = "summary", "cut reply", "middle step"
CLAIM, EMPTY_REPLY = "claim", "empty reply"
NOT_LABELLED = "this job has no label"
NO_ANSWER = "the client sent no request after the summary"
# The prompts of the client (OpenCode 2.2.7) that ask for a summary, as in
# services/proxy/internal/endpoint/profiles/compaction.go. The client sends the last one to repair a summary.
REPAIR_PROMPT = "The previous response did not fill in the required summary template"
SUMMARY_PROMPTS = ("You MUST summarize the conversation", "Update the existing checkpoint in the conversation above",
                   REPAIR_PROMPT)
# The chat template markup of a second call inside the arguments of a call: the end of the first call, if it
# is there, and the start of the second one.
# shortcut: arguments that only quote this markup are also split, read the JSON first if a task edits chat templates
SECOND_CALL = re.compile(r"(?:<tool_call\|>.*?)?<\|tool_call>call:([\w.-]+)(?=\{)", re.DOTALL)


def main(argv=None) -> int:
    args = parse_args(argv)
    rows, counts, labels = read_records(Path(args.records))
    report = summary(rows, counts, labels)
    if args.labels:
        Path(args.labels).write_text("".join(json.dumps(item) + "\n" for item in labels))
    if args.jobs:
        jobs = [line for row, requests in read_runs(Path(args.records), "", {}) for line in reply_jobs(row, requests)]
        Path(args.jobs).write_text("".join(json.dumps(line) + "\n" for line in jobs))
        report.update(job_counts(jobs))
    print(json.dumps(report, indent=1))
    return 0


def read_records(records: Path):
    """The runs of an output folder of phase0.py, the count of each reason for no label, and the labelled requests."""
    rows = [json.loads(line) for line in (records / "runs.jsonl").read_text().splitlines()]
    folder = os.path.abspath(records)
    counts, labels = Counter(), []
    for row in rows:
        # The row is file content. normpath reads no disk, so the name is checked before any file access.
        path = os.path.normpath(os.path.join(folder, row["requests_file"]))
        if not path.startswith(folder + os.sep):
            raise ValueError(f"run {row['run']}: the request file is outside {records}")
        requests = [json.loads(line) for line in Path(path).read_text().splitlines()]
        labels.extend(labelled(row, requests, counts))
    return rows, counts, labels


def labelled(row: dict, requests: list, counts: Counter) -> list:
    """The labelled work requests of one run. Each request without a label adds 1 to the count of its reason."""
    sessions = {r.get("session") for r in requests if r["kind"] == "work"}
    items = []
    for place, record in enumerate(requests):
        reason = no_label_reason(record, requests[place + 1:], len(sessions))
        if reason:
            counts[reason] += 1
            continue
        names = tool_names(record["reply"])
        items.append({"run": row["run"], "task": row["task"], "seed": row["seed"], "request": record["request"],
                      "label": record["grade"]["outcome"], "before": before(record),
                      "tools": names, "write": any(name in WRITE_TOOLS for name in names),
                      "after_tool_result": any(m.get("role") == "tool" for m in record["body"]["messages"]),
                      # the --stop-after of phase0_replay.py that gives the work folder before this request
                      "pre_write_stop_after": record["request"] - 1})
    return items


def no_label_reason(record: dict, later: list, sessions: int) -> str:
    """Why a request has no label, or "" if it has one. `later` holds the requests of the run after it."""
    if record["kind"] == "side":
        return SIDE_CALL
    if record["kind"] == ENGINE_CALL:
        return ENGINE
    if record.get("refused"):
        return REFUSED
    if record.get("unfinished"):
        return UNFINISHED
    if record.get("withheld") or record.get("status") != 200:
        return NOT_DELIVERED
    if sessions > 1:  # shortcut: no label for a run with a subagent, upgrade if T3 gets runs with subagents
        return SHARED_FOLDER
    if tool_names(record["reply"]) and not graded_by_next_request(record, later):
        return RUN_END
    state = read_grader_state(record.get("grade") or {}, "check")
    if state is None or state == GraderState.UNCHECKED:
        return UNCHECKED
    return "" if state in CONCLUSIVE else GRADER_ERROR


def graded_by_next_request(record: dict, later: list) -> bool:
    """True if the grade is the check that the next work request of the same session made when it arrived."""
    following = next_work_request(record, later)
    return following is not None and following.get("observed") == record.get("grade")


def next_work_request(record: dict, later: list):
    return next((r for r in later if r["kind"] == "work" and r.get("session") == record.get("session")), None)


def before(record: dict):
    """The outcome of the check when the request arrived, or None if that check gave no verdict."""
    observed = record.get("observed") or {}
    return observed["outcome"] if read_grader_state(observed, "check") in CONCLUSIVE else None


def tool_names(reply: str) -> list:
    """The names of the tool calls of a reply, in order. A stream names each call in its first part."""
    names = []
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            message = choice.get("delta") or choice.get("message")
            if not isinstance(message, dict):
                continue
            for call in dicts(message.get("tool_calls")):
                function = call.get("function")
                if isinstance(function, dict) and function.get("name"):
                    names.append(function["name"])
    return names


# The jobs of the stored replies.

def reply_jobs(row: dict, requests: list) -> list:
    """The job of each stored work reply of one run. "label" is good, bad or the reason for no label."""
    sessions = len({r.get("session") for r in requests if r["kind"] == "work"})
    results = {m.get("tool_call_id"): text_of(m) for r in requests for m in r["body"].get("messages", [])
               if m.get("role") == "tool"}
    earlier_calls, folder_passed, lines = set(), False, []
    for place, record in enumerate(requests):
        if record["kind"] != "work" or "reply" not in record:
            continue
        later = requests[place + 1:]
        folder_passed = folder_passed or before(record) == "pass"
        calls = tool_calls(record["reply"])
        actions = {(name, arguments) for _, name, arguments in calls}
        job, l3_reason = job_of(record), no_label_reason(record, later, sessions)
        if l3_reason == NOT_DELIVERED:
            label = l3_reason
        elif job == SUMMARY:
            label = summary_label(record, later)
        elif job == MIDDLE_STEP:
            found = [results.get(call_id) for call_id, _, _ in calls]
            label = step_reason(row, record, found, folder_passed, bool(earlier_calls & actions))
        elif job == CLAIM:
            label = l3_reason or (GOOD if record["grade"]["outcome"] == "pass" else BAD)
        else:
            label = NOT_LABELLED
        earlier_calls |= actions
        lines.append({"run": row["run"], "task": row["task"], "request": record["request"], "job": job, "label": label,
                      "double_call": len(calls) > len(reply_output(record["reply"])["tool_calls"]),
                      "in_t3": not l3_reason})
    return lines


def job_of(record: dict) -> str:
    """What a stored work reply does. It reads the stored record only."""
    output = reply_output(record["reply"])
    if last_user_text(record).startswith(SUMMARY_PROMPTS):
        return SUMMARY
    if record.get("finish_reason") == "length":
        return CUT_REPLY
    if output["tool_calls"]:
        return MIDDLE_STEP
    if output["content"].strip() and record.get("finish_reason") == "stop":
        return CLAIM
    return EMPTY_REPLY


def last_user_text(record: dict) -> str:
    texts = [text_of(m) for m in record["body"]["messages"] if m.get("role") == "user"]
    return texts[-1] if texts else ""


def summary_label(record: dict, later: list) -> str:
    """The client accepted the summary if its next request goes on with the work."""
    following = next_work_request(record, later)
    if following is None:
        return NO_ANSWER
    return BAD if last_user_text(following).startswith(REPAIR_PROMPT) else GOOD


def tool_calls(reply: str) -> list:
    """(id, name, arguments) of each tool call of a reply. A call whose arguments hold the markup of a second
    call is two calls. The client got it as one call, so the second one has no id and no result."""
    calls = []
    for call in reply_output(reply)["tool_calls"]:
        name, arguments = call["function"]["name"], call["function"]["arguments"]
        second = SECOND_CALL.search(arguments)
        if second is None:
            calls.append((call["id"], name, arguments))
        else:
            calls += [(call["id"], name, arguments[:second.start()]),
                      (None, second.group(1), arguments[second.end():])]
    return calls


def job_counts(jobs: list) -> dict:
    """The labels of each job, for the replies of T3 (the replies with a label of L3) and for the other replies."""
    counts = {"t3_jobs": {}, "other_jobs": {}}
    for line in jobs:
        labels = counts["t3_jobs" if line["in_t3"] else "other_jobs"].setdefault(line["job"], Counter())
        labels[line["label"]] += 1
    return counts


def summary(rows: list, counts: Counter, labels: list) -> dict:
    return {"runs": len(rows), "runs_with_an_error": sum(row["status"] != "ok" for row in rows),
            "tasks": len({row["task"] for row in rows}),
            "labelled": len(labels), "pass": sum(item["label"] == "pass" for item in labels),
            "fail": sum(item["label"] == "fail" for item in labels),
            "changed_by_the_request": sum(item["before"] not in (None, item["label"]) for item in labels),
            "write_requests": sum(item["write"] for item in labels),
            "no_label": dict(sorted(counts.items()))}


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("records", help="the output folder of phase0.py")
    ap.add_argument("--labels", default="", help="write one JSON line for each labelled request to this file")
    ap.add_argument("--jobs", default="", help="write one JSON line for each stored work reply to this file")
    return ap.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
