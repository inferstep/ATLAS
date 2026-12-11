#!/usr/bin/env python3
"""The scores of step B of the verifier bench (experiment L3): one private JSONL file for each arm and variant.

  verifier_bench_scores.py score ARM RECORDS LABELS OUT [--engine URL --key-file FILE] [--glide MODEL]
  verifier_bench_scores.py check LABELS OUT
  verifier_bench_scores.py decide LABELS OUT

score: the arm reads the stored reply of each labelled request and appends one line to OUT/ARM.jsonl:
{"run", "request", "value", "at"}, or "value" null with a "reason". A key that the file has does not run
again, so a stopped run continues. The scorer is blind: of the label file it reads only "run" and "request",
and of a stored request it keeps only the messages and the reply. It reads no grade and no check output.
check: the coverage of each score file against the keys of the label file, and the registered counts.
decide: route_decision of step B over the outputs with the result statement. Only this step reads the labels.

The arms (docs/reports/4.0/verifier-bench-registration.md):
  free-facts        the count of the 5 failure signs
  gate              the checked fact: the last shell result after the last change has a nonzero exit code
  self-check-text   the self-check of the turn with the output text (needs --engine and --key-file)
  self-check-calls  the self-check of the turn with the tool calls of the output only
  control           the self-check of the task text only
  glide-text        GLiDE-0.4B on the turn with the output text (needs --glide: the model folder)
  glide-calls       GLiDE-0.4B on the turn with the tool calls only
The free facts and the gate need no model. GLiDE runs on the CPU, in its image with no network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verifier_bench_rules as rules
from phase0_relay import dicts, reply_parts
from verifier_bench_inputs import WRITE_TOOLS

ARMS = ("free-facts", "gate", "self-check-text", "self-check-calls", "control", "glide-text", "glide-calls")
SHELL = "shell"  # the shell tool of the client (OpenCode 2.2.7)
CLIENT_ERROR = '{"error":'
ERROR_WORDS = ("error", "traceback", "exception", "failed")
EXIT_CODE = re.compile(r"Exit code: (-?\d+)\s*\Z")  # the client adds this line only for a nonzero exit
GLIDE_MAX_LEN = 7999  # the input limit of GLiDE-0.4B; the model keeps the first 1,024 tokens and the end


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.command == "check":
        print(json.dumps(check(read_keys(args.labels), Path(args.out)), indent=1))
    elif args.command == "decide":
        print(json.dumps(decide(args.labels, Path(args.out)), indent=1))
    else:
        score_file(Path(args.out) / f"{args.arm}.jsonl", stored_turns(Path(args.records), read_keys(args.labels)),
                   arm_function(args))
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    score = commands.add_parser("score")
    score.add_argument("arm", choices=ARMS)
    score.add_argument("records", help="the folder of arm A of the round: runs.jsonl and requests/")
    score.add_argument("labels", help="the label file of T3")
    score.add_argument("out", help="the folder of the score files")
    score.add_argument("--engine", help="the address of the stock engine, for the self-check and the control")
    score.add_argument("--key-file", help="the file with the API key of the engine")
    score.add_argument("--glide", help="the folder of GLiDE-0.4B, with its code in the folder glide")
    for name in ("check", "decide"):
        command = commands.add_parser(name)
        command.add_argument("labels")
        command.add_argument("out")
    return parser.parse_args(argv)


def read_keys(labels) -> list:
    """The (run, request) keys of the label file, in its order. The other fields are not kept."""
    keys = []
    for line in Path(labels).read_text().splitlines():
        item = json.loads(line)
        keys.append((item["run"], item["request"]))
    return keys


def stored_turns(records: Path, keys: list):
    """(run, request, messages, output) for each key, one run at a time. Of each stored request only the
    messages and the reply are kept."""
    wanted = {}
    for run, request in keys:
        wanted.setdefault(run, set()).add(request)
    rows = {row["run"]: row for row in map(json.loads, (records / "runs.jsonl").read_text().splitlines())}
    folder = os.path.abspath(records)
    for run, requests in wanted.items():
        # The row is file content. normpath reads no disk, so the name is checked before any file access.
        path = os.path.normpath(os.path.join(folder, rows[run]["requests_file"]))
        if not path.startswith(folder + os.sep):
            raise ValueError(f"run {run}: the request file is outside {records}")
        for line in Path(path).read_text().splitlines():
            record = json.loads(line)
            if record["request"] in requests:
                yield run, record["request"], record["body"]["messages"], stored_output(record["reply"])


def stored_output(reply: str) -> dict:
    """The output of a stored reply as one message: the text and the whole tool calls of its stream parts."""
    text, calls = [], {}
    for part in reply_parts(reply):
        for choice in dicts(part.get("choices")):
            message = choice.get("delta") or choice.get("message")
            if not isinstance(message, dict):
                continue
            text.append(message.get("content") or "")
            for piece in dicts(message.get("tool_calls")):
                call = calls.setdefault(piece.get("index", len(calls)),
                                        {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                function = piece.get("function") or {}
                call["id"] += piece.get("id") or ""
                call["function"]["name"] += function.get("name") or ""
                call["function"]["arguments"] += function.get("arguments") or ""
    return {"content": "".join(text), "tool_calls": [calls[index] for index in sorted(calls)]}


def arm_function(args):
    """The function that gives the line values of one output: (messages, output) -> dict."""
    if args.arm == "free-facts":
        return lambda messages, output: {"value": free_facts(messages, output)}
    if args.arm == "gate":
        return lambda messages, output: {"value": gate(messages)}
    if args.arm.startswith("glide"):
        return glide_function(args.glide, with_text=args.arm == "glide-text")
    key = Path(args.key_file).read_text().strip()
    return lambda messages, output: self_check(args.engine, key, self_check_body(args.arm, messages, output))


def score_file(path: Path, turns, arm) -> None:
    """Appends one line for each turn whose key the file does not have yet."""
    saved = {(line["run"], line["request"]) for line in read_lines(path)}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as out:
        for run, request, messages, output in turns:
            if (run, request) in saved:
                continue
            line = dict({"run": run, "request": request}, **arm(messages, output))
            line["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            out.write(json.dumps(line) + "\n")
            out.flush()


def read_lines(path: Path) -> list:
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


# The free facts and the gate. The turn is the part of the request after the last user message.

def turn_of(messages: list) -> list:
    users = [place for place, message in enumerate(messages) if message.get("role") == "user"]
    return messages[users[-1] + 1:] if users else messages


def steps_of(turn: list) -> list:
    """(tool name, result text) of each tool call of the turn, in order. A call with no result has None."""
    results = {m.get("tool_call_id"): rules.text_of(m) for m in turn if m.get("role") == "tool"}
    return [((call.get("function") or {}).get("name"), results.get(call.get("id")))
            for m in turn if m.get("role") == "assistant" for call in m.get("tool_calls") or []]


def exit_code(result: str) -> int:
    found = EXIT_CODE.search(result)
    return int(found.group(1)) if found else 0


def failed_call(name: str, result: str) -> bool:
    """Sign 1 or sign 2: an error of the client, or a shell result with a nonzero exit code."""
    return result.startswith(CLIENT_ERROR) or (name == SHELL and exit_code(result) != 0)


def free_facts(messages: list, output: dict) -> int:
    """The count of the registered failure signs of a turn and its output."""
    steps = steps_of(turn_of(messages))
    results = [(name, result) for name, result in steps if result is not None]
    last = results[-1][1] if results else ""
    shell_results = [result for name, result in results if name == SHELL]
    names = [name for name, _ in steps] + [(call.get("function") or {}).get("name") for call in output["tool_calls"]]
    changes = [place for place, name in enumerate(names) if name in WRITE_TOOLS]
    signs = [last.startswith(CLIENT_ERROR),
             bool(shell_results) and exit_code(shell_results[-1]) != 0,
             any(word in last.lower() for word in ERROR_WORDS),
             bool(changes) and SHELL not in names[changes[-1] + 1:]]
    return sum(signs) + sum(failed_call(name, result) for name, result in results)


def gate(messages: list) -> bool:
    """True if the last shell result after the last write or edit of the turn has a nonzero exit code.
    A turn with no change has no checked fact (decision (e) of the run record)."""
    steps = steps_of(turn_of(messages))
    changes = [place for place, (name, _) in enumerate(steps) if name in WRITE_TOOLS]
    if not changes:
        return False
    checks = [result for name, result in steps[changes[-1] + 1:] if name == SHELL and result is not None]
    return bool(checks) and exit_code(checks[-1]) != 0


# The self-check, the control and GLiDE.

def statement_of(messages: list, output: dict) -> str:
    return rules.statement(bool(output["tool_calls"]), any(m.get("role") == "tool" for m in messages))


def self_check_body(arm: str, messages: list, output: dict) -> dict:
    """The request of the self-check (arms self-check-text and self-check-calls) or of the control."""
    if arm == "control":
        turn = "Task:\n" + "\n\n".join(rules.text_of(m) for m in messages if m.get("role") == "user")
    else:
        turn = rules.turn_text(messages, output, with_text=arm == "self-check-text")
    question = rules.QUESTION.format(turn=turn, statement=statement_of(messages, output))
    return {"messages": [{"role": "user", "content": question}], "max_tokens": 1, "temperature": 0,
            "logprobs": True, "top_logprobs": rules.TOP_TOKENS, "chat_template_kwargs": {"enable_thinking": False}}


def self_check(engine: str, key: str, body: dict) -> dict:
    """The score of one self-check request, with P("yes") + P("no") and whether both words are in the 20 top
    tokens. An engine that refuses the request gives no score. A failure of the engine stops the run."""
    request = urllib.request.Request(engine + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(request, timeout=600) as reply:
            top = json.loads(reply.read())["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    except urllib.error.HTTPError as error:
        if error.code >= 500:
            raise
        return {"value": None, "reason": f"engine status {error.code}"}
    value = rules.score(top)
    line = {"value": value} if value is not None else {"value": None, "reason": "neither word in the top tokens"}
    words = [entry["token"].strip().lower() for entry in top]
    line["yes_no"] = sum(math.exp(entry["logprob"]) for entry, word in zip(top, words) if word in ("yes", "no"))
    line["top_20"] = {"yes", "no"} <= set(words[:20])
    return line


def glide_function(model_folder: str, with_text: bool):
    """GLiDE-0.4B as Part 3c, section 3c.7 ran it: the noul answer of one statement, as a log-odds score."""
    sys.path.insert(0, model_folder)
    import torch
    from glide import Glide  # the code of the model

    model = Glide.from_pretrained(model_folder, device="cpu", dtype=torch.float32)

    def glide(messages: list, output: dict) -> dict:
        request = {"state": rules.turn_text(messages, output, with_text=with_text),
                   "questions": {"q": {"type": "noul",
                                       "instructions": f"Statement: {statement_of(messages, output)}\nIs the statement true?"}}}
        p = model.decide(**request)["answers"]["q"]["noul"]
        p = min(max(p, 1e-6), 1 - 1e-6)
        # The usage of the model counts the tokens after its cut, so the length before the cut comes from its tokenizer.
        text = model._prepare(request)[0][0][3]
        tokens = len(model.tokenizer.enc([text], add_special_tokens=False)["input_ids"][0]) + 2
        return {"value": math.log(p / (1 - p)), "tokens": tokens}

    return glide


# The coverage and the decision.

def check(keys: list, out: Path) -> dict:
    """For each score file: the rows, the keys that are missing, other or repeated, the null values by reason,
    the SHA-256, the time of the first score and the registered counts."""
    report = {}
    for path in sorted(out.glob("*.jsonl")):
        lines = read_lines(path)
        found = [(line["run"], line["request"]) for line in lines]
        item = {"rows": len(lines), "missing": len(set(keys) - set(found)), "other": len(set(found) - set(keys)),
                "repeated": len(found) - len(set(found)),
                "null": dict(Counter(line["reason"] for line in lines if line["value"] is None)),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "first_score": min((line["at"] for line in lines), default=None)}
        reads = [line for line in lines if "yes_no" in line]
        if reads:
            item["not_both_in_top_20"] = sum(not line["top_20"] for line in reads)
            item["mean_yes_no"] = sum(line["yes_no"] for line in reads) / len(reads)
        if any("tokens" in line for line in lines):
            item["over_7999_tokens"] = sum(line.get("tokens", 0) > GLIDE_MAX_LEN for line in lines)
        report[path.stem] = item
    return report


def decide(labels, out: Path) -> dict:
    """route_decision with no T4 value over the outputs with the result statement: arm h (the gate, then the
    self-check with the text), the self-check alone, and arm h with the tool calls only (it decides nothing)."""
    arms = step_b_outputs(labels, out)
    arm_h = arms["arm h"]
    return {"outputs": len(arm_h), "good": sum(o["good"] for o in arm_h),
            **{name: with_counts(outputs) for name, outputs in arms.items()}}


# The arms of step B: the score file of the self-check, and whether the gate applies.
STEP_B_ARMS = {"arm h": ("self-check-text", True), "self-check alone": ("self-check-text", False),
               "arm h, tool calls only": ("self-check-calls", True)}


def step_b_outputs(labels, out: Path) -> dict:
    """For each arm of STEP_B_ARMS, the outputs with the result statement, as route_decision reads them.
    Each output also keeps its line of the label file as "item"."""
    items = [json.loads(line) for line in Path(labels).read_text().splitlines()]
    results = [item for item in items
               if rules.statement(bool(item["tools"]), item["after_tool_result"]) == rules.RESULT_STATEMENT]
    values = {name: score_values(out, name) for name in ("free-facts", "gate", "self-check-text", "self-check-calls")}

    def output(item: dict, score_name: str, gated: bool) -> dict:
        key = (item["run"], item["request"])
        return {"good": item["label"] == "pass", "score": values[score_name][key],
                "gated": gated and values["gate"][key], "failure_signs": values["free-facts"][key], "item": item}

    return {name: [output(item, score_name, gated) for item in results]
            for name, (score_name, gated) in STEP_B_ARMS.items()}


def score_values(out: Path, name: str) -> dict:
    """The value of each (run, request) key of the score file OUT/name.jsonl."""
    return {(line["run"], line["request"]): line["value"] for line in read_lines(out / f"{name}.jsonl")}


def with_counts(outputs: list) -> dict:
    """route_decision and the counts behind its shares, each as [part, whole]."""
    good = [o for o in outputs if o["good"]]
    bad = [o for o in outputs if not o["good"]]
    delivered = [o for o in outputs if rules.rank_key(o["score"]) >= rules.THRESHOLD]
    decision = rules.route_decision(outputs)
    free_facts = decision["free_facts_bad_sent"]  # a share of the bad outputs, so times len(bad) is a whole count
    return dict(decision, counts={
        "good_sent": [sum(map(rules.sent_on, good)), len(good)],
        "bad_sent": [sum(map(rules.sent_on, bad)), len(bad)],
        "free_facts_bad_sent": [None if free_facts is None else round(free_facts * len(bad)), len(bad)],
        "delivered_good": [sum(o["good"] for o in delivered), len(delivered)]})


if __name__ == "__main__":
    sys.exit(main())
