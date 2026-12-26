"""Count the inputs of the second-change collaboration replay and give the power of each comparison.

  second_change_collaboration.py count --classifier FILE --v3 SUITE --v4 SUITE --calibration FOLDER \
      --gf1273 FOLDER --private FILE INPUT1 ... INPUT6 > COUNTS
  second_change_collaboration.py count-round --classifier FILE --v3-list FILE --round FOLDER --private FILE > COUNTS
  second_change_collaboration.py power COUNTS
  second_change_collaboration.py --self-check

docs/reports/4.0/second-change-collaboration.md registers the rules. This program reads no grade and sends no
model call. `count` reads the stored records with the hidden-check fields removed, and it prints counts only.
It writes one private row for each request to --private. INPUT1 to INPUT6 are the six input folders of
second_change_candidates.py, in their order. `count` runs in client image 17 with no network, because the
classifier runs the tests of each start folder. `power` and `--self-check` need no private file.

`count-round` does the same for the 900 runs of the integrated round, by the rules of
docs/reports/4.0/second-change-integrated-round.md. --v3-list is the suite.json of split v3.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import hashlib
import importlib.util
from itertools import product
import json
import os
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
from types import SimpleNamespace

from client_results import add_calls, arguments, reply_calls, reply_messages
from masking_replay import request_hash

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
from phase0_compare import InputError, sign_test

FIRST, NEW, V4 = "24 first tasks", "12 new tasks", "24 v4 tasks"
GROUPS = (FIRST, NEW, V4)

CLASSIFIER_SHA256 = "d0a4eab639ceb3dc9b8ee50cc57ea540e43937ef016ec3722e1254a10a6270a3"
V3_SUITE_SHA256 = "daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00"
V4_SUITE_SHA256 = "20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc"
CALIBRATION_MANIFEST_SHA256 = "5b88e0027f4954f99ac4389d73f57c5de1f3a9d47cfca552c1ac881b19aebae9"
GF1273_MANIFEST_SHA256 = "1379af933fad8d73bae8a79e0afff4a4286a399ee1fd2a1865d6533a560edbdd"
GF1273_CONTROL_SHA256 = "45c067c3b03d3f8591399fb0e4b6c160f4ae30367db1c0f8d73b21251c4fbc84"
CLIENT_IMAGE_7 = "sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db"
CLIENT_IMAGE_17 = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
RUN_LIST, SUITE_LIST, MANIFEST_FILE = "runs.jsonl", "suite.json", "MANIFEST.sha256"
INPUTS = (  # (stored test, kind of task, arm, SHA-256 of runs.jsonl), in the order of the command line of `count`
    ("Level 1 check, bare engine", FIRST, "a", "c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55"),
    ("Level 1 check, endpoint", FIRST, "b", "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7"),
    ("Masking test, bare engine", FIRST, "a", "9b4be5293800b779935a78bf62bac25199e4aff687eaa130c6a9383a9084e4df"),
    ("Masking test, masking on", FIRST, "b", "02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b"),
    ("Masking test, masking off", FIRST, "c", "e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02"),
    ("Count on the new tasks, endpoint", NEW, "b", "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9"),
)

# The integrated round. The folder gives the arm, because the field `arm` is "B" for level1 and for chain.
ROUND_MANIFEST_SHA256 = "e87b4f4b64b7a54b4427ee2a17ddad1c89322788efbc95ec903427f5e66b3491"
ROUND_RUNS_SHA256 = {"bare": "f35dcb9a8718abf437b37e48e16722c1c1531d6afdc14d25a0bb7d9a81c484b8",
                     "level1": "e496e5e72aabcc57c215cf753ec57befdb9cbb042f5a990c1f12ef103db50cea",
                     "chain": "fd0606ebf6c017eba5f98cb8586762ec6306a0f8d1802b4da4623a998e79cd0d"}
ROUND_ARMS = {"bare": "a", "level1": "b", "chain": "b"}
ROUND_DECIDING = ("bare", "level1")  # chain is a description only
ROUND_SEEDS = range(80, 85)

DECIDED = "agrees"  # the control class of second_change_candidates.py that a decided request has

# The hidden-check fields. The blind step drops them from each line before it reads the line.
HIDDEN_FIELDS = frozenset({"observed", "grade", "grader_state", "check", "outcome", "check_reason", "grade_reason",
                           "grade_output", "reason", "output", "obligations_met", "grader_errors"})
RUN_FIELDS = ("arm", "client_image", "requests_file", "run", "seed", "task")  # the only fields read from a run row

MEANINGFUL = {"C2", "C3a", "C4"}  # the classes of a meaningful client test result
VISIBLE_TEST, WHY_NOT_CLEAN, CLEAN_PAIRS = "visible test", "why not clean", "clean pairs"  # keys of the counts
TOO_FEW_CHANGES, NO_OWN_REQUEST = "runs with fewer than two changes", "second changes with no own request"
TASK_REQUESTS = "requests of each task"
PLACEHOLDER = "The result of this command is not shown."
TOOL_MESSAGE_FIELDS = {"role", "tool_call_id", "content", "name"}
OUTCOME_LINE = re.compile(r"\d (passed|failed|errors?)\b|Traceback|AssertionError|\bFAILED\b|\bPASSED\b|Error\b")
OUTCOME_WORD = re.compile(r"\b(pass|passes|passed|passing|fail|fails|failed|failing|failure|failures|errors?|traceback|"
                          r"assert\w*)\b", re.I)

# The power simulation of docs/reports/4.0/development-split-v4-calibration.md, with the registered values.
ROUNDS, SIMULATION_SEED = 4000, 1389
LEVEL = Fraction(1, 10)
DECISION_GAIN, DECISION_POWER, MIN_TASKS = 0.10, 0.80, 4
GAINS = (-0.10, 0.0, 0.05, 0.10, 0.15, 0.20)  # a negative gain is a harm
ACTS, CHANCE_PARTS = 0.6, 0.45
DESCRIPTIVE_ONLY = "descriptive only"
C_AGAINST_D, MAIN_EFFECT, INTERACTION = "C against D", "main effect", "interaction"
FAMILY = {C_AGAINST_D: 1, "cell against its D": 7, MAIN_EFFECT: 7, INTERACTION: 7, "visible against hidden": 5}


# --- Blind reading ------------------------------------------------------------


def blind(line):
    """One JSON line with the hidden-check fields removed before any other field is read."""
    value = json.loads(line)
    return {key: item for key, item in value.items() if key not in HIDDEN_FIELDS} if isinstance(value, dict) else value


def blind_lines(path):
    return [blind(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_rows(path):
    return [{key: row[key] for key in RUN_FIELDS} for row in blind_lines(path)]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise InputError(message)


# --- One second-change request ------------------------------------------------


def valid_change(call):
    """The arguments of a write or edit call that parse and hold a path and a text, or None."""
    fields = {"write": ("path", "content"), "edit": ("path", "oldString", "newString")}.get(call["name"])
    values = arguments({"function": call})
    return values if fields and all(isinstance(values.get(field), str) for field in fields) and values["path"] else None


def change_positions(records):
    """The positions of the work records whose reply has a valid write or edit."""
    return [position for position, record in enumerate(records)
            if record["kind"] == "work" and any(map(valid_change, reply_calls(record.get("reply") or "")))]


def sent_record(records, position, arm):
    """The record whose body is sent: in arm a the work record, in arms b and c the first engine call with tools
    after it. A call that makes a title has no tools and can come first."""
    if arm == "a":
        return records[position]
    return next(later for later in records[position:] if later["kind"] == "engine_call" and later["body"].get("tools"))


def reply_calls_with_ids(reply):
    """(id, call) of each tool call of a stored reply, in their order."""
    calls = {}
    for choice, message in reply_messages(reply or ""):
        add_calls(choice, message, calls)
    return [(call["id"], call["function"]) for call in calls.values()]


def period_ids(records, first, second):
    """The ids of the tool calls of the first-change period: after the first valid change call of the reply at
    `first`, and all calls of the work replies between `first` and `second`. A withheld reply reached no client."""
    ids, after_change = [], False
    for call_id, call in reply_calls_with_ids(records[first].get("reply")):
        if after_change:
            ids.append(call_id)
        after_change = after_change or valid_change(call) is not None
    for record in records[first + 1:second]:
        if record["kind"] == "work" and "status" in record and not record.get("withheld"):
            ids += [call_id for call_id, _ in reply_calls_with_ids(record.get("reply"))]
    return ids


def text_of(message):
    content = message.get("content") or ""
    if isinstance(content, list):
        return "\n".join(part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))
    return content if isinstance(content, str) else ""


def state_in_request(messages, call_id, client_text):
    """visible, removed, duplicate or changed: what the sent request holds of one result of the client."""
    places = [index for index, message in enumerate(messages)
              if message.get("role") == "tool" and message.get("tool_call_id") == call_id]
    if not places:
        return "removed"
    if len(places) > 1:
        return "duplicate"
    message = messages[places[0]]
    called = any(call.get("id") == call_id for earlier in messages[:places[0]] if earlier.get("role") == "assistant"
                 for call in earlier.get("tool_calls") or [])
    return "visible" if called and text_of(message) == client_text and set(message) <= TOOL_MESSAGE_FIELDS else "changed"


def hidden_copy(body, call_ids):
    """The body with the content of each named tool result replaced by the placeholder."""
    messages = [dict(message, content=PLACEHOLDER) if message.get("role") == "tool" and message.get("tool_call_id")
                in call_ids else message for message in body["messages"]]
    return dict(body, messages=messages)


def changed_places(visible, hidden):
    """The places of the messages that differ, or None when anything other than the content of a tool result differs."""
    if set(visible) != set(hidden) or len(visible["messages"]) != len(hidden["messages"]):
        return None
    if any(visible[key] != hidden[key] for key in visible if key != "messages"):
        return None
    places = []
    for place, (before, after) in enumerate(zip(visible["messages"], hidden["messages"])):
        if before != after:
            if dict(before, content=None) != dict(after, content=None) or before.get("role") != "tool":
                return None
            places.append(place)
    return places


def leaks(messages, hidden_places):
    """True when a message after the first hidden result repeats an outcome line of a hidden result, or is an
    assistant message that speaks of passing, failing or errors."""
    hidden_lines = {line.strip() for place in hidden_places for line in text_of(messages[place]).splitlines()
                    if len(line.strip()) >= 8 and OUTCOME_LINE.search(line)}
    for place, message in enumerate(messages):
        if place <= min(hidden_places) or place in hidden_places:
            continue
        texts = [text_of(message), message.get("reasoning_content") or ""]
        if any(line in text for line in hidden_lines for text in texts):
            return True
        if message.get("role") == "assistant" and any(map(OUTCOME_WORD.search, texts)):
            return True
    return False


def result_state(observation, messages, client_texts, duplicate_ids):
    """The state of one test result in the sent request. A call id that occurs more than once is ambiguous."""
    call_id = observation["tool_call_id"]
    return "ambiguous" if call_id in duplicate_ids else state_in_request(messages, call_id, client_texts.get(call_id))


def request_row(source, group, arm, task, records, observations, client_texts, duplicate_ids):
    """The counts of one second-change request. `observations` are the test observations of the classifier for the
    run, `client_texts` the first text of each result that the client sent, and `duplicate_ids` the call ids that
    occur more than once in the replies of the run."""
    first, second = change_positions(records)[:2]
    body = sent_record(records, second, arm)["body"]
    period = set(period_ids(records, first, second))
    tests = []
    for observation in observations:
        call_id = observation["tool_call_id"]
        if call_id in period:
            state = result_state(observation, body["messages"], client_texts, duplicate_ids)
            first_arrival = observation["arriving_request"] == records[second]["request"]
            tests.append({"id": call_id, "class": observation["class"], "state": state, "first": first_arrival})
    useful = [test for test in tests if test["state"] == "visible" and test["class"] in MEANINGFUL]
    row = {"source": source, "group": group, "arm": arm, "task": task, "classes": Counter(t["class"] for t in tests),
           "states": Counter(t["state"] for t in tests), VISIBLE_TEST: any(t["state"] == "visible" for t in tests),
           "eligible": bool(useful), "first": any(t["first"] for t in useful),
           "retained": any(not t["first"] for t in useful), "clean": False, WHY_NOT_CLEAN: None}
    if useful:
        row["clean"], row[WHY_NOT_CLEAN] = clean_pair(body, tests)
    return row


def clean_pair(body, tests):
    """(True, None) when the hidden copy of the request is a clean pair, else (False, reason)."""
    if any(test["state"] != "visible" for test in tests):
        return False, "a result is not visible once"
    hidden = hidden_copy(body, {test["id"] for test in tests})
    places = changed_places(body, hidden)
    expected = [place for place, message in enumerate(body["messages"])
                if message.get("role") == "tool" and message.get("tool_call_id") in {test["id"] for test in tests}]
    if places != expected:
        return False, "the copy differs in more than the hidden results"
    if leaks(body["messages"], set(places)):
        return False, "a later message repeats or speaks of the result"
    return True, None


# --- The count ----------------------------------------------------------------


def load_classifier(path):
    require(sha256(path) == CLASSIFIER_SHA256, "the classifier is not the verified classifier")
    spec = importlib.util.spec_from_file_location("classify_blind", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stripped_suite(suite, digest, tasks, target):
    """A copy of the start folders, prompts and messages of the tasks, each file checked against suite.json.
    task.json keeps only stratum and runtime. Nothing of the grader or the controls is copied."""
    require(sha256(suite / SUITE_LIST) == digest, f"{suite} is not the registered suite")
    entries = {entry["id"]: entry["files"] for entry in json.loads((suite / SUITE_LIST).read_text())["tasks"]}
    for task in tasks:
        for name, file_sha in entries[task].items():
            if name.startswith(("seed/", "messages/")) or name == "prompt.md":
                source, copy = suite / "tasks" / task / name, target / "tasks" / task / name
                require(sha256(source) == file_sha, f"{task}/{name} differs from suite.json")
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, copy)
        meta = json.loads((suite / "tasks" / task / "task.json").read_text())
        (target / "tasks" / task / "task.json").write_text(json.dumps({key: meta.get(key) for key in ("stratum", "runtime")}))
    return target


def run_facts(classifier, row, records, spec):
    """The test observations of one run with any exit status, the first text of each client result, and the call
    ids that occur more than once in the replies of the run."""
    clean = classifier.is_clean_result
    classifier.is_clean_result = lambda result, strict=False: result is not None
    try:
        _, observations, _ = classifier.process_run(("collaboration", "", "", row["arm"]), row, records, spec, [])
    finally:
        classifier.is_clean_result = clean
    texts = {}
    for record in records:
        if record["kind"] == "work":
            for message in (record.get("body") or {}).get("messages") or []:
                if message.get("role") == "tool" and message.get("tool_call_id"):
                    texts.setdefault(message["tool_call_id"], text_of(message))
    ids = Counter(call_id for record in records if record["kind"] == "work" and "status" in record
                  for call_id, _ in reply_calls_with_ids(record.get("reply")))
    return observations, texts, {call_id for call_id, number in ids.items() if number > 1}


def gf1273_rows(classifier, specs, folder, input_folders):
    """The rows of the 153 selected requests of the second-change test, each checked against its stored run."""
    require(len(input_folders) == len(INPUTS), "give the six input folders in their order")
    for path, (name, _kind, _arm, runs_sha) in zip(input_folders, INPUTS):
        require(sha256(path / RUN_LIST) == runs_sha, f"the runs of the {name} are not the registered runs")
    require(sha256(folder / "manifest.jsonl") == GF1273_MANIFEST_SHA256, "the manifest is not the registered one")
    require(sha256(folder / "control.jsonl") == GF1273_CONTROL_SHA256, "the control file is not the registered one")
    manifest = blind_lines(folder / "manifest.jsonl")
    control = [blind(line)["class"] for line in (folder / "control.jsonl").read_text().splitlines() if line.strip()]
    require(len(control) == len(manifest), "the control file does not have one row for each request")
    runs = {(number, row["requests_file"]): row for number, path in enumerate(input_folders)
            for row in run_rows(path / RUN_LIST)}
    rows, selection = [], Counter()
    for entry, control_class in zip(manifest, control):
        row = runs[entry["input"], entry["requests_file"]]
        require(row["client_image"]["id"] == CLIENT_IMAGE_7, "a first-test run is not on client image 7")
        records = blind_lines(input_folders[entry["input"]] / entry["requests_file"])
        require(change_positions(records)[1] == entry["position"], "a stored second change moved")
        sent = sent_record(records, entry["position"], entry["arm"])
        require(sent["reply"] == entry["reply"], "a stored reply differs")  # the manifest holds the sent reply
        require(request_hash(sent["body"]) == entry["request"] == request_hash(entry["body"]), "a stored body differs")
        selection[entry["kind"], control_class] += 1
        if control_class == DECIDED:
            facts = run_facts(classifier, row, records, specs[row["task"]])
            rows.append(request_row(INPUTS[entry["input"]][0], entry["kind"], entry["arm"], row["task"], records, *facts))
    return rows, selection


def v4_rows(classifier, specs, calibration, v4_tasks):
    """The rows of all second changes of the 48 final calibrated bare runs, and the counts of the published
    all-request measure."""
    require(sha256(calibration / MANIFEST_FILE) == CALIBRATION_MANIFEST_SHA256, "the record manifest differs")
    lines = (calibration / MANIFEST_FILE).read_text().splitlines()
    frozen = {path: digest for digest, path in (line.split("  ", 1) for line in lines)}
    require(frozen["./final/runs.jsonl"] == sha256(calibration / "final" / RUN_LIST), "the final run list differs")
    runs = run_rows(calibration / "final" / RUN_LIST)
    require(len(runs) == 48 and {row["task"] for row in runs} == v4_tasks, "the final run list is not 48 v4 runs")
    require(sorted(Counter((row["task"], row["seed"]) for row in runs).values()) == [1] * 48, "a run is repeated")
    require({row["seed"] for row in runs} == {1, 2}, "the final runs are not the seeds 1 and 2")
    rows, published = [], Counter()
    for row in runs:
        require(row["client_image"]["id"] == CLIENT_IMAGE_17, "a version 4 run is not on client image 17")
        path = calibration / "final" / row["requests_file"]
        require(frozen["./" + row["requests_file"]] == sha256(path), "a request file differs from the manifest")
        records = blind_lines(path)
        observations, texts, duplicates = run_facts(classifier, row, records, specs[row["task"]])
        published["work requests"] += sum(record["kind"] == "work" for record in records)
        published["meaningful first arrivals"] += len({o["arriving_request"] for o in observations
                                                       if o["class"] in MEANINGFUL and o["arriving_request"] is not None})
        if len(change_positions(records)) >= 2:
            rows.append(request_row("Calibration of split v4, bare engine", V4, "a", row["task"], records,
                                    observations, texts, duplicates))
        else:
            published[TOO_FEW_CHANGES] += 1
    return rows, published


def records_until_next_work(records, position):
    """The records up to the next work record, so that an engine call of a later work record is never taken."""
    end = next((place for place in range(position + 1, len(records)) if records[place]["kind"] == "work"), len(records))
    return records[:end]


def answered_request(records, position, arm):
    """The sent request of the work record at `position`, or None when it has no own engine call with tools or when
    the engine refused the first one. `records` end before the next work record."""
    if arm == "a":
        sent = records[position]
    else:
        sent = next((record for record in records[position:]
                     if record["kind"] == "engine_call" and record["body"].get("tools")), None)
    return sent if sent and sent.get("status") == 200 else None


def first_arrivals(records, arm, observations, client_texts, duplicate_ids):
    """One entry for each work request where a meaningful test result arrives for the first time: "clean",
    "not clean" or "no own request". The hidden copy hides all test results that arrive in this request."""
    positions = {record["request"]: place for place, record in enumerate(records) if record["kind"] == "work"}
    arriving = defaultdict(list)
    for observation in observations:
        if observation["arriving_request"] is not None:
            arriving[observation["arriving_request"]].append(observation)
    found = []
    for request, arrived in arriving.items():
        if not any(observation["class"] in MEANINGFUL for observation in arrived):
            continue
        position = positions[request]
        sent = answered_request(records_until_next_work(records, position), position, arm)
        if sent is None:
            found.append("no own request")
            continue
        tests = [{"id": observation["tool_call_id"],
                  "state": result_state(observation, sent["body"]["messages"], client_texts, duplicate_ids)}
                 for observation in arrived]
        found.append("clean" if clean_pair(sent["body"], tests)[0] else "not clean")
    return found


def round_runs(folder, name, tasks):
    """The rows of the run list of one arm of the integrated round, checked against the registration."""
    require(sha256(folder / name / RUN_LIST) == ROUND_RUNS_SHA256[name], f"the run list of {name} differs")
    runs = run_rows(folder / name / RUN_LIST)
    require(sorted((row["task"], row["seed"]) for row in runs) == sorted(product(tasks, ROUND_SEEDS)),
            f"{name} does not have one run for each of the 60 tasks and the seeds 80 to 84")
    require(all(row["client_image"]["id"] == CLIENT_IMAGE_17 for row in runs),
            f"a run of {name} is not on client image 17")
    return runs


def round_rows(classifier, specs, group_of, folder, name, runs, frozen):
    """The rows of the second changes of one arm folder of the integrated round, and the descriptions of each group."""
    arm = ROUND_ARMS[name]
    rows = []
    facts = defaultdict(lambda: Counter({TOO_FEW_CHANGES: 0, NO_OWN_REQUEST: 0}))
    arrival_tasks, clean_arrival_tasks = defaultdict(set), defaultdict(set)
    for row in runs:
        path = f"{name}/{row['requests_file']}"
        require(frozen.get("./" + path) == sha256(folder / path), f"a request file of {name} differs from the manifest")
        records = blind_lines(folder / path)
        observations, texts, duplicates = run_facts(classifier, row, records, specs[row["task"]])
        task, group = row["task"], group_of[row["task"]]

        arrivals = first_arrivals(records, arm, observations, texts, duplicates)
        facts[group].update({"runs": 1, "test results": len(observations),
                             "test results with no class": sum(o["class"] == "C6" for o in observations),
                             "first arrivals": len(arrivals), "first arrivals, clean pairs": arrivals.count("clean"),
                             "first arrivals with no own request": arrivals.count("no own request")})
        if arrivals:
            arrival_tasks[group].add(task)
        if "clean" in arrivals:
            clean_arrival_tasks[group].add(task)

        changes = change_positions(records)
        if len(changes) < 2:
            facts[group][TOO_FEW_CHANGES] += 1
            continue
        own = records_until_next_work(records, changes[1])
        if answered_request(own, changes[1], arm):
            rows.append(request_row(f"Integrated round, {name}", group, arm, task, own, observations, texts, duplicates))
        else:
            facts[group][NO_OWN_REQUEST] += 1
    descriptions = [{"arm": name, "group": group, **dict(sorted(facts[group].items())),
                     "tasks first arrivals": len(arrival_tasks[group]),
                     "tasks first arrivals, clean pairs": len(clean_arrival_tasks[group])}
                    for group in GROUPS if group in facts]
    return rows, descriptions


def table_rows(rows):
    """Counts by source, group and arm. Task names stay out."""
    table = defaultdict(Counter)
    tasks = defaultdict(lambda: defaultdict(set))
    for row in rows:
        key = row["source"], row["group"], row["arm"]
        flags = {"requests": True, VISIBLE_TEST: row[VISIBLE_TEST], "eligible": row["eligible"],
                 "first only": row["first"] and not row["retained"], "retained only": row["retained"] and not row["first"],
                 "first and retained": row["first"] and row["retained"], CLEAN_PAIRS: row["clean"]}
        for name, flag in flags.items():
            if flag:
                table[key][name] += 1
                tasks[key][name].add(row["task"])
        table[key].update({"class " + name: number for name, number in row["classes"].items()})
        table[key].update({"result " + name: number for name, number in row["states"].items()})
        if row[WHY_NOT_CLEAN]:
            table[key]["not clean: " + row[WHY_NOT_CLEAN]] += 1
    return [{"source": key[0], "group": key[1], "arm": key[2], **dict(sorted(table[key].items())),
             **{"tasks " + name: len(found) for name, found in sorted(tasks[key].items())}} for key in table]


def task_counts(rows, flag):
    """The number of requests of each task with the flag, largest first, for each group. Task names stay out."""
    counts = defaultdict(Counter)
    for row in rows:
        if flag is None or row[flag]:
            counts[row["group"]][row["task"]] += 1
    return {group: sorted(counts[group].values(), reverse=True) for group in GROUPS}


def write_private(path, rows):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as private:
        for row in rows:
            private.write(json.dumps(row, sort_keys=True) + "\n")


def requests_of_each_task(rows):
    return {"decided": task_counts(rows, None), "eligible": task_counts(rows, "eligible"),
            CLEAN_PAIRS: task_counts(rows, "clean")}


def count(args):
    classifier = load_classifier(args.classifier)
    v3_tasks = {path.name for path in (args.v3 / "tasks").iterdir()}
    v4_tasks = {path.name for path in (args.v4 / "tasks").iterdir()} - v3_tasks
    require(len(v3_tasks) == 36 and len(v4_tasks) == 24, "the suites do not hold 36 and 24 tasks")
    with tempfile.TemporaryDirectory() as temporary:
        v3 = stripped_suite(args.v3, V3_SUITE_SHA256, v3_tasks, Path(temporary) / "v3")
        v4 = stripped_suite(args.v4, V4_SUITE_SHA256, v4_tasks, Path(temporary) / "v4")
        specs = {**classifier.build_task_specs(v3, v3_tasks, set()), **classifier.build_task_specs(v4, v4_tasks, set())}
        first_rows, selection = gf1273_rows(classifier, specs, args.gf1273, args.inputs)
        second_rows, published = v4_rows(classifier, specs, args.calibration, v4_tasks)
    rows = first_rows + second_rows
    write_private(args.private, rows)
    v4_visible = [row for row in second_rows if row[VISIBLE_TEST]]
    print(json.dumps({
        "selected requests of the second-change test": {f"{kind}, {name}": number
                                                        for (kind, name), number in sorted(selection.items())},
        "rows": table_rows(rows),
        TASK_REQUESTS: requests_of_each_task(rows),
        "version 4, all requests": dict(sorted(published.items())),
        "planning bound": {"requests with a visible first-change test result": len(v4_visible),
                           "tasks": len({row["task"] for row in v4_visible}),
                           "requests with a first arrival": sum(row["first"] for row in v4_visible)},
    }, indent=1))


def round_groups(v3_list, v4_list):
    """The group of each of the 60 tasks. In split v3, the 24 first tasks have the 24 lowest numbers."""
    require(sha256(v3_list) == V3_SUITE_SHA256, "the list of split v3 is not the registered one")
    require(sha256(v4_list) == V4_SUITE_SHA256, "the suite of the round is not the registered one")
    v3_tasks = sorted(entry["id"] for entry in json.loads(v3_list.read_text())["tasks"])
    v4_tasks = {entry["id"] for entry in json.loads(v4_list.read_text())["tasks"]} - set(v3_tasks)
    require(len(v3_tasks) == 36 and len(v4_tasks) == 24, "the suites do not hold 36 and 24 tasks")
    return {**dict.fromkeys(v3_tasks[:24], FIRST), **dict.fromkeys(v3_tasks[24:], NEW), **dict.fromkeys(v4_tasks, V4)}


def count_round(args):
    classifier = load_classifier(args.classifier)
    suite, manifest = args.round / "suite", args.round / MANIFEST_FILE
    group_of = round_groups(args.v3_list, suite / SUITE_LIST)
    require(sha256(manifest) == ROUND_MANIFEST_SHA256, "the manifest of the round is not the registered one")
    frozen = {path: digest for digest, path in (line.split("  ", 1) for line in manifest.read_text().splitlines())}
    runs = {name: round_runs(args.round, name, group_of) for name in ROUND_ARMS}
    with tempfile.TemporaryDirectory() as temporary:
        start_folders = stripped_suite(suite, V4_SUITE_SHA256, group_of, Path(temporary))
        specs = classifier.build_task_specs(start_folders, set(group_of), set())
    rows, deciding, descriptions = [], [], []
    for name in ROUND_ARMS:
        arm_rows, arm_descriptions = round_rows(classifier, specs, group_of, args.round, name, runs[name], frozen)
        rows += arm_rows
        descriptions += arm_descriptions
        if name in ROUND_DECIDING:
            deciding += arm_rows
    write_private(args.private, rows)
    print(json.dumps({
        "rows": table_rows(rows),
        "descriptions": descriptions,
        TASK_REQUESTS: requests_of_each_task(deciding),
        "pooled sensitivity": {"group": "client image 17, all 60 tasks together", "groups": GROUPS},
    }, indent=1))


# --- The power ----------------------------------------------------------------


def contrast(kind, cells):
    """The value of one request for a contrast of the four cells and their own D."""
    if kind == MAIN_EFFECT:
        return Fraction(cells["criticism"] - cells["neither"] + cells["both"] - cells["synthesis"], 2)
    if kind == INTERACTION:
        return cells["both"] - cells["criticism"] - cells["synthesis"] + cells["neither"]
    return cells["treated"] - cells["control"]


def chance(rng, all_between):
    """The chance of a good reply of one task: always, never, or between."""
    draw = rng.random()
    if all_between:
        return rng.uniform(0.1, 0.9)
    if draw < 0.33:
        return 1.0
    return 0.0 if draw < 0.5 else rng.uniform(0.1, 0.9)


def lifted(q, gain, acts, all_between):
    """The chance of a good reply where the mechanism acts, so that the mean gain over all requests is `gain`."""
    room_up, room_down = (0.5, 0.5) if all_between else (0.17 + 0.5 * 0.5, 0.33 + 0.5 * 0.5)
    if gain >= 0:
        return q + gain / (acts * room_up) * (1 - q)
    return q + gain / (acts * room_down) * q


def other_arm(rng, q, base, gain, acts, all_between):
    """One request of the other arm: it acts, it parts from the base arm by chance, or it gives the same result."""
    draw = rng.random()
    if draw < acts:
        return rng.random() < lifted(q, gain, acts, all_between)
    if draw < acts + (1 - acts) * CHANCE_PARTS:
        return rng.random() < q
    return base


def simulated_request(rng, kind, q, gain, acts, all_between):
    base = rng.random() < q
    if kind in (MAIN_EFFECT, INTERACTION):
        lifted_cells = {MAIN_EFFECT: ("criticism", "both"), INTERACTION: ("both",)}[kind]
        cells = {"neither": base}
        for cell in ("criticism", "synthesis", "both"):
            cells[cell] = other_arm(rng, q, base, gain if cell in lifted_cells else 0.0, acts, all_between)
        return cells
    return {"control": base, "treated": other_arm(rng, q, base, gain, acts, all_between)}


def power(counts, kind, gain, rounds=ROUNDS, acts=ACTS, all_between=False):
    """(share of rounds with a gain, share with a harm, share of discordant requests) of the registered sign test
    at the level of the family of the contrast, for these requests of each task."""
    rng = random.Random(SIMULATION_SEED)
    level = LEVEL / FAMILY[kind]
    up = down = discordant = requests = 0
    for _ in range(rounds):
        means = []
        for number in counts:
            q = chance(rng, all_between)
            values = [contrast(kind, simulated_request(rng, kind, q, gain, acts, all_between)) for _ in range(number)]
            means.append(Fraction(sum(values), number))
            discordant += sum(value != 0 for value in values)
            requests += number
        up += sign_test(means) <= level
        down += sign_test([-mean for mean in means]) <= level
    return up / rounds, down / rounds, discordant / requests


def smallest_gain(counts, kind, steps=8):
    """The smallest gain in steps of 1/256 of 0.25 with power of 0.80 or more, or None up to 0.25."""
    low, high = 0.0, 0.25
    if power(counts, kind, high)[0] < DECISION_POWER:
        return None
    for _ in range(steps):
        middle = (low + high) / 2
        low, high = (low, middle) if power(counts, kind, middle)[0] >= DECISION_POWER else (middle, high)
    return high


def decision(counts, power_at_gain, clean_comparison=True):
    if not clean_comparison:
        return "unavailable"
    if len(counts) < MIN_TASKS or power_at_gain < DECISION_POWER:
        return DESCRIPTIVE_ONLY
    return "decides"


def power_row(planned):
    """The power and the decision of one comparison: (group, population, kind of contrast, requests of each task)."""
    group, population, kind, counts = planned
    row = {"group": group, "population": population, "contrast": kind, "tasks": len(counts),
           "requests": sum(counts), "level": str(LEVEL / FAMILY[kind])}
    if counts:
        for gain in GAINS:
            up, down, discordant = power(counts, kind, gain)
            row[f"{round(gain * 100):+d} pp"] = {"gain": up, "harm": down, "discordant": round(discordant, 3)}
        row["smallest gain"] = smallest_gain(counts, kind)
    row["decision"] = decision(counts, row.get("+10 pp", {}).get("gain", 0.0), clean_comparison=bool(counts))
    return row


def power_rows(task_counts_of):
    """One row for each comparison, group and kind of contrast. Each simulation starts again from the seed, so the
    rows are independent and four processes give the same values as one."""
    plan = []
    for group in GROUPS:
        decided = task_counts_of["decided"][group]
        for kind in (C_AGAINST_D, "cell against its D", MAIN_EFFECT, INTERACTION):
            plan.append((group, "all decided requests", kind, decided))
        plan.append((group, CLEAN_PAIRS, "visible against hidden", task_counts_of[CLEAN_PAIRS][group]))
    with ProcessPoolExecutor(max_workers=4) as processes:
        return list(processes.map(power_row, plan))


def sensitivity_row(planned):
    """The C against D power at +10 pp under one other assumption."""
    group, assumption, counts, acts, all_between = planned
    gain = power(counts, C_AGAINST_D, 0.10, acts=acts, all_between=all_between)[0]
    return {"group": group, "assumption": assumption, "gain": gain}


def sensitivity_rows(task_counts_of, pooled_group, pooled_groups):
    """The rows under other assumptions, in four processes. They decide nothing."""
    decided = task_counts_of["decided"]
    plan = []
    for group in GROUPS:
        counts = decided[group]
        plan += [(group, "all tasks between", counts, ACTS, True),
                 (group, "the mechanism acts in each request", counts, 1.0, False),
                 (group, "one request for each task", [1] * len(counts), ACTS, False)]
    pooled = [number for group in pooled_groups for number in decided[group]]
    plan.append((pooled_group, "pooled, descriptive only", pooled, ACTS, False))
    with ProcessPoolExecutor(max_workers=4) as processes:
        return list(processes.map(sensitivity_row, plan))


def print_power(path):
    stored = json.loads(Path(path).read_text())
    counts = stored[TASK_REQUESTS]
    pooled = stored.get("pooled sensitivity",  # the counts file of `count` does not have this key
                        {"group": "image 7, first and new tasks together", "groups": [FIRST, NEW]})
    rows = power_rows(counts)
    print(json.dumps({"rounds": ROUNDS, "seed": SIMULATION_SEED, "rows": rows,
                      "sensitivity": sensitivity_rows(counts, pooled["group"], pooled["groups"]),
                      "a comparison decides": any(row["decision"] == "decides" for row in rows)}, indent=1))


# --- Self-check ---------------------------------------------------------------


def invented_reply(*calls, reasoning=""):
    """A stored stream reply with these (id, name, arguments) tool calls."""
    delta = {"reasoning_content": reasoning, "tool_calls": [
        {"index": index, "id": _id, "function": {"name": name, "arguments": json.dumps(values)}}
        for index, (_id, name, values) in enumerate(calls)]}
    return "data: " + json.dumps({"choices": [{"index": 0, "delta": delta}]}) + "\ndata: [DONE]\n"


def invented_run(test_text, middle_reasoning=None):
    """Records of one run: the first change and a test, an optional read, and then the second change."""
    edit = {"path": "app.py", "oldString": "a", "newString": "b"}
    user = {"role": "user", "content": "Fix the fee."}
    call = {"role": "assistant", "content": "", "tool_calls": [{"id": "t1", "type": "function"}]}
    result = {"role": "tool", "tool_call_id": "t1", "content": test_text}
    records = [{"kind": "work", "request": 1, "status": 200, "body": {"messages": [user]},
                "reply": invented_reply(("c1", "edit", edit), ("t1", "shell", {"command": "pytest -q"}))}]
    if middle_reasoning is not None:
        read = {"role": "assistant", "content": "", "reasoning_content": middle_reasoning,
                "tool_calls": [{"id": "r1", "type": "function"}]}
        records.append({"kind": "work", "request": 2, "status": 200, "body": {"messages": [user, call, result]},
                        "reply": invented_reply(("r1", "read", {"path": "app.py"}))})
        later = [user, call, result, read, {"role": "tool", "tool_call_id": "r1", "content": "a = 1"}]
    else:
        later = [user, call, result]
    records.append({"kind": "work", "request": len(records) + 1, "status": 200, "body": {"messages": later},
                    "reply": invented_reply(("c2", "edit", edit))})
    return records


def check_blind_boundary():
    line = json.dumps({"kind": "work", "grade": {"check": "pass"}, "outcome": "good", "reason": "x", "request": 1})
    assert blind(line) == {"kind": "work", "request": 1}
    assert set(RUN_FIELDS).isdisjoint(HIDDEN_FIELDS)


def check_request_rows():
    test_text = "1 failed, 2 passed in 0.03s\nExit code: 1"
    failing = [{"tool_call_id": "t1", "arriving_request": 2, "class": "C2"}]
    records = invented_run(test_text)
    row = request_row("s", FIRST, "a", "d01", records, failing, {"t1": test_text}, set())
    assert row["eligible"], row
    assert row["first"], row
    assert not row["retained"], row
    assert row["clean"], row
    assert row["classes"] == {"C2": 1}, "a failing test result counts"
    assert period_ids(records, 0, 1) == ["t1"], "the edit call itself is no test of the first change"

    retained = invented_run(test_text, middle_reasoning="I read the file next.")
    row = request_row("s", FIRST, "a", "d01", retained, failing, {"t1": test_text}, set())
    assert row["retained"], row
    assert not row["first"], row
    assert row["clean"], row
    spoken = invented_run(test_text, middle_reasoning="The test failed, so I read the file.")
    row = request_row("s", FIRST, "a", "d01", spoken, failing, {"t1": test_text}, set())
    assert row["eligible"], row
    assert not row["clean"], row
    assert row[WHY_NOT_CLEAN].startswith("a later message"), row
    table = table_rows([row, dict(row, task="d02", clean=True, retained=False, first=True)])
    assert table[0]["requests"] == 2, table
    assert table[0]["tasks eligible"] == 2, table
    assert table[0][CLEAN_PAIRS] == 1, table
    assert table[0]["retained only"] == 1, table
    assert table[0]["first only"] == 1, table
    assert task_counts([row, row], "eligible")[FIRST] == [2]
    assert task_counts([row], "clean")[FIRST] == []

    other_class = [{"tool_call_id": "t1", "arriving_request": 2, "class": "C1"}]
    row = request_row("s", FIRST, "a", "d01", records, other_class, {"t1": test_text}, set())
    assert row[VISIBLE_TEST], row
    assert not row["eligible"], "only a meaningful class makes a request eligible"
    row = request_row("s", FIRST, "a", "d01", records, failing, {"t1": test_text}, {"t1"})
    assert row["states"] == {"ambiguous": 1}, "a repeated call id is ambiguous"
    assert not row["eligible"], row

    endpoint = invented_run(test_text)
    sent = json.loads(json.dumps(endpoint[-1]["body"]))
    sent["tools"] = [{"type": "function"}]
    endpoint.append({"kind": "engine_call", "body": sent})
    row = request_row("s", NEW, "b", "d31", endpoint, failing, {"t1": test_text}, set())
    assert row["eligible"], "arm b reads the engine call with tools after the work record"
    assert row["clean"], row
    endpoint[-1]["body"]["messages"][2]["content"] = "[masked]"
    row = request_row("s", NEW, "b", "d31", endpoint, failing, {"t1": test_text}, set())
    assert row["states"] == {"changed": 1}, "a result that the endpoint changed is not visible"
    assert not row["eligible"], row
    endpoint[-1]["body"]["messages"].append(dict(endpoint[-1]["body"]["messages"][2]))
    assert state_in_request(endpoint[-1]["body"]["messages"], "t1", "[masked]") == "duplicate"


def check_round_rows():
    test_text = "1 failed, 2 passed in 0.03s\nExit code: 1"
    observations = [{"tool_call_id": "t1", "arriving_request": 2, "class": "C2"}]
    classifier = SimpleNamespace(is_clean_result=None, process_run=lambda *_: ([], observations, []))
    run = {"task": "d01", "seed": 80, "arm": "B", "requests_file": "requests/r.jsonl"}
    work = invented_run(test_text)
    engine_call = {"kind": "engine_call", "status": 200, "body": dict(work[-1]["body"], tools=[{"type": "function"}])}
    refused_call = {"kind": "engine_call", "refused": True, "body": engine_call["body"]}
    later_work = dict(work[-1], request=3, reply="")

    def rows_of(name, records, digest=None):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / name / "requests" / "r.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text("".join(json.dumps(record) + "\n" for record in records))
            frozen = {f"./{name}/requests/r.jsonl": digest or sha256(path)}
            rows, descriptions = round_rows(classifier, {"d01": {}}, {"d01": FIRST}, Path(temporary), name, [run],
                                            frozen)
        return rows, descriptions[0]

    rows, facts = rows_of("bare", work)
    assert rows[0]["arm"] == "a", "the folder gives the arm, not the field arm"
    assert rows[0]["clean"], rows
    assert facts["first arrivals, clean pairs"] == 1, facts
    rows, facts = rows_of("level1", [*work, engine_call])
    assert rows[0]["arm"] == "b", rows
    assert rows[0]["source"] == "Integrated round, level1", rows
    assert facts["test results with no class"] == 0, facts

    for name, records in (("a missing engine call", work),
                          ("an engine call of a later work record", [*work, later_work, engine_call]),
                          ("a refused engine call", [*work, refused_call, engine_call])):
        rows, facts = rows_of("level1", records)
        assert not rows, name
        assert facts[NO_OWN_REQUEST] == 1, name
        assert facts["first arrivals with no own request"] == 1, name

    try:
        rows_of("bare", work, digest="0" * 64)
    except InputError as error:
        assert "differs from the manifest" in str(error)
    else:
        raise AssertionError("a wrong hash must stop the program")


def check_hiding():
    body = invented_run("1 failed in 0.01s\nExit code: 1")[-1]["body"]
    hidden = hidden_copy(body, {"t1"})
    assert hidden["messages"][2]["content"] == PLACEHOLDER
    assert body["messages"][2]["content"] != PLACEHOLDER, "the original stays unchanged"
    assert changed_places(body, hidden) == [2]
    assert not leaks(body["messages"], {2})
    widened = dict(hidden, messages=hidden["messages"] + [{"role": "user", "content": "more"}])
    assert changed_places(body, widened) is None
    repeated = body["messages"] + [{"role": "tool", "tool_call_id": "x", "content": "1 failed in 0.01s"}]
    assert leaks(repeated, {2}), "a copy of an outcome line in a later message is a leak"


def check_exact_test_and_stop():
    assert sign_test([1, 1, 1, 1]) == Fraction(1, 16)
    assert sign_test([-1, -1, -1, -1]) == 1
    assert sign_test([0, 0]) == 1, "no difference gives no evidence"
    assert decision([3, 2, 2], 0.99) == DESCRIPTIVE_ONLY, "fewer than 4 tasks decide nothing"
    assert decision([3, 2, 2, 2], 0.79) == DESCRIPTIVE_ONLY
    assert decision([3, 2, 2, 2], 0.80) == "decides"
    assert decision([], 0.0, clean_comparison=False) == "unavailable"


def check_interaction():
    cells = {"neither": 0, "criticism": 0, "synthesis": 0, "both": 1}
    assert contrast(INTERACTION, cells) == 1
    assert contrast(MAIN_EFFECT, cells) == Fraction(1, 2)
    assert contrast(INTERACTION, {"neither": 1, "criticism": 1, "synthesis": 1, "both": 1}) == 0
    assert contrast(INTERACTION, {"neither": 0, "criticism": 1, "synthesis": 1, "both": 0}) == -2
    assert contrast(C_AGAINST_D, {"treated": 1, "control": 0}) == 1


def check_power():
    counts = [3, 3, 2, 2, 2, 1]
    assert power(counts, C_AGAINST_D, 0.1, rounds=300) == power(counts, C_AGAINST_D, 0.1, rounds=300), "repeatable"
    null = power(counts, C_AGAINST_D, 0.0, rounds=300)
    assert null[0] <= 0.2, null
    assert null[1] <= 0.2, null
    strong = power([8] * 20, C_AGAINST_D, 0.2, rounds=100)
    assert strong[0] > 0.8, strong
    assert strong[1] == 0, strong
    harm = power([8] * 20, C_AGAINST_D, -0.2, rounds=100)
    assert harm[1] > 0.8, "the rule finds a harm in the other direction"
    assert harm[0] == 0, harm
    for q in (0.0, 0.3, 1.0):
        assert 0 <= lifted(q, 0.2, ACTS, False) <= 1
        assert 0 <= lifted(q, -0.2, ACTS, False) <= 1


def self_check():
    check_blind_boundary()
    check_request_rows()
    check_round_rows()
    check_hiding()
    check_exact_test_and_stop()
    check_interaction()
    check_power()
    print("self-check passed")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    counting = commands.add_parser("count")
    for name in ("classifier", "v3", "v4", "calibration", "gf1273", "private"):
        counting.add_argument("--" + name, type=Path, required=True)
    counting.add_argument("inputs", type=Path, nargs="+")
    round_counting = commands.add_parser("count-round")
    for name in ("classifier", "v3-list", "round", "private"):
        round_counting.add_argument("--" + name, type=Path, required=True)
    powering = commands.add_parser("power")
    powering.add_argument("counts", type=Path)
    return parser.parse_args()


def main():
    args = parse_args()
    if args.self_check:
        self_check()
    elif args.command == "count":
        count(args)
    elif args.command == "count-round":
        count_round(args)
    elif args.command == "power":
        print_power(args.counts)
    else:
        sys.exit("give count, count-round, power or --self-check")


if __name__ == "__main__":
    main()
