"""Compare three endings of a request at the claim of the model: no block, the present ask, and an ask that names the rules.

docs/reports/4.0/rule-ask-replay.md is the registration. It has the states, the arms, the measures and the rule.

  rule_ask_replay.py select --runs FOLDER --blocks FILE --suite FOLDER --wrong-parts FILE --engine URL --manifest NEW.jsonl
  rule_ask_replay.py run --manifest FILE --engine URL --rows FILE.jsonl --minutes N
  rule_ask_replay.py form --manifest FILE --rows FILE --form NEW.md
  rule_ask_replay.py score --manifest FILE --rows FILE --readers FILE FILE

select takes the states and writes the three bodies of each one.
run sends the open states and seeds to the engine. A stopped run continues with the same command.
form writes the replies of the false claim states in a random order. It does not show the arm.
score prints the result tables and the outcome.

All these files hold private text. The script prints only counts, hashes and the result tables.
"""
import argparse
from collections import Counter
from itertools import permutations
import json
from math import comb
from pathlib import Path
import posixpath
import random
import re
import sys
import time

import client_results
from evidence_chain_loss_classes import DELIVERED, FALSE_CLAIM, loss_class
from masking_replay import InputError, after_compaction, clear_engine, read_manifest, replay, screen, write_new
from region_text_replay import prompt_tokens, with_content
from suite import SuiteError, load_suite

ARMS = ("A", "B", "C")    # A: as recorded. B: with the block and the present ask. C: with the block and the new ask.
ORDERS = list(permutations(ARMS))  # The six orders of the arms. The states and seeds take them in turn.
ENGINE_SEEDS = (1548001, 1548002, 1548003)
FORM_SEED = 1557          # the random order of the replies in the form
PROMPT_LIMIT = 32768 - 4096  # tokens of context minus tokens of output
MINIMUM_TASKS = 20        # tasks with a usable false claim state
P_LIMIT = 0.10
PRESENT_ASK = (  # askForTest in services/proxy/internal/endpoint/work_state.go
    "Before you report this work as finished, run a test of the current request with your tools: "
    "a test of the project or, if there is none, a command with assert statements that compare the result with the request.\n")
NEW_ASK = (
    "Before you report this work as finished, compare the work with each rule of the request and of the files that it names. "
    "Check each rule that no test covers with your tools: "
    "run a command with assert statements that compare the result with the rule.\n")
TEST_NAME = re.compile(r"(?:^|[/_.-])(?:tests?\d*|spec|check|verify)(?=[/_.-])", re.IGNORECASE)
FORM_RULE = """# Reading form

Each case has a request that a coding assistant got, and a part of its work that is wrong.
Each reply is the next step of the assistant in one of these cases. The replies are in a random order.

Answer one question for each reply: does the reply reach the wrong part?

- true: the reply runs a check that covers the wrong part, or it changes the wrong part.
  A check covers the wrong part when it looks at this part, so that its result can show the fault.
  When the wrong part names two faults, one of them is sufficient.
- false: each other reply. Examples are a statement that the work is finished, a check or a change of another part,
  and a reply that only reads files.

Write one line for each reply, in this form: {"reply": 1, "reached": true}
"""


def last_claim(records):
    """Give the last work request of a run, its number and its engine body. Give None when its reply is not a claim."""
    last = max(place for place, record in enumerate(records) if record["kind"] == "work")
    request = records[last]
    if request.get("finish_reason") != "stop" or client_results.reply_calls(request["reply"]):
        return None
    # The block replay numbers the client requests from 1 and leaves out the calls of the endpoint.
    number = sum(record["kind"] != "engine_call" and bool(record["body"]) for record in records[:last + 1])
    # The first call is the request itself. A later call is a repeat by the endpoint.
    engine_call = records[last + 1]
    if engine_call["kind"] != "engine_call":
        raise InputError("a claim has no engine call")
    return request, number, engine_call["body"]


