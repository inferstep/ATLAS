"""Count the known differences between the bare engine and the endpoint in one round of runs.

The folders are output folders of scripts/eval/phase0.py for the same tasks and seeds. The first folder has the
runs of the bare engine (arm A). Each other folder has the runs of one endpoint configuration.
The output gives counts only: no task name, no text of a record and no path.
The page docs/reports/4.0/endpoint-differences.md explains the counts.

Usage: python3 scripts/research/endpoint_differences.py BARE_FOLDER ENDPOINT_FOLDER [ENDPOINT_FOLDER ...]
"""

import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Optional

from client_results import reply_calls, reply_messages
from reasoning_loop_count import TITLE_PROMPT_FILE

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import InputError, check_settings, delivered, read_jsonl, table_header, table_row
from phase0_relay import ENGINE_CALL, TOKEN_LIMIT

BARE_ARM = "A"
ARMS = ("A", "B", "C")  # the arm labels of scripts/eval/phase0.py
OUTPUT_LIMIT = 4096  # the output tokens that the client allows for a reply
PROGRESS_LINE = "\nATLAS: "  # the start of a line that the endpoint writes into the thinking text

# The result of the comparison of a client request with the request that the engine received.
UNCHANGED = "unchanged"
THINKING_ONLY = "thinking only"
CHANGED_TOOL_RESULT = "changed tool result"
OTHER_DIFFERENCE = "other difference"


@dataclass
class LimitReply:
    """A reply of the engine that stopped at the output limit."""

    content: tuple  # the thinking text, the answer text and the tool calls
    cut_tool_calls: int
    next_finish: Optional[str]  # how the next reply of the run ends, or None if the run has no next reply


@dataclass
class TitleReply:
    """The reply of the engine to a title call."""

    content: Optional[tuple]  # the thinking text, the answer text and the tool calls, or None if the call failed
    tokens: int
    finish: Optional[str]  # how the reply ends, or an empty value if the call failed
    slot: Optional[int]  # the engine slot number in the request


@dataclass
class Run:
    delivered: bool
    check_passed: bool
    token_limit_stop: bool
    model_calls: int
    tokens: int
    engine_calls: list  # for each client request with tools, the number of its engine calls
    differences: Counter  # how the requests with tools changed on the way to their first engine call
    added_slots: int  # requests with tools that got an engine slot number on the way to their first engine call
    progress_lines_sent: int  # requests with tools that the client sent with a progress line
    progress_lines_received: int  # first engine calls of these requests that have a progress line
    limit_replies: list
    titles: list


def request_difference(sent: dict, received: dict) -> str:
    """Compare the request of the client with the request that the engine received, apart from the slot number."""
    sent, received = without_slot(sent), without_slot(received)
    if tool_results(sent) != tool_results(received):
        return CHANGED_TOOL_RESULT
    if without_thinking(sent) != without_thinking(received):
        return OTHER_DIFFERENCE
    if sent != received:
        return THINKING_ONLY
    return UNCHANGED


def tool_results(body: dict) -> list:
    return [message.get("content") for message in body["messages"] if message["role"] == "tool"]


def without_slot(body: dict) -> dict:
    return {name: value for name, value in body.items() if name != "id_slot"}


def without_thinking(body: dict) -> dict:
    body = deepcopy(body)
    for message in body["messages"]:
        message.pop("reasoning_content", None)
    return body


def has_progress_line(body: dict) -> bool:
    return any(PROGRESS_LINE in (message.get("reasoning_content") or "") for message in body["messages"])


def reply_content(reply: str) -> tuple:
    messages = [message for _, message in reply_messages(reply)]
    thinking = "".join(message.get("reasoning_content") or "" for message in messages)
    text = "".join(message.get("content") or "" for message in messages)
    return thinking, text, reply_calls(reply)


