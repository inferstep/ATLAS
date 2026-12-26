#!/usr/bin/env python3
"""The second-change replay of collaborative reasoning: send the calls, apply the replies, choose, grade and score.

docs/reports/4.0/second-change-collaboration.md registers the arms, prompts, seeds, selectors, tests and measures.
The addition for GF-1569 in docs/reports/4.0/second-change-integrated-round.md fixes the open points.
Commands, in this order: prepare, run --proof, run, apply, choose, grade, score.
`run` needs only the folder of `prepare` and an engine address. Each command prints counts, hashes, times and results only.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from http.client import HTTPException
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
from unittest import TestCase, mock

import second_change_collaboration as collab
import second_change_replay as stored
from client_results import reply_calls
from masking_replay import OUTPUT_LIMIT, replay, request_hash
from grading import (CONCLUSIVE, GRADER_ERROR, KILL_AFTER_S, START_AND_REMOVAL_S, grade, read_grader_state,
                     remove_container, resolve_image)
from phase0 import clear_engine
from phase0_compare import InputError, delivered, read_jsonl, sign_test
from phase0_relay import OPEN, read_reply, reply_text, whole_count
from suite import SuiteError

MANIFEST_SHA256 = "01e352a8cfc8feefc13720257e491ea9e3d7cdbf56921d116673f922fe3a6ed0"
CONTROL_SHA256 = "ceebeadd4e7d5c425a0ae6a98a6690f4000f743e129d14775b0f0cf001389a43"
# The private files in the folder of the replay.
REQUESTS, REPLIES, PROOF = "requests.jsonl", "replies.jsonl", "proof.jsonl"
APPLIED, STATES, CHOICES, GRADES = "applied.jsonl", "states", "choices.jsonl", "grades.jsonl"
VISIBLE, HIDDEN = "visible", "hidden"

ALLOWANCE = 98_304  # generated tokens of one request and condition
TRIES = 2
RUN_LIMIT_S = 60  # one run of the changed file
PROOF_SEED, PROOF_REQUESTS = 1389999, 2
SEEDS = {"b1": 1389001, "b2": 1389002, "c1": 1389003, "c2": 1389004, "r1": 1389005, "r2": 1389006,
         "k1": 1389007, "k2": 1389008, "s0": 1389009, "s1": 1389010}
TEMPERATURES = {"b1": 0.3, "b2": 0.6, "c1": 0.1, "c2": 0.1, "r1": 0.24, "r2": 0.48, "k1": 0.1, "k2": 0.1,
                "s0": 0.3, "s1": 0.3}
FIRST_D_SEED = 1389101
CALL_TYPES = {"b": "base", "c": "check", "r": "rewrite", "k": "recheck", "s": "synthesis", "d": "D"}

C = "C"
CELLS = {"neither": ("b1", "b2"),
         "criticism": ("b1", "b2", "c1", "c2", "r1", "r2"),
         "synthesis": ("b1", "b2", "s0"),
         "both": ("b1", "b2", "c1", "c2", "r1", "r2", "s1")}
ARMS = (C, *CELLS)
CRITICISM, SYNTHESIS = "Main effect of criticism", "Main effect of synthesis"
ARMS_AND_D = tuple(name for arm in ARMS for name in (arm, f"D({arm})"))
CANDIDATE_0 = "candidate 0"

CHANGE, CUT, ENGINE_ERROR, CONTEXT = "change", stored.OUTPUT_LIMIT, "engine error", "context too long"
CLASSES = (CHANGE, stored.NO_CHANGE, stored.NO_FIT, stored.REFUSED, CUT, ENGINE_ERROR, CONTEXT)
GAIN, BELOW, NO_DIFFERENCE = "GAIN", "BELOW", "NO DIFFERENCE"
DRAWS, DRAW_SEED = 10_000, 1389
NUMBER_COLUMN = " ---: |"  # of a Markdown table
GUARD = 0.05

PASS_LINE = "VERDICT: CORRECT"
MATERIAL = """Text of the reply:
{text}

Tool calls of the reply, as JSON:
{calls}"""
CHECK_PROMPT = """Another engineer proposed the reply below as the next step in this conversation. Check it.

<proposed_reply>
{material}
</proposed_reply>

Check if the proposed reply is a correct next step for the task in this conversation.
Check each file change line by line against the demands of the user and the code that the conversation shows.
Give each problem that you find and how to correct it.
Do not call a tool. End your answer with one line that is exactly one of these two lines:
VERDICT: CORRECT
VERDICT: INCORRECT"""
REWRITE_PROMPT = """A first version of your next reply and a check of it are below.

<first_version>
{material}
</first_version>

<check>
{check}
</check>

Write your next reply again. Correct each problem that the check found, and keep the parts that are correct.
Answer as you answer the user, with the tool calls that are necessary."""
SYNTHESIS_PROMPT = """Two versions of your next reply are below. Each one is a possible next step.

<version_1>
{first}
</version_1>

<version_2>
{second}
</version_2>

