"""Count the recorded Python writes that Python cannot parse, and replay the requests before them in three arms.

  python_write_replay.py count FOLDER [FOLDER ...]
  python_write_replay.py select --manifest FILE FOLDER [FOLDER ...]
  python_write_replay.py run --arm ARM --manifest FILE --engine URL --rows FILE --minutes N [--seed N] [--proof]
  python_write_replay.py score --manifest FILE --rows FILE [--seeds N [N ...]]
  python_write_replay.py forms --manifest FILE --rows FILE [--seeds N [N ...]]
  python_write_replay.py --self-check

docs/reports/4.0/python-write-replay.md registers the rules, python-write-replay-repeat.md those of the
repeat with two seeds, and form-errors-by-model-file.md those of the forms command. The manifest and the
rows hold private text, so the script prints only counts, hashes and the result tables.
"""
import argparse
import ast
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys
import time
import warnings

from client_results import arguments, record_files, reply_calls, reply_messages, work_requests
from masking_replay import invalid_reply, replay, request_hash
from masking_screen import reply_counts

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from experiment_e1 import valid_call
from phase0 import clear_engine
from phase0_compare import InputError, read_jsonl, result_text
from phase0_relay import read_reply

SEED = 938           # the default seed of a scored call, and the seed of the bootstrap
PROOF_SEED = 1       # the seed of the two calls that prove the script
DRAWS = 10_000       # bootstrap resamples of the tasks
FEW = 70             # fewer replies with a Python write: INCONCLUSIVE
REPRODUCED = 0.30    # a lower share of the control: INCONCLUSIVE
FEW_INVALID = 20     # fewer replies with an invalid form in the two arms together: TOO FEW TO DECIDE
CONTROL = "control"
ENGINE_ERROR = "engine error"  # the names of three counts of the result table
OUTPUT_LIMIT = "output limit"
NO_WRITE = "no write"
EMPTY_REPLY = "empty reply"  # the four classes of an invalid form
CUT_CALL = "call at the output limit"
INVALID_CALL = "invalid call"
UNKNOWN_TOOL = "unknown tool"
INVALID_FORM = "invalid form"
REPLAY_ROWS = "replay rows"  # the name of the rows file in an error message
ARMS = {
    CONTROL: {},
    "replacement-file": {},
    "newest-file": {},
    "precision-file": {},
    "temperature-0": {"temperature": 0},
}  # fields added to the request


def python_writes(reply):
    """The content of each write call with a path that ends in .py."""
    contents = []
    for function in reply_calls(reply):
        values = arguments({"function": function})
        path, content = values.get("path"), values.get("content")
        if (function["name"] == "write" and isinstance(path, str) and path.strip().endswith(".py")
                and isinstance(content, str)):
            contents.append(content)
    return contents


def parse_error(text):
    """The message of the Python parser, or "" when the text parses."""
    try:
        ast.parse(text)
    except (SyntaxError, ValueError) as error:  # ValueError: the text has a null character
        return str(error)
    return ""


def is_unmatched(error):
    return error.startswith("unmatched ")  # "unmatched ')'": a closing bracket with no opening bracket


def count(folders):
    print("| Folder | Python writes | Do not parse | Unmatched closing bracket |")
    print("| --- | ---: | ---: | ---: |")
    total = [0, 0, 0]
    for folder in folders:
        errors = [parse_error(content) for path in record_files(folder) for row in work_requests(path)
                  for content in python_writes(row.get("reply") or "")]
        counts = [len(errors), sum(map(bool, errors)), sum(map(is_unmatched, errors))]
        total = [a + b for a, b in zip(total, counts)]
        print(f"| {folder.name} | {counts[0]} | {counts[1]} | {counts[2]} |")
    print(f"| total | {total[0]} | {total[1]} | {total[2]} |")


def select(folders, manifest):
    """Write each distinct request whose recorded reply has the first Python write of a run."""
    entries, runs = {}, 0
    for folder in folders:
        for row in read_jsonl(folder / "runs.jsonl", "run rows"):
            for record in work_requests(folder / row["requests_file"]):
                if python_writes(record.get("reply") or ""):
                    request = request_hash(record["body"])
                    entries.setdefault(request, {"request": request, "task": row["task"], "body": record["body"]})
                    runs += 1
                    break
    with manifest.open("x", encoding="utf-8") as out:  # A manifest is never replaced.
        for request in sorted(entries):
            out.write(json.dumps(entries[request], ensure_ascii=False) + "\n")
    tasks = {entry["task"] for entry in entries.values()}
    print(f"runs: {runs}\ndistinct requests: {len(entries)}\ntasks: {len(tasks)}")
    print(f"manifest SHA-256: {hashlib.sha256(manifest.read_bytes()).hexdigest()}")


