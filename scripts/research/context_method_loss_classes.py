"""Search the round of the context method for the cause of its result. It prints counts and script numbers only.

docs/reports/4.0/context-method-loss-classes.md defines each term and holds the result.

Usage: python3 context_method_loss_classes.py GRADED_FOLDER
GRADED_FOLDER holds the folders off and layer1. Python 3.12 or later. It needs no network and no other program.
"""
import ast
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import client_fact_rules as rules
import client_results as p0
from evidence_chain_loss_classes import (DELIVERED, ERROR, FALSE_CLAIM, LIMIT_ON_CORRECT_WORK, LIMIT_ON_WRONG_WORK,
                                         LOSS_CLASSES, PAIRS, compare_pairs, exchange, loss_class, print_columns)
from level_1_against_bare import read_call
from phase0_compare import completed_call, read_jsonl, result_text, table_header, table_row

ARMS = ("off", "layer1")
OLDER_SCRIPTS = 12  # The scripts 1 to 12 are also in the older suite. The scripts 13 to 18 are newer.
PACKET_START = "ATLAS made this message from the earlier part of this session."
FILE_COPY = re.compile(r'^Text of the file ("[^\n]*"):\n(`{3,})\n(.*?)\n\2$', re.M | re.S)
READ_LINES = re.compile(r"Read file .*, lines (\d+)-(\d+)")

GPU_SECONDS = "GPU seconds"
KINDS = PACKET, TOOL_RESULT, TOOL_RESULT_DIGITS, REPLY, OTHER, NEVER = (
    "packet", "tool result", "tool result, only digits differ", "reply to an equal input", "other", "never")
COPY_STATES = EQUAL_WHOLE, EQUAL_PART, CHANGED_LATER, NOT_EQUAL, NOT_KNOWN = (
    "equal, all lines", "equal, only some lines read", "not equal, a newer step changed the file",
    "not equal, no newer change", "not known")

# The numbers of docs/reports/4.0/integrated-round-context-method-results.md for off and layer1.
PUBLISHED = {
    ERROR: [0, 0], DELIVERED: [25, 20], LIMIT_ON_CORRECT_WORK: [0, 0], FALSE_CLAIM: [25, 26],
    LIMIT_ON_WRONG_WORK: [4, 8], GPU_SECONDS: [17474.699, 19606.63], "generated tokens": [749610, 852897],
    "requests with a packet": [0, 306], "files read again": [0, 16],
}


@dataclass
class Run:
    row: dict
    loss: str
    calls: list         # (the messages that the model read, its reply as a hash) of each engine call with tools
    costs: list         # the engine calls as level_1_against_bare.py reads them, with and without tools
    packets: int        # the client requests with a packet
    read_again: Counter  # the files read again by the state of their copy in the packet


# The reading of one run.

def messages_read(call):
    """Give the messages of an engine call with no call identifiers."""
    return [(message["role"], result_text(message), [made["function"] for made in message.get("tool_calls") or []])
            for message in call["body"]["messages"]]


def packet_of(messages):
    return next((text for role, text, _ in messages if role == "user" and text.startswith(PACKET_START)), "")


def answered_requests(records):
    """Give (client request, first engine call for it). A later engine call for the same request is a repair."""
    pairs, waiting = [], None
    for record in records:
        if record["kind"] == "work":
            waiting = record
        elif record["kind"] == "engine_call" and record["body"].get("tools") and waiting:
            pairs.append((waiting, record))
            waiting = None
    return pairs


def file_path(function):
    return completed_call(function, "").path


def copy_state(copy, result, newer_calls, path):
    """Compare the copy of a file in the packet with the lines that the later read gave.
    newer_calls are the calls in the messages after the packet."""
    lines = READ_LINES.match(result)
    if not lines:
        return NOT_KNOWN
    first, last = map(int, lines.groups())
    copied = copy.splitlines()
    if rules.plain_view(result).splitlines() == copied[first - 1:last]:
        return EQUAL_WHOLE if first == 1 and last == len(copied) else EQUAL_PART
    changed = any(call["name"] in ("write", "edit") and file_path(call) == path for call in newer_calls)
    return CHANGED_LATER if changed else NOT_EQUAL


def files_read_again(records):
    """Count the reads of a file whose copy is in the packet of the same request, by the state of the copy."""
    answered = answered_requests(records)
    results = {message["tool_call_id"]: result_text(message) for request, _ in answered
               for message in request["body"]["messages"] if message["role"] == "tool"}
    states = Counter()
    for request, engine_call in answered:
        messages = messages_read(engine_call)
        copies = {file_path({"arguments": {"path": ast.literal_eval(name)}}): copy
                  for name, _, copy in FILE_COPY.findall(packet_of(messages))}
        newer_calls = [call for _, _, calls in messages for call in calls]
        calls = {}
        for choice, message in p0.reply_messages(request.get("reply") or "{}"):
            p0.add_calls(choice, message, calls)
        for call in calls.values():
            path = file_path(call["function"])
            if call["function"]["name"] == "read" and path in copies:
                states[copy_state(copies[path], results.get(call["id"], ""), newer_calls, path)] += 1
    return states