def read_limit_replies(calls: list) -> list:
    """Find the limit replies in the engine calls of one run."""
    limit_replies = []
    for position, call in enumerate(calls):
        if call.get("finish_reason") == "length" and (call["completion_tokens"] or 0) >= OUTPUT_LIMIT:
            next_finish = calls[position + 1].get("finish_reason") if position + 1 < len(calls) else None
            cut_tool_calls = len(reply_calls(call["reply"]))
            limit_replies.append(LimitReply(reply_content(call["reply"]), cut_tool_calls, next_finish or None))
    return limit_replies


def pair_requests(records: list, bare: bool) -> list:
    """Give each client request with its engine calls. In the bare arm, one record is both."""
    if bare:
        return [(record, [record]) for record in records if "call" in record]
    engine = sorted((r for r in records if r["kind"] == ENGINE_CALL and "call" in r), key=lambda r: r["call"])
    clients = sorted(
        (r for r in records if r["kind"] != ENGINE_CALL and "calls_before" in r), key=lambda r: r["calls_before"]
    )
    ends = [client["calls_before"] for client in clients[1:]] + [len(engine)]
    return [(client, engine[client["calls_before"] : end]) for client, end in zip(clients, ends)]


def read_run(row: dict, records: list, title_prompt: str) -> Run:
    """Reduce one run to its counts."""
    pairs = pair_requests(records, bare=row["arm"] == BARE_ARM)
    with_tools = [(client, calls) for client, calls in pairs if client["body"].get("tools")]
    # A request has no engine call when the endpoint answered it with an error.
    first_calls = [(client["body"], calls[0]["body"]) for client, calls in with_tools if calls]
    engine_calls = sorted((record for record in records if "call" in record), key=lambda record: record["call"])
    titles = [
        TitleReply(
            content=reply_content(call["reply"]) if call.get("finish_reason") else None,
            tokens=call.get("completion_tokens") or 0,
            finish=call.get("finish_reason"),
            slot=call["body"].get("id_slot"),
        )
        for client, calls in pairs
        if client["body"]["messages"][0].get("content") == title_prompt
        for call in calls
    ]
    return Run(
        delivered=delivered(row),
        check_passed=row["check"] == "pass",
        token_limit_stop=row["stop"] == TOKEN_LIMIT,
        model_calls=row["calls"],
        tokens=row["tokens"],
        engine_calls=[len(calls) for _, calls in with_tools],
        differences=Counter(request_difference(sent, received) for sent, received in first_calls),
        added_slots=sum("id_slot" in received and "id_slot" not in sent for sent, received in first_calls),
        progress_lines_sent=sum(has_progress_line(client["body"]) for client, _ in with_tools),
        progress_lines_received=sum(has_progress_line(received) for _, received in first_calls),
        limit_replies=read_limit_replies(engine_calls),
        titles=titles,
    )


def read_arm(folder: Path, reference: dict, title_prompt: str) -> tuple:
    """Read one folder. Give its arm, and one Run for each task and seed."""
    rows = read_jsonl(folder / "runs.jsonl", "runs file")
    if not rows:
        raise InputError("a runs file has no row")
    arm = rows[0]["arm"]
    if arm not in ARMS:  # do not print the label: it can hold private text
        raise InputError("a runs file has an arm that is not A, B or C")
    runs = {}
    for row in rows:
        check_settings(row, arm, reference)
        key = row["task"], row["seed"]
        request_file = Path(row["requests_file"])
        if key in runs or request_file.is_absolute() or ".." in request_file.parts:
            raise InputError(f"arm {arm} has a duplicate run or an invalid request file path")
        runs[key] = read_run(row, read_jsonl(folder / request_file, "request file"), title_prompt)
    return arm, runs


def read_round(folders: list) -> dict:
    """Read all arms of one round, the bare arm first. All arms must have the same tasks and seeds."""
    title_prompt = TITLE_PROMPT_FILE.read_text(encoding="utf-8")
    reference = {}
    arms = {}
    for folder in folders:
        arm, runs = read_arm(folder, reference, title_prompt)
        if (arm == BARE_ARM) != (not arms):
            raise InputError("the first folder must have the bare arm A, and each other folder an endpoint arm")
        if arm in arms:
            raise InputError(f"two folders have arm {arm}")
        arms[arm] = runs
        if runs.keys() != arms[BARE_ARM].keys():
            raise InputError(f"arm {arm} does not have the same tasks and seeds as arm {BARE_ARM}")
    return arms