def run(arm, manifest, engine, rows, minutes, proof, seed):
    """Replay the open requests of one arm in manifest order. Start no request after the given minutes."""
    entries = read_jsonl(manifest, "manifest")
    if proof:
        entries = entries[:2]
    if proof:
        seed = PROOF_SEED
    done = set()
    if rows.exists():
        done = {row["request"] for row in read_jsonl(rows, REPLAY_ROWS) if row["arm"] == arm and row["seed"] == seed}
    still_open = [entry for entry in entries if entry["request"] not in done]
    stop = time.monotonic() + minutes * 60
    replayed = 0
    with rows.open("a", encoding="utf-8") as out:
        for entry in still_open:
            if time.monotonic() >= stop:
                break
            clear_engine(engine, "")
            started = datetime.now(timezone.utc).isoformat(timespec="seconds")
            answer = replay(engine, json.dumps({**entry["body"], **ARMS[arm]}), seed)
            row = {"arm": arm, "request": entry["request"], "seed": seed, "started_utc": started, **answer}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            replayed += 1
    print(f"{arm}: {replayed} replayed now, {len(still_open) - replayed} still open")


def read_rows(rows, tasks, seeds):
    """The replies of each arm: {arm: {(request, seed): row}}. Refuse a row that the registration does not give."""
    replies = {arm: {} for arm in ARMS}
    for row in rows:
        if row["seed"] not in seeds or row["request"] not in tasks:
            raise InputError("a row with a seed or a request that is not registered")
        key = (row["request"], row["seed"])
        if key in replies[row["arm"]]:
            raise InputError("a second row for the same arm, request and seed")
        replies[row["arm"]][key] = row
    return replies


def count_arm(replies, tasks):
    """The table counts of one arm, and {task: [failed replies, replies with a Python write]}."""
    counts = dict.fromkeys(("replies", ENGINE_ERROR, OUTPUT_LIMIT, NO_WRITE, "write", "failed", "unmatched"), 0)
    by_task = defaultdict(lambda: [0, 0])
    for (request, _), row in replies.items():
        counts["replies"] += 1
        finish = read_reply(row["reply"])[1] if row["status"] == 200 else ""
        if not finish:
            counts[ENGINE_ERROR] += 1
            continue
        counts[OUTPUT_LIMIT] += finish == "length"
        errors = [parse_error(content) for content in python_writes(row["reply"])]
        if not errors:
            counts[NO_WRITE] += 1
            continue
        failed = any(errors)
        counts["write"] += 1
        counts["failed"] += failed
        counts["unmatched"] += any(map(is_unmatched, errors))
        by_task[tasks[request]][0] += failed
        by_task[tasks[request]][1] += 1
    return counts, by_task


def share(pairs):
    """Failed replies divided by counted replies: those with a Python write in score, all replies in forms."""
    return sum(failed for failed, _ in pairs) / sum(counted for _, counted in pairs)


def bootstrap_bounds(control, arm):
    """The 95 % interval of the share of the control minus the share of the arm, from draws of whole tasks."""
    tasks = sorted(control.keys() | arm.keys())
    pairs = [(control.get(task, [0, 0]), arm.get(task, [0, 0])) for task in tasks]
    draw = random.Random(SEED)
    differences = []
    for _ in range(DRAWS):
        of_control, of_arm = zip(*draw.choices(pairs, k=len(pairs)))
        differences.append(share(of_control) - share(of_arm))
    differences.sort()
    return differences[249], differences[9749]  # the 250th and the 9,750th of the 10,000


