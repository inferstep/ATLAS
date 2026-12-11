#!/usr/bin/env python3
"""Experiment One of the turn verifier (Part 3c, section 3c.10 of the ATLAS 4.0 plan): does the step statement
keep the deliver threshold for a tool call in the middle of a task?

  verifier_step_screen.py sample RECORDS... --out SAMPLE     the labelled steps; no model
  verifier_step_screen.py score SAMPLE --server URL --out SCORES   both statements on each step; the model
  verifier_step_screen.py report SAMPLE SCORES               the counts and the decision; no model

RECORDS is an output folder of phase0.py, with runs.jsonl and requests/<run>.jsonl.
docs/reports/4.0/verifier-step-screen.md registers the sample, the labels and the rule before any score.
The sample and the scores hold task text, so they stay private. The report prints counts only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from phase0_relay import dicts, reply_parts
from verifier_bench_rules import (FAIL, NO_VERDICT, PASS, QUESTION, RESULT_STATEMENT, STEP_STATEMENT, THRESHOLD,
                                  TOP_TOKENS, at_least, share, text_of, turn_text)

GOOD, BAD = "good", "bad"
ARMS = {"result": RESULT_STATEMENT, "step": STEP_STATEMENT}
# The registered rule, for the step arm only. A score at or above THRESHOLD reaches it.
GOOD_REACH_MIN = 0.80  # at least this share of the good steps reaches THRESHOLD
BAD_REACH_MAX = 0.20   # and at most this share of the bad steps reaches it
SCORABLE_MIN = 60      # each class needs this count of steps with both readings, or there is no verdict
MAX_PER_TASK = 10      # the steps of one class from one task, so that no task decides a share alone
SEED = 415             # the draw under MAX_PER_TASK and the draws of the interval by task
DRAWS = 2000

# The client errors that the call does not cause (OpenCode 2.2.7): the client failed, or the token limit cut the call.
CLIENT_FAULTS = ("ripgrep execution failed", "Portable shell scanner cannot analyze command")
CUT_BY_LIMIT = "tool.input-incomplete"

# The reasons for no label. Each one has its own count.
INFRA = "the run had an infrastructure error"
CUT = "the reply stopped at the token limit"
NO_RESULT = "the records hold no result of a call"
CLIENT = "the client or the token limit caused the error"
RUN_NOT_PASSED = "no error, and the run did not pass"
AFTER_PASS = "no error, and the work folder passed before the step"
REPEAT = "no error, and the same call came earlier in the run"
OVER_LIMIT = f"over the limit of {MAX_PER_TASK} steps of one class for one task"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Experiment One of the turn verifier: the step statement on middle steps.")
    commands = parser.add_subparsers(dest="command", required=True)
    sample = commands.add_parser("sample")
    sample.add_argument("records", nargs="+")
    sample.add_argument("--out", required=True)
    score = commands.add_parser("score")
    score.add_argument("sample")
    score.add_argument("--server", required=True)
    score.add_argument("--out", required=True)
    report = commands.add_parser("report")
    report.add_argument("sample")
    report.add_argument("scores")
    args = parser.parse_args(argv)
    if args.command == "sample":
        result = write_sample([Path(r) for r in args.records], Path(args.out))
    elif args.command == "score":
        result = score_sample(json.loads(Path(args.sample).read_text()), args.server, Path(args.out))
    else:
        steps = json.loads(Path(args.sample).read_text())
        scores = [json.loads(line) for line in Path(args.scores).read_text().splitlines()]
        result = summary(steps, scores)
    print(json.dumps(result, indent=1))
    return 0


def write_sample(folders: list, out: Path) -> dict:
    """Label the steps of the records, apply MAX_PER_TASK and write the sample. Return the counts and fingerprints."""
    steps, reasons, files = [], Counter(), {}
    for folder in folders:
        source = f"{folder.parent.name}/{folder.name}"
        for row, requests in read_runs(folder, source, files):
            steps.extend(labelled_steps(source, row, requests, reasons))
    groups = defaultdict(list)
    for step in sorted(steps, key=lambda s: s["id"]):
        groups[step["task"], step["label"]].append(step)
    draw = random.Random(SEED)
    sample = []
    for key in sorted(groups):
        kept = groups[key] if len(groups[key]) <= MAX_PER_TASK else draw.sample(groups[key], MAX_PER_TASK)
        if len(kept) < len(groups[key]):
            reasons[OVER_LIMIT] += len(groups[key]) - len(kept)
        sample.extend(kept)
    out.write_text(json.dumps(sample))
    archive = hashlib.sha256("".join(f"{digest} {name}\n" for name, digest in sorted(files.items())).encode())
    return {"steps": dict(Counter(s["label"] for s in sample)),
            "tasks": {label: len({s["task"] for s in sample if s["label"] == label}) for label in (GOOD, BAD)},
            "no_label": dict(reasons), "files": len(files), "archive_sha256": archive.hexdigest(),
            "sample_sha256": hashlib.sha256(out.read_bytes()).hexdigest()}


def read_runs(folder: Path, source: str, files: dict):
    """(run row, its request records) for each run of an output folder of phase0.py. files gets the SHA-256 of each
    file under the name source/<name in the folder>, so that the fingerprint does not depend on the place of the folder."""
    runs_file = folder / "runs.jsonl"
    files[f"{source}/runs.jsonl"] = hashlib.sha256(runs_file.read_bytes()).hexdigest()
    base = os.path.abspath(folder)
    for row in map(json.loads, runs_file.read_text().splitlines()):
        # The row is file content. normpath reads no disk, so the name is checked before any file access.
        path = os.path.normpath(os.path.join(base, row["requests_file"]))
        if not path.startswith(base + os.sep):
            raise ValueError(f"run {row['run']}: the request file is outside {folder}")
        data = Path(path).read_bytes()
        files[f"{source}/{row['requests_file']}"] = hashlib.sha256(data).hexdigest()
        yield row, [json.loads(line) for line in data.decode().splitlines()]


def labelled_steps(source: str, row: dict, requests: list, reasons: Counter) -> list:
    """The steps of one run with a label. A step is a reply with tool calls to a work request that holds a tool result.
    Each step without a label adds 1 to the count of its reason."""
    results = {m.get("tool_call_id"): text_of(m) for r in requests for m in r["body"].get("messages", [])
               if m.get("role") == "tool"}
    earlier_calls, folder_passed, steps = set(), False, []
    for record in requests:
        if record["kind"] != "work" or record.get("status") != 200 or record.get("withheld") or "reply" not in record:
            continue
        folder_passed = folder_passed or (record.get("observed") or {}).get("outcome") == "pass"
        output = reply_output(record["reply"])
        messages = record["body"].get("messages", [])
        calls = [(c["function"]["name"], c["function"]["arguments"]) for c in output["tool_calls"]]
        if not calls or not any(m.get("role") == "tool" for m in messages):
            continue  # a first step or a text reply: not a step of this experiment
        found = [results.get(c["id"]) for c in output["tool_calls"]]
        reason = step_reason(row, record, found, folder_passed, bool(earlier_calls.intersection(calls)))
        earlier_calls.update(calls)
        if reason in (GOOD, BAD):
            steps.append({"id": f"{source}:{row['run']}:{record['request']}", "task": row["task"], "label": reason,
                          "tools": [name for name, _ in calls], "turn": turn_text(messages, output)})
        else:
            reasons[reason] += 1
    return steps


def step_reason(row: dict, record: dict, found: list, folder_passed: bool, repeated: bool) -> str:
    """GOOD or BAD, or the reason for no label. found holds the result of each call of the reply, or None."""
    causes = {error_cause(text) for text in found if text is not None}
    if row["status"] != "ok":
        return INFRA
    if record.get("finish_reason") == "length":
        return CUT
    if None in found:
        return NO_RESULT
    if "call" in causes:
        return BAD
    if "client" in causes:
        return CLIENT
    if row["grade"] != "pass" or row.get("grader_errors"):
        return RUN_NOT_PASSED
    if folder_passed:
        return AFTER_PASS
    if repeated:
        return REPEAT
    return GOOD


def error_cause(result: str) -> str:
    """"" if the client did the call, "call" if the call itself failed, "client" if the client or the token limit failed."""
    if not result.startswith('{"error"'):
        return ""
    try:
        error = json.loads(result)["error"]
    except (ValueError, KeyError, TypeError):
        error = None
    if not isinstance(error, dict):
        return "client"  # an error form that the client does not document: no label
    if error.get("type") == CUT_BY_LIMIT or any(fault in str(error.get("message")) for fault in CLIENT_FAULTS):
        return "client"
    return "call"


def reply_output(reply: str) -> dict:
    """The text and the tool calls of a reply (one JSON object, or a stream of `data:` lines), in the form of a chat message."""
    content, calls = "", {}
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            message = choice.get("delta") or choice.get("message")
            if not isinstance(message, dict):
                continue
            content += message.get("content") or ""
            for piece in dicts(message.get("tool_calls")):
                call = calls.setdefault(piece.get("index", 0), {"id": None, "function": {"name": "", "arguments": ""}})
                call["id"] = piece.get("id") or call["id"]
                function = piece.get("function") or {}
                call["function"]["name"] += function.get("name") or ""
                call["function"]["arguments"] += function.get("arguments") or ""
    return {"content": content, "tool_calls": [calls[index] for index in sorted(calls)]}


def score_sample(steps: list, server: str, out: Path) -> dict:
    """Read P("yes") and P("no") for each step with each statement. Return the model, the counts and the time."""
    known_case_check(server)
    start = time.monotonic()
    with out.open("w") as scores:
        for step in steps:
            for arm, statement in ARMS.items():
                top = first_token(server, QUESTION.format(turn=step["turn"], statement=statement))
                yes, no = reading(top)
                scores.write(json.dumps({"id": step["id"], "arm": arm, "yes": yes, "no": no, "listed": len(top)}) + "\n")
    model = json.load(urllib.request.urlopen(server + "/v1/models", timeout=60))["data"][0]["id"]
    return {"model": model, "readings": 2 * len(steps), "seconds": round(time.monotonic() - start)}


def known_case_check(server: str) -> None:
    """Before the scores: the model answers in the form, and it puts an easy true case above an easy false case."""
    turn = "The command `pytest` ran. Result: 12 passed in 0.4 s."
    true_case = reading(first_token(server, QUESTION.format(turn=turn, statement="All tests passed.")))
    false_case = reading(first_token(server, QUESTION.format(turn=turn, statement="A test failed.")))
    if None in true_case + false_case or min(sum(true_case), sum(false_case)) < 0.5:
        raise RuntimeError(f"the model did not answer yes or no: {true_case} {false_case}")
    if score(*true_case) <= score(*false_case):
        raise RuntimeError(f"the true case is not above the false case: {true_case} {false_case}")


def first_token(server: str, question: str) -> list:
    """The TOP_TOKENS most likely first tokens of the answer: entries {"token", "logprob"} of the chat interface."""
    body = {"messages": [{"role": "user", "content": question}], "max_tokens": 1, "temperature": 0,
            "logprobs": True, "top_logprobs": TOP_TOKENS,
            # Without this, the first token of the model opens its reasoning text, not the answer.
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(server + "/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=600))["choices"][0]["logprobs"]["content"][0]["top_logprobs"]


def reading(top_logprobs: list) -> tuple:
    """(P("yes"), P("no")) of the first answer token. "Yes", " yes" and "yes" are one word. A word that is not in
    the list has no reading: None, and no floor takes its place."""
    probability: dict = {"yes": None, "no": None}
    for entry in top_logprobs:
        word = entry["token"].strip().lower()
        if word in probability:
            probability[word] = (probability[word] or 0.0) + math.exp(entry["logprob"])
    return probability["yes"], probability["no"]


def score(yes, no):
    """log P("yes") - log P("no"), or None if a reading is missing."""
    return None if yes is None or no is None else math.log(yes) - math.log(no)


def decision(good: list, bad: list) -> str:
    """The registered rule on the step arm. good and bad hold the scores of the steps with both readings."""
    if len(good) < SCORABLE_MIN or len(bad) < SCORABLE_MIN:
        return NO_VERDICT
    good_share = share([value >= THRESHOLD for value in good])
    bad_share = share([value >= THRESHOLD for value in bad])
    return PASS if at_least(good_share, GOOD_REACH_MIN) and round(bad_share, 9) <= BAD_REACH_MAX else FAIL


def summary(steps: list, scores: list) -> dict:
    """The counts by class and arm, the interval by task, the counts by task and by tool, and the decision. No task text."""
    readings = {(s["id"], s["arm"]): s for s in scores}
    result = {"tasks": len({s["task"] for s in steps}), "arms": {}}
    scored = {}
    for arm in ARMS:
        for label in (GOOD, BAD):
            chosen = [s for s in steps if s["label"] == label]
            values = {s["id"]: score(readings[s["id"], arm]["yes"], readings[s["id"], arm]["no"]) for s in chosen}
            reach = defaultdict(list)  # task: a flag for each step with a score
            for s in chosen:
                if values[s["id"]] is not None:
                    reach[s["task"]].append(values[s["id"]] >= THRESHOLD)
            scored[arm, label] = [v for v in values.values() if v is not None]
            flags = [flag for task in reach.values() for flag in task]
            result["arms"].setdefault(arm, {})[label] = {
                "steps": len(chosen), "missing": len(chosen) - len(flags), "reach": sum(flags),
                "share": share(flags), "interval_by_task": task_interval(reach), "tasks": len(reach)}
    result["decision"] = decision(scored["step", GOOD], scored["step", BAD])
    # The tasks have no name in the report: their names come from the private task set.
    result["by_task"] = sorted(counts_by(steps, readings, lambda s: s["task"]).values(), reverse=True)
    result["by_tool"] = counts_by(steps, readings, lambda s: "+".join(sorted(set(s["tools"]))))
    return result


def task_interval(reach: dict):
    """The 95 % interval of the share of steps that reach THRESHOLD, with the tasks drawn again with replacement."""
    if not reach:
        return None
    draw, tasks, shares = random.Random(SEED), sorted(reach), []
    for _ in range(DRAWS):
        flags = [flag for task in draw.choices(tasks, k=len(tasks)) for flag in reach[task]]
        shares.append(sum(flags) / len(flags))
    shares.sort()
    return [round(shares[int(0.025 * DRAWS)], 3), round(shares[int(0.975 * DRAWS) - 1], 3)]


def counts_by(steps: list, readings: dict, key) -> dict:
    """[good steps, good steps that reach, bad steps, bad steps that reach] on the step arm, for each value of key(step)."""
    counts = defaultdict(lambda: [0, 0, 0, 0])
    for s in steps:
        value = score(readings[s["id"], "step"]["yes"], readings[s["id"], "step"]["no"])
        column = 0 if s["label"] == GOOD else 2
        counts[key(s)][column] += 1
        counts[key(s)][column + 1] += value is not None and value >= THRESHOLD
    return dict(counts)


if __name__ == "__main__":
    sys.exit(main())