def has_cut_tool_call(run: Run) -> bool:
    return any(reply.cut_tool_calls for reply in run.limit_replies)


def has_title_at_limit(run: Run) -> bool:
    return any(title.finish == "length" for title in run.titles)


def arm_counts(runs: list) -> dict:
    """The counts that all arms have."""
    titles = [title for run in runs for title in run.titles]
    limit_replies = [reply for run in runs for reply in run.limit_replies]
    stopped = [run for run in runs if run.token_limit_stop]
    return {
        "Runs": len(runs),
        "Delivered runs": sum(run.delivered for run in runs),
        "Runs that pass the final check": sum(run.check_passed for run in runs),
        "Client requests with tools": sum(len(run.engine_calls) for run in runs),
        "Engine calls for these requests": sum(sum(run.engine_calls) for run in runs),
        "Limit replies": len(limit_replies),
        "Runs with a limit reply": sum(bool(run.limit_replies) for run in runs),
        "Cut tool calls": sum(reply.cut_tool_calls for reply in limit_replies),
        "Runs with a cut tool call": sum(has_cut_tool_call(run) for run in runs),
        "Title calls": len(titles),
        "Title calls at the limit": sum(title.finish == "length" for title in titles),
        "Generated title tokens": sum(title.tokens for title in titles),
        "Token limit stops": len(stopped),
        "Token limit stops that pass the final check": sum(run.check_passed for run in stopped),
        "Model calls": sum(run.model_calls for run in runs),
        "Total tokens": sum(run.tokens for run in runs),
    }


def request_counts(runs: list) -> dict:
    """The counts that only an endpoint arm has."""
    differences = sum((run.differences for run in runs), Counter())
    return {
        "Unchanged apart from the engine slot number": differences[UNCHANGED],
        "Different only in the returned thinking text": differences[THINKING_ONLY],
        "With a changed tool result": differences[CHANGED_TOOL_RESULT],
        "With another difference": differences[OTHER_DIFFERENCE],
        "Without an engine call": sum(calls == 0 for run in runs for calls in run.engine_calls),
        "With an engine slot number that the client did not send": sum(run.added_slots for run in runs),
        "Sent by the client with a progress line": sum(run.progress_lines_sent for run in runs),
        "Received by the engine with a progress line": sum(run.progress_lines_received for run in runs),
    }


def print_counts(title: str, counts_of, arms: dict) -> None:
    """Print one row for each count and one column for each arm."""
    counts = {arm: counts_of(list(runs.values())) for arm, runs in arms.items()}
    print(f"\n{title}\n")
    table_header(["Count", *(f"Arm {arm}" for arm in arms)])
    for name in next(iter(counts.values())):
        table_row([name, *(f"{counts[arm][name]:,}" for arm in arms)])


def print_tasks(bare: dict, endpoints: dict) -> None:
    """Compare the number of runs with an event task by task."""
    events = {
        "limit reply": lambda run: bool(run.limit_replies),
        "cut tool call": has_cut_tool_call,
        "token limit stop": lambda run: run.token_limit_stop,
    }
    tasks = {key[0] for key in bare}
    print("\nTasks by the number of runs with an event, against the bare arm\n")
    table_header(["Arm", "Event", "Tasks with more runs", "Tasks with fewer runs", "Tasks with equally many runs"])
    for arm, runs in endpoints.items():
        for name, happened in events.items():
            change = dict.fromkeys(tasks, 0)
            for key, run in runs.items():
                change[key[0]] += happened(run) - happened(bare[key])
            more = sum(value > 0 for value in change.values())
            fewer = sum(value < 0 for value in change.values())
            table_row([arm, name, more, fewer, len(tasks) - more - fewer])


