#!/usr/bin/env python3
"""The second-change replay of collaborative reasoning: send the calls, apply the replies, choose, grade and score.

docs/reports/4.0/second-change-collaboration.md registers the arms, prompts, seeds, selectors, tests and measures.
The additions for GF-1569 and GF-1574 in docs/reports/4.0/second-change-integrated-round.md fix the open points.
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
from operator import itemgetter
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
from grading import (CONCLUSIVE, KILL_AFTER_S, START_AND_REMOVAL_S, grade, read_grader_state, remove_container,
                     resolve_image)
from phase0 import clear_engine
from phase0_compare import InputError, delivered, read_jsonl, sign_test
from phase0_relay import OPEN, read_reply, reply_parts, reply_text, whole_count
from suite import SuiteError

MANIFEST_SHA256 = "01e352a8cfc8feefc13720257e491ea9e3d7cdbf56921d116673f922fe3a6ed0"
CONTROL_SHA256 = "ceebeadd4e7d5c425a0ae6a98a6690f4000f743e129d14775b0f0cf001389a43"
# The list that `prepare` wrote before the proof: 200 visible requests and one hidden copy.
REQUESTS_SHA256 = "c594dd67ec7104292c616a9922cf9d10223f589a24eedb1c8afb54266af2c901"
# The private files in the folder of the replay.
REQUESTS, REPLIES, PROOF = "requests.jsonl", "replies.jsonl", "proof.jsonl"
APPLIED, STATES, CHOICES, GRADES = "applied.jsonl", "states", "choices.jsonl", "grades.jsonl"
VISIBLE, HIDDEN = "visible", "hidden"

ALLOWANCE = 98_304  # generated tokens of one request and condition
CHECK_REASONING = 2048  # reasoning tokens of a check or a recheck: without a limit, most checks gave no text
TRIES = 2
RUN_LIMIT_S = 60  # one run of the changed file
PROOF_SEED, PROOF_REQUESTS = 1389999, 6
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
NOT_SENT = "not sent"  # no budget or no allowance was left
CLASSES = (CHANGE, stored.NO_CHANGE, stored.NO_FIT, stored.REFUSED, CUT, ENGINE_ERROR, CONTEXT, NOT_SENT)
GAIN, BELOW, NO_DIFFERENCE = "GAIN", "BELOW", "NO DIFFERENCE"
DRAWS, DRAW_SEED = 10_000, 1389
NUMBER_COLUMN = " ---: |"  # of a Markdown table
GUARD = Fraction(5, 100)

PASS_LINE, FAIL_LINE = "VERDICT: CORRECT", "VERDICT: INCORRECT"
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


def reported(row, name):
    """A token count of the engine, or None when it is not valid."""
    return whole_count(read_reply(row["reply"])[0].get(name))


def has_token_count(row):
    return refused_for_context(row) or reported(row, "completion_tokens") is not None


def generated_tokens(row, limit):
    """A try with no valid count is charged its output limit. A refused prompt generates nothing."""
    if refused_for_context(row):
        return 0
    return reported(row, "completion_tokens") if has_token_count(row) else limit


def engine_times(row):
    """The times that the engine gives at the end of its stream, or nothing."""
    times = [part["timings"] for part in reply_parts(row["reply"]) if isinstance(part.get("timings"), dict)]
    return times[-1] if times else {}


def gpu_seconds(row):
    """The exact sum, so that the comparison with the 5 % guard has no rounding error."""
    times = engine_times(row)
    return sum(Fraction(str(times.get(name) or 0)) for name in ("prompt_ms", "predicted_ms")) / 1000


class Call:
    """One call of the replay. `tries` gives (key, saved row, charged tokens) of each try. With no try, it was not sent."""

    def __init__(self, name, tries=()):
        self.name, self.tries = name, tries
        rows = [row for _, row, _ in tries]
        self.key, self.reply = next(((key, row["reply"]) for key, row, _ in tries if answered(row)), (None, None))
        self.tokens = sum(tokens for _, _, tokens in tries)
        self.prompt_tokens = sum(reported(row, "prompt_tokens") or 0 for row in rows)
        self.gpu_s = sum(gpu_seconds(row) for row in rows)
        self.elapsed_s = sum(row["elapsed_s"] for row in rows)

    def failure(self):
        """The class of a call with no reply."""
        if not self.tries:
            return NOT_SENT
        return CONTEXT if any(refused_for_context(row) for _, row, _ in self.tries) else ENGINE_ERROR


def not_saved(_name, _key, _body):
    raise InputError("not all replies are saved")


class Calls:
    """The calls of one request and condition. An equal try is sent one time, as a first try or as a repeat of any call.
    `saved` holds the saved rows by the key of the try. `send` makes one more try: without it, a missing try stops the
    command."""

    def __init__(self, body, saved, send=not_saved, proof=False):
        self.body, self.saved, self.send, self.proof = body, saved, send, proof
        self.tries, self.used = {}, 0

    def ask(self, name, seed, budget=ALLOWANCE, message=None, **settings):
        """One call, with at most one repeat after an engine error. Each try is charged before the next limit."""
        body = {**self.body, **settings, "seed": PROOF_SEED if self.proof else seed, "id_slot": 0}
        if message:
            body["messages"] = [*body["messages"], {"role": "user", "content": message}]
        tries = []
        for _ in range(TRIES):
            limit = min(OUTPUT_LIMIT, budget - sum(tokens for _, _, tokens in tries))
            body["max_completion_tokens"] = limit
            key = request_hash(body)
            if tries and tries[0][0] == key:  # the same body failed in this call: send it again
                key += "-repeat"
            one = self.one_try(name, key, body) if limit > 0 else None
            if one is None:
                break
            tries.append(one)
            if answered(one[1]) or refused_for_context(one[1]):
                break
        return Call(name, tries)

    def one_try(self, name, key, body):
        """(key, row, charged tokens) of a try, or None when it can pass the allowance. An equal try is charged one time."""
        if key not in self.tries:
            limit = body["max_completion_tokens"]
            if self.used + limit > ALLOWANCE:
                return None
            row = self.saved[key] if key in self.saved else self.send(name, key, body)
            self.tries[key] = key, row, generated_tokens(row, limit)
            self.used += self.tries[key][2]
        return self.tries[key]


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
    return check.reply is not None and verdict_line(check.reply) == PASS_LINE


def verdict_line(reply):
    """The last line with text when it is exactly a verdict, or None. A cut reply and a tool call give no verdict."""
    _, finish, has_tool_call = read_reply(reply)
    lines = [line for line in reply_text(reply).splitlines() if line.strip()]
    if finish == "length" or has_tool_call or not lines or lines[-1] not in (PASS_LINE, FAIL_LINE):
        return None
    return lines[-1]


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
        ask(name, lambda: CHECK_PROMPT.format(material=material(candidate)), [candidate], tool_choice="none",
            reasoning_budget_tokens=CHECK_REASONING)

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
    """The unchanged request again and again while budget is left. Each try is cut at the balance."""
    made = []
    while budget > 0:
        number = len(made)
        call = calls.ask(f"d{number + 1}", FIRST_D_SEED + number, budget)
        made.append(call)
        if not call.tokens or call.failure() == CONTEXT:  # not sent, or refused: the next one would be too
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
    listed_requests(args.folder)
    print(f"SHA-256 of {REQUESTS}: {REQUESTS_SHA256}")


def listed_requests(folder):
    """The full registered list, in its order. The hash refuses an omission, a duplicate and a changed body."""
    stored.check_hash(folder / REQUESTS, REQUESTS_SHA256, "the request list")
    return read_jsonl(folder / REQUESTS, "requests")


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


def saved_rows(path):
    """{key of the try: its row}."""
    rows = read_jsonl(path, "replies") if path.exists() else []
    saved = {row["call"]: row for row in rows}
    collab.require(len(saved) == len(rows), "a try is saved two times")
    return saved


def run(args):
    requests, path = listed_requests(args.folder), args.folder / REPLIES
    runs = len(requests)
    if args.proof:
        path = args.folder / PROOF
        requests = [row for row in requests if row["condition"] == VISIBLE][:PROOF_REQUESTS]
    saved, stop, seconds = saved_rows(path), time.monotonic() + args.minutes * 60, []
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
    print("| Call type | Tries | Status | Finish reasons | With a tool call | Context too long | No token count |"
          " With a verdict line | Generated tokens | Prompt tokens | Reused prompt tokens | Seconds |")
    print("| --- | ---: | --- | --- |" + NUMBER_COLUMN * 8)
    for letter, kind in CALL_TYPES.items():
        own = [row for row in rows if row["name"][0] == letter]
        replies = [read_reply(row["reply"]) for row in own]
        print(f"| {kind} | {len(own)} | {counts(row['status'] for row in own)}"
              f" | {counts(reply[1] or 'none' for reply in replies)} | {sum(reply[2] for reply in replies)}"
              f" | {sum(map(refused_for_context, own))} | {sum(not has_token_count(row) for row in own)}"
              f" | {sum(verdict_line(row['reply']) is not None for row in own)}"
              f" | {sum(reported(row, 'completion_tokens') or 0 for row in own)}"
              f" | {sum(reported(row, 'prompt_tokens') or 0 for row in own)}"
              f" | {sum(engine_times(row).get('cache_n') or 0 for row in own)}"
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
    saved = saved_rows(folder / REPLIES)
    for row in listed_requests(folder):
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


def make_private(folder):
    """Only the owner gets access. The archive and the container give other modes. The right to run a file stays."""
    for path in [folder, *folder.rglob("*")]:
        if not path.is_symlink():
            path.chmod(path.stat().st_mode & 0o700)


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
    make_private(state)
    return facts


def apply(args):
    """Apply candidate 0 and each reply that an arm can give. A stopped command continues."""
    for arm in collab.ROUND_DECIDING:  # before a file runs or a row is saved: the reader checks the hash at its end only
        stored.check_hash(args.packs / f"{arm}.tar.gz", stored.PACKS[arm], f"the {arm} pack")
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


def reply_of_d(made, calls, applied):
    """The largest group of a D. A D with no budget has no call. It has the prompt of b1, so a refused b1 is its cause."""
    if calls:
        return largest_group(calls, applied)
    return made["b1"] if made["b1"].failure() == CONTEXT else Call("d1")


def choose_request(made, again, applied):
    """{arm: {"call": the hash of its call or None, "class": the class of its reply}} for C, each cell and each D."""
    chosen = {"neither": largest_group([made["b1"], made["b2"]], applied),
              "criticism": largest_group([version(made, 1), version(made, 2)], applied)}
    chosen["synthesis"] = made["s0"] if made["s0"].reply is not None else chosen["neither"]
    chosen["both"] = made["s1"] if made["s1"].reply is not None else chosen["criticism"]
    chosen[C] = path_of_c(made)[1] or largest_group([made[name] for name in ("b1", "b2", "r1", "r2")], applied)
    chosen.update({f"D({arm})": reply_of_d(made, again[arm], applied) for arm in ARMS})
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


def rate(amount, base):
    """The exact rate, or None: with a zero base, or with no amount, it is not defined."""
    return Fraction(amount) / Fraction(base) if base and amount is not None else None


def shown(value, form):
    return "unavailable" if value is None else format(float(value), form)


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


def visibility(visible, hidden):
    """The rows of visible - hidden on the clean pairs, all descriptive only. First the evidence family: a test for C and
    each cell. Then the change of each advantage over D and of the interaction, with an interval only."""
    seen = {case["request"]: case["good"] for case in visible}
    pairs = [{"task": case["task"], "good": (seen[case["request"]], case["good"])}
             for case in hidden if case["request"] in seen]
    if not pairs:
        return []

    def differences(value):
        return task_means(pairs, lambda pair: value(pair[0]) - value(pair[1]))

    results = []
    for arm in ARMS:
        values = differences(itemgetter(arm))
        results.append((arm, values, sign_test(values), sign_test([-one for one in values]), collab.DESCRIPTIVE_ONLY))
    for name, _, value in contrasts():
        if name not in (CRITICISM, SYNTHESIS):
            results.append((f"Change: {name}", differences(value), None, None, collab.DESCRIPTIVE_ONLY))
    return results


def is_invalid(scored, selected):
    """More than 1 in 10 requests of the group are not decided."""
    return (selected - scored) * 10 > selected


def print_comparisons(results):
    print("\n| Comparison | Mean of the task values | 95 % interval | Tasks with a gain | Tasks with a harm |"
          " Probability of a gain by chance | Probability of a harm by chance | Outcome |")
    print("| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |")
    for name, values, gain, harm, outcome in results:
        low, high = interval(values)
        chances = "no test | no test" if gain is None else f"{float(gain):.4f} | {float(harm):.4f}"
        print(f"| {name} | {float(mean(values)):+.1%} | {low:+.1%} to {high:+.1%} | {sum(one > 0 for one in values)}"
              f" | {sum(one < 0 for one in values)} | {chances} | {outcome} |")


def print_correctness(cases):
    print("\n| Arm | Good, mean of the task shares | Good, share of requests | Recovered | Harmed | "
          + " | ".join(CLASSES) + " |")
    print("| --- | ---: | ---: | ---: | ---: |" + NUMBER_COLUMN * len(CLASSES))
    for arm in (CANDIDATE_0, *ARMS_AND_D):
        shares = task_means(cases, lambda good, arm=arm: good[arm])
        changes = Counter(case["good"][arm] - case["good"][CANDIDATE_0] for case in cases)
        recovered, harmed = (f"{changes[sign]} ({changes[sign] / len(cases):.1%})" for sign in (1, -1))
        classes = Counter(case["chosen"][arm]["class"] for case in cases)
        print(f"| {arm} | {float(mean(shares)):.1%} | {mean(case['good'][arm] for case in cases):.1%}"
              f" | {recovered} | {harmed} | {' | '.join(str(classes[name]) for name in CLASSES)} |")


def print_cost(cases):
    """The full cost of the calls of each arm and its D, and the guard for equal compute."""
    print("\n| Arm | Calls | Generated tokens | Prompt tokens | GPU seconds | Latency, s | Good for each 1,000 generated tokens |"
          " Good for each GPU hour | GPU seconds for each 1,000 generated tokens |")
    print("| --- |" + NUMBER_COLUMN * 8)
    tokens, rates, each = {}, {}, len(cases)
    for arm in ARMS_AND_D:
        calls = [call for case in cases for call in case["calls"][arm]]
        good = sum(case["good"][arm] for case in cases)
        tokens[arm], gpu_s = sum(call.tokens for call in calls), sum(call.gpu_s for call in calls)
        rates[arm] = rate(gpu_s * 1000, tokens[arm])
        print(f"| {arm} | {sum(len(call.tries) for call in calls) / each:.1f} | {tokens[arm] / each:.0f}"
              f" | {sum(call.prompt_tokens for call in calls) / each:.0f} | {float(gpu_s / each):.1f}"
              f" | {sum(call.elapsed_s for call in calls) / each:.1f} | {shown(rate(good * 1000, tokens[arm]), '.4f')}"
              f" | {shown(rate(good * 3600, gpu_s), '.2f')} | {shown(rates[arm], '.2f')} |")
    print("Each cost is the mean of a request.")
    for arm in ARMS:
        own, other = tokens[arm], tokens[f"D({arm})"]
        print(f"- {arm} against its D: {own} and {other} generated tokens in total, remaining difference {own - other}."
              f" GPU seconds for each 1,000 generated tokens: {compute_guard(rates[arm], rates[f'D({arm})'])}")


def compute_guard(own, other):
    """The difference of two rates, and if the compute was equal. A difference of exactly 5 % is inside the guard."""
    ratio = rate(own, other)
    if ratio is None:
        return shown(None, "")
    equal = "the compute was not equal" if abs(ratio - 1) > GUARD else "inside the guard"
    return f"{float(ratio - 1):+.2%}, {equal}"


def second_try(runs, tasks):
    """(gain, mean generated tokens) of the stored runs of these tasks. The gain is the share of runs that are lost while
    another run of the task delivers, as a mean over the other runs."""
    own, by_task = [row for row in runs if row["task"] in tasks], defaultdict(list)
    for row in own:
        by_task[row["task"]].append(delivered(row))
    gain = mean(0 if won else sum(results) / (len(results) - 1) for results in by_task.values() for won in results)
    return gain, mean(row["generated_tokens"] for row in own)


def print_second_try(cases, round_folder, tasks):
    print("\n| Second full try with a perfect choice, at the generated tokens of the arm | "
          + " | ".join(ARMS) + " |\n| --- |" + NUMBER_COLUMN * len(ARMS))
    for name in collab.ROUND_DECIDING:
        path = round_folder / name / collab.RUN_LIST
        stored.check_hash(path, collab.ROUND_RUNS_SHA256[name], "a run list")
        gain, run_tokens = second_try(read_jsonl(path, "stored runs"), tasks)
        shares = [gain * mean(sum(call.tokens for call in case["calls"][arm]) for case in cases) / run_tokens for arm in ARMS]
        print(f"| Stored runs of `{name}` | " + " | ".join(f"{share:+.1%}" for share in shares) + " |")


def score(args):
    """Print the tables of the registration."""
    choices = saved_choices(args.folder)
    grades = {row["call"]: row for row in read_jsonl(args.folder / GRADES, "grades")}
    _, group = stored.inputs(args)  # the requests of the 24 tasks of split v4, in a round of 60 tasks
    entries, cases = decided_entries(args), {VISIBLE: [], HIDDEN: []}
    closed = list(saved_requests(args.folder))
    collab.require(len(closed) == len(choices), "the number of choices differs from the number of requests")
    for (row, _, used, again), choice in zip(closed, choices):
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
    print_comparisons(outcomes(visible))
    print_correctness(visible)
    print_cost(visible)
    print_second_try(visible, args.round, {row["task"] for row in group.values()})
    print("\nVisible against hidden on the clean pairs. The five tests are one family, with Holm at 0.10.")
    results = visibility(visible, cases[HIDDEN])
    if results:
        print_comparisons(results)
    else:
        print("unavailable: no clean pair has a result")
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


def invented_call(name, reply):
    return Call(name, [(name, invented_row(reply), 1)])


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
    given = [call for call in [*made.values(), *sum(again.values(), [])] if call.reply is not None]
    every = {call.key: call.name for call in given}
    chosen = choose_request(made, again, invented_applied(given))
    return {arm: every.get(one["call"], one["class"]) for arm, one in chosen.items()}


def check_verdict():
    for text, finish, expected in (
            ("Fine.\nVERDICT: CORRECT\n\n", "stop", True), (FAIL_LINE, "stop", False),
            ("VERDICT: CORRECT.", "stop", False), ("**VERDICT: CORRECT**", "stop", False),
            ("VERDICT: CORRECT\nBut see above.", "stop", False), ("", "stop", False),
            ("VERDICT: CORRECT", "length", False)):
        check = invented_call("c1", invented_reply(text, finish=finish))
        CHECK.assertEqual(passes(check), expected, text)
    with_tool_call = invented_call("c1", invented_reply(PASS_LINE, CODE))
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
    CHECK.assertEqual({name: body["reasoning_budget_tokens"] for name, body in sent.items()
                       if "reasoning_budget_tokens" in body}, dict.fromkeys(("c1", "c2", "k1", "k2"), CHECK_REASONING))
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
    CHECK.assertEqual(again["neither"][0].key, again["both"][0].key)
    CHECK.assertEqual(sum(call.tokens for call in again["neither"]), made["b1"].tokens + made["b2"].tokens)
    # A call that can pass the allowance is not sent.
    calls = invented_calls()
    calls.used = ALLOWANCE - OUTPUT_LIMIT + 1
    CHECK.assertEqual((calls.ask("b1", 1).tries, calls.ask("b1", 1).failure()), ([], NOT_SENT))


def check_repeat_inside_the_budget():
    """A try with no token count is charged its limit. The repeat gets what is left of the budget, or it is not sent."""
    for budget, limits in ((200, [200]), (5000, [4096, 904]), (9000, [4096, 4096])):
        send = mock.Mock(return_value=invented_row("", status=500))
        call = Calls({"messages": []}, {}, send).ask("d1", 1, budget)
        CHECK.assertEqual((send.call_count, [tokens for _, _, tokens in call.tries]), (len(limits), limits))
        CHECK.assertEqual((call.tokens, call.failure()), (sum(limits), ENGINE_ERROR))
    # Two arms share the first try. Each repeat has the limit of its own arm. A saved row finds the same try again.
    saved = {}
    calls = Calls({"messages": []}, {}, lambda _name, key, _body: saved.setdefault(key, invented_row("", status=500)))
    CHECK.assertEqual([calls.ask("d1", 1, budget).tokens for budget in (5000, 4500, 5000)], [5000, 4500, 5000])
    CHECK.assertEqual(len(saved), 3)
    CHECK.assertEqual(Calls({"messages": []}, saved).ask("d1", 1, 4500).tokens, 4500)


def check_shared_tries():
    """The repeat of D(C) and the first try of D(neither) have an equal body, so it is sent one time, in either order."""
    for budgets in ((5000, 904), (904, 5000)):
        saved = {}

        def send(_name, key, body, saved=saved):
            limit = body["max_completion_tokens"]
            saved[key] = invented_row("", 500) if limit == OUTPUT_LIMIT else invented_row(invented_reply(CODE, tokens=limit))
            return saved[key]

        for calls in (Calls({"messages": []}, {}, send), Calls({"messages": []}, saved)):  # then after a restart
            made = {budget: calls.ask("d1", FIRST_D_SEED, budget) for budget in budgets}
            CHECK.assertEqual((made[5000].key, made[5000].tokens, made[904].tokens), (made[904].key, 5000, 904))
            CHECK.assertEqual((len(saved), calls.used), (2, 5000))
    # A failed try with an equal limit gets a real repeat.
    send = mock.Mock(side_effect=[invented_row("", 500), invented_row(invented_reply(CODE))])
    call = Calls({"messages": []}, {}, send).ask("d1", FIRST_D_SEED, 9000)
    CHECK.assertEqual((send.call_count, call.tokens, call.key), (2, OUTPUT_LIMIT + 100, call.tries[0][0] + "-repeat"))


def check_refused_repeat_of_d():
    """D stops when the repeat finds that the prompt is too long. The charge of the first try stays."""
    refused = invented_row('{"error": {"type": "exceed_context_size_error"}}', 400)
    send = mock.Mock(side_effect=[invented_row("", 500), refused])
    made = d_calls(Calls({"messages": []}, {}, send), 2 * OUTPUT_LIMIT)
    CHECK.assertEqual([(call.name, call.tokens, call.failure()) for call in made], [("d1", OUTPUT_LIMIT, CONTEXT)])


def printed(function, *values):
    """The text that a function prints."""
    with mock.patch("builtins.print") as fake:
        function(*values)
    return "\n".join(str(call.args[0]) for call in fake.call_args_list if call.args)


def check_empty_results():
    """A request with a prompt that is too long gets a class in each arm, and tables with no rate."""
    refused = invented_row('{"error": {"type": "exceed_context_size_error"}}', 400)
    made, used, again = replay_request(Calls({"messages": []}, {}, lambda *_: refused))
    CHECK.assertEqual((len(made["b1"].tries), made["b1"].tokens, made["b1"].failure()), (1, 0, CONTEXT))
    CHECK.assertEqual(again[C], [])
    chosen = choose_request(made, again, {})
    CHECK.assertEqual(chosen, {arm: {"call": None, "class": CONTEXT} for arm in ARMS_AND_D})
    chosen[CANDIDATE_0] = {"call": "q", "class": stored.NO_CHANGE}
    case = {"task": "t", "good": good_replies(chosen, {}), "chosen": chosen,
            "calls": {**used, **{f"D({arm})": again[arm] for arm in ARMS}}}
    CHECK.assertIn("| D(C) | 0.0% | 0.0% | 0 (0.0%) | 0 (0.0%) | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |",
                   printed(print_correctness, [case]))
    CHECK.assertEqual(printed(print_cost, [case]).count("unavailable"), 3 * len(ARMS_AND_D) + len(ARMS))
    # A null token count is charged in the arm and is not a reported number.
    names = {"name": "b1", "request": "q", "condition": VISIBLE, "erased": False}
    no_count = invented_row(invented_reply(code=CODE, tokens=None))
    CHECK.assertEqual(generated_tokens(no_count, 700), 700)
    table = printed(print_calls, [{**names, **no_count}, {**names, **refused}])
    CHECK.assertIn("| base | 2 | 200: 1, 400: 1 | none: 1, stop: 1 | 1 | 1 | 1 | 0 | 0 | 50 | 0 | 6.0 |", table)
    # The table counts both verdicts together, and not a cut check.
    checks = [invented_row(invented_reply(text, finish=finish))
              for text, finish in ((PASS_LINE, "stop"), (FAIL_LINE, "stop"), (PASS_LINE, "length"), ("Fine.", "stop"))]
    table = printed(print_calls, [{**names, "name": "c1", **row} for row in checks])
    CHECK.assertIn("| check | 4 | 200: 4 | length: 1, stop: 3 | 0 | 0 | 0 | 2 | 400 | 200 | 0 | 12.0 |", table)


def check_largest_group():
    codes = {"b1": CODE, "b2": "y = 1", "r1": "y  =  1  # same tree", "r2": "x=1"}
    calls = [invented_call(name, invented_reply(code=code)) for name, code in codes.items()]
    cut = invented_call("cut", invented_reply(code="y = 1", finish="length"))
    no_change = invented_call("none", invented_reply(NO_EDIT))
    applied = invented_applied([*calls, cut, no_change])
    CHECK.assertEqual(largest_group(calls, applied).name, "b1")  # a tie goes to the earliest group
    CHECK.assertEqual(largest_group([cut, no_change, *calls[:3]], applied).name, "b2")
    CHECK.assertEqual(largest_group([cut, no_change], applied).name, "cut")  # no group: the earliest reply


def check_run_and_stop():
    """A stopped `run` continues at the first missing call. `grade` needs the full list, all replies and choices."""
    body = {"messages": [{"role": "user", "content": "task"}], "tools": []}
    with tempfile.TemporaryDirectory() as tmp:
        args = argparse.Namespace(folder=Path(tmp), engine="http://engine", minutes=1, proof=False)
        requests = [{"request": "q", "condition": condition, "body": {**body, "user": condition}}
                    for condition in (VISIBLE, HIDDEN)]
        collab.write_private(args.folder / REQUESTS, requests)
        registered = collab.sha256(args.folder / REQUESTS)
        listed = (args.folder / REQUESTS).read_text().splitlines(keepends=True)
        engine = mock.Mock(side_effect=lambda *_: invented_row(invented_reply(NO_EDIT, CODE)))
        with mock.patch.multiple(__name__, replay=engine, clear_engine=mock.DEFAULT, OPEN=mock.DEFAULT,
                                 REQUESTS_SHA256=registered) as fakes, \
                mock.patch("builtins.print"):
            run(args)
            rows = (args.folder / REPLIES).read_text().splitlines(keepends=True)
            CHECK.assertEqual((fakes["clear_engine"].call_count, engine.call_count), (2, len(rows)))
            (args.folder / REPLIES).write_text("".join(rows[:4]))
            with CHECK.assertRaisesRegex(InputError, "no saved choices"):
                grade_all(args)
            collab.write_private(args.folder / CHOICES, [])
            collab.write_private(args.folder / APPLIED, [])
            with CHECK.assertRaisesRegex(InputError, "not all replies are saved"):
                grade_all(args)
            for other in (listed[:1], [*listed, listed[0]]):  # an omission, then a duplicate
                (args.folder / REQUESTS).write_text("".join(other))
                with CHECK.assertRaisesRegex(InputError, "the request list"):
                    grade_all(args)
            (args.folder / REQUESTS).write_text("".join(listed))
            run(args)
        again = read_jsonl(args.folder / REPLIES, "replies")
        CHECK.assertEqual([row["call"] for row in again], [json.loads(row)["call"] for row in rows])
        CHECK.assertEqual([place for place, row in enumerate(again) if row["erased"]], [0, 4, len(rows) // 2])


def check_score():
    """The command line of `score` reads the files of the earlier steps and prints each table."""
    requests = [{"request": "q", "condition": condition, "body": {"messages": [], "tools": [], "user": condition}}
                for condition in (VISIBLE, HIDDEN)]
    runs = [{"task": "t", "status": "ok", "generated_tokens": 100, "grade": grade} for grade in ("pass", "fail")]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        collab.write_private(folder / REQUESTS, requests)
        collab.write_private(folder / stored.MANIFEST, [{}])
        for name in collab.ROUND_DECIDING:
            (folder / name).mkdir()
            collab.write_private(folder / name / collab.RUN_LIST, runs)
        run_list_sha256 = collab.sha256(folder / "bare" / collab.RUN_LIST)
        # Each try gives the same change. It is good, and candidate 0 made no change.
        saved, applied, grades = {}, [{"call": "q", "class": stored.NO_CHANGE}], []

        def send(name, key, _body):
            saved[key] = {**invented_row(invented_reply(code=CODE)), "call": key, "name": name, "request": "q",
                          "condition": VISIBLE, "erased": False}
            applied.append({"call": key, "class": CHANGE, "path": "a.py", "code": CODE})
            grades.append({"call": key, "check": "pass", "good": True})
            return saved[key]

        for request in requests:
            replay_request(Calls(request["body"], {}, send))
        for name, rows in ((REPLIES, saved.values()), (APPLIED, applied), (GRADES, grades)):
            collab.write_private(folder / name, rows)
        argv = ["program", "score", "--folder", tmp, "--first", tmp, "--round", tmp, "--rows", tmp]
        with mock.patch.multiple(__name__, REQUESTS_SHA256=collab.sha256(folder / REQUESTS),
                                 decided_entries=lambda _: {"q": {"task": "t"}}), \
                mock.patch.object(stored, "inputs", return_value=({}, {"r": {"task": "t"}})), \
                mock.patch.dict(collab.ROUND_RUNS_SHA256, bare=run_list_sha256, level1=run_list_sha256), \
                mock.patch.object(sys, "argv", argv):
            printed(choose, argparse.Namespace(folder=folder))
            text = printed(main)
    for expected in ("requests scored: 1 of 1, tasks: 1", "| C | 100.0% | 100.0% | 1 (100.0%) | 0 (0.0%) | 1 |",
                     "- C against its D:", "| Stored runs of `level1` |", "| Change: Interaction | +0.0% |", "| base | "):
        CHECK.assertIn(expected, text)


def check_apply():
    """A wrong archive stops the command before a row is saved. Each file of a saved state is for the owner only."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "bare.tar.gz").write_bytes(b"another archive")
        with CHECK.assertRaisesRegex(InputError, "the bare pack"):
            apply(argparse.Namespace(folder=folder, packs=folder, first=folder))
        CHECK.assertFalse((folder / APPLIED).exists())

        def unpack(_record, state):
            state.mkdir()
            for name, mode in (("a.py", 0o644), ("tool.sh", 0o755)):
                (state / name).write_text("")
                (state / name).chmod(mode)

        state = folder / "state"
        with mock.patch.object(stored, "unpack", unpack), \
                mock.patch.object(sys.modules[__name__], "run_in_container", return_value=(0, 1.0)):
            facts = apply_reply(invented_reply(code=CODE), {}, state)
        CHECK.assertEqual((facts["class"], facts["exit_code"]), (CHANGE, 0))
        CHECK.assertEqual([oct((state / name).stat().st_mode & 0o777) for name in ("", "a.py", "tool.sh")],
                          ["0o700", "0o600", "0o700"])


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