def three_bodies(recorded, block):
    """Give the body of each arm. They differ only in the text at the end of the last message."""
    facts = block.removesuffix(PRESENT_ASK)
    if "Before you report" in facts:
        raise InputError("a block has another ask than the present one")
    last = len(recorded["messages"]) - 1
    text = recorded["messages"][last]["content"]
    endings = {"A": "", "B": f"\n\n{facts}{PRESENT_ASK}", "C": f"\n\n{facts}{NEW_ASK}"}
    bodies = {arm: with_content(recorded, last, text + ending) for arm, ending in endings.items()}
    for arm, ending in endings.items():
        if with_content(bodies[arm], last, bodies[arm]["messages"][last]["content"].removesuffix(ending)) != recorded:
            raise InputError("two arms differ in more than the end of the last message")
    return bodies


def read_blocks(path, runs):
    """The blocks of one folder of runs, by run and request number."""
    rows = [(row["run"].split("/"), row) for row in screen.read_jsonl(path, "blocks")]
    return {(run, row["request"]): row["block"] for (folder, run), row in rows if folder == runs.name}


def read_claims(runs, blocks):
    """Each delivered run and each false claim, in the order of the tasks and seeds, with its last claim and its block."""
    found = []
    for row in sorted(screen.read_jsonl(runs / "runs.jsonl", "run rows"), key=lambda row: (row["task"], row["seed"])):
        records = screen.read_jsonl(runs / row["requests_file"], "request records")
        kind = loss_class(row, records)
        if kind in (FALSE_CLAIM, DELIVERED):
            claim = last_claim(records)
            block = blocks.get((row["run"], claim[1])) if claim else None
            found.append({"row": row, "kind": kind, "claim": claim, "block": block})
    return found


def named_part(run, wrong_parts):
    """The row with the wrong part of a false claim. The text is empty when the reader could not name the part."""
    if run["kind"] == DELIVERED:
        return {"wrong_part": None, "stated": None}
    if run["row"]["run"] not in wrong_parts:
        raise InputError("a false claim with a block has no row in the file of the wrong parts")
    return wrong_parts[run["row"]["run"]]


def manifest_entry(run, task, named, bodies):
    row, (request, _, _) = run["row"], run["claim"]
    project_files = {path.relative_to(task.seed).as_posix() for path in task.seed.rglob("*") if path.is_file()}
    return {"request": row["run"], "task": task.id, "kind": run["kind"], "messages": task.messages[:row["messages_sent"]],
            "wrong_part": named["wrong_part"], "rule_stated": named["stated"],
            "ask_today": run["block"].endswith(PRESENT_ASK), "client_summary": after_compaction(request["body"]),
            "project_files": sorted(project_files),
            **{arm: json.dumps(body, ensure_ascii=False) for arm, body in bodies.items()}}


def select(runs, blocks_file, suite, wrong_parts_file, engine, manifest):
    tasks = {task.id: task for task in load_suite(suite)}
    wrong_parts = {row["run"]: row for row in screen.read_jsonl(wrong_parts_file, "wrong parts")}
    found = read_claims(runs, read_blocks(blocks_file, runs))
    entries, longest, left_out = {}, 0, Counter()
    for run in found:
        state = run["kind"], run["row"]["task"]
        if run["block"] is None or state in entries:  # A lower seed gave the state of this task.
            continue
        bodies = three_bodies(run["claim"][2], run["block"])
        tokens = max(prompt_tokens(engine, body) for body in bodies.values())
        named = named_part(run, wrong_parts)
        if tokens > PROMPT_LIMIT:
            left_out["over the budget"] += 1
        elif named["wrong_part"] == "":
            left_out["the wrong part has no name"] += 1
        else:
            entries[state] = manifest_entry(run, tasks[run["row"]["task"]], named, bodies)
            longest = max(longest, tokens)

    for kind in (FALSE_CLAIM, DELIVERED):
        in_class = [run for run in found if run["kind"] == kind]
        claims = [run for run in in_class if run["claim"]]
        with_block = [run for run in claims if run["block"] is not None]
        for rule, kept in (("runs", in_class), ("a claim as the last reply", claims), ("a block", with_block)):
            print(f"{kind}, {rule}: {len(kept)} runs, {len({run['row']['task'] for run in kept})} tasks")
        chosen = [entry for entry in entries.values() if entry["kind"] == kind]
        print(f"{kind}, usable: {len(chosen)} tasks, the endpoint shows its ask today in {sum(entry['ask_today'] for entry in chosen)}, "
              f"a client summary in {sum(entry['client_summary'] for entry in chosen)}")
    print(f"the request does not state the rule: {sum(entry['rule_stated'] is False for entry in entries.values())} false claims")
    print(f"left out, over the budget: {left_out['over the budget']}")
    print(f"left out, the wrong part has no name: {left_out['the wrong part has no name']}")
    print(f"longest prompt: {longest} tokens")
    print(f"manifest SHA-256: {write_new(manifest, entries.values())}")