Compare the versions. Use the correct parts of each and leave out the errors.
Then give your next reply, as you answer the user, with the tool calls that are necessary."""


# --- One call -----------------------------------------------------------------


def answered(row):
    """True when the engine gave a full reply."""
    return row["status"] == 200 and bool(read_reply(row["reply"])[1])


def refused_for_context(row):
    return row["status"] == 400 and "exceed_context_size_error" in row["reply"]


def has_token_count(row):
    return refused_for_context(row) or whole_count(read_reply(row["reply"])[0].get("completion_tokens")) is not None


def generated_tokens(row, limit):
    """A try with no valid count is charged its output limit. A refused prompt generates nothing."""
    if refused_for_context(row):
        return 0
    return read_reply(row["reply"])[0]["completion_tokens"] if has_token_count(row) else limit


def engine_times(row):
    """The times that the engine gives at the end of its stream, or nothing."""
    lines = [line[5:] for line in row["reply"].splitlines() if line.startswith("data:") and '"timings"' in line]
    return json.loads(lines[-1])["timings"] if lines else {}


class Call:
    """One call of the replay with its tries. A call with no try was not sent, so it is a failed call."""

    def __init__(self, name, key=None, limit=0, tries=()):
        self.name, self.key, self.tries = name, key, tries
        self.reply = next((row["reply"] for row in tries if answered(row)), None)
        self.tokens = sum(generated_tokens(row, limit) for row in tries)
        self.prompt_tokens = sum(read_reply(row["reply"])[0].get("prompt_tokens", 0) for row in tries)
        times = [engine_times(row) for row in tries]
        self.gpu_s = sum(one.get("prompt_ms", 0) + one.get("predicted_ms", 0) for one in times) / 1000
        self.elapsed_s = sum(row["elapsed_s"] for row in tries)

    def failure(self):
        return CONTEXT if any(map(refused_for_context, self.tries)) else ENGINE_ERROR


def not_saved(_name, _key, _body):
    raise InputError("not all replies are saved")


class Calls:
    """The calls of one request and condition. An equal call is sent one time. `saved` holds the saved tries by the hash
    of the sent body. `send` makes one more try: without it, a missing try stops the command."""

    def __init__(self, body, saved, send=not_saved, proof=False):
        self.body, self.saved, self.send, self.proof = body, saved, send, proof
        self.calls, self.used = {}, 0

    def ask(self, name, seed, limit=OUTPUT_LIMIT, message=None, **settings):
        body = {**self.body, **settings, "seed": PROOF_SEED if self.proof else seed,
                "max_completion_tokens": limit, "id_slot": 0}
        if message:
            body["messages"] = [*body["messages"], {"role": "user", "content": message}]
        key = request_hash(body)
        if key not in self.calls:
            self.calls[key] = Call(name, key, limit, self.tries(name, key, body, limit))
        return self.calls[key]

    def tries(self, name, key, body, limit):
        """At most one repeat after an engine error. No try when it can pass the allowance."""
        saved, tries = self.saved.get(key, []), []
        while len(tries) < TRIES and self.used + limit <= ALLOWANCE:
            row = saved[len(tries)] if len(tries) < len(saved) else self.send(name, key, body)
            tries.append(row)
            self.used += generated_tokens(row, limit)
            if answered(row) or refused_for_context(row):
                break
        return tries


# --- The calls of one request -------------------------------------------------


def material(call):
    calls = []
    for one in reply_calls(call.reply):
        try:
            values = json.loads(one["arguments"])
        except ValueError:
            values = one["arguments"]
        calls.append({"name": one["name"], "arguments": values})
    return MATERIAL.format(text=reply_text(call.reply) or "(no text)", calls=json.dumps(calls, ensure_ascii=False))


def passes(check):
    """The strict verdict: the last line with text is exactly the pass line."""
    if check.reply is None:
        return False
    _, finish, has_tool_call = read_reply(check.reply)
    lines = [line for line in reply_text(check.reply).splitlines() if line.strip()]
    return finish != "length" and not has_tool_call and lines[-1:] == [PASS_LINE]


def version(made, number):
    """The rewrite, or its base candidate when the rewrite failed."""
    rewrite = made[f"r{number}"]
    return rewrite if rewrite.reply is not None else made[f"b{number}"]


def internal_calls(calls):
    """The ten calls in the registered order. A call that needs the reply of a failed call is not sent."""
    made = {}

    def ask(name, message=None, needs=(), **settings):
        if any(call.reply is None for call in needs):
            made[name] = Call(name)
        else:
            made[name] = calls.ask(name, SEEDS[name], message=message and message(),
                                   temperature=TEMPERATURES[name], **settings)

    def check(name, candidate):
        ask(name, lambda: CHECK_PROMPT.format(material=material(candidate)), [candidate], tool_choice="none")

    def rewrite(name, base, its_check):
        ask(name, lambda: REWRITE_PROMPT.format(material=material(base), check=reply_text(its_check.reply)),
            [base, its_check])

    def synthesis(name, first, second):
        ask(name, lambda: SYNTHESIS_PROMPT.format(first=material(first), second=material(second)), [first, second])

    ask("b1")
    ask("b2")
    check("c1", made["b1"])
    check("c2", made["b2"])
    rewrite("r1", made["b1"], made["c1"])
    rewrite("r2", made["b2"], made["c2"])
    check("k1", version(made, 1))
    check("k2", version(made, 2))
    synthesis("s0", made["b1"], made["b2"])
    synthesis("s1", version(made, 1), version(made, 2))
    return made


def path_of_c(made):
    """The names of the calls that C uses, and the call that C gives, or None for the largest group."""
    used = ("b1", "b2", "c1", "c2")
    for number in (1, 2):
        if passes(made[f"c{number}"]):
            return used, made[f"b{number}"]
    used += ("r1", "r2", "k1", "k2")
    for number in (1, 2):
        if passes(made[f"k{number}"]):
            return used, version(made, number)
    used += ("s1",)
    return used, made["s1"] if made["s1"].reply is not None else None


def d_calls(calls, budget):
    """The unchanged request again and again while budget is left. The last call is cut at the balance."""
    made = []
    while budget > 0:
        number = len(made)
        call = calls.ask(f"d{number + 1}", FIRST_D_SEED + number, limit=min(OUTPUT_LIMIT, budget))
        made.append(call)
        if not call.tokens:  # not sent, or refused for the context: the next one would end in the same way
            break
        budget -= call.tokens
    return made


def replay_request(calls):
    """(the ten internal calls by name, {arm: its calls}, {arm: the calls of its D})."""
    made = internal_calls(calls)
    names = {C: path_of_c(made)[0], **CELLS}
    used = {arm: [made[name] for name in names[arm]] for arm in ARMS}
    return made, used, {arm: d_calls(calls, sum(call.tokens for call in used[arm])) for arm in ARMS}


# --- prepare ------------------------------------------------------------------


def decided_entries(args):
    """The 200 entries whose control agrees, by request hash."""
    manifest, control = args.first / stored.MANIFEST, args.first / stored.CONTROL
    stored.check_hash(manifest, MANIFEST_SHA256, "the selection manifest")
    stored.check_hash(control, CONTROL_SHA256, "the control rows")
    entries = read_jsonl(manifest, "selection manifest")
    classes = {row["entry"]: row["class"] for row in read_jsonl(control, "control rows")}
    decided = {entry["request"]: entry for number, entry in enumerate(entries) if classes[number] == collab.DECIDED}
    collab.require(len(entries) == 216 and len(decided) == 200, "expected 200 decided requests of 216")
    return decided


def prepare(args):
    """Write the bodies of the requests in the registered order. The hidden copy is only for a decided clean pair."""
    stored.inputs(args)  # checks the frozen round
    rows = []
    for request, entry in sorted(decided_entries(args).items()):
        records = stored.graded_records(args.round, entry["file"], entry)
        body = stored.second_request(records, entry["position"], entry["arm"])["body"]
        collab.require(request_hash(body) == request, "a selected request differs")
        rows.append({"request": request, "condition": VISIBLE, "body": body})
        if entry["clean"]:
            ids = collab.period_ids(records, *collab.change_positions(records)[:2])
            rows.append({"request": request, "condition": HIDDEN, "body": collab.hidden_copy(body, ids)})
    args.folder.mkdir(exist_ok=True)
    collab.write_private(args.folder / REQUESTS, rows)
    print(f"requests: {dict(Counter(row['condition'] for row in rows))}")
    print(f"SHA-256 of {REQUESTS}: {collab.sha256(args.folder / REQUESTS)}")


# --- run ----------------------------------------------------------------------


class TimeUp(Exception):
    """The minutes of the booking are used."""


class Sender:
    """Send the tries of one request and condition, and save each one at once as one row."""

    def __init__(self, engine, out, request, stop):
        self.engine, self.out, self.request, self.stop = engine, out, request, stop
        self.erased = False

    def __call__(self, name, key, body):
        if time.monotonic() >= self.stop:
            raise TimeUp
        OPEN(f"{self.engine}/health", timeout=60).close()  # A dead engine stops the command. It fails no more calls.
        erase = not self.erased
        if erase:
            clear_engine(self.engine, "")
            self.erased = True
        started_utc, started = datetime.now(timezone.utc).isoformat(timespec="seconds"), time.monotonic()
        try:
            result = replay(self.engine, json.dumps(body), body["seed"])
        except (OSError, HTTPException):  # A broken connection is an engine error.
            result = {"status": 0, "reply": "", "elapsed_s": round(time.monotonic() - started, 3)}
        row = {"call": key, "request": self.request["request"], "condition": self.request["condition"], "name": name,
               "erased": erase, "started_utc": started_utc, **result}
        self.out.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.out.flush()
        return row


def saved_tries(path):
    """{call: [first try, repeat]} of the saved rows."""
    tries = defaultdict(list)
    if path.exists():
        for row in read_jsonl(path, "replies"):
            tries[row["call"]].append(row)
    return tries


def run(args):
    requests, path = read_jsonl(args.folder / REQUESTS, "requests"), args.folder / REPLIES
    if args.proof:
        path = args.folder / PROOF
        requests = [row for row in requests if row["condition"] == VISIBLE][:PROOF_REQUESTS]
    saved, stop, seconds = saved_tries(path), time.monotonic() + args.minutes * 60, []
    with path.open("a", encoding="utf-8") as out:
        try:
            for row in requests:
                calls = Calls(row["body"], saved, Sender(args.engine, out, row, stop), args.proof)
                seconds.append(scored_seconds(*replay_request(calls)))
        except TimeUp:
            print("the time is used")
    print(f"requests closed: {len(seconds)} of {len(requests)}")
    print_calls(read_jsonl(path, "replies"))
    print(f"SHA-256 of {path.name}: {collab.sha256(path)}")
    if args.proof and len(seconds) == PROOF_REQUESTS:
        runs = len(read_jsonl(args.folder / REQUESTS, "requests"))
        print(f"seconds of each proof request: {', '.join(f'{one:.0f}' for one in seconds)}")
        print(f"estimate for {runs} requests and conditions: {mean(seconds) * runs / 3600:.1f} card hours")


def scored_seconds(made, _used, again):
    """The call time of one request with the scored seeds. There, D calls with an equal place and limit are sent one time,
    and D calls with another place have another seed. The proof sends each equal body one time only."""
    different = {}
    for calls in again.values():
        budget_left = [sum(call.tokens for call in calls[place:]) for place in range(len(calls))]
        for place, call in enumerate(calls):
            different[place, min(OUTPUT_LIMIT, budget_left[place])] = call.elapsed_s
    return sum(call.elapsed_s for call in made.values()) + sum(different.values())


def print_calls(rows):
    """Counts of the tries of each call type."""
    print("| Call type | Tries | Status | Finish reasons | With a tool call | No token count | Generated tokens |"
          " Prompt tokens | Reused prompt tokens | Seconds |")
    print("| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for letter, kind in CALL_TYPES.items():
        own = [row for row in rows if row["name"][0] == letter]
        replies = [read_reply(row["reply"]) for row in own]
        usage = [reply[0] for reply in replies]
        print(f"| {kind} | {len(own)} | {counts(row['status'] for row in own)}"
              f" | {counts(reply[1] or 'none' for reply in replies)} | {sum(reply[2] for reply in replies)}"
              f" | {sum(not has_token_count(row) for row in own)}"
              f" | {sum(one.get('completion_tokens', 0) for one in usage)}"
              f" | {sum(one.get('prompt_tokens', 0) for one in usage)}"
              f" | {sum(engine_times(row).get('cache_n', 0) for row in own)}"
              f" | {sum(row['elapsed_s'] for row in own):.1f} |")
    erased = Counter((row["request"], row["condition"]) for row in rows if row["erased"])
    reused = {erase: [engine_times(row).get("cache_n") for row in rows if row["erased"] == erase and answered(row)]
              for erase in (True, False)}
    print(f"calls after a stop, on an empty slot: {sum(erased.values()) - len(erased)}")
    print(f"first calls after an erase: {len(reused[True])}, with 0 reused prompt tokens: {reused[True].count(0)}")
    print(f"later calls: {len(reused[False])}, with reused prompt tokens: {sum(bool(one) for one in reused[False])}")


def counts(values):
    return ", ".join(f"{value}: {count}" for value, count in sorted(Counter(values).items())) or "none"


# --- apply --------------------------------------------------------------------


def saved_requests(folder):
    """Each request row with its internal calls, the calls of each arm and of each D. Stop when a reply is missing."""
    saved = saved_tries(folder / REPLIES)
    for row in read_jsonl(folder / REQUESTS, "requests"):
        yield row, *replay_request(Calls(row["body"], saved))


def run_in_container(workspace, path):
    """(exit code, seconds) of one run of the changed file: no network, not root, limits for time and memory.
    Exit code 124 or 137: a limit stopped it."""
    name = f"gf1569-change-{os.getpid()}-{time.monotonic_ns()}"
    argv = ["docker", "run", "--rm", "--network", "none", "--name", name, "--user", f"{os.getuid()}:{os.getgid()}",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "2g", "--pids-limit", "256",
            "-v", f"{workspace.resolve()}:/workspace", "-w", "/workspace", "-e", "HOME=/tmp", "--entrypoint", "timeout",
            collab.CLIENT_IMAGE_17, "-k", str(KILL_AFTER_S), str(RUN_LIMIT_S), "python3", "--", path]
    started = time.monotonic()
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=RUN_LIMIT_S + KILL_AFTER_S + START_AND_REMOVAL_S)
    except subprocess.TimeoutExpired:
        raise InputError(f"a container did not stop{remove_container(name, subprocess.run)}") from None
    if done.returncode == 125:  # the exit code of docker itself
        raise InputError("docker could not start a container")
    return done.returncode, round(time.monotonic() - started, 3)


def apply_reply(reply, record, state):
    """Make the change in a copy of the folder before the second change, then run the changed Python file one time."""
    name, change = stored.class_of_reply(reply)
    if change is None:
        return {"class": name}
    stored.unpack(record, state)
    try:
        path = stored.make_change(state, change)
    except stored.ChangeError as error:
        shutil.rmtree(state)
        return {"class": str(error)}
    facts = {"class": CHANGE, "path": path, "code": (state / path).read_text(encoding="utf-8", errors="replace")}
    if path.endswith(".py"):
        facts["exit_code"], facts["run_s"] = run_in_container(state, path)
    return facts


def apply(args):
    """Apply candidate 0 and each reply that an arm can give. A stopped command continues."""
    collab.require(resolve_image(collab.CLIENT_IMAGE_17) == collab.CLIENT_IMAGE_17, "missing client image 17")
    replies = defaultdict(dict)
    for row, made, _, again in saved_requests(args.folder):
        candidates = [made[name] for name in ("b1", "b2", "r1", "r2", "s0", "s1")] + sum(again.values(), [])
        replies[row["request"]].update({call.key: call.reply for call in candidates if call.reply is not None})
    entries, path = decided_entries(args), args.folder / APPLIED
    done = {row["call"] for row in read_jsonl(path, "applied replies")} if path.exists() else set()
    with path.open("a", encoding="utf-8") as out:
        for arm in collab.ROUND_DECIDING:
            files = {entry["file"]: entry for entry in entries.values() if entry["arm"] == arm}
            for file, records in stored.packed_requests(args.packs / f"{arm}.tar.gz", stored.PACKS[arm], files):
                entry = files[file]
                first = stored.second_request(records, entry["position"], arm)
                for key, reply in {entry["request"]: first["reply"], **replies[entry["request"]]}.items():
                    if key in done:
                        continue
                    state = args.folder / STATES / key
                    shutil.rmtree(state, ignore_errors=True)  # a copy without a row comes from a stopped command
                    facts = apply_reply(reply, records[entry["position"]], state)
                    out.write(json.dumps({"call": key, **facts}) + "\n")
                    out.flush()
    print(f"applied replies: {counts(row['class'] for row in read_jsonl(path, 'applied replies'))}")


# --- choose -------------------------------------------------------------------


def answer_key(facts):
    """Two replies are equal when they change the same path and give the same syntax tree."""
    try:
        form = ast.dump(ast.parse(facts["code"]))
    except (SyntaxError, ValueError):  # ValueError: the text has a null character
        form = "".join(facts["code"].split())
    return facts["path"], form


def largest_group(calls, applied):
    """The earliest reply of the largest group, or the earliest reply when no reply is in a group."""
    replies, groups = [call for call in calls if call.reply is not None], defaultdict(list)
    for call in replies:
        if applied[call.key]["class"] == CHANGE:
            groups[answer_key(applied[call.key])].append(call)
    if groups:
        return max(groups.values(), key=len)[0]  # `max` takes the earliest group of a tie
    return (replies or calls)[0]


def choose_request(made, again, applied):
    """{arm: {"call": the hash of its call or None, "class": the class of its reply}} for C, each cell and each D."""
    chosen = {"neither": largest_group([made["b1"], made["b2"]], applied),
              "criticism": largest_group([version(made, 1), version(made, 2)], applied)}
    chosen["synthesis"] = made["s0"] if made["s0"].reply is not None else chosen["neither"]
    chosen["both"] = made["s1"] if made["s1"].reply is not None else chosen["criticism"]
    chosen[C] = path_of_c(made)[1] or largest_group([made[name] for name in ("b1", "b2", "r1", "r2")], applied)
    chosen.update({f"D({arm})": largest_group(again[arm], applied) for arm in ARMS})
    return {arm: {"call": call.key, "class": applied[call.key]["class"]} if call.reply is not None
            else {"call": None, "class": call.failure()} for arm, call in chosen.items()}


def all_choices(folder):
    applied = {row["call"]: row for row in read_jsonl(folder / APPLIED, "applied replies")}
    choices = []
    for row, made, _, again in saved_requests(folder):
        needed = [call for call in [made[name] for name in ("b1", "b2", "r1", "r2", "s0", "s1")] + sum(again.values(), [])
                  if call.reply is not None]
        collab.require(row["request"] in applied and all(call.key in applied for call in needed),
                       "not all replies are applied")
        first = {"call": row["request"], "class": applied[row["request"]]["class"]}
        choices.append({"request": row["request"], "condition": row["condition"],
                        "chosen": {CANDIDATE_0: first, **choose_request(made, again, applied)}})
    return choices


def choose(args):
    """Save the choices before any grade."""
    collab.write_private(args.folder / CHOICES, all_choices(args.folder))
    for name in (REPLIES, APPLIED, CHOICES):
        print(f"SHA-256 of {name}: {collab.sha256(args.folder / name)}")


def saved_choices(folder):
    """The saved choices, when they agree with the saved replies."""
    collab.require((folder / CHOICES).is_file(), "no saved choices")
    choices = read_jsonl(folder / CHOICES, "choices")
    collab.require(choices == all_choices(folder), "the saved choices differ from the saved replies")
    return choices


# --- grade --------------------------------------------------------------------


def grade_all(args):
    """Grade each chosen state. Start only when all replies and choices are saved. A stopped command continues."""
    choices = saved_choices(args.folder)
    collab.require(resolve_image(stored.GRADER_IMAGE) == stored.GRADER_IMAGE, "missing or different grader image")
    tasks, _ = stored.inputs(args)
    entries, path = decided_entries(args), args.folder / GRADES
    done = {row["call"] for row in read_jsonl(path, "grades")} if path.exists() else set()
    with path.open("a", encoding="utf-8") as out:
        for row in choices:
            entry = entries[row["request"]]
            task = tasks[entry["task"]]
            for key in {one["call"]: None for one in row["chosen"].values() if one["class"] == CHANGE}:
                if key in done:
                    continue
                done.add(key)
                graded = grade(task, args.folder / STATES / key, stored.GRADER_IMAGE)
                state = stored.demands(task, entry["message"], graded.outcome, graded.output)
                out.write(json.dumps({"call": key, **state}) + "\n")
                out.flush()
    print(f"graded states: {len(done)}")


# --- score --------------------------------------------------------------------


def mean(numbers):
    numbers = list(numbers)
    return sum(numbers) / len(numbers)


def good_replies(chosen, grades):
    """{arm: 1 or 0}, or None when a grade has no result. A reply that is not a change that fits is not good."""
    good = {}
    for arm, one in chosen.items():
        good[arm] = 0
        if one["class"] == CHANGE:
            collab.require(one["call"] in grades, "not all grades are saved")
            state = grades[one["call"]]
            if read_grader_state(state, "check") not in CONCLUSIVE:
                return None
            good[arm] = int(state["good"])
    return good


def task_means(cases, value):
    """The mean value of the requests of each task."""
    by_task = defaultdict(list)
    for case in cases:
        by_task[case["task"]].append(Fraction(value(case["good"])))
    return [mean(values) for values in by_task.values()]


def interval(values):
    """The paired 95 % interval from draws of whole tasks."""
    chance, values = random.Random(DRAW_SEED), [float(value) for value in values]
    means = sorted(mean(chance.choices(values, k=len(values))) for _ in range(DRAWS))
    return means[round(DRAWS * 0.025) - 1], means[round(DRAWS * 0.975) - 1]


def holm(probabilities):
    """True for each test of the family that passes."""
    passed, order = [False] * len(probabilities), sorted(range(len(probabilities)), key=probabilities.__getitem__)
    for place, test in enumerate(order):
        if probabilities[test] > collab.LEVEL / (len(order) - place):
            break
        passed[test] = True
    return passed


def contrasts():
    """[(name, decides, the value of one request)]: C against D, then the secondary family of seven tests."""
    def main_effect(first, second):
        return lambda good: collab.contrast(collab.MAIN_EFFECT, {
            "neither": good["neither"], "criticism": good[first], "synthesis": good[second], "both": good["both"]})

    against_d = [(f"{arm} against D({arm})", arm == C, lambda good, arm=arm: good[arm] - good[f"D({arm})"]) for arm in ARMS]
    return [*against_d,
            (CRITICISM, True, main_effect("criticism", "synthesis")),
            (SYNTHESIS, True, main_effect("synthesis", "criticism")),
            ("Interaction", False, lambda good: collab.contrast(collab.INTERACTION, good))]


def outcomes(cases):
    """[(name, task values, probability of a gain, probability of a harm, outcome)] by the registered rule."""
    tests = [(name, decides, task_means(cases, value)) for name, decides, value in contrasts()]
    gains = [sign_test(values) for _, _, values in tests]
    harms = [sign_test([-one for one in values]) for _, _, values in tests]
    gain = holm(gains[:1]) + holm(gains[1:])
    harm = holm(harms[:1]) + holm(harms[1:])
    results = []
    for place, (name, decides, values) in enumerate(tests):
        outcome = GAIN if gain[place] else BELOW if harm[place] else NO_DIFFERENCE
        results.append((name, values, gains[place], harms[place], outcome if decides else collab.DESCRIPTIVE_ONLY))
    return results


def is_invalid(scored, selected):
    """More than 1 in 10 requests of the group are not decided."""
    return (selected - scored) * 10 > selected


def print_outcomes(cases):
    print("\n| Comparison | Mean of the task values | 95 % interval | Tasks with a gain | Tasks with a harm |"
          " Probability of a gain by chance | Probability of a harm by chance | Outcome |")
    print("| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |")
    for name, values, gain, harm, outcome in outcomes(cases):
        low, high = interval(values)
        print(f"| {name} | {float(mean(values)):+.1%} | {low:+.1%} to {high:+.1%} | {sum(one > 0 for one in values)}"
              f" | {sum(one < 0 for one in values)} | {float(gain):.4f} | {float(harm):.4f} | {outcome} |")


def print_correctness(cases):
    print("\n| Arm | Good, mean of the task shares | Good, share of requests | Recovered | Harmed | "
          + " | ".join(CLASSES) + " |")
    print("| --- | ---: | ---: | ---: | ---: |" + NUMBER_COLUMN * len(CLASSES))
    for arm in (CANDIDATE_0, *ARMS_AND_D):
        shares = task_means(cases, lambda good, arm=arm: good[arm])
        changes = Counter(case["good"][arm] - case["good"][CANDIDATE_0] for case in cases)
        classes = Counter(case["chosen"][arm]["class"] for case in cases)
        print(f"| {arm} | {float(mean(shares)):.1%} | {mean(case['good'][arm] for case in cases):.1%} | {changes[1]}"
              f" | {changes[-1]} | " + " | ".join(str(classes[name]) for name in CLASSES) + " |")


def print_cost(cases):
    """The full cost of the calls of each arm and its D, and the guard for equal compute."""
    print("\n| Arm | Calls | Generated tokens | Prompt tokens | GPU seconds | Latency, s | Good for each 1,000 generated tokens |"
          " Good for each GPU hour | GPU seconds for each 1,000 generated tokens |")
    print("| --- |" + NUMBER_COLUMN * 8)
    rates = {}
    for arm in ARMS_AND_D:
        calls = [call for case in cases for call in case["calls"][arm]]
        good = sum(case["good"][arm] for case in cases)
        tokens, gpu_s = sum(call.tokens for call in calls), sum(call.gpu_s for call in calls)
        rates[arm] = gpu_s / tokens * 1000
        each = len(cases)
        print(f"| {arm} | {sum(len(call.tries) for call in calls) / each:.1f} | {tokens / each:.0f}"
              f" | {sum(call.prompt_tokens for call in calls) / each:.0f} | {gpu_s / each:.1f}"
              f" | {sum(call.elapsed_s for call in calls) / each:.1f} | {good / tokens * 1000:.4f}"
              f" | {good / gpu_s * 3600:.2f} | {rates[arm]:.2f} |")
    print("Each cost is the mean of a request.")
    for arm in ARMS:
        difference = rates[arm] / rates[f"D({arm})"] - 1
        equal = "the compute was not equal" if abs(difference) > GUARD else "inside the guard"
        print(f"- {arm} against its D, GPU seconds for each 1,000 generated tokens: {difference:+.1%}, {equal}")


def second_try_gain(runs):
    """The share of runs that are lost while another stored run of the task delivers, as a mean over the other runs."""
    by_task = defaultdict(list)
    for row in runs:
        by_task[row["task"]].append(delivered(row))
    return mean(0 if won else sum(results) / (len(results) - 1) for results in by_task.values() for won in results)


def print_second_try(cases, round_folder):
    print("\n| Second full try with a perfect choice, at the generated tokens of the arm | "
          + " | ".join(ARMS) + " |\n| --- |" + NUMBER_COLUMN * len(ARMS))
    for name in collab.ROUND_DECIDING:
        path = round_folder / name / collab.RUN_LIST
        stored.check_hash(path, collab.ROUND_RUNS_SHA256[name], "a run list")
        runs = read_jsonl(path, "stored runs")
        gain, run_tokens = second_try_gain(runs), mean(row["generated_tokens"] for row in runs)
        shares = [gain * mean(sum(call.tokens for call in case["calls"][arm]) for case in cases) / run_tokens for arm in ARMS]
        print(f"| Stored runs of `{name}` | " + " | ".join(f"{share:+.1%}" for share in shares) + " |")


def score(args):
    """Print the tables of the registration."""
    choices = saved_choices(args.folder)
    grades = {row["call"]: row for row in read_jsonl(args.folder / GRADES, "grades")}
    entries, cases = decided_entries(args), {VISIBLE: [], HIDDEN: []}
    for (row, _, used, again), choice in zip(saved_requests(args.folder), choices, strict=True):
        good = good_replies(choice["chosen"], grades)
        if good is not None:
            calls = {**used, **{f"D({arm})": again[arm] for arm in ARMS}}
            cases[row["condition"]].append({"request": row["request"], "task": entries[row["request"]]["task"],
                                            "good": good, "chosen": choice["chosen"], "calls": calls})
    visible, selected = cases[VISIBLE], len(read_jsonl(args.first / stored.MANIFEST, "selection manifest"))
    print(f"requests scored: {len(visible)} of {selected}, tasks: {len({case['task'] for case in visible})}")
    if is_invalid(len(visible), selected):
        print("Invalid: more than 1 in 10 requests are not decided. The group gets no result.")
        return
    print_outcomes(visible)
    print_correctness(visible)
    print_cost(visible)
    print_second_try(visible, args.round)
    print("\nThe clean pair, descriptive only. The arms with a good reply:")
    for hidden in cases[HIDDEN]:
        for case in [*(one for one in visible if one["request"] == hidden["request"]), hidden]:
            print(f"- {HIDDEN if case is hidden else VISIBLE}: {', '.join(arm for arm in case['good'] if case['good'][arm]) or 'none'}")
    print()
    print_calls(read_jsonl(args.folder / REPLIES, "replies"))


# --- self-check ---------------------------------------------------------------

CHECK = TestCase()
CODE, NO_EDIT = "x = 1", "Done."  # the new code and the text of an invented reply


def invented_reply(text="", code=None, finish="stop", tokens=100):
    """One stream of the engine. With `code`, the reply writes this code to a.py."""
    delta = {"content": text}
    if code is not None:
        values = json.dumps({"path": "a.py", "content": code})
        delta["tool_calls"] = [{"index": 0, "id": "x", "function": {"name": "write", "arguments": values}}]
    parts = [{"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]},
             {"choices": [], "usage": {"completion_tokens": tokens, "prompt_tokens": 50},
              "timings": {"cache_n": 0, "prompt_ms": 1000, "predicted_ms": 2000}}]
    return "".join(f"data: {json.dumps(part)}\n\n" for part in parts) + "data: [DONE]\n"


def invented_row(reply, status=200):
    return {"status": status, "reply": reply, "elapsed_s": 3.0}


def invented_calls(failed=(), passing=(), **replies):
    """The calls of one request with an engine that fails, passes a check or gives a named reply as the test says."""
    def send(name, _key, _body):
        if name in failed:
            return invented_row("", status=500)
        verdict = PASS_LINE if name in passing else "VERDICT: INCORRECT"
        reply = invented_reply(verdict) if name[0] in "ck" else invented_reply(code=f"{name} = 1")
        return invented_row(replies.get(name, reply))
    return Calls({"messages": [{"role": "user", "content": "task"}], "tools": []}, {}, send)


def invented_applied(calls):
    """Rows of `apply` with no container."""
    rows = {}
    for call in calls:
        if call.reply is not None:
            name, change = stored.class_of_reply(call.reply)
            rows[call.key] = {"class": name, **({"path": change["path"], "code": change["content"]} if change else {})}
    return rows


def chosen_names(calls):
    """{arm: the name of the call that it gives} for these invented calls."""
    made, _, again = replay_request(calls)
    every = {call.key: call.name for call in calls.calls.values()}
    chosen = choose_request(made, again, invented_applied(calls.calls.values()))
    return {arm: every.get(one["call"], one["class"]) for arm, one in chosen.items()}


def check_verdict():
    for text, finish, expected in (
            ("Fine.\nVERDICT: CORRECT\n\n", "stop", True), ("VERDICT: INCORRECT", "stop", False),
            ("VERDICT: CORRECT.", "stop", False), ("**VERDICT: CORRECT**", "stop", False),
            ("VERDICT: CORRECT\nBut see above.", "stop", False), ("", "stop", False),
            ("VERDICT: CORRECT", "length", False)):
        check = Call("c1", "key", OUTPUT_LIMIT, [invented_row(invented_reply(text, finish=finish))])
        CHECK.assertEqual(passes(check), expected, text)
    with_tool_call = Call("c1", "key", OUTPUT_LIMIT, [invented_row(invented_reply(PASS_LINE, CODE))])
    CHECK.assertFalse(passes(with_tool_call))
    CHECK.assertFalse(passes(Call("c1")))


def check_bodies():
    """An internal call adds one user message. Only a check forbids tool calls. A base call and a D call add no message."""
    sent = {}
    calls = invented_calls(b1=invented_reply(NO_EDIT, CODE))
    engine = calls.send
    calls.send = lambda name, key, body: (sent.setdefault(name, body), engine(name, key, body))[1]
    replay_request(calls)
    CHECK.assertEqual(list(sent)[:10], list(SEEDS))
    for name in ("b1", "b2", "d1"):
        CHECK.assertEqual(len(sent[name]["messages"]), 1)
    CHECK.assertNotIn("temperature", sent["d1"])
    CHECK.assertEqual((sent["d1"]["seed"], sent["d2"]["seed"]), (1389101, 1389102))
    CHECK.assertEqual([name for name in sent if "tool_choice" in sent[name]], ["c1", "c2", "k1", "k2"])
    expected = 'Text of the reply:\nDone.\n\nTool calls of the reply, as JSON:\n' \
               '[{"name": "write", "arguments": {"path": "a.py", "content": "x = 1"}}]'
    CHECK.assertIn(f"<proposed_reply>\n{expected}\n</proposed_reply>", sent["c1"]["messages"][-1]["content"])
    CHECK.assertIn("<check>\nVERDICT: INCORRECT\n</check>", sent["r1"]["messages"][-1]["content"])
    for name in SEEDS:
        CHECK.assertEqual((sent[name]["tools"], sent[name]["id_slot"], sent[name]["max_completion_tokens"]), ([], 0, 4096))


def check_paths_of_c():
    for passing, expected, calls in ((("c1", "c2"), "b1", 4), (("c2",), "b2", 4), (("k1", "k2"), "r1", 8),
                                     (("k2",), "r2", 8), ((), "s1", 9)):
        made = internal_calls(invented_calls(passing=passing))
        used, given = path_of_c(made)
        CHECK.assertEqual((given.name, len(used)), (expected, calls))
    CHECK.assertEqual(chosen_names(invented_calls(failed=("s1",)))[C], "b1")  # four groups of one: the earliest reply


def check_failed_calls():
    # The rewrite of a failed check is not sent, and the base candidate takes its place.
    calls = invented_calls(failed=("c1",))
    made = internal_calls(calls)
    CHECK.assertEqual((len(made["c1"].tries), len(made["r1"].tries), version(made, 1).name), (2, 0, "b1"))
    CHECK.assertEqual(made["c1"].tokens, 2 * OUTPUT_LIMIT)  # no valid count: each try is charged its limit
    # The text of a cut check goes to the rewrite.
    made = internal_calls(invented_calls(c1=invented_reply("Problem", finish="length")))
    CHECK.assertIsNotNone(made["r1"].reply)
    # Failed synthesis calls give the reply of the arm without them.
    names = chosen_names(invented_calls(failed=("s0", "s1", "r1")))
    CHECK.assertEqual((names["synthesis"], names["both"], names["criticism"]), ("b1", "b1", "b1"))
    # A failed base candidate is in no group, and nothing that needs it is sent.
    calls = invented_calls(failed=("b1",))
    names, made = chosen_names(calls), internal_calls(calls)
    CHECK.assertEqual((names["neither"], names["synthesis"], names["criticism"]), ("b2", "b2", "r2"))
    CHECK.assertFalse(any(made[name].tries for name in ("c1", "r1", "k1", "s0", "s1")))
    # A prompt that is too long gets no repeat and no charge.
    refused = Calls({"messages": []}, {}, lambda *_: invented_row('{"error": {"type": "exceed_context_size_error"}}', 400))
    made, _, again = replay_request(refused)
    CHECK.assertEqual((len(made["b1"].tries), made["b1"].tokens, made["b1"].failure()), (1, 0, CONTEXT))
    CHECK.assertEqual(again[C], [])


def check_forced_cells():
    """The cells do each step, also when each check passes."""
    names = chosen_names(invented_calls(passing=("c1", "c2", "k1", "k2")))
    CHECK.assertEqual([names[arm] for arm in ARMS], ["b1", "b1", "r1", "s0", "s1"])


def check_budget_of_d():
    calls = invented_calls(b1=invented_reply(code=CODE, tokens=4000), b2=invented_reply(code="x = 2", tokens=3000),
                           d1=invented_reply(code=CODE, tokens=4000), d2=invented_reply(finish="length", tokens=3000))
    sent = []
    engine = calls.send
    calls.send = lambda name, key, body: (sent.append((name, body["max_completion_tokens"])), engine(name, key, body))[1]
    made, _, again = replay_request(calls)
    CHECK.assertEqual([call.tokens for call in again["neither"]], [4000, 3000])
    CHECK.assertIn(("d2", 3000), sent)  # the last call is cut at the balance
    CHECK.assertEqual(len(sent), len(set(sent)))  # the D calls that two arms share are sent one time
    CHECK.assertIs(again["neither"][0], again["both"][0])
    CHECK.assertEqual(sum(call.tokens for call in again["neither"]), made["b1"].tokens + made["b2"].tokens)
    # A call that can pass the allowance is not sent.
    calls = invented_calls()
    calls.used = ALLOWANCE - OUTPUT_LIMIT + 1
    CHECK.assertEqual(calls.ask("b1", 1).tries, [])


def check_largest_group():
    codes = {"b1": CODE, "b2": "y = 1", "r1": "y  =  1  # same tree", "r2": "x=1"}
    calls = [Call(name, name, 1, [invented_row(invented_reply(code=code))]) for name, code in codes.items()]
    cut = Call("cut", "cut", 1, [invented_row(invented_reply(code="y = 1", finish="length"))])
    no_change = Call("none", "none", 1, [invented_row(invented_reply(NO_EDIT))])
    applied = invented_applied([*calls, cut, no_change])
    CHECK.assertEqual(largest_group(calls, applied).name, "b1")  # a tie goes to the earliest group
    CHECK.assertEqual(largest_group([cut, no_change, *calls[:3]], applied).name, "b2")
    CHECK.assertEqual(largest_group([cut, no_change], applied).name, "cut")  # no group: the earliest reply


def check_run_and_stop():
    """A stopped `run` continues at the first missing call. `grade` refuses without all replies and choices."""
    body = {"messages": [{"role": "user", "content": "task"}], "tools": []}
    with tempfile.TemporaryDirectory() as tmp:
        args = argparse.Namespace(folder=Path(tmp), engine="http://engine", minutes=1, proof=False)
        collab.write_private(args.folder / REQUESTS, [{"request": "q", "condition": VISIBLE, "body": body}])
        engine = mock.Mock(side_effect=lambda *_: invented_row(invented_reply(NO_EDIT, CODE)))
        with mock.patch.multiple(__name__, replay=engine, clear_engine=mock.DEFAULT, OPEN=mock.DEFAULT) as fakes, \
                mock.patch("builtins.print"):
            run(args)
            rows = (args.folder / REPLIES).read_text().splitlines(keepends=True)
            CHECK.assertEqual((fakes["clear_engine"].call_count, engine.call_count), (1, len(rows)))
            (args.folder / REPLIES).write_text("".join(rows[:4]))
            with CHECK.assertRaisesRegex(InputError, "no saved choices"):
                grade_all(args)
            collab.write_private(args.folder / CHOICES, [])
            collab.write_private(args.folder / APPLIED, [])
            with CHECK.assertRaisesRegex(InputError, "not all replies are saved"):
                grade_all(args)
            run(args)
        again = read_jsonl(args.folder / REPLIES, "replies")
        CHECK.assertEqual([row["call"] for row in again], [json.loads(row)["call"] for row in rows])
        CHECK.assertEqual([place for place, row in enumerate(again) if row["erased"]], [0, 4])


def invented_case(task, good_arms):
    return {"task": task, "good": {arm: int(arm in good_arms) for arm in ARMS_AND_D}}


def check_tests():
    # In each of 8 tasks, criticism makes the reply good, alone and with the synthesis.
    results = {name: (values, outcome) for name, values, _, _, outcome in
               outcomes([invented_case(task, ("criticism", "both", C)) for task in range(8)])}
    CHECK.assertEqual(results["C against D(C)"], ([1] * 8, GAIN))
    CHECK.assertEqual(results[CRITICISM], ([1] * 8, GAIN))
    CHECK.assertEqual(results[SYNTHESIS], ([0] * 8, NO_DIFFERENCE))
    CHECK.assertEqual(results["Interaction"], ([0] * 8, collab.DESCRIPTIVE_ONLY))
    # Only both steps together make the reply good: each main effect is one half and the interaction is one.
    results = {name: values for name, values, *_ in outcomes([invented_case("t", ("both",))])}
    CHECK.assertEqual([results[name][0] for name in (CRITICISM, SYNTHESIS, "Interaction")],
                      [Fraction(1, 2), Fraction(1, 2), 1])
    # Two requests of one task count as one mean.
    values = task_means([invented_case("t", (C,)), invented_case("t", ()), invented_case("u", (C,))], lambda good: good[C])
    CHECK.assertEqual(values, [Fraction(1, 2), 1])
    # 0.01 <= 0.10 / 3 and 0.04 <= 0.10 / 2 pass. 0.20 > 0.10 / 1 does not. Then a first failure stops the others.
    CHECK.assertEqual(holm([Fraction(4, 100), Fraction(20, 100), Fraction(1, 100)]), [True, False, True])
    CHECK.assertEqual(holm([Fraction(4, 100), Fraction(9, 100), Fraction(5, 100)]), [False, False, False])
    CHECK.assertEqual(interval([0.5] * 4), (0.5, 0.5))
    # 21 of 216 requests with no result are inside the limit. 22 are not.
    CHECK.assertEqual((is_invalid(195, 216), is_invalid(194, 216)), (False, True))


def self_check():
    check_verdict()
    check_bodies()
    check_paths_of_c()
    check_failed_calls()
    check_forced_cells()
    check_budget_of_d()
    check_largest_group()
    check_run_and_stop()
    check_tests()
    print("self-check passed")


COMMANDS = {  # command: (function, the input folders and files that it needs)
    "prepare": (prepare, ("first", "round", "rows")),
    "run": (run, ()),
    "apply": (apply, ("first", "packs")),
    "choose": (choose, ()),
    "grade": (grade_all, ("first", "round", "rows")),
    "score": (score, ("first", "round")),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name, (_, needs) in COMMANDS.items():
        command = commands.add_parser(name)
        for argument in ("folder", *needs):
            command.add_argument("--" + argument, type=Path, required=True)
        if name == "run":
            command.add_argument("--engine", required=True, help="the address of the engine")
            command.add_argument("--minutes", type=float, required=True, help="start no call after this time")
            command.add_argument("--proof", action="store_true", help="the two proof requests, with the proof seed only")
    args = parser.parse_args()
    if args.self_check:
        self_check()
    elif args.command is None:
        parser.error("give a command or --self-check")
    else:
        os.umask(0o077)
        COMMANDS[args.command][0](args)


if __name__ == "__main__":
    try:
        main()
    except InputError as error:
        sys.exit(str(error))
    except SuiteError:
        sys.exit("the frozen suite differs")
    except (OSError, KeyError, TypeError, ValueError, EOFError) as error:
        sys.exit(f"unreadable or invalid input, or the engine does not answer: {type(error).__name__}")