def check_visibility():
    """On a clean pair, C is good only with the visible reply, and its D is good only with the hidden copy."""
    visible = [{**invented_case("t", (C,)), "request": "q"}, {**invented_case("u", (C,)), "request": "not a clean pair"}]
    hidden = [{**invented_case("t", (f"D({C})",)), "request": "q"}]
    results = {name: (values, gain, outcome) for name, values, gain, _, outcome in visibility(visible, hidden)}
    CHECK.assertEqual(list(results), [*ARMS, *(f"Change: {arm} against D({arm})" for arm in ARMS), "Change: Interaction"])
    CHECK.assertEqual(results[C], ([1], Fraction(1, 2), collab.DESCRIPTIVE_ONLY))
    CHECK.assertEqual(results["Change: C against D(C)"], ([2], None, collab.DESCRIPTIVE_ONLY))
    CHECK.assertEqual(visibility(visible, []), [])


def check_guard():
    """5 % in each direction is inside the guard. One more microsecond is not."""
    for own_ms, d_ms, equal in ((2.1, 2.0, True), (2.101, 2.0, False), (1.9, 2.0, True), (1.899, 2.0, False)):
        own, other = (gpu_seconds({"reply": f'data: {{"timings": {{"prompt_ms": {ms}, "predicted_ms": null}}}}\n\n'})
                      for ms in (own_ms, d_ms))
        CHECK.assertEqual("inside the guard" in compute_guard(own, other), equal, own_ms)
    CHECK.assertEqual(compute_guard(None, Fraction(1)), "unavailable")