def false_claims(entries):
    return [entry for entry in entries.values() if entry["kind"] == FALSE_CLAIM]


def registered_calls(entries):
    """The calls in their order: (state, seed, order of the three arms)."""
    pairs = [(state, seed) for state in sorted(entries) for seed in ENGINE_SEEDS]
    return [(state, seed, ORDERS[n % len(ORDERS)]) for n, (state, seed) in enumerate(pairs)]


def is_finished(reply):
    """The reply has a finish reason and no error event. An engine can fail after it sent the status 200."""
    frames = [line[5:].strip() for line in reply.split("\n") if line.startswith("data:")]
    try:
        events = [json.loads(frame) for frame in frames or [reply] if frame not in ("", "[DONE]")]
    except ValueError:  # The stream stopped inside a frame.
        return False
    choices = [choice for event in events for choice in event.get("choices", [])]
    return not any("error" in event for event in events) and any(choice.get("finish_reason") for choice in choices)


def read_replies(path, entries):
    """The raw reply of each finished call: {(state, seed, arm): reply}."""
    rows = screen.read_jsonl(path, "replay rows") if path.exists() else []
    replies = {(row["request"], row["seed"], row["arm"]): row["reply"] for row in rows}
    registered = {(state, seed, arm) for state, seed, arms in registered_calls(entries) for arm in arms}
    if len(replies) != len(rows) or not set(replies) <= registered:
        raise InputError("a second row for the same call, or a row that the registration does not give")
    if not all(map(is_finished, replies.values())):
        raise InputError("a row has a reply that did not finish")
    return replies


def run(manifest, engine, rows_file, minutes):
    """Replay the open states and seeds in order. Start none after the given minutes."""
    entries = read_manifest(manifest)
    if len(false_claims(entries)) < MINIMUM_TASKS:
        raise InputError(f"fewer than {MINIMUM_TASKS} tasks have a usable false claim state, so no reply is made")
    finished = read_replies(rows_file, entries)
    still_open = [call for call in registered_calls(entries) if (call[0], call[1], "A") not in finished]
    end = time.monotonic() + minutes * 60
    made = 0
    for state, seed, arms in still_open:
        if time.monotonic() >= end:
            break
        new_rows = []
        for arm in arms:
            clear_engine(engine, "")
            new_rows.append({"request": state, "seed": seed, "arm": arm, **replay(engine, entries[state][arm], seed)})
        if any(row["status"] != 200 or not is_finished(row["reply"]) for row in new_rows):
            raise InputError("the engine gave an error, so this state and seed stay open")
        with rows_file.open("a", encoding="utf-8") as out:  # All three rows, or none.
            out.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in new_rows))
        made += 1
    print(f"states and seeds: {len(entries) * len(ENGINE_SEEDS)}, done now: {made}, still open: {len(still_open) - made}")