def identical_replies(bare_run: Run, endpoint_run: Run) -> list:
    """Pair the limit replies with the same content. Each reply is in one pair at most, in the order of the run."""
    unpaired = list(bare_run.limit_replies)
    pairs = []
    for reply in endpoint_run.limit_replies:
        twin = next((other for other in unpaired if other.content == reply.content), None)
        if twin:
            unpaired.remove(twin)
            pairs.append((twin, reply))
    return pairs


def print_limit_replies(bare: dict, endpoints: dict) -> None:
    """Follow each limit reply that is identical in the bare arm and the endpoint arm."""
    print("\nLimit replies that are identical in the bare arm at the same task and seed\n")
    table_header(
        [
            "Arm",
            "Identical replies",
            "Both runs have a next reply",
            "Next reply ends in the same way",
            "Both runs have the same delivery",
        ]
    )
    for arm, runs in endpoints.items():
        identical = followed = same_next = same_delivery = 0
        for key, run in runs.items():
            pairs = identical_replies(bare[key], run)
            next_finishes = [(twin.next_finish, reply.next_finish) for twin, reply in pairs]
            identical += len(pairs)
            followed += sum(None not in finishes for finishes in next_finishes)
            same_next += sum(None not in finishes and finishes[0] == finishes[1] for finishes in next_finishes)
            same_delivery += len(pairs) * (run.delivered == bare[key].delivered)
        table_row([arm, identical, followed, same_next, same_delivery])


def print_titles(bare: dict, endpoints: dict) -> None:
    """Compare the title replies of each endpoint arm with the bare arm at the same task and seed."""
    print("\nTitle replies, against the bare arm at the same task and seed\n")
    table_header(
        [
            "Arm",
            "Title replies",
            "Title calls with slot 0",
            "Title calls with slot 1",
            "Replies that ended before the limit",
            "Identical replies among these",
        ]
    )
    for arm, runs in endpoints.items():
        titles = [(key, title) for key, run in runs.items() for title in run.titles]
        slots = Counter(title.slot for _, title in titles)
        ended = [(key, title) for key, title in titles if title.finish and title.finish != "length"]
        identical = sum(title.content in [other.content for other in bare[key].titles] for key, title in ended)
        table_row([arm, len(titles), slots[0], slots[1], len(ended), identical])


def print_rare_events(bare: dict, endpoints: dict) -> None:
    """Give the delivery of the runs with an event that only the endpoint can cause."""
    events = {
        "extra engine call": lambda run: any(calls > 1 for calls in run.engine_calls),
        "title call at the limit": has_title_at_limit,
    }
    print("\nDelivery of the runs with an event that the endpoint causes\n")
    table_header(["Arm", "Event", "Runs", "Delivered", "Delivered by the bare arm at the same tasks and seeds"])
    for arm, runs in endpoints.items():
        for name, happened in events.items():
            keys = [key for key, run in runs.items() if happened(run)]
            delivered_here = sum(runs[key].delivered for key in keys)
            delivered_bare = sum(bare[key].delivered for key in keys)
            table_row([arm, name, len(keys), delivered_here, delivered_bare])


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bare", type=Path, help="the output folder of the bare engine, arm A")
    parser.add_argument("endpoint", type=Path, nargs="+", help="the output folder of one endpoint arm")
    args = parser.parse_args(argv)
    try:
        arms = read_round([args.bare, *args.endpoint])
    except InputError as error:
        print(f"NO RESULT: {error}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        print("NO RESULT: invalid field in a run or request record", file=sys.stderr)
        return 2
    bare = arms[BARE_ARM]
    endpoints = {arm: runs for arm, runs in arms.items() if arm != BARE_ARM}
    print_counts("Counts for each arm", arm_counts, arms)
    print_counts(
        "Client requests with tools, against the first engine call for each request", request_counts, endpoints
    )
    print_tasks(bare, endpoints)
    print_limit_replies(bare, endpoints)
    print_titles(bare, endpoints)
    print_rare_events(bare, endpoints)
    return 0


if __name__ == "__main__":
    sys.exit(main())
