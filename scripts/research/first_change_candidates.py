"""Test if more candidates for the first change of a run give a better change, and if a selector finds it.

  first_change_candidates.py select --folder FOLDER --suite SUITE LEVEL1 NEW_TASKS
  first_change_candidates.py run --folder FOLDER --engine URL --minutes N [--proof]
  first_change_candidates.py apply --folder FOLDER --suite SUITE
  first_change_candidates.py choose --folder FOLDER --suite SUITE
  first_change_candidates.py grade --folder FOLDER --suite SUITE LEVEL1 NEW_TASKS
  first_change_candidates.py score --folder FOLDER LEVEL1 NEW_TASKS
  first_change_candidates.py --self-check

docs/reports/4.0/first-change-candidates.md registers the rules. The commands run in this order. FOLDER holds
private text, so the program prints only counts, hashes and the result tables. `choose` and `--self-check` need
the packages of services/v3-service.
"""
import argparse
import ast
from collections import Counter, defaultdict
import contextlib
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import time
import warnings

from client_results import arguments, reply_calls
from masking_replay import replay, request_hash
from python_write_replay import bootstrap_bounds

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "eval"))
sys.path.insert(0, str(ROOT / "services" / "v3-service"))
from grading import (FAIL, GRADER_ERROR, KILL_AFTER_S, PASS, START_AND_REMOVAL_S, build_workspace, grade,
                     remove_container)
from phase0 import clear_engine, obligations_met
from phase0_compare import InputError, delivered, read_jsonl, result_text
from phase0_relay import read_reply
from suite import load_suite, suite_digest

FIRST, NEW = "24 first tasks", "12 new tasks"  # the two kinds of task
RUNS_SHA256 = {  # of the runs.jsonl of the two inputs
    FIRST: "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7",
    NEW: "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9",
}
SUITE_SHA256 = "daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00"
CLIENT_IMAGE = "sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db"
GRADER_IMAGE = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"

SEEDS = (41, 42, 43)   # of the candidates 1, 2 and 3
PROOF_SEED = 1         # of the two calls that prove the program
CANDIDATES = range(4)  # candidate 0 is the stored reply
TRIES = 2              # an engine error gets one repeat
RUN_LIMIT_S = 60       # for one run of the changed file, and for one run of the tests
USEFUL = 0.10          # the useful headroom, and the largest share of requests that are not decided

# The class of a candidate. Only the first one can be good.
CHANGE = "change"
NO_CHANGE = "no change"
NO_FIT = "edit does not fit"
REFUSED = "refused path"
OUTPUT_LIMIT = "output limit"
ENGINE_ERROR = "engine error"
CLASSES = (CHANGE, NO_CHANGE, NO_FIT, REFUSED, OUTPUT_LIMIT, ENGINE_ERROR)

# Files of the private folder, and keys and labels that the program uses more than one time.
MANIFEST, REPLIES, APPLIED, GRADES = "manifest.jsonl", "replies.jsonl", "applied.jsonl", "grades.jsonl"
REQUEST_RECORDS = "request records"
LARGEST_GROUP = "largest group"
EARLY_RULE = "early rule fires"
SMALL_CODE = "x = 1\n"  # the text of an invented file in the self-check

# The state of a work folder that gets a grade.
AFTER_RUN = "after the change and one run of the file"  # the main grade
AFTER_CHANGE = "after the change alone"


# --- Read a reply and put its change into a work folder -----------------------


class ChangeError(Exception):
    """A change that the client could not make. The text is the class of the candidate."""


def first_change(reply):
    """The arguments of the first write or edit call that parse and hold a path and a text, or None."""
    for call in reply_calls(reply):
        fields = {"write": ("path", "content"), "edit": ("path", "oldString", "newString")}.get(call["name"])
        values = arguments({"function": call})
        if fields and all(isinstance(values.get(field), str) for field in fields) and values["path"]:
            return values
    return None


def safe_target(workspace, path):
    """The file of a change. Refuse each path that can leave the work folder."""
    path = PurePosixPath(path)
    if path.is_absolute():
        try:
            path = path.relative_to("/workspace")  # the work folder in the client container
        except ValueError:
            raise ChangeError(REFUSED) from None
    if not path.parts or ".." in path.parts or "\0" in str(path):
        raise ChangeError(REFUSED)
    target = workspace
    for part in path.parts:
        target = target / part
        if target.is_symlink():
            raise ChangeError(REFUSED)
    return target