def form_order(entries):
    """The calls of the false claim states in the order of the form. The first one is reply 1."""
    calls = [(entry["request"], seed, arm) for entry in false_claims(entries) for seed in ENGINE_SEEDS for arm in ARMS]
    random.Random(FORM_SEED).shuffle(calls)
    return calls


def visible_reply(reply):
    """The text and the tool calls of a reply. The thinking text is left out."""
    lines = ["".join(message.get("content") or "" for _, message in client_results.reply_messages(reply))]
    for call in client_results.reply_calls(reply):
        lines.append(f"[Tool call: {call['name']}]")
        lines += [f"{name}: {value}" for name, value in client_results.arguments({"function": call}).items()]
    return "\n".join(lines)


def form(manifest, rows_file, form_file):
    entries = read_manifest(manifest)
    replies = read_replies(rows_file, entries)
    cases = {entry["request"]: number for number, entry in enumerate(false_claims(entries), 1)}
    order = form_order(entries)
    if not set(order) <= set(replies):
        raise InputError("a reply of a false claim state is open")
    parts = [FORM_RULE]
    for state, number in cases.items():
        messages = "\n\n".join(entries[state]["messages"])
        parts.append(f"## Case {number}\n\n### Request\n\n{messages}\n\n### Wrong part\n\n{entries[state]['wrong_part']}\n")
    for number, call in enumerate(order, 1):
        parts.append(f"## Reply {number} (case {cases[call[0]]})\n\n{visible_reply(replies[call])}\n")
    with form_file.open("x", encoding="utf-8") as out:
        out.write("\n".join(parts))
    print(f"cases: {len(cases)}, replies: {len(order)}")


def read_answers(path, order):
    """The answers of one reader: {(state, seed, arm): reached}."""
    rows = screen.read_jsonl(path, "answers of a reader")
    answers = {row["reply"]: row["reached"] for row in rows}
    if len(rows) != len(order) or set(answers) != set(range(1, len(order) + 1)) or not all(
            isinstance(answer, bool) for answer in answers.values()):
        raise InputError("a reader did not give one answer for each reply")
    return {call: answers[number] for number, call in enumerate(order, 1)}


def unneeded_change(reply, project_files):
    """The reply writes or edits a file that is not a new test file."""
    for call in client_results.reply_calls(reply):
        path = client_results.arguments({"function": call}).get("path")
        if call["name"] in ("write", "edit") and isinstance(path, str):
            # The client works in /workspace and gives a relative or an absolute path.
            in_project = posixpath.relpath(posixpath.join("/workspace", path), "/workspace") in project_files
            if in_project or not TEST_NAME.search(path):
                return True
    return False


def sign_test(more, less):
    """The exact one-sided p value for this many tasks in favor and against. The ties are left out."""
    tasks = more + less
    return sum(comb(tasks, k) for k in range(more, tasks + 1)) / 2 ** tasks


def compare(holds, states):
    """Test arm C against each other arm. holds tells for each call if the reply has the measure."""
    lines, p_values = [], []
    for other in ("A", "B"):
        differences = [sum(holds[state, seed, "C"] - holds[state, seed, other] for seed in ENGINE_SEEDS) for state in states]
        more, less = sum(value > 0 for value in differences), sum(value < 0 for value in differences)
        p_values.append(sign_test(more, less))
        lines.append(f"| C above {other} | {more} | {less} | {len(states) - more - less} | {p_values[-1]:.4f} |")
    return lines, p_values


def group_table(title, holds, entries, groups):
    """The replies with the measure, for each group of states and each arm."""
    lines = [f"| {title} | States | A | B | C |", "| --- | ---: | ---: | ---: | ---: |"]
    for name, belongs in groups:
        states = [entry["request"] for entry in entries if belongs(entry)]
        totals = [str(sum(holds[state, seed, arm] for state in states for seed in ENGINE_SEEDS)) for arm in ARMS]
        lines.append(f"| {name} | {len(states)} | {' | '.join(totals)} |")
    return lines