def check_second_try():
    """A run of a task that is not in the group changes nothing."""
    runs = [{"task": task, "won": won, "generated_tokens": tokens}
            for task, won, tokens in (("t", 1, 100), ("t", 0, 300), ("other", 1, 9000), ("other", 0, 9000))]
    with mock.patch.object(sys.modules[__name__], "delivered", lambda row: row["won"]):
        CHECK.assertEqual(second_try(runs, {"t"}), (0.5, 200))


def self_check():
    check_verdict()
    check_bodies()
    check_paths_of_c()
    check_failed_calls()
    check_forced_cells()
    check_budget_of_d()
    check_repeat_inside_the_budget()
    check_shared_tries()
    check_refused_repeat_of_d()
    check_empty_results()
    check_largest_group()
    check_run_and_stop()
    check_apply()
    check_score()
    check_tests()
    check_visibility()
    check_guard()
    check_second_try()
    print("self-check passed")


COMMANDS = {  # command: (function, the input folders and files that it needs)
    "prepare": (prepare, ("first", "round", "rows")),
    "run": (run, ()),
    "apply": (apply, ("first", "packs")),
    "choose": (choose, ()),
    "grade": (grade_all, ("first", "round", "rows")),
    "score": (score, ("first", "round", "rows")),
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
            command.add_argument("--proof", action="store_true", help="the first requests, with the proof seed only")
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