# The client reads these characters as the plain character when the exact text is not in the file.
PLAIN = {ord(character): plain for characters, plain in (
    ("\u2018\u2019\u201a\u201b", "'"), ("\u201c\u201d\u201e\u201f", '"'),
    ("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
    ("\u00a0\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000", " "),
) for character in characters}


def edited(text, change):
    """The text after an edit, by the rule of the OpenCode 2.2.7 client: look for the exact text, then
    ignore the form of quotes, dashes and spaces, then also ignore white space at the end of a line.
    shortcut: for files with LF line ends only, as in this suite; a file with CRLF needs the client's rule for them."""
    old, new = change["oldString"], change["newString"]
    if not old:
        raise ChangeError(NO_FIT)
    lines = [re.escape(line.rstrip()) + r"[^\S\n]*" for line in old.translate(PLAIN).split("\n")]
    if old.endswith("\n"):
        whole_lines = "^" + "\n".join(lines[:-1]) + "\n"
    else:
        whole_lines = "^" + "\n".join(lines) + "$"
    places = (list(re.finditer(re.escape(old), text))
              or list(re.finditer(re.escape(old.translate(PLAIN)), text.translate(PLAIN)))
              or list(re.finditer(whole_lines, text.translate(PLAIN), re.MULTILINE)))
    if not places or (len(places) > 1 and change.get("replaceAll") is not True):
        raise ChangeError(NO_FIT)
    for place in reversed(places):
        text = text[:place.start()] + new + text[place.end():]
    return text


def make_change(workspace, change):
    """Make the change in the work folder and give the path of the file in this folder."""
    target = safe_target(workspace, change["path"])
    if "content" in change:
        text = change["content"]
    elif target.is_file():
        text = edited(target.read_bytes().decode(), change)
    else:
        raise ChangeError(NO_FIT)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode(errors="replace"))
    except (FileExistsError, IsADirectoryError, NotADirectoryError):
        raise ChangeError(REFUSED) from None
    return target.relative_to(workspace).as_posix()


# --- The files of the test folder ---------------------------------------------


def read_manifest(folder):
    return read_jsonl(folder / MANIFEST, "manifest")


def answered(row):
    """True when the engine gave a full reply."""
    return row["status"] == 200 and bool(read_reply(row["reply"])[1])


def read_tries(path):
    """The rows of each call: {(request, seed): [first try, repeat]}."""
    tries = defaultdict(list)
    if path.exists():
        for row in read_jsonl(path, "replies"):
            tries[row["request"], row["seed"]].append(row)
    return tries


def is_closed(tries):
    """True when a call needs no more tries."""
    return len(tries) == TRIES or any(map(answered, tries))


def closed_replies(folder, manifest):
    """The tries of each call. Refuse to continue while a call is open."""
    tries = read_tries(folder / REPLIES)
    if not all(is_closed(tries[entry["request"], seed]) for entry in manifest for seed in SEEDS):
        raise InputError("not all replies are saved")
    return tries


def read_applied(folder, manifest):
    """The apply row of each candidate: {(entry, candidate): row}. Refuse to continue while one is missing."""
    path = folder / APPLIED
    rows = {(row["entry"], row["candidate"]): row for row in read_jsonl(path, "apply rows")} if path.exists() else {}
    if len(rows) != len(manifest) * len(CANDIDATES):
        raise InputError("not all candidates are applied")
    return rows


def read_choices(folder, manifest):
    """The choices of each manifest entry. Refuse to continue while one is missing."""
    path = folder / "choices.jsonl"
    rows = read_jsonl(path, "choices") if path.exists() else []
    if len(rows) != len(manifest):
        raise InputError("not all choices are saved")
    return rows


def copy_folder(folder, entry, candidate, state):
    """The saved work folder of one candidate in one state."""
    return folder / "copies" / f"{entry:03d}-{candidate}" / {AFTER_CHANGE: "change", AFTER_RUN: "run"}[state]


def read_runs(level1, new_tasks):
    """(kind, folder, run row) of each stored run. Refuse a file that is not the registered one."""
    for kind, folder in ((FIRST, level1), (NEW, new_tasks)):
        if hashlib.sha256((folder / "runs.jsonl").read_bytes()).hexdigest() != RUNS_SHA256[kind]:
            raise InputError(f"the runs of the {kind} are not the registered runs")
        for row in read_jsonl(folder / "runs.jsonl", "run rows"):
            yield kind, folder, row


def read_tasks(suite):
    if suite_digest(suite) != SUITE_SHA256:
        raise InputError("the suite is not the registered suite")
    return {task.id: task for task in load_suite(suite)}


# --- select -------------------------------------------------------------------


def first_change_call(records):
    """(position of the client request, engine call) of the first change of a run, or None.
    A title call has no tools and can come before the engine call that gives the change."""
    for position, record in enumerate(records):
        if record["kind"] == "work" and first_change(record.get("reply") or ""):
            return position, next(later for later in records[position:]
                                  if later["kind"] == "engine_call" and later["body"].get("tools"))
    return None


def messages_sent(messages, client_requests):
    """The number of the last message of the task that these client requests hold."""
    texts = [result_text(row) for record in client_requests for row in record["body"]["messages"]
             if row["role"] == "user"]
    return max(number for number, message in enumerate(messages, 1)
               if any(message.strip() in text for text in texts))