def read_run(row, records):
    engine_calls = [record for record in records if record["kind"] == "engine_call"]
    return Run(
        row=row, loss=loss_class(row, records),
        # A call that the harness refused at a limit has no status and no reply.
        calls=[(messages_read(call), exchange({"status": None} | call)[2])
               for call in engine_calls if call["body"].get("tools")],
        costs=[read_call(call, ()) for call in engine_calls],
        packets=sum(bool(packet_of(messages_read(call))) for _, call in answered_requests(records)),
        read_again=files_read_again(records))


# The first difference of a pair.

def newest_results(messages):
    """Give the messages after the last reply of the model."""
    replies = [place for place, message in enumerate(messages) if message[0] == "assistant"]
    return messages[replies[-1] + 1:] if replies else []


def without_digits(messages):
    return re.sub(r"\d+", "0", repr(messages))


def first_difference(off_calls, layer1_calls):
    """Name the first difference between the engine calls of two runs."""
    for (off_messages, off_reply), (messages, reply) in zip(off_calls, layer1_calls):
        off_results, results = newest_results(off_messages), newest_results(messages)
        if off_results != results:
            return TOOL_RESULT_DIGITS if without_digits(off_results) == without_digits(results) else TOOL_RESULT
        if off_messages != messages:
            return PACKET if packet_of(messages) else OTHER
        if off_reply != reply:
            return REPLY
    return NEVER if len(off_calls) == len(layer1_calls) else OTHER


# The tables.

def check_published(arms):
    """Stop when a total is not the published one."""
    totals = {loss: [sum(run.loss == loss for run in runs) for runs in arms.values()] for loss in LOSS_CLASSES}
    totals[GPU_SECONDS] = [round(sum(run.row["gpu_s"] for run in runs), 3) for runs in arms.values()]
    totals["generated tokens"] = [sum(run.row["generated_tokens"] for run in runs) for runs in arms.values()]
    totals["requests with a packet"] = [sum(run.packets for run in runs) for runs in arms.values()]
    totals["files read again"] = [sum(run.read_again.total() for run in runs) for runs in arms.values()]
    print_columns("Published totals, off and layer1", totals, {"This count": totals, "Published": PUBLISHED})
    if totals != PUBLISHED:
        sys.exit("a total differs from the published one")


def print_costs(title, groups):
    """Print the cost of the pairs in each group. groups holds the pairs of compare_pairs() by group name."""
    print(f"\n### {title}\n")
    table_header(["Pairs", "Number", "Arm", GPU_SECONDS, "Generated tokens", "Engine calls",
                  "Seconds of generation", "Seconds of prompt reading"])
    for name, pairs in groups.items():
        for arm, runs in zip(ARMS, ([off for _, off, _ in pairs], [on for _, _, on in pairs])):
            costs = [cost for run in runs for cost in run.costs]
            table_row([name, len(pairs), arm, f"{sum(run.row['gpu_s'] for run in runs):.0f}",
                       sum(run.row["generated_tokens"] for run in runs), len(costs),
                       f"{sum(cost.generate_s for cost in costs):.0f}", f"{sum(cost.read_s for cost in costs):.0f}"])


def main():
    folder = Path(sys.argv[1])
    arms = {arm: [read_run(row, read_jsonl(folder / arm / row["requests_file"], f"{arm} request file"))
                  for row in read_jsonl(folder / arm / "runs.jsonl", f"{arm} runs file")] for arm in ARMS}
    check_published(arms)
    script_of = {task: number for number, task in enumerate(sorted({run.row["task"] for run in arms["off"]}), 1)}
    pairs = sorted(compare_pairs(arms["off"], arms["layer1"]), key=lambda pair: (pair[2].row["task"], pair[2].row["seed"]))

    kinds = {name: Counter() for name in PAIRS.values()}
    for name, off, on in pairs:
        kinds[name][first_difference(off.calls, on.calls)] += 1
    print_columns("First difference of all pairs", KINDS, kinds | {"all": sum(kinds.values(), Counter())})

    print("\n### The harmed and the recovered pairs\n")
    table_header(["Script", "Seed", "Pair", "Class in off", "Class in layer1", "First difference",
                  "Requests with a packet", "Files read again"])
    for name, off, on in pairs:
        if name in ("harmed", "recovered"):
            table_row([script_of[on.row["task"]], on.row["seed"], name, off.loss, on.loss,
                       first_difference(off.calls, on.calls), on.packets, on.read_again.total()])

    print_columns("Copies of the files that the model read again", COPY_STATES,
                  {"Reads": sum((run.read_again for _, _, run in pairs), Counter())})

    older = [pair for pair in pairs if script_of[pair[2].row["task"]] <= OLDER_SCRIPTS]
    newer = [pair for pair in pairs if script_of[pair[2].row["task"]] > OLDER_SCRIPTS]
    print_costs("Cost by script group", {
        f"{group}, {packet}": [pair for pair in group_pairs if bool(pair[2].packets) == sent]
        for group, group_pairs in (("older", older), ("newer", newer))
        for packet, sent in (("with a packet in layer1", True), ("with no packet", False))})


if __name__ == "__main__":
    main()
