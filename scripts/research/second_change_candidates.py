"""Test if more candidates for the second change of a run give a better change, and if a selector finds it.

  second_change_candidates.py select --folder FOLDER --suite SUITE INPUT1 ... INPUT6
  second_change_candidates.py rebuild --folder FOLDER --suite SUITE INPUT1 ... INPUT6
  second_change_candidates.py control --folder FOLDER --suite SUITE INPUT1 ... INPUT6
  second_change_candidates.py run --folder FOLDER --engine URL --minutes N [--proof]
  second_change_candidates.py apply --folder FOLDER --suite SUITE
  second_change_candidates.py choose --folder FOLDER
  second_change_candidates.py grade --folder FOLDER --suite SUITE
  second_change_candidates.py score --folder FOLDER INPUT1 ... INPUT6
  second_change_candidates.py --self-check

docs/reports/4.0/second-change-candidates.md registers the rules. The commands run in this order.
INPUT1 to INPUT6 are the folders of the stored tests, in the order of INPUTS. FOLDER holds private text,
so the program prints only counts, hashes and the result tables. `choose` and `--self-check` need the packages
of services/v3-service. The shell step of `--self-check` needs docker and the client image.
The helpers of scripts/research/first_change_candidates.py that this program imports use no seed,
input hash or input file of that test.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
import warnings

from client_results import arguments, reply_calls
from first_change_candidates import (AFTER_CHANGE, AFTER_RUN, CANDIDATES, CHANGE, CLASSES, ENGINE_ERROR, FIRST,
                                     LARGEST_GROUP, NEW, NO_CHANGE, NO_FIT, OUTPUT_LIMIT, REFUSED, SMALL_CODE, USEFUL,
                                     ChangeError, answered, bounds, check_edit, check_paths,
                                     check_v3_removes_undefined_name, class_of_reply, client_trial, copy_folder,
                                     demands, failed_tests, first_change, headroom, invented_reply, is_closed,
                                     largest_group, make_change, mean, messages_sent, print_calls, read_tries,
                                     run_in_container, second_try_gain, send, total_cost, v3_choice)
from masking_replay import request_hash

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
sys.path.insert(0, str(ROOT / "services" / "v3-service"))
from grading import FAIL, GRADER_ERROR, PASS, build_workspace, grade
from phase0 import clear_engine
from phase0_compare import InputError, delivered, read_jsonl
from suite import load_suite, suite_digest

INPUTS = (  # (stored test, kind of task, arm, SHA-256 of runs.jsonl), in the order of the command line
    ("Level 1 check, bare engine", FIRST, "a", "c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55"),
    ("Level 1 check, endpoint", FIRST, "b", "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7"),
    ("Masking test, bare engine", FIRST, "a", "9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df"),
    ("Masking test, masking on", FIRST, "b", "02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b"),
    ("Masking test, masking off", FIRST, "c", "e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02"),
    ("Count on the new tasks, endpoint", NEW, "b", "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9"),
)
SUITE_SHA256 = "daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00"
GRADER_IMAGE = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"

SEEDS = (1273001, 1273002, 1273003)  # of the candidates 1, 2 and 3
PROOF_SEED = 1273999                 # of the two calls that prove the program
REPLY_LIMIT = 4096                   # generated tokens of one reply, so 12,288 for the three candidates of a request
FIRST_CHANGE_HEADROOM = {FIRST: 1 / 70, NEW: 2 / 36}  # docs/reports/4.0/first-change-candidates-results.md

# What the rebuild did with one tool call of a stored reply. An edit that does not fit and a refused path change nothing.
CHANGE_MADE = "change made"
SHELL = "shell command"
SHELL_STOPPED = "shell command at the time limit"
OTHER_TOOL = "other tool"
ACTIONS = (CHANGE_MADE, NO_FIT, REFUSED, SHELL, SHELL_STOPPED, OTHER_TOOL)

# The control class of a request. Only the first one is decided.
AGREES = "agrees"
CHECK_DIFFERS = "check differs"
MET_DIFFERS = "met differs"
GRADER_FAULT = "grader error"
CONTROL_CLASSES = (AGREES, CHECK_DIFFERS, MET_DIFFERS, GRADER_FAULT, NO_CHANGE, NO_FIT, REFUSED, OUTPUT_LIMIT)

# Files of the private folder.
MANIFEST, REBUILT, CONTROL = "manifest.jsonl", "rebuilt.jsonl", "control.jsonl"
REPLIES, APPLIED, CHOICES, GRADES = "replies.jsonl", "applied.jsonl", "choices.jsonl", "grades.jsonl"
REQUEST_RECORDS = "request records"


# --- The input files and the files of the test folder -------------------------


def read_inputs(input_folders):
    """(input number, folder, run row) of each stored run. Refuse a file that is not the registered one."""
    if len(input_folders) != len(INPUTS):
        raise InputError(f"give the {len(INPUTS)} folders of the inputs, in their order")
    for folder, (name, _, _, sha256) in zip(input_folders, INPUTS):
        if hashlib.sha256((folder / "runs.jsonl").read_bytes()).hexdigest() != sha256:
            raise InputError(f"the runs of the {name} are not the registered runs")
    return [(number, folder, row) for number, folder in enumerate(input_folders)
            for row in read_jsonl(folder / "runs.jsonl", "run rows")]


def read_records(input_folders, entry):
    return read_jsonl(input_folders[entry["input"]] / entry["requests_file"], REQUEST_RECORDS)


def read_tasks(suite):
    if suite_digest(suite) != SUITE_SHA256:
        raise InputError("the suite is not the registered suite")
    return {task.id: task for task in load_suite(suite)}


def read_manifest(folder):
    return read_jsonl(folder / MANIFEST, "manifest")


def read_all(folder, name, count):
    """The rows of one file of the test folder. Refuse to continue while a row is missing."""
    rows = read_jsonl(folder / name, name) if (folder / name).exists() else []
    if len(rows) != count:
        raise InputError(f"{name} does not have all rows")
    return rows


def rebuilt_folder(folder, entry):
    return folder / "rebuilt" / f"{entry:03d}"


def kinds_with_result(manifest, control_rows):
    """A kind of task has a result when the control decides 9 in 10 of its requests or more."""
    total, not_decided = Counter(), Counter()
    for entry, row in zip(manifest, control_rows):
        total[entry["kind"]] += 1
        not_decided[entry["kind"]] += row["class"] != AGREES
    return {kind: not_decided[kind] <= USEFUL * total[kind] for kind in (FIRST, NEW)}


def scored_entries(manifest, control_rows):
    """The manifest entries that get new candidates: the control decided them, in a kind of task with a result."""
    with_result = kinds_with_result(manifest, control_rows)
    return [number for number, (entry, row) in enumerate(zip(manifest, control_rows))
            if row["class"] == AGREES and with_result[entry["kind"]]]


def closed_replies(folder, manifest, scored):
    """The tries of each call. Refuse to continue while a call is open."""
    tries = read_tries(folder / REPLIES)
    if not all(is_closed(tries[manifest[number]["request"], seed]) for number in scored for seed in SEEDS):
        raise InputError("not all replies are saved")
    return tries


def read_applied(folder, scored):
    """The apply row of each candidate: {(entry, candidate): row}. Refuse to continue while one is missing."""
    rows = read_all(folder, APPLIED, len(scored) * len(CANDIDATES))
    return {(row["entry"], row["candidate"]): row for row in rows}


def read_choices(folder, scored):
    return {row["entry"]: row for row in read_all(folder, CHOICES, len(scored))}


# --- select -------------------------------------------------------------------


def change_positions(records):
    """The positions of the work records whose reply has a valid write or edit, by the rule of the first-change test."""
    return [position for position, record in enumerate(records)
            if record["kind"] == "work" and first_change(record.get("reply") or "")]


def sent_record(records, position, arm):
    """The record whose body is sent: in arm a the work record, in arms b and c the first engine call with tools
    after it. A call that makes a title has no tools and can come first."""
    if arm == "a":
        return records[position]
    return next(later for later in records[position:] if later["kind"] == "engine_call" and later["body"].get("tools"))


def messages_until(task, records, position):
    """The number of the last message of the task that the client sent up to this record."""
    return messages_sent(task.messages, [record for record in records[:position + 1] if record["kind"] == "work"])


def stored_state(task, records, position):
    """The stored state directly after the reply of the work record at this position."""
    stored = records[position]["grade"]
    return demands(task, messages_until(task, records, position), stored["check"], stored["output"])


def check_body(body):
    """The program adds only the seed, so the stored body must have no seed and an output limit of one reply."""
    if "seed" in body or not 0 < body.get("max_completion_tokens", 0) <= REPLY_LIMIT:
        raise InputError("a body to send has a seed, or no output limit of 4,096 tokens or fewer")


def select(folder, suite, input_folders):
    """Write the request of each second change after a first change that is not good. The stored reply is candidate 0."""
    tasks = read_tasks(suite)
    entries, counts = [], defaultdict(Counter)
    for number, records_folder, run in read_inputs(input_folders):
        _, kind, arm, _ = INPUTS[number]
        task, records = tasks[run["task"]], read_jsonl(records_folder / run["requests_file"], REQUEST_RECORDS)
        changes = change_positions(records)
        counts[number]["runs"] += 1
        counts[number]["first change"] += bool(changes)
        if not changes or stored_state(task, records, changes[0])["good"]:
            continue
        counts[number]["not good"] += 1
        if len(changes) < 2:
            continue
        position = changes[1]
        sent = sent_record(records, position, arm)
        check_body(sent["body"])
        entries.append({"request": request_hash(sent["body"]), "input": number, "kind": kind, "arm": arm,
                        "task": run["task"], "requests_file": run["requests_file"], "position": position,
                        "message": messages_until(task, records, position), "body": sent["body"], "reply": sent["reply"]})
    entries.sort(key=lambda entry: (entry["request"], entry["input"], entry["requests_file"]))
    folder.mkdir(mode=0o700, exist_ok=True)
    manifest = folder / MANIFEST
    with manifest.open("x", encoding="utf-8") as out:  # A manifest is never replaced.
        for entry in entries:
            out.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print("| Stored test | Kind of task | Arm | Runs | First change | Not good after it | Requests | Different requests"
          " | Tasks |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for number, (name, kind, arm, _) in enumerate(INPUTS):
        chosen = [entry for entry in entries if entry["input"] == number]
        print(f"| {name} | {kind} | {arm} | {counts[number]['runs']} | {counts[number]['first change']}"
              f" | {counts[number]['not good']} | {len(chosen)} | {len({entry['request'] for entry in chosen})}"
              f" | {len({entry['task'] for entry in chosen})} |")
    for kind in (FIRST, NEW):
        chosen = [entry for entry in entries if entry["kind"] == kind]
        print(f"{kind}: requests {len(chosen)}, different requests {len({entry['request'] for entry in chosen})},"
              f" tasks {len({entry['task'] for entry in chosen})}, after message 1 only"
              f" {sum(entry['message'] == 1 for entry in chosen)}")
    print(f"different requests in all: {len({entry['request'] for entry in entries})}")
    print(f"manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}")


# --- rebuild ------------------------------------------------------------------


def valid_change(call):
    """The arguments of a write or edit call that parse and hold a path and a text, or None: the rule of first_change."""
    fields = {"write": ("path", "content"), "edit": ("path", "oldString", "newString")}.get(call["name"])
    values = arguments({"function": call})
    return values if fields and all(isinstance(values.get(field), str) for field in fields) and values["path"] else None


def replay_reply(workspace, reply):
    """Do in the work folder what the client did with the tool calls of one stored reply. Give the action of each call."""
    actions = []
    for call in reply_calls(reply):
        change = valid_change(call)
        command = arguments({"function": call}).get("command") if call["name"] == "shell" else None
        if change is not None:
            try:
                make_change(workspace, change)
                actions.append(CHANGE_MADE)
            except ChangeError as error:
                actions.append(str(error))
        elif isinstance(command, str) and command.strip():
            code, _, _ = run_in_container(workspace, ["bash", "-c", command])
            actions.append(SHELL_STOPPED if code in (124, 137) else SHELL)  # the exit codes of timeout
        else:
            actions.append(OTHER_TOOL)
    return actions


def rebuild(folder, suite, input_folders):
    """Make the work folder before each second change: the start folder of the task and each earlier reply of the run.
    A stopped command starts again after the rebuilt folders and their rows are removed by hand."""
    read_inputs(input_folders)  # checks the hashes
    manifest, tasks = read_manifest(folder), read_tasks(suite)
    totals = defaultdict(Counter)
    with (folder / REBUILT).open("x", encoding="utf-8") as out:
        for number, entry in enumerate(manifest):
            workspace = rebuilt_folder(folder, number)
            workspace.mkdir(parents=True)  # It must not hold an earlier rebuild.
            build_workspace(tasks[entry["task"]], workspace)
            actions = Counter()
            for record in read_records(input_folders, entry)[:entry["position"]]:
                if record["kind"] == "work":
                    actions.update(replay_reply(workspace, record.get("reply") or ""))
            actions["links"] = sum(path.is_symlink() for path in workspace.rglob("*"))
            out.write(json.dumps({"entry": number, **actions}) + "\n")
            out.flush()
            totals[entry["kind"]].update(actions)
    print("| Kind of task | " + " | ".join(ACTIONS) + " | Links in the folders |")
    print("| --- |" + " ---: |" * (len(ACTIONS) + 1))
    for kind in (FIRST, NEW):
        print(f"| {kind} | " + " | ".join(str(totals[kind][name]) for name in (*ACTIONS, "links")) + " |")


# --- control ------------------------------------------------------------------


def control_class(stored, again):
    """Does candidate 0 in the rebuilt folder give the stored state again: the same check result and demands met?"""
    if GRADER_ERROR in (stored["check"], again["check"]):
        return GRADER_FAULT
    if again["check"] != stored["check"]:
        return CHECK_DIFFERS
    return AGREES if again["met"] == stored["met"] else MET_DIFFERS


def control_one(folder, number, entry, task, records):
    """The control class of one request: make the change of candidate 0 in a copy of the rebuilt folder and grade it."""
    name, change = class_of_reply(entry["reply"])
    if change is None:
        return name
    with tempfile.TemporaryDirectory(prefix="second-change-") as tmp:
        copy = Path(tmp) / "w"
        shutil.copytree(rebuilt_folder(folder, number), copy, symlinks=True)
        try:
            make_change(copy, change)
        except ChangeError as error:
            return str(error)
        graded = grade(task, copy, GRADER_IMAGE)
    again = demands(task, entry["message"], graded.outcome, graded.output)
    return control_class(stored_state(task, records, entry["position"]), again)


def control(folder, suite, input_folders):
    """Save the control class of each request. Print only counts by kind of task, arm and class."""
    read_inputs(input_folders)  # checks the hashes
    manifest, tasks = read_manifest(folder), read_tasks(suite)
    read_all(folder, REBUILT, len(manifest))
    classes = defaultdict(Counter)
    with (folder / CONTROL).open("x", encoding="utf-8") as out:
        for number, entry in enumerate(manifest):
            name = control_one(folder, number, entry, tasks[entry["task"]], read_records(input_folders, entry))
            out.write(json.dumps({"entry": number, "class": name}) + "\n")
            out.flush()
            classes[entry["kind"], entry["arm"]][name] += 1
    print("| Kind of task | Arm | Requests | " + " | ".join(CONTROL_CLASSES) + " |")
    print("| --- | --- | ---: |" + " ---: |" * len(CONTROL_CLASSES))
    for (kind, arm), counts in sorted(classes.items()):
        print(f"| {kind} | {arm} | {sum(counts.values())} | " + " | ".join(str(counts[name]) for name in CONTROL_CLASSES)
              + " |")
    rows = read_jsonl(folder / CONTROL, "control rows")
    with_result = kinds_with_result(manifest, rows)
    for kind in (FIRST, NEW):
        numbers = [number for number, entry in enumerate(manifest) if entry["kind"] == kind]
        print(f"{kind}: requests {len(numbers)}, not decided {sum(rows[number]['class'] != AGREES for number in numbers)},"
              f" scored calls: {'yes' if with_result[kind] else 'no'}")
    print(f"control SHA-256: {hashlib.sha256((folder / CONTROL).read_bytes()).hexdigest()}")


# --- run ----------------------------------------------------------------------


def run(folder, engine, minutes, proof):
    """Send the open calls of the scored requests in the order of the request hash. Erase all slots before each call.
    Start no call after the minutes."""
    manifest = read_manifest(folder)
    scored = scored_entries(manifest, read_all(folder, CONTROL, len(manifest)))
    bodies = {manifest[number]["request"]: manifest[number]["body"] for number in scored}  # an equal body is sent one time
    requests, seeds, rows = sorted(bodies), SEEDS, folder / REPLIES
    if proof:
        requests, seeds, rows = requests[:2], (PROOF_SEED,), folder / "proof.jsonl"
    tries = read_tries(rows)
    stop = time.monotonic() + minutes * 60
    with rows.open("a", encoding="utf-8") as out:
        for request in requests:
            for seed in seeds:
                while not is_closed(tries[request, seed]) and time.monotonic() < stop:
                    clear_engine(engine, "")
                    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    row = {"request": request, "seed": seed, "started_utc": started, **send(engine, bodies[request], seed)}
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    out.flush()
                    tries[request, seed].append(row)
    closed = sum(is_closed(tries[request, seed]) for request in requests for seed in seeds)
    print(f"calls closed: {closed} of {len(requests) * len(seeds)}")


# --- apply --------------------------------------------------------------------


def apply_candidate(task, reply, rebuilt, change_copy, run_copy):
    """Make the change in a copy of the rebuilt folder, run the changed file in a second copy, and give the facts."""
    name, change = class_of_reply(reply)
    if change is None:
        return {"class": name}
    shutil.copytree(rebuilt, change_copy, symlinks=True)
    try:
        path = make_change(change_copy, change)
    except ChangeError as error:
        shutil.rmtree(change_copy)  # Only a candidate with a change keeps its copies.
        return {"class": str(error)}
    shutil.copytree(change_copy, run_copy, symlinks=True)
    code, seconds = None, None
    if path.endswith(".py"):
        code, seconds, _ = run_in_container(run_copy, ["python3", path])
    return {"class": CHANGE, "path": path, "exit_code": code, "run_s": seconds,
            "failed_tests": failed_tests(task, change_copy)}


def apply(folder, suite):
    """Apply each candidate of the scored requests. A stopped command starts again after its copies and rows are removed."""
    manifest, tasks = read_manifest(folder), read_tasks(suite)
    scored = scored_entries(manifest, read_all(folder, CONTROL, len(manifest)))
    tries = closed_replies(folder, manifest, scored)
    classes = Counter()
    with (folder / APPLIED).open("x", encoding="utf-8") as out:
        for number in scored:
            entry = manifest[number]
            replies = [entry["reply"]]
            for seed in SEEDS:
                last = tries[entry["request"], seed][-1]
                replies.append(last["reply"] if answered(last) else None)
            for candidate, reply in enumerate(replies):
                facts = {"class": ENGINE_ERROR}
                if reply is not None:
                    facts = apply_candidate(tasks[entry["task"]], reply, rebuilt_folder(folder, number),
                                            copy_folder(folder, number, candidate, AFTER_CHANGE),
                                            copy_folder(folder, number, candidate, AFTER_RUN))
                out.write(json.dumps({"entry": number, "candidate": candidate, **facts}) + "\n")
                out.flush()
                classes[facts["class"]] += 1
    print(", ".join(f"{name}: {classes[name]}" for name in CLASSES))


# --- choose -------------------------------------------------------------------


def python_files(workspace):
    """The text of each Python file of a work folder. A shell command can write bytes that are not UTF-8."""
    return {file.relative_to(workspace).as_posix(): file.read_bytes().decode(errors="replace")
            for file in sorted(workspace.rglob("*.py")) if file.is_file() and not file.is_symlink()}


def choose(folder):
    """Save the choice of each selector for each scored request. This command reads no grade."""
    from early_rule_count import require_name_checks
    require_name_checks()  # Without their parser the checks of V3 remove nothing and give no error.
    manifest = read_manifest(folder)
    scored = scored_entries(manifest, read_all(folder, CONTROL, len(manifest)))
    applied = read_applied(folder, scored)
    choices = folder / CHOICES
    with choices.open("x", encoding="utf-8") as out:
        for number in scored:
            candidates = []
            for index in CANDIDATES:
                row = applied[number, index]
                if row["class"] == CHANGE:
                    file = copy_folder(folder, number, index, AFTER_CHANGE) / row["path"]
                    candidates.append({**row, "index": index, "code": file.read_bytes().decode()})
            project_files = python_files(rebuilt_folder(folder, number))
            choice = {"entry": number, "first": 0, LARGEST_GROUP: largest_group(candidates),
                      "V3 as it is": v3_choice(candidates, project_files), "simulated client trial": client_trial(candidates)}
            out.write(json.dumps(choice) + "\n")
    print(f"choices saved: {len(scored)}")
    print(f"choices SHA-256: {hashlib.sha256(choices.read_bytes()).hexdigest()}")


# --- grade --------------------------------------------------------------------


def grade_all(folder, suite):
    """Grade each saved copy. Start only when all replies and all choices are saved. A stopped command continues."""
    manifest = read_manifest(folder)
    scored = scored_entries(manifest, read_all(folder, CONTROL, len(manifest)))
    closed_replies(folder, manifest, scored)
    applied = read_applied(folder, scored)
    read_choices(folder, scored)
    tasks = read_tasks(suite)
    path = folder / GRADES
    done = {(row["entry"], row["candidate"], row["state"]) for row in read_jsonl(path, "grades")} if path.exists() else set()
    with path.open("a", encoding="utf-8") as out:
        for number, candidate in sorted(applied):
            entry = manifest[number]
            task = tasks[entry["task"]]
            for state in (AFTER_CHANGE, AFTER_RUN):
                if applied[number, candidate]["class"] != CHANGE or (number, candidate, state) in done:
                    continue
                graded = grade(task, copy_folder(folder, number, candidate, state), GRADER_IMAGE)
                row = {"entry": number, "candidate": candidate, "state": state,
                       **demands(task, entry["message"], graded.outcome, graded.output)}
                out.write(json.dumps(row) + "\n")
                out.flush()
    print(f"saved states graded: {len(read_jsonl(path, 'grades'))}")


# --- score --------------------------------------------------------------------

SELECTORS = ("first", "random", LARGEST_GROUP, "V3 as it is", "simulated client trial")
NOT_GRADED = {"check": FAIL, "good": False, "met": 0}  # a candidate with no change


def make_case(entry, states, choices, tries):
    """The facts of one request for the tables."""
    values, good = {}, {}
    for state in (AFTER_RUN, AFTER_CHANGE):
        graded = [states.get((candidate, state), NOT_GRADED) for candidate in CANDIDATES]
        good[state] = [one["good"] for one in graded]
        # First tasks: 1 for a good candidate. New tasks: the number of demands met, so more is better.
        values[state] = [int(one["good"]) if entry["kind"] == FIRST else one["met"] for one in graded]
    picks = {name: list(CANDIDATES) if name == "random" else [choices[name]] for name in SELECTORS}
    replies = [row["reply"] for seed in SEEDS for row in tries[entry["request"], seed]]
    return {"kind": entry["kind"], "arm": entry["arm"], "task": entry["task"], "values": values, "good": good,
            "picks": picks, "cost": total_cost(replies)}


def score_selector(cases, state, name):
    """The correct share, the recovered and harmed shares with the interval of their difference, and the closed gap."""
    correct, recovered, harmed = [], [], []
    for case in cases:
        values = case["values"][state]
        chosen = [values[index] for index in case["picks"][name]]
        recovered.append(mean(value > values[0] for value in chosen))
        harmed.append(mean(value < values[0] for value in chosen))
        # Correct: good on a first task, better than candidate 0 on a new task.
        correct.append(mean(value == 1 for value in chosen) if case["kind"] == FIRST else recovered[-1])
    gap, net = mean(headroom(cases, state, len(SEEDS))), mean(recovered) - mean(harmed)
    return {"correct": mean(correct), "recovered": mean(recovered), "harmed": mean(harmed), "net": net,
            "bounds": bounds(cases, recovered, harmed), "closed": net / gap if gap else None}


def selector_works(result):
    """It closes half of the gap or more, and the lower bound of its difference is above 0."""
    return result["closed"] is not None and result["closed"] >= 0.5 and result["bounds"][0] > 0


def larger_than_first_change(kind, gap, lower):
    """The comparison rule: a useful headroom, with its lower bound above the headroom of the first-change test."""
    return gap >= USEFUL and lower > FIRST_CHANGE_HEADROOM[kind]


def print_state(cases, state):
    """The headroom and selector tables of one state. Give the headroom with three new candidates and its lower bound."""
    print(f"\nGrade {state}\n")
    print("| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |")
    print("| ---: | ---: | ---: | ---: | ---: |")
    for new_candidates in range(1, len(SEEDS) + 1):
        gains = headroom(cases, state, new_candidates)
        lower, upper = bounds(cases, gains, [0] * len(cases))
        good = mean(any(case["good"][state][:new_candidates + 1]) for case in cases)
        print(f"| {new_candidates} | {good:.1%} | {mean(gains):.1%} | {lower:.1%} | {upper:.1%} |")
    print("\n| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for name in SELECTORS:
        result = score_selector(cases, state, name)
        closed = "none" if result["closed"] is None else f"{result['closed']:.1%}"
        low, high = result["bounds"]
        print(f"| {name} | {result['correct']:.1%} | {result['recovered']:.1%} | {result['harmed']:.1%}"
              f" | {result['net']:+.1%} | {low:+.1%} | {high:+.1%} | {closed}"
              f" | {'yes' if selector_works(result) else 'no'} |")
    return mean(gains), lower


def print_endpoint_arms(cases):
    """The headroom of arms b and c alone: the first-change test used only the endpoint arm. It decides nothing."""
    endpoint = [case for case in cases if case["arm"] != "a"]
    if endpoint:
        gains = headroom(endpoint, AFTER_RUN, len(SEEDS))
        lower, upper = bounds(endpoint, gains, [0] * len(endpoint))
        print(f"\narms b and c alone: {len(endpoint)} requests, headroom {mean(gains):.1%},"
              f" interval {lower:.1%} to {upper:.1%}")


def print_compute(cases, runs):
    """The cost, the baseline with the same compute, and the estimate of the delivered tasks for each GPU hour."""
    tokens, seconds = (mean(case["cost"][part] for case in cases) for part in (0, 1))
    run_tokens, run_seconds = (mean(one["cost"][part] for one in runs) for part in (0, 1))
    print("\n| Cost | Generated tokens | GPU seconds | GPU seconds for each 1,000 tokens |")
    print("| --- | ---: | ---: | ---: |")
    print(f"| Three new candidates, mean of a request | {tokens:.0f} | {seconds:.1f} | {seconds / tokens * 1000:.2f} |")
    print(f"| A full run, mean | {run_tokens:.0f} | {run_seconds:.1f} | {run_seconds / run_tokens * 1000:.2f} |")

    after_good = [case["delivered"] for case in cases if case["good"][AFTER_RUN][0]]
    after_other = [case["delivered"] for case in cases if not case["good"][AFTER_RUN][0]]
    # What one more good second change is worth, in delivered tasks. No estimate when one group is empty.
    worth = mean(after_good) - mean(after_other) if after_good and after_other else None
    gap = mean(headroom(cases, AFTER_RUN, len(SEEDS)))
    second_try = second_try_gain(runs)
    print("\n| Gain in delivered tasks with a perfect choice and the same generated tokens | Share of runs |")
    print("| --- | ---: |")
    print(f"| Candidates, estimate | {'none' if worth is None else f'{gap * worth:+.1%}'} |")
    print(f"| Candidates, upper limit: each better candidate delivers | {gap:+.1%} |")
    print(f"| Second full try | {second_try * tokens / run_tokens:+.1%} |")

    base = mean(one["delivered"] for one in runs)
    print("\n| Delivered tasks for each GPU hour, estimate | Value |\n| --- | ---: |")
    print(f"| Stored runs | {base / run_seconds * 3600:.2f} |")
    print(f"| Second full try, perfect choice | {(base + second_try) / (2 * run_seconds) * 3600:.2f} |")
    nets = {"perfect choice": gap, **{name: score_selector(cases, AFTER_RUN, name)["net"] for name in SELECTORS[1:]}}
    for name, net in nets.items():
        value = "none" if worth is None else f"{(base + net * worth) / (run_seconds + seconds) * 3600:.2f}"
        print(f"| Candidates, {name} | {value} |")


def stored_run(number, folder, row):
    """The result and the cost of one stored run. Each model call has a call number, also a title call."""
    records = read_jsonl(folder / row["requests_file"], REQUEST_RECORDS)
    return {"kind": INPUTS[number][1], "input": number, "task": row["task"], "requests_file": row["requests_file"],
            "delivered": delivered(row), "cost": total_cost(record.get("reply") or "" for record in records if "call" in record)}


def score_kind(kind, numbers, facts):
    """Print the tables of one kind of task, or that it has no result."""
    manifest, control_rows, tries, applied, choices, states, runs = facts
    results = {(one["input"], one["requests_file"]): one["delivered"] for one in runs}
    scored = set(scored_entries(manifest, control_rows))
    cases = [{**make_case(manifest[number], states[number], choices[number], tries),
              "delivered": results[manifest[number]["input"], manifest[number]["requests_file"]]}
             for number in numbers
             if number in scored and all(state["check"] != GRADER_ERROR for state in states[number].values())]
    control_counts = Counter(control_rows[number]["class"] for number in numbers)
    print(f"\n## {kind}\n")
    print(f"requests: {len(numbers)}, not decided: {len(numbers) - len(cases)}, control classes: "
          + ", ".join(f"{name} {control_counts[name]}" for name in CONTROL_CLASSES))
    requests = {manifest[number]["request"] for number in numbers if number in scored}
    print_calls([row for request in requests for seed in SEEDS for row in tries[request, seed]])
    if len(numbers) - len(cases) > USEFUL * len(numbers):
        print("NO RESULT: more than 1 in 10 requests are not decided")
        return
    classes = Counter(applied[number, candidate]["class"] for number in numbers if number in scored
                      for candidate in CANDIDATES[1:])
    print("new candidates: " + ", ".join(f"{name} {classes[name]}" for name in CLASSES))
    gap, lower = print_state(cases, AFTER_RUN)
    print(f"\nheadroom larger than at the first change ({FIRST_CHANGE_HEADROOM[kind]:.1%}):"
          f" {'yes' if larger_than_first_change(kind, gap, lower) else 'no'}")
    print_state(cases, AFTER_CHANGE)
    print_endpoint_arms(cases)
    print_compute(cases, [one for one in runs if one["kind"] == kind])


def score(folder, input_folders):
    """Print the totals. The registration permits one run of this command."""
    manifest = read_manifest(folder)
    control_rows = read_all(folder, CONTROL, len(manifest))
    scored = scored_entries(manifest, control_rows)
    tries, applied = closed_replies(folder, manifest, scored), read_applied(folder, scored)
    choices = read_choices(folder, scored)
    states = defaultdict(dict)
    for row in read_jsonl(folder / GRADES, "grades"):
        states[row["entry"]][row["candidate"], row["state"]] = row
    if sum(map(len, states.values())) != 2 * sum(row["class"] == CHANGE for row in applied.values()):
        raise InputError("not all saved copies have a grade")
    runs = [stored_run(*one) for one in read_inputs(input_folders)]
    facts = manifest, control_rows, tries, applied, choices, states, runs
    for kind in (FIRST, NEW):
        score_kind(kind, [number for number, entry in enumerate(manifest) if entry["kind"] == kind], facts)


# --- The self-check, with invented data ---------------------------------------


def check_selection():
    """The first change, a call that does not parse, and the second change. In arm b the body is the engine call after
    the work record. The rule of valid_change gives the change of first_change."""
    records = [
        {"kind": "work", "reply": invented_reply("read", {"path": "a.py"})},
        {"kind": "work", "reply": invented_reply("write", {"path": "a.py", "content": SMALL_CODE})},
        {"kind": "engine_call", "body": {"tools": ["write"], "number": 1}},
        {"kind": "work", "reply": invented_reply("edit", '{"path": "a.py", "oldString": "x')},
        {"kind": "work", "reply": invented_reply("edit", {"path": "a.py", "oldString": "1", "newString": "2"})},
        {"kind": "engine_call", "body": {"messages": ["title"]}},
        {"kind": "engine_call", "body": {"tools": ["edit"], "number": 2}},
    ]
    assert change_positions(records) == [1, 4]
    assert sent_record(records, 4, "a") is records[4]
    assert sent_record(records, 4, "b") is records[6]
    for record in records:
        if record["kind"] == "work":
            calls = reply_calls(record["reply"])
            assert next(filter(None, map(valid_change, calls)), None) == first_change(record["reply"])


def check_rebuild():
    """A write, an edit, an edit that does not fit, a refused path and another tool. Then a shell command that makes
    a file, when docker is here. Give True when the shell step ran."""
    replies = [invented_reply("write", {"path": "a.py", "content": SMALL_CODE}),
               invented_reply("edit", {"path": "a.py", "oldString": "x = 1", "newString": "x = 2"}),
               invented_reply("edit", {"path": "a.py", "oldString": "z = 9", "newString": "z = 0"}),
               invented_reply("write", {"path": "../b.py", "content": SMALL_CODE}),
               invented_reply("read", {"path": "a.py"})]
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp) / "w"
        workspace.mkdir()
        actions = [action for reply in replies for action in replay_reply(workspace, reply)]
        assert actions == [CHANGE_MADE, CHANGE_MADE, NO_FIT, REFUSED, OTHER_TOOL], actions
        assert (workspace / "a.py").read_text() == "x = 2\n"
        assert sorted(path.name for path in Path(tmp).rglob("*")) == ["a.py", "w"]
        if shutil.which("docker") is None:
            return False
        shell = invented_reply("shell", {"command": "python3 a.py && echo made > made.txt"})
        assert replay_reply(workspace, shell) == [SHELL]
        assert (workspace / "made.txt").read_text() == "made\n"
    return True


def check_control():
    """The control decides only a request that gives the stored check and demands met again, with no grader error.
    One request in ten that is not decided leaves a result. Two in ten do not."""
    stored = {"check": FAIL, "good": False, "met": 1}
    assert control_class(stored, dict(stored)) == AGREES
    assert control_class(stored, {**stored, "met": 2}) == MET_DIFFERS
    assert control_class(stored, {**stored, "check": PASS, "good": True}) == CHECK_DIFFERS
    assert control_class(stored, {**stored, "check": GRADER_ERROR}) == GRADER_FAULT
    manifest = [{"kind": FIRST}] * 10 + [{"kind": NEW}] * 10
    rows = [{"class": AGREES}] * 9 + [{"class": MET_DIFFERS}] + [{"class": AGREES}] * 8 + [{"class": NO_FIT}] * 2
    assert kinds_with_result(manifest, rows) == {FIRST: True, NEW: False}
    assert scored_entries(manifest, rows) == list(range(9))


def check_score():
    """Selector and comparison arithmetic on invented requests of two tasks."""
    cases = [{"kind": FIRST, "task": "one", "values": {AFTER_RUN: [0, 1, 1, 0]}, "picks": {LARGEST_GROUP: [1]}},
             {"kind": FIRST, "task": "two", "values": {AFTER_RUN: [1, 0, 0, 0]}, "picks": {LARGEST_GROUP: [2]}}]
    result = score_selector(cases, AFTER_RUN, LARGEST_GROUP)
    assert (result["recovered"], result["harmed"], result["net"], result["closed"]) == (0.5, 0.5, 0, 0)
    assert not selector_works(result)
    assert headroom(cases, AFTER_RUN, 1) == [1, 0]
    better = [{"kind": NEW, "task": "one", "values": {AFTER_RUN: [1, 2, 0, 1]}, "picks": {LARGEST_GROUP: [1]}}]
    assert score_selector(better, AFTER_RUN, LARGEST_GROUP)["correct"] == 1  # better than candidate 0 on a new task
    assert larger_than_first_change(FIRST, 0.10, 0.02)
    assert not larger_than_first_change(FIRST, 0.10, 0.014)  # 1 of 70 is 1.43 %
    assert not larger_than_first_change(NEW, 0.09, 0.06)


def self_check():
    check_selection()
    shell_checked = check_rebuild()
    check_control()
    check_score()
    check_edit()
    check_paths()
    check_v3_removes_undefined_name()
    print("self-check passed" if shell_checked else "self-check passed, without the shell step: docker is not here")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name, needs_suite, needs_inputs, purpose in (
            ("select", True, True, "write the requests of the second changes"),
            ("rebuild", True, True, "make the work folder before each second change"),
            ("control", True, True, "check that candidate 0 gives the stored state again"),
            ("run", False, False, "send the open calls to the engine"),
            ("apply", True, False, "make each change in a copy of the rebuilt folder and run the changed file"),
            ("choose", False, False, "save the choice of each selector"),
            ("grade", True, False, "grade the saved copies"),
            ("score", False, True, "print the result tables")):
        command = commands.add_parser(name, help=purpose)
        command.add_argument("--folder", type=Path, required=True, help="the private folder of this test")
        if needs_suite:
            command.add_argument("--suite", type=Path, required=True)
        if needs_inputs:
            command.add_argument("inputs", type=Path, nargs=len(INPUTS), help="the folders of the stored tests")
        if name == "run":
            command.add_argument("--engine", required=True)
            command.add_argument("--minutes", type=float, required=True, help="start no call after this time")
            command.add_argument("--proof", action="store_true", help="two calls that are not scored")
    args = parser.parse_args()
    if not args.self_check and args.command is None:
        parser.error("give a command or --self-check")
    return args


def main():
    args = parse_args()
    warnings.simplefilter("ignore")  # A warning of the Python parser can print a private line.
    if args.self_check:
        self_check()
    elif args.command == "select":
        select(args.folder, args.suite, args.inputs)
    elif args.command == "rebuild":
        rebuild(args.folder, args.suite, args.inputs)
    elif args.command == "control":
        control(args.folder, args.suite, args.inputs)
    elif args.command == "run":
        run(args.folder, args.engine.rstrip("/"), args.minutes, args.proof)
    elif args.command == "apply":
        apply(args.folder, args.suite)
    elif args.command == "choose":
        choose(args.folder)
    elif args.command == "grade":
        grade_all(args.folder, args.suite)
    elif args.command == "score":
        score(args.folder, args.inputs)


if __name__ == "__main__":
    main()