def select(folder, suite, level1, new_tasks):
    """Write the request of each first change, with the stored reply as candidate 0."""
    tasks = read_tasks(suite)
    entries, runs = [], Counter()
    for kind, records_folder, run in read_runs(level1, new_tasks):
        runs[kind] += 1
        records = read_jsonl(records_folder / run["requests_file"], REQUEST_RECORDS)
        found = first_change_call(records)
        if found is None:
            continue
        position, call = found
        client_requests = [record for record in records[:position + 1] if record["kind"] == "work"]
        entries.append({
            "request": request_hash(call["body"]), "kind": kind, "task": run["task"],
            "requests_file": run["requests_file"], "position": position,
            "message": messages_sent(tasks[run["task"]].messages, client_requests),
            "body": call["body"], "reply": call["reply"]})
    entries.sort(key=lambda entry: (entry["request"], entry["requests_file"]))
    folder.mkdir(mode=0o700, exist_ok=True)
    manifest = folder / MANIFEST
    with manifest.open("x", encoding="utf-8") as out:  # A manifest is never replaced.
        for entry in entries:
            out.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print("| Tasks | Runs | Requests | Different requests | Tasks with a request |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for kind in (FIRST, NEW):
        chosen = [entry for entry in entries if entry["kind"] == kind]
        print(f"| {kind} | {runs[kind]} | {len(chosen)} | {len({entry['request'] for entry in chosen})}"
              f" | {len({entry['task'] for entry in chosen})} |")
    print(f"requests after message 1 only: {sum(entry['message'] == 1 for entry in entries)}")
    print(f"manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}")


# --- run ----------------------------------------------------------------------


def send(engine, body, seed):
    """One call. A connection that breaks is an engine error too."""
    try:
        return replay(engine, json.dumps(body), seed)
    except (OSError, HTTPException):
        return {"status": 0, "reply": "", "elapsed_s": None}


def run(folder, engine, minutes, proof):
    """Send the open calls in the order of the request hash. Start no call after the given minutes."""
    bodies = {entry["request"]: entry["body"] for entry in read_manifest(folder)}  # an equal body is sent one time
    requests, seeds, rows = sorted(bodies), SEEDS, folder / REPLIES
    if proof:
        requests, seeds, rows = requests[:2], (PROOF_SEED,), folder / "proof.jsonl"
    tries = read_tries(rows)
    stop = time.monotonic() + minutes * 60
    with rows.open("a", encoding="utf-8") as out:
        for request in requests:
            open_seeds = [seed for seed in seeds if not is_closed(tries[request, seed])]
            if open_seeds and time.monotonic() < stop:
                clear_engine(engine, "")
            for seed in open_seeds:
                while not is_closed(tries[request, seed]) and time.monotonic() < stop:
                    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    row = {"request": request, "seed": seed, "started_utc": started, **send(engine, bodies[request], seed)}
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    out.flush()
                    tries[request, seed].append(row)
    closed = sum(is_closed(tries[request, seed]) for request in requests for seed in seeds)
    print(f"calls closed: {closed} of {len(requests) * len(seeds)}")


# --- apply --------------------------------------------------------------------


def run_in_container(workspace, command):
    """(exit code, seconds, output) of one command in the client image: no network, not root, a time limit.
    The program of the model sees only this copy of the work folder. Exit code 124 or 137: the limit stopped it."""
    name = f"first-change-{os.getpid()}-{time.monotonic_ns()}"
    argv = ["docker", "run", "--rm", "--network", "none", "--name", name, "--user", f"{os.getuid()}:{os.getgid()}",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--memory", "2g", "--pids-limit", "256",
            "-v", f"{workspace.resolve()}:/workspace", "-w", "/workspace", "-e", "HOME=/tmp", "--entrypoint", "timeout",
            CLIENT_IMAGE, "-k", str(KILL_AFTER_S), str(RUN_LIMIT_S), *command]
    started = time.monotonic()
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, errors="replace", timeout=RUN_LIMIT_S + KILL_AFTER_S + START_AND_REMOVAL_S)
    except subprocess.TimeoutExpired:
        raise InputError(f"a container did not stop{remove_container(name, subprocess.run)}") from None
    if done.returncode == 125:  # the exit code of docker itself
        raise InputError("docker could not start a container")
    return done.returncode, round(time.monotonic() - started, 3), done.stdout


def start_tests(seed):
    """The test files of a start folder."""
    return sorted(path.relative_to(seed) for pattern in ("test_*.py", "*_test.py") for path in seed.rglob(pattern))


def failed_count(code, output):
    """Failed tests from the exit code and output of pytest -q. None: the tests did not all run."""
    if code == 0:
        return 0
    last_line = (output.strip().splitlines() or [""])[-1]
    words = last_line.replace(",", " ").split()  # for example "== 2 failed, 1 error, 3 passed in 0.5s =="
    failed = sum(int(number) for number, word in zip(words, words[1:])
                 if number.isdecimal() and word in ("failed", "error", "errors"))
    if code == 1 and failed:  # pytest: the tests ran and some failed
        return failed
    return None  # code 1 with no count: pytest stopped early, or a line came after the summary