def compare(control, arm, complete):
    """(outcome, difference, lower bound, upper bound) of two {task: [failed, with a write]}. No bounds: None."""
    if not complete or min(sum(written for _, written in tally.values()) for tally in (control, arm)) < FEW:
        return "INCONCLUSIVE", None, None, None
    lower, upper = bootstrap_bounds(control, arm)
    control_share, arm_share = share(control.values()), share(arm.values())
    if control_share < REPRODUCED:
        outcome = "INCONCLUSIVE"
    elif lower <= 0:
        outcome = "NO EFFECT SHOWN"
    elif arm_share <= control_share / 2:
        outcome = "EXPLAINS MOST"
    else:
        outcome = "EXPLAINS PART"
    return outcome, control_share - arm_share, lower, upper


def score(manifest, rows, seeds):
    tasks = {entry["request"]: entry["task"] for entry in read_jsonl(manifest, "manifest")}
    replies = read_rows(read_jsonl(rows, REPLAY_ROWS), tasks, seeds)
    print(f"first scored call: {min(row['started_utc'] for arm in replies.values() for row in arm.values())}\n")
    print("| Arm | Replies | Engine error | Output limit | No Python write | Python write | Failed | Share failed"
          " | Unmatched closing bracket |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    tallies = {}
    for arm in ARMS:
        if not replies[arm]:
            continue
        counts, tallies[arm] = count_arm(replies[arm], tasks)
        failed_share = f"{share(tallies[arm].values()):.1%}" if counts["write"] else "none"
        print(f"| {arm} | {counts['replies']} | {counts[ENGINE_ERROR]} | {counts[OUTPUT_LIMIT]} | {counts[NO_WRITE]}"
              f" | {counts['write']} | {counts['failed']} | {failed_share} | {counts['unmatched']} |")
    print("\n| Comparison with the control | Difference | Lower bound | Upper bound | Outcome |")
    print("| --- | ---: | ---: | ---: | --- |")
    for arm in ARMS:
        if arm == CONTROL or not replies[arm]:
            continue
        complete = len(replies[CONTROL]) == len(replies[arm]) == len(tasks) * len(seeds)
        outcome, *numbers = compare(tallies[CONTROL], tallies[arm], complete)
        cells = " | ".join("none" if number is None else f"{number:+.4f}" for number in numbers)
        print(f"| {arm} | {cells} | {outcome} |")


def form_classes(raw, finish, tools):
    """The classes that make the form of a complete reply invalid. reply_counts gives only the one flag for them."""
    schemas = {tool["function"]["name"]: tool["function"]["parameters"] for tool in tools}
    calls = reply_calls(raw)
    text = "".join(result_text(message) for _, message in reply_messages(raw))
    classes = set()
    if not calls and not text.strip():
        classes.add(EMPTY_REPLY)
    if calls and finish == "length":
        classes.add(CUT_CALL)
    for function in calls:
        function["arguments"] = function["arguments"] or "{}"  # as in reply_counts
        if function["name"] not in schemas:
            classes.add(UNKNOWN_TOOL)
        elif not valid_call({"type": "function", "function": function}, schemas):
            classes.add(INVALID_CALL)
    if bool(classes) != reply_counts(raw, finish, tools)[0]:
        raise InputError("the form classes of a reply disagree with reply_counts")
    return classes


def count_forms(replies, tasks, tools):
    """The table counts of one arm, and {task: [replies with an invalid form, replies]}."""
    counts = dict.fromkeys(("replies", ENGINE_ERROR, OUTPUT_LIMIT, EMPTY_REPLY, CUT_CALL, INVALID_CALL, UNKNOWN_TOOL,
                            INVALID_FORM), 0)
    by_task = defaultdict(lambda: [0, 0])
    for (request, _), row in replies.items():
        counts["replies"] += 1
        finish = read_reply(row["reply"])[1] if row["status"] == 200 else ""
        if finish:
            counts[OUTPUT_LIMIT] += finish == "length"
            for name in form_classes(row["reply"], finish, tools[request]):
                counts[name] += 1
        else:
            counts[ENGINE_ERROR] += 1
        invalid = invalid_reply(row, tools[request])
        counts[INVALID_FORM] += invalid
        by_task[tasks[request]][0] += invalid
        by_task[tasks[request]][1] += 1
    return counts, by_task


def compare_forms(control, arm):
    """(outcome, difference, lower bound, upper bound) of two {task: [with an invalid form, replies]}."""
    lower, upper = bootstrap_bounds(control, arm)
    if sum(invalid for tally in (control, arm) for invalid, _ in tally.values()) < FEW_INVALID:
        outcome = "TOO FEW TO DECIDE"
    elif lower > 0:
        outcome = "LESS FORM ERROR WITH THE ARM"
    elif upper < 0:
        outcome = "MORE FORM ERROR WITH THE ARM"
    else:
        outcome = "NO DIFFERENCE SHOWN"
    return outcome, share(control.values()) - share(arm.values()), lower, upper


def forms(manifest, rows, seeds):
    entries = read_jsonl(manifest, "manifest")
    tasks = {entry["request"]: entry["task"] for entry in entries}
    tools = {entry["request"]: entry["body"]["tools"] for entry in entries}
    replies = read_rows(read_jsonl(rows, REPLAY_ROWS), tasks, seeds)
    print("| Arm | Replies | Engine error | Output limit | Empty reply | Call at the output limit | Invalid call"
          " | Unknown tool | Invalid form |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    tallies = {}
    for arm in ARMS:
        if replies[arm]:
            counts, tallies[arm] = count_forms(replies[arm], tasks, tools)
            print(f"| {arm} | {' | '.join(map(str, counts.values()))} |")
    print("\n| Comparison with the control | Difference | Lower bound | Upper bound | Outcome |")
    print("| --- | ---: | ---: | ---: | --- |")
    for arm in tallies:
        if arm != CONTROL:
            outcome, difference, lower, upper = compare_forms(tallies[CONTROL], tallies[arm])
            print(f"| {arm} | {difference:+.4f} | {lower:+.4f} | {upper:+.4f} | {outcome} |")


def self_check_forms():
    tools = [{"function": {"name": "read", "parameters": {
        "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]

    def row(finish, content="", name=None, arguments=""):
        calls = [{"function": {"name": name, "arguments": arguments}}] if name else []
        choice = {"message": {"content": content, "tool_calls": calls}, "finish_reason": finish}
        return {"status": 200, "reply": json.dumps({"choices": [choice]})}

    good = '{"path": "a"}'
    expected = {
        "valid call": (row("tool_calls", name="read", arguments=good), set()),
        "text only": (row("length", content="text"), set()),
        "blank text": (row("stop", content=" \n"), {EMPTY_REPLY}),
        "cut after the call": (row("length", name="read", arguments=good), {CUT_CALL}),
        "cut in the call": (row("length", name="read", arguments='{"pa'), {CUT_CALL, INVALID_CALL}),
        "no arguments": (row("tool_calls", name="read"), {INVALID_CALL}),
        "other tool": (row("tool_calls", name="other", arguments=good), {UNKNOWN_TOOL}),
    }
    for reply, classes in expected.values():
        finish = read_reply(reply["reply"])[1]
        assert form_classes(reply["reply"], finish, tools) == classes
        assert reply_counts(reply["reply"], finish, tools)[0] == bool(classes)
    rows = {(name, SEED): reply for name, (reply, _) in expected.items()}
    rows["refused", SEED] = {"status": 500, "reply": ""}
    counts, by_task = count_forms(rows, dict.fromkeys([*expected, "refused"], "task"),
                                  {name: tools for name in [*expected, "refused"]})
    assert counts == {"replies": 8, ENGINE_ERROR: 1, OUTPUT_LIMIT: 3, EMPTY_REPLY: 1, CUT_CALL: 2, INVALID_CALL: 2,
                      UNKNOWN_TOOL: 1, INVALID_FORM: 6}
    assert by_task == {"task": [6, 8]}

    def ten_tasks(invalid):
        return {task: [invalid, 10] for task in range(10)}

    assert compare_forms(ten_tasks(3), ten_tasks(1))[0] == "LESS FORM ERROR WITH THE ARM"
    assert compare_forms(ten_tasks(1), ten_tasks(3))[0] == "MORE FORM ERROR WITH THE ARM"
    assert compare_forms(ten_tasks(1), ten_tasks(1))[0] == "NO DIFFERENCE SHOWN"  # 20 invalid replies
    assert compare_forms(ten_tasks(1), ten_tasks(0))[0] == "TOO FEW TO DECIDE"    # 10 invalid replies


def self_check():
    def reply(path, content):
        call = {"function": {"name": "write", "arguments": json.dumps({"path": path, "content": content})}}
        return json.dumps({"choices": [{"message": {"tool_calls": [call]}, "finish_reason": "tool_calls"}]})

    good_text = "print(1)\n"
    good, bracket, no_write = reply("a.py ", good_text), reply("a.py", "print(1))\n"), reply("a.txt", "x)")
    assert python_writes(good) == [good_text]
    assert parse_error(good_text) == ""
    assert is_unmatched(parse_error(python_writes(bracket)[0]))
    assert python_writes(no_write) == []
    texts = {"good": good, "bracket": bracket, NO_WRITE: no_write, "no finish reason": "{}"}
    tasks = dict.fromkeys(texts, "task")
    rows = {(name, SEED): {"status": 200, "reply": text} for name, text in texts.items()}
    counts, by_task = count_arm(rows, tasks)
    assert counts == {"replies": 4, ENGINE_ERROR: 1, OUTPUT_LIMIT: 0, NO_WRITE: 1, "write": 2, "failed": 1,
                      "unmatched": 1}
    assert by_task == {"task": [1, 2]}
    two_seeds = [{"arm": CONTROL, "request": name, "seed": seed, **row}
                 for (name, _), row in rows.items() for seed in (1040, 1041)]
    assert count_arm(read_rows(two_seeds, tasks, (1040, 1041))[CONTROL], tasks)[1] == {"task": [2, 4]}

    def ten_tasks(failed, written=10):
        return {task: [failed, written] for task in range(10)}

    control = ten_tasks(6)
    assert compare(control, ten_tasks(3), True)[0] == "EXPLAINS MOST"
    assert compare(control, ten_tasks(4), True)[0] == "EXPLAINS PART"
    assert compare(control, ten_tasks(6), True)[0] == "NO EFFECT SHOWN"
    assert compare(control, ten_tasks(3), False)[0] == "INCONCLUSIVE"              # the cap stopped an arm
    assert compare(control, ten_tasks(3, written=6), True)[0] == "INCONCLUSIVE"    # 60 replies with a write
    assert compare(ten_tasks(2), ten_tasks(0), True)[0] == "INCONCLUSIVE"          # the fault did not occur again
    self_check_forms()
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    counting = commands.add_parser("count", help="count the recorded Python writes that do not parse")
    counting.add_argument("folders", type=Path, nargs="+")
    selecting = commands.add_parser("select", help="write the manifest of the sample")
    selecting.add_argument("--manifest", type=Path, required=True, help="new file")
    selecting.add_argument("folders", type=Path, nargs="+")
    running = commands.add_parser("run", help="replay the open requests of one arm")
    running.add_argument("--arm", choices=ARMS, required=True)
    running.add_argument("--manifest", type=Path, required=True)
    running.add_argument("--engine", required=True)
    running.add_argument("--rows", type=Path, required=True)
    running.add_argument("--minutes", type=float, required=True, help="start no request after this time")
    running.add_argument("--seed", type=int, default=SEED, help="the seed of each call")
    running.add_argument("--proof", action="store_true", help="two requests with seed 1, for a separate rows file")
    scoring = commands.add_parser("score", help="print the result tables")
    scoring.add_argument("--manifest", type=Path, required=True)
    scoring.add_argument("--rows", type=Path, required=True)
    scoring.add_argument("--seeds", type=int, nargs="+", default=[SEED], help="the registered seeds of the calls")
    forming = commands.add_parser("forms", help="print the replies with an invalid tool-call form")
    forming.add_argument("--manifest", type=Path, required=True)
    forming.add_argument("--rows", type=Path, required=True)
    forming.add_argument("--seeds", type=int, nargs="+", default=[SEED], help="the registered seeds of the calls")
    args = parser.parse_args()
    warnings.simplefilter("ignore")  # A warning of the Python parser can print a private line.
    if args.self_check:
        self_check()
    elif args.command == "count":
        count(args.folders)
    elif args.command == "select":
        select(args.folders, args.manifest)
    elif args.command == "run":
        run(args.arm, args.manifest, args.engine.rstrip("/"), args.rows, args.minutes, args.proof, args.seed)
    elif args.command == "score":
        score(args.manifest, args.rows, args.seeds)
    elif args.command == "forms":
        forms(args.manifest, args.rows, args.seeds)
    else:
        parser.error("give a command or --self-check")


if __name__ == "__main__":
    main()