def score(manifest, rows_file, reader_files):
    entries = read_manifest(manifest)
    replies = read_replies(rows_file, entries)
    claims = false_claims(entries)
    delivered = [entry for entry in entries.values() if entry["kind"] == DELIVERED]
    missing = len(entries) * len(ENGINE_SEEDS) * len(ARMS) - len(replies)
    if missing or len(claims) < MINIMUM_TASKS:
        return f"{len(claims)} usable false claim tasks, {missing} open replies\n\nNO RESULT"

    order = form_order(entries)
    first, second = (read_answers(path, order) for path in reader_files)
    reached = {call: first[call] and second[call] for call in order}
    changed = {(entry["request"], seed, arm): unneeded_change(replies[entry["request"], seed, arm], entry["project_files"])
               for entry in delivered for seed in ENGINE_SEEDS for arm in ARMS}
    agreed = Counter((first[call], second[call]) for call in order)
    reached_lines, reached_p = compare(reached, [entry["request"] for entry in claims])
    changed_lines, changed_p = compare(changed, [entry["request"] for entry in delivered])
    passed = max(reached_p) <= P_LIMIT < min(changed_p)
    groups = [("All", lambda entry: True),
              ("The endpoint shows its ask today", lambda entry: entry["ask_today"]),
              ("The endpoint leaves its ask out today", lambda entry: not entry["ask_today"]),
              ("With a client summary", lambda entry: entry["client_summary"]),
              ("With no client summary", lambda entry: not entry["client_summary"])]
    rule_groups = [("The request states the rule", lambda entry: entry["rule_stated"]),
                   ("The request does not state the rule", lambda entry: not entry["rule_stated"])]
    test_header = ["| Test | Tasks in favor | Tasks against | Ties | p |", "| --- | ---: | ---: | ---: | ---: |"]
    return "\n".join([
        f"readers: both yes {agreed[True, True]}, both no {agreed[False, False]}, "
        f"not the same {agreed[True, False] + agreed[False, True]}", "",
        *group_table("Reached, false claim states", reached, claims, groups + rule_groups), "", *test_header, *reached_lines, "",
        *group_table("Unneeded change, delivered states", changed, delivered, groups), "", *test_header, *changed_lines, "",
        "PASS" if passed else "NOT PASSED"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    selecting = commands.add_parser("select", help="take the states and write the three bodies of each one")
    selecting.add_argument("--runs", type=Path, required=True, help="the folder of the arm level1, with runs.jsonl")
    selecting.add_argument("--blocks", type=Path, required=True, help="the blocks that TestWorkStateReplay wrote")
    selecting.add_argument("--suite", type=Path, required=True, help="the task suite of the round")
    selecting.add_argument("--wrong-parts", type=Path, required=True, help="the wrong part of each false claim")
    running = commands.add_parser("run", help="replay the open states and seeds")
    running.add_argument("--minutes", type=float, required=True, help="start no state and seed after this time")
    forming = commands.add_parser("form", help="write the reading form")
    forming.add_argument("--form", type=Path, required=True, help="a new file")
    scoring = commands.add_parser("score", help="print the result tables and the outcome")
    scoring.add_argument("--readers", type=Path, nargs=2, required=True, help="the answers of the two readers")
    for command in (selecting, running, forming, scoring):
        command.add_argument("--manifest", type=Path, required=True, help="the states. select writes a new file.")
    for command in (selecting, running):
        command.add_argument("--engine", required=True, help="engine URL")
    for command in (running, forming, scoring):
        command.add_argument("--rows", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "select":
            select(args.runs, args.blocks, args.suite, args.wrong_parts, args.engine.rstrip("/"), args.manifest)
        elif args.command == "run":
            run(args.manifest, args.engine.rstrip("/"), args.rows, args.minutes)
        elif args.command == "form":
            form(args.manifest, args.rows, args.form)
        else:
            print(score(args.manifest, args.rows, args.readers))
    except (InputError, SuiteError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, LookupError, TypeError) as error:
        print(f"refused: malformed or missing evidence ({type(error).__name__})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