def failed_tests(task, changed):
    """The number of failed tests of the start folder, or None when the tests could not all run."""
    tests = start_tests(task.seed)
    if not tests:
        return 0
    with tempfile.TemporaryDirectory(prefix="first-change-") as tmp:
        copy = Path(tmp) / "w"
        shutil.copytree(changed, copy)
        for test in tests:  # A candidate that changes a test does not change the tests of the start folder.
            shutil.copy2(task.seed / test, copy / test)
        code, _, output = run_in_container(copy, ["python3", "-m", "pytest", "-q", *map(str, tests)])
    return failed_count(code, output)


def class_of_reply(reply):
    """(class, change) of a raw reply before its change is made."""
    finish = read_reply(reply)[1]
    if finish == "length":
        return OUTPUT_LIMIT, None
    change = first_change(reply)
    return (CHANGE, change) if change else (NO_CHANGE, None)


def apply_candidate(task, reply, change_copy, run_copy):
    """Make the change in a copy of the start folder, run the changed file in a second copy, and give the facts."""
    name, change = class_of_reply(reply)
    if change is None:
        return {"class": name}
    build_workspace(task, change_copy)
    try:
        path = make_change(change_copy, change)
    except ChangeError as error:
        return {"class": str(error)}
    shutil.copytree(change_copy, run_copy)
    code, seconds = None, None
    if path.endswith(".py"):
        code, seconds, _ = run_in_container(run_copy, ["python3", path])
    return {"class": CHANGE, "path": path, "exit_code": code, "run_s": seconds,
            "failed_tests": failed_tests(task, change_copy)}


def apply(folder, suite):
    """Apply each candidate. A stopped command starts again after its copies and its rows are removed by hand."""
    manifest, tasks = read_manifest(folder), read_tasks(suite)
    tries = closed_replies(folder, manifest)
    classes = Counter()
    with (folder / APPLIED).open("x", encoding="utf-8") as out:
        for number, entry in enumerate(manifest):
            replies = [entry["reply"]]
            for seed in SEEDS:
                last = tries[entry["request"], seed][-1]
                replies.append(last["reply"] if answered(last) else None)
            for candidate, reply in enumerate(replies):
                facts = {"class": ENGINE_ERROR}
                if reply is not None:
                    facts = apply_candidate(tasks[entry["task"]], reply,
                                            copy_folder(folder, number, candidate, AFTER_CHANGE),
                                            copy_folder(folder, number, candidate, AFTER_RUN))
                out.write(json.dumps({"entry": number, "candidate": candidate, **facts}) + "\n")
                out.flush()
                classes[facts["class"]] += 1
    print(", ".join(f"{name}: {classes[name]}" for name in CLASSES))


# --- choose -------------------------------------------------------------------
# Each selector gets the candidates with a change: {"index", "path", "code", "exit_code", "failed_tests"}.
# It gives the index of one candidate, and candidate 0 when it has none.


def answer_key(candidate):
    """Two answers are equal when they have the same path and the same syntax tree."""
    try:
        form = ast.dump(ast.parse(candidate["code"]))
    except (SyntaxError, ValueError):  # ValueError: the text has a null character
        form = "".join(candidate["code"].split())
    return candidate["path"], form


def largest_group(candidates):
    """The earliest candidate of the largest group of equal answers. A tie goes to the earliest group."""
    groups = defaultdict(list)
    for candidate in candidates:
        groups[answer_key(candidate)].append(candidate["index"])
    return min(groups.values(), key=lambda group: (-len(group), group[0]), default=[0])[0]


def v3_choice(candidates, start_files):
    """The earliest candidate that stays after the parse, structural and call-graph checks of V3, in this order."""
    from parse_check import FAILED, parse_check
    from vetoes import _call_graph_veto, _structural_veto

    def no_event(*_args, **_kwargs):
        """The checks report their events to the V3 service. This test needs only the candidates that stay."""

    kept = []
    with contextlib.redirect_stdout(None):  # The checks print private text.
        for path in {candidate["path"] for candidate in candidates}:
            language = "python" if path.endswith(".py") else "other"
            others = {name: text for name, text in start_files.items() if name != path}
            same_path = [{"index": candidate["index"], "code": candidate["code"], "passed": True}
                         for candidate in candidates
                         if candidate["path"] == path and parse_check(path, candidate["code"])[0] != FAILED]
            same_path = _structural_veto(same_path, others, language, no_event)
            kept += _call_graph_veto(same_path, others, path, language, no_event)
    return min((candidate["index"] for candidate in kept), default=0)


def client_trial(candidates):
    """The candidate with the fewest failed tests, then exit code 0, then the earliest."""
    def rank(candidate):
        failed = candidate["failed_tests"]
        return float("inf") if failed is None else failed, candidate["exit_code"] != 0, candidate["index"]

    return min(candidates, key=rank)["index"] if candidates else 0


def early_rule_fires(stored, start_files):
    """True when the early rule of V3 asks for more candidates after the stored reply."""
    from early_rule_count import FIRES, early_rule
    others = {name: text for name, text in start_files.items() if name != stored["path"]}
    request = {"file_path": stored["path"], "baseline_code": start_files.get(stored["path"], ""),
               "project_context": others, "first_reply": {"code": stored["code"], "gates_passed": True}}
    return early_rule(request)[0] == FIRES


def choose(folder, suite):
    """Save the choice of each selector for each request. This command reads no grade."""
    from early_rule_count import require_name_checks
    require_name_checks()  # Without their parser the checks of V3 remove nothing and give no error.
    manifest, tasks = read_manifest(folder), read_tasks(suite)
    applied = read_applied(folder, manifest)
    choices = folder / "choices.jsonl"
    with choices.open("x", encoding="utf-8") as out:
        for number, entry in enumerate(manifest):
            candidates = []
            for index in CANDIDATES:
                row = applied[number, index]
                if row["class"] == CHANGE:
                    file = copy_folder(folder, number, index, AFTER_CHANGE) / row["path"]
                    candidates.append({**row, "index": index, "code": file.read_bytes().decode()})
            seed = tasks[entry["task"]].seed
            start_files = {file.relative_to(seed).as_posix(): file.read_bytes().decode()
                           for file in sorted(seed.rglob("*.py"))}
            stored = [candidate for candidate in candidates if candidate["index"] == 0]
            choice = {"entry": number, "first": 0, LARGEST_GROUP: largest_group(candidates),
                      "V3 as it is": v3_choice(candidates, start_files), "simulated client trial": client_trial(candidates),
                      EARLY_RULE: bool(stored) and early_rule_fires(stored[0], start_files)}
            out.write(json.dumps(choice) + "\n")
    print(f"choices saved: {len(manifest)}")
    print(f"early rule fires: {sum(row['early rule fires'] for row in read_jsonl(choices, 'choices'))}")
    print(f"choices SHA-256: {hashlib.sha256(choices.read_bytes()).hexdigest()}")


# --- grade --------------------------------------------------------------------


def demands(task, message, check, output):
    """Good: the state meets each demand of the messages sent so far. Met: the number of these demands that it meets.
    Good has the rule of Relay.label in scripts/eval/phase0_relay.py, which gave the stored states."""
    met = obligations_met(task, output, message)
    sent = sum(demand["message"] <= message for demand in task.obligations)
    later = len(task.obligations) > sent
    return {"check": check, "good": check == PASS or (check == FAIL and later and met == sent), "met": met}


def stored_state(task, entry, folders):
    """The stored state directly after the first change of the run. None: the run has no such state."""
    records = read_jsonl(folders[entry["kind"]] / entry["requests_file"], REQUEST_RECORDS)
    stored = records[entry["position"]].get("grade")
    return demands(task, entry["message"], stored["check"], stored["output"]) if stored else None


def grade_all(folder, suite, level1, new_tasks):
    """Grade each saved copy. Start only when all replies and all choices are saved. A stopped command continues."""
    manifest = read_manifest(folder)
    closed_replies(folder, manifest)
    applied = read_applied(folder, manifest)
    read_choices(folder, manifest)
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
                if candidate == 0 and state == AFTER_CHANGE:
                    row["stored"] = stored_state(task, entry, {FIRST: level1, NEW: new_tasks})
                out.write(json.dumps(row) + "\n")
                out.flush()
    print(f"saved states graded: {len(read_jsonl(path, 'grades'))}")


# --- score --------------------------------------------------------------------

SELECTORS = ("first", "random", LARGEST_GROUP, "V3 as it is", "simulated client trial")
NOT_GRADED = {"check": FAIL, "good": False, "met": 0}  # a candidate with no change


def engine_times(reply):
    """The times of the engine in one raw reply, or None when the engine gave none."""
    lines = [line[5:] for line in reply.splitlines() if line.startswith("data:") and '"timings"' in line]
    return json.loads(lines[-1])["timings"] if lines else None


def engine_cost(reply):
    """(generated tokens, GPU seconds) of one model call, as scripts/eval/README.md defines them."""
    times = engine_times(reply)
    return (times["predicted_n"], (times["prompt_ms"] + times["predicted_ms"]) / 1000) if times else (0, 0)


def total_cost(replies):
    """(generated tokens, GPU seconds) of these model calls."""
    costs = [engine_cost(reply) for reply in replies]
    return sum(tokens for tokens, _ in costs), sum(seconds for _, seconds in costs)


def is_decided(states):
    """Candidate 0 must give the stored state again, and no grader can fail."""
    again = states[0, AFTER_CHANGE]
    return (again.get("stored") == {name: again[name] for name in NOT_GRADED}
            and all(state["check"] != GRADER_ERROR for state in states.values()))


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
    return {"kind": entry["kind"], "task": entry["task"], "values": values, "good": good, "picks": picks,
            "cost": total_cost(replies), EARLY_RULE: choices[EARLY_RULE]}


def mean(numbers):
    numbers = list(numbers)
    return sum(numbers) / len(numbers)


def bounds(cases, gained, lost):
    """The 95 % interval of the share gained minus the share lost, from 10,000 draws of whole tasks."""
    of_gained, of_lost = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for case, gain, loss in zip(cases, gained, lost):
        for tally, value in ((of_gained, gain), (of_lost, loss)):
            tally[case["task"]][0] += value
            tally[case["task"]][1] += 1
    return bootstrap_bounds(of_gained, of_lost)


def headroom(cases, state, new_candidates):
    """1 for each request where one of the first new candidates is better than candidate 0, else 0."""
    return [int(max(case["values"][state][1:new_candidates + 1]) > case["values"][state][0]) for case in cases]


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


def selector_works(result, gap):
    return gap >= USEFUL and result["closed"] >= 0.5 and result["bounds"][0] > 0


def print_state(cases, state):
    print(f"\nGrade {state}\n")
    print("| New candidates | One or more good candidates | Headroom | Lower bound | Upper bound |")
    print("| ---: | ---: | ---: | ---: | ---: |")
    for new_candidates in range(1, len(SEEDS) + 1):
        gains = headroom(cases, state, new_candidates)
        lower, upper = bounds(cases, gains, [0] * len(cases))
        good = mean(any(case["good"][state][:new_candidates + 1]) for case in cases)
        print(f"| {new_candidates} | {good:.1%} | {mean(gains):.1%} | {lower:.1%} | {upper:.1%} |")
    gap = mean(gains)
    print("\n| Selector | Correct | Recovered | Harmed | Difference | Lower bound | Upper bound | Closed gap | Works |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for name in SELECTORS:
        result = score_selector(cases, state, name)
        closed = "none" if result["closed"] is None else f"{result['closed']:.1%}"
        lower, upper = result["bounds"]
        print(f"| {name} | {result['correct']:.1%} | {result['recovered']:.1%} | {result['harmed']:.1%}"
              f" | {result['net']:+.1%} | {lower:+.1%} | {upper:+.1%} | {closed}"
              f" | {'yes' if selector_works(result, gap) else 'no'} |")


def second_try_gain(runs):
    """The share of runs that are lost while another stored run of the task delivers, as a mean over the other runs."""
    by_task = defaultdict(list)
    for one in runs:
        by_task[one["task"]].append(one["delivered"])
    return mean(0 if won else sum(results) / (len(results) - 1) for results in by_task.values() for won in results)


def print_compute(cases, runs):
    """The cost, the baseline with the same compute, and the estimate of the delivered tasks for each GPU hour."""
    tokens, seconds = (mean(case["cost"][part] for case in cases) for part in (0, 1))
    run_tokens, run_seconds = (mean(one["cost"][part] for one in runs) for part in (0, 1))
    fires = [case for case in cases if case[EARLY_RULE]]
    print("\n| Cost | Generated tokens | GPU seconds | GPU seconds for each 1,000 tokens |")
    print("| --- | ---: | ---: | ---: |")
    print(f"| Three new candidates, mean of a request | {tokens:.0f} | {seconds:.1f} | {seconds / tokens * 1000:.2f} |")
    print(f"| The same, only when the early rule fires ({len(fires)} of {len(cases)} requests)"
          f" | {sum(case['cost'][0] for case in fires) / len(cases):.0f}"
          f" | {sum(case['cost'][1] for case in fires) / len(cases):.1f} | |")
    print(f"| A full run, mean | {run_tokens:.0f} | {run_seconds:.1f} | {run_seconds / run_tokens * 1000:.2f} |")

    after_good = [case["delivered"] for case in cases if case["good"][AFTER_RUN][0]]
    after_other = [case["delivered"] for case in cases if not case["good"][AFTER_RUN][0]]
    # What one more good first change is worth, in delivered tasks. No estimate when one group is empty.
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


def stored_run(kind, folder, row):
    """The result and the cost of one stored run. Each model call has a call number, also a title call."""
    records = read_jsonl(folder / row["requests_file"], REQUEST_RECORDS)
    return {"kind": kind, "task": row["task"], "requests_file": row["requests_file"], "delivered": delivered(row),
            "cost": total_cost(record.get("reply") or "" for record in records if "call" in record)}


def print_calls(rows):
    """The totals of the model calls that were sent."""
    times = [engine_times(row["reply"]) for row in rows]
    known = [one for one in times if one]
    prompt_tokens = sum(one["prompt_n"] + one["cache_n"] for one in known)
    print(f"model calls: {len(rows)}, with no engine times: {len(rows) - len(known)}, prompt tokens: {prompt_tokens},"
          f" wall-clock seconds: {sum(row['elapsed_s'] or 0 for row in rows):.0f}")


def score(folder, level1, new_tasks):
    """Print the totals. The registration permits one run of this command."""
    manifest = read_manifest(folder)
    tries, applied = closed_replies(folder, manifest), read_applied(folder, manifest)
    choices = read_choices(folder, manifest)
    states = defaultdict(dict)
    for row in read_jsonl(folder / GRADES, "grades"):
        states[row["entry"]][row["candidate"], row["state"]] = row
    if sum(map(len, states.values())) != 2 * sum(row["class"] == CHANGE for row in applied.values()):
        raise InputError("not all saved copies have a grade")
    runs = [stored_run(*one) for one in read_runs(level1, new_tasks)]
    results = {(one["kind"], one["requests_file"]): one["delivered"] for one in runs}

    for kind in (FIRST, NEW):
        entries = [(number, entry) for number, entry in enumerate(manifest) if entry["kind"] == kind]
        cases = [{**make_case(entry, states[number], choices[number], tries),
                  "delivered": results[kind, entry["requests_file"]]}
                 for number, entry in entries if (0, AFTER_CHANGE) in states[number] and is_decided(states[number])]
        classes = Counter(applied[number, candidate]["class"] for number, _ in entries for candidate in CANDIDATES[1:])
        requests = {entry["request"] for _, entry in entries}
        print(f"\n## {kind}\n")
        print(f"requests: {len(entries)}, not decided: {len(entries) - len(cases)}")
        print("new candidates: " + ", ".join(f"{name} {classes[name]}" for name in CLASSES))
        print_calls([row for request in requests for seed in SEEDS for row in tries[request, seed]])
        if len(entries) - len(cases) > USEFUL * len(entries):
            print("no result: more than 1 in 10 requests are not decided")
            continue
        for state in (AFTER_RUN, AFTER_CHANGE):
            print_state(cases, state)
        print_compute(cases, [one for one in runs if one["kind"] == kind])


# --- The self-check, with invented data ---------------------------------------


def invented_reply(name, values):
    """A raw reply with one tool call. The values are the arguments, or a text that does not parse."""
    text = values if isinstance(values, str) else json.dumps(values)
    message = {"tool_calls": [{"function": {"name": name, "arguments": text}}]}
    return json.dumps({"choices": [{"message": message, "finish_reason": "tool_calls"}]})


def check_title_call():
    """The title call comes before the first engine call with tools."""
    records = [
        {"kind": "work", "body": {}, "reply": invented_reply("write", {"path": "a.py", "content": SMALL_CODE})},
        {"kind": "engine_call", "body": {"messages": ["title"]}},
        {"kind": "engine_call", "body": {"messages": ["work"], "tools": ["write"]}},
    ]
    assert first_change_call(records) == (0, records[2])


def check_arguments_do_not_parse():
    """The first call has arguments that do not parse, so the second request has the first change."""
    records = [
        {"kind": "work", "body": {}, "reply": invented_reply("write", '{"path": "a.py", "content": "x')},
        {"kind": "engine_call", "body": {"tools": ["write"], "number": 1}},
        {"kind": "work", "body": {}, "reply": invented_reply("write", {"path": "a.py", "content": SMALL_CODE})},
        {"kind": "engine_call", "body": {"tools": ["write"], "number": 2}},
    ]
    assert first_change_call(records) == (2, records[3])


def check_edit():
    """An edit fits also when only the white space at the end of a line is different. Two places need replaceAll."""
    text = "a = 1  \nb = 2\nb = 2\n"
    assert edited(text, {"oldString": "a = 1\nb = 2", "newString": "c = 3"}) == "c = 3\nb = 2\n"
    assert edited(text, {"oldString": "b = 2", "newString": "d", "replaceAll": True}) == "a = 1  \nd\nd\n"
    for old in ("b = 2", "z = 9"):
        try:
            edited(text, {"oldString": old, "newString": "d"})
        except ChangeError as error:
            assert str(error) == NO_FIT
        else:
            raise AssertionError("an edit with no single place was made")


def check_paths():
    """A path inside the work folder is written. A path that can leave it is refused."""
    with tempfile.TemporaryDirectory() as tmp:
        workspace, outside = Path(tmp) / "w", Path(tmp) / "outside"
        workspace.mkdir()
        outside.mkdir()
        (workspace / "link").symlink_to(outside)
        assert make_change(workspace, {"path": "/workspace/new/a.py", "content": SMALL_CODE}) == "new/a.py"
        assert (workspace / "new" / "a.py").read_text() == SMALL_CODE
        for path in (f"{outside}/a.py", "../outside/a.py", "link/a.py"):
            try:
                make_change(workspace, {"path": path, "content": SMALL_CODE})
            except ChangeError as error:
                assert str(error) == REFUSED
            else:
                raise AssertionError("a path outside the work folder was accepted")
        assert list(outside.iterdir()) == []


def check_group_tie():
    """Two groups of two equal answers: the group with the earliest candidate wins."""
    candidates = [{"index": 0, "path": "a.py", "code": SMALL_CODE}, {"index": 1, "path": "a.py", "code": "x = 2\n"},
                  {"index": 2, "path": "a.py", "code": "x = 2  # the same tree\n"},
                  {"index": 3, "path": "a.py", "code": "x  =  1\n"}]
    assert largest_group(candidates) == 0
    assert largest_group(candidates[:3]) == 1


def check_v3_removes_undefined_name():
    """V3 must remove a call of a name that is not defined. Without the package tree_sitter it keeps the candidate."""
    candidates = [{"index": 0, "path": "a.py", "code": "print(total_of([1, 2]))\n"},
                  {"index": 1, "path": "a.py", "code": "print(sum([1, 2]))\n"}]
    assert v3_choice(candidates, {}) == 1, "the name checks of V3 do not run: install the packages of services/v3-service"
    assert v3_choice(candidates[:1], {}) == 0  # none stays


def check_client_trial():
    """Fewer failed tests come before the exit code. Tests that could not run are the worst result."""
    candidates = [{"index": 0, "failed_tests": None, "exit_code": 0}, {"index": 1, "failed_tests": 1, "exit_code": 1},
                  {"index": 2, "failed_tests": 1, "exit_code": 0}, {"index": 3, "failed_tests": 2, "exit_code": 0}]
    assert client_trial(candidates) == 2


def check_failed_count():
    """Exit code 1 with no failure count in the last line: the tests did not all run."""
    assert failed_count(1, "F.\n1 failed, 1 passed in 0.02s\n") == 1
    assert failed_count(1, "F.\n1 failed, 1 passed in 0.02s\na line printed at exit\n") is None
    assert failed_count(1, ".\n") is None  # a test called os._exit(1)
    assert failed_count(1, "F.\n\u00b2 failed\n") is None  # superscript two: isdigit() is true, int() raises ValueError


def check_harmed():
    """The selector takes a candidate that is worse than candidate 0 in one of two requests."""
    cases = [{"kind": FIRST, "task": "one", "values": {AFTER_RUN: [1, 0, 1, 1]}, "picks": {LARGEST_GROUP: [1]}},
             {"kind": FIRST, "task": "two", "values": {AFTER_RUN: [0, 0, 0, 1]}, "picks": {LARGEST_GROUP: [0]}}]
    result = score_selector(cases, AFTER_RUN, LARGEST_GROUP)
    assert (result["recovered"], result["harmed"], result["net"]) == (0, 0.5, -0.5)
    assert result["closed"] == -1
    assert headroom(cases, AFTER_RUN, 2) == [0, 0]
    assert headroom(cases, AFTER_RUN, 3) == [0, 1]


def check_grade_needs_choices():
    """All replies and all candidates are saved, but no choice is saved."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        reply = invented_reply("write", {"path": "a.py", "content": SMALL_CODE})
        rows = {MANIFEST: [{"request": "r"}],
                REPLIES: [{"request": "r", "seed": seed, "status": 200, "reply": reply} for seed in SEEDS],
                APPLIED: [{"entry": 0, "candidate": candidate, "class": CHANGE} for candidate in CANDIDATES]}
        for name, values in rows.items():
            (folder / name).write_text("".join(json.dumps(value) + "\n" for value in values))
        try:
            grade_all(folder, folder, folder, folder)
        except InputError as error:
            assert str(error) == "not all choices are saved"
        else:
            raise AssertionError("grade started without saved choices")
        assert not (folder / GRADES).exists()


def check_repeat():
    """One engine error leaves the call open. A second one closes it."""
    error = {"status": 500, "reply": ""}
    assert not is_closed([error])
    assert is_closed([error, error])
    assert is_closed([{"status": 200, "reply": invented_reply("read", {"path": "a.py"})}])


def self_check():
    check_title_call()
    check_arguments_do_not_parse()
    check_edit()
    check_paths()
    check_group_tie()
    check_client_trial()
    check_failed_count()
    check_harmed()
    check_grade_needs_choices()
    check_repeat()
    check_v3_removes_undefined_name()
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name, needs_suite, needs_runs, purpose in (
            ("select", True, True, "write the requests of the first changes"),
            ("run", False, False, "send the open calls to the engine"),
            ("apply", True, False, "make each change in a copy of the start folder and run the changed file"),
            ("choose", True, False, "save the choice of each selector"),
            ("grade", True, True, "grade the saved copies"),
            ("score", False, True, "print the result tables")):
        command = commands.add_parser(name, help=purpose)
        command.add_argument("--folder", type=Path, required=True, help="the private folder of this test")
        if needs_suite:
            command.add_argument("--suite", type=Path, required=True)
        if needs_runs:
            command.add_argument("level1", type=Path)
            command.add_argument("new_tasks", type=Path)
        if name == "run":
            command.add_argument("--engine", required=True)
            command.add_argument("--minutes", type=float, required=True, help="start no call after this time")
            command.add_argument("--proof", action="store_true", help="two calls with seed 1 that are not scored")
    args = parser.parse_args()
    warnings.simplefilter("ignore")  # A warning of the Python parser can print a private line.
    if args.self_check:
        self_check()
    elif args.command == "select":
        select(args.folder, args.suite, args.level1, args.new_tasks)
    elif args.command == "run":
        run(args.folder, args.engine.rstrip("/"), args.minutes, args.proof)
    elif args.command == "apply":
        apply(args.folder, args.suite)
    elif args.command == "choose":
        choose(args.folder, args.suite)
    elif args.command == "grade":
        grade_all(args.folder, args.suite, args.level1, args.new_tasks)
    elif args.command == "score":
        score(args.folder, args.level1, args.new_tasks)
    else:
        parser.error("give a command or --self-check")


if __name__ == "__main__":
    main()
