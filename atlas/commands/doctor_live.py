"""Check the endpoint with one live test chat: `atlas doctor --live`.

The check sends a fixed task through the client of `atlas chat`. Then it reads the saved turn of
that exchange with the reader of `atlas record`. Each step has the status pass, fail or skip.
After a failed or skipped step, each later step that needs its result is skipped and names that step.
"""

import argparse
import http.client
import json
import time
from dataclasses import asdict, dataclass, field
from typing import Callable, Optional

from atlas import env
from atlas.commands import chat, doctor, record
from atlas.commands.doctor import CheckResult
from atlas.display import BOLD, DASH, RESET, safe_print

TASK = "Write a file, then read it."
TIME_LIMIT = 120.0  # Seconds for each request. A local model can take a minute to answer.
RECORD_WAIT = 10.0  # Seconds. The endpoint saves the turn after it sends the reply.
REPLY_LENGTH = 80
PASSING_OUTCOMES = ("successful", "not_verified")


@dataclass
class LiveRun:
    """What the steps found: the exchange, its write and read calls, and its saved turn."""
    messages: list = field(default_factory=list)
    turn_id: Optional[str] = None
    stopped: Optional[chat.ChatError] = None
    write_and_read: Optional[tuple] = None  # ((write arguments, result), (read arguments, result))
    turn: Optional[dict] = None


def _connection(run: LiveRun) -> tuple:
    try:
        status, _, data = chat.send("GET", "/version", None, {}, TIME_LIMIT)
    except (OSError, ValueError, http.client.HTTPException) as error:
        return "fail", f"GET /version failed: {error}"
    if status != 200:
        return "fail", f"GET /version returned HTTP {status}."
    try:
        version = json.loads(data)["format_version"]
    except (ValueError, KeyError, TypeError):
        version = None
    if type(version) is not int or version != record.FORMAT_VERSION:
        return "fail", f"GET /version gave format version {version!r}; atlas record reads {record.FORMAT_VERSION}."
    return "pass", f"GET /version gives format version {version}, which atlas record reads."


def _key(run: LiveRun) -> tuple:
    # The first request of the exchange is the key check, so this step runs the exchange.
    try:
        run.messages, run.turn_id = chat.exchange(TASK, timeout=TIME_LIMIT)
    except chat.ChatError as error:
        run.messages, run.turn_id, run.stopped = error.messages, error.turn_id, error
    # The endpoint gives a request ID only to a request that passed its key check.
    if run.stopped is not None and run.turn_id is None:
        return "fail", str(run.stopped)
    return "pass", "The endpoint accepted the client key."


def _reply(run: LiveRun) -> tuple:
    if run.stopped is not None:
        return "fail", str(run.stopped)
    reply = " ".join(run.messages[-1]["content"].split())
    if not reply:
        return "fail", "The model gave an empty reply."
    if len(reply) > REPLY_LENGTH:
        reply = reply[:REPLY_LENGTH - 3] + "..."
    return "pass", f"The model replied: {reply}"


def _arguments(call: dict) -> dict:
    try:
        arguments = json.loads(call["function"]["arguments"])
    except ValueError:
        return {}
    return arguments if isinstance(arguments, dict) else {}


def _tool_calls(run: LiveRun) -> tuple:
    writes, calls = {}, {}
    for message in run.messages:
        if message["role"] == "assistant":
            calls.update((call["id"], call) for call in message.get("tool_calls") or [])
        if message["role"] != "tool":
            continue
        call = calls[message["tool_call_id"]]
        arguments, result = _arguments(call), json.loads(message["content"])
        path, name = arguments.get("path"), call["function"]["name"]
        if name == "write_file" and isinstance(path, str):
            writes.setdefault(path, (arguments, result))
        elif name == "read_file" and isinstance(path, str) and path in writes:
            run.write_and_read = writes[path], (arguments, result)
            return "pass", f"write_file, then read_file on {path!r}."
    return "fail", "The model did not call write_file and then read_file on the same path."


def _tool_results(run: LiveRun) -> tuple:
    (write, written), (_, read) = run.write_and_read
    if written != {"written": True}:
        return "fail", f"write_file gave the error: {written.get('error')}"
    if "error" in read:
        return "fail", f"read_file gave the error: {read['error']}"
    if read["content"] != write["content"]:
        return "fail", "read_file returned other text than write_file wrote."
    return "pass", 'write_file gave {"written": true}, and read_file returned the same text.'


def _store_is_disabled() -> bool:
    try:
        return json.loads(chat.send("GET", "/health", None, {}, TIME_LIMIT)[2])["session_store"] == "disabled"
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return False  # The search for the saved turn then gives the problem.


def _record(run: LiveRun) -> tuple:
    if run.turn_id is None:
        return "fail", "The first response had no X-Request-ID, so the saved turn cannot be found."
    if _store_is_disabled():
        return "skip", "The endpoint saves no conversations, because ATLAS_SESSION_STORE is off."
    deadline = time.monotonic() + RECORD_WAIT
    while True:
        try:
            run.turn, = record.select_turns(None, run.turn_id)
            return "pass", f"The endpoint saved turn {run.turn_id}."
        except record.RecordError as error:
            problem = str(error)
        except (OSError, UnicodeDecodeError) as error:
            problem = f"Cannot read the saved turns: {type(error).__name__}"
        if time.monotonic() >= deadline:
            return "fail", f"{problem} The doctor waited {RECORD_WAIT:g} s."
        time.sleep(0.2)


def _stages(run: LiveRun) -> tuple:
    stages = [event for event in run.turn["events"] if event["payload"]["record_type"] in ("stage", "request")]
    outcome = run.turn["summary"]["outcome"]
    if not stages:
        return "fail", f"The saved turn has no stage event. The turn outcome is {outcome}.", None
    status = "pass" if outcome in PASSING_OUTCOMES else "fail"
    # The same lines as `atlas record` shows for these events.
    detail = "\n".join(record.event_text(event) for event in stages)
    return status, f"The turn outcome is {outcome}, after {len(stages)} stage events.", detail


def _verifier(run: LiveRun) -> tuple:
    scores = [event["payload"] for event in run.turn["events"]
              if event["payload"]["record_type"] == "verifier_score"]
    if not scores:
        return "skip", "The saved turn has no verifier score."
    return "pass", "Verifier scores: " + ", ".join(f"{score['target_id']} p {score['p']}" for score in scores)


# Each step, the step whose result it needs, and its check.
STEPS = [
    ("live_connection", None, _connection),
    ("live_key", "live_connection", _key),
    ("live_reply", "live_key", _reply),
    ("live_tool_calls", "live_reply", _tool_calls),
    ("live_tool_results", "live_tool_calls", _tool_results),
    ("live_record", "live_key", _record),
    ("live_stages", "live_record", _stages),
    ("live_verifier", "live_record", _verifier),
]


def run_steps(show: Callable[[CheckResult], None]) -> tuple[list[CheckResult], LiveRun]:
    """Run each step in order and give each result to show. Return the results and what they found."""
    run = LiveRun()
    results = []
    stopped_by = {}  # A step with no result for the later steps: the reason.
    for name, need, check in STEPS:
        if need in stopped_by:
            stopped_by[name] = stopped_by[need]
            result = CheckResult(name, "skip", f"Skipped, because {stopped_by[need]}.")
        else:
            result = CheckResult(name, *check(run))
            if result.status == "fail":
                stopped_by[name] = f"{name} failed"
            elif result.status == "skip":
                stopped_by[name] = f"{name} was skipped"
        results.append(result)
        show(result)
    return results, run


def main(args: argparse.Namespace, color: bool) -> int:
    """Run the live steps and print them as text or JSON. Return 1 when a step fails, else 0."""
    if not args.json:
        title = f"{BOLD}ATLAS doctor{RESET}" if color else "ATLAS doctor"
        safe_print(f"{title} {DASH} live check of the endpoint at {env.PROXY_URL}")
        safe_print()
    # Text output shows each detail: the stage lines are the evidence of the live run.
    show = (lambda result: None) if args.json else (lambda result: doctor._print_result(result, True, color))
    results, run = run_steps(show)
    counts = {status: sum(result.status == status for result in results)
              for status in ("pass", "warn", "fail", "skip")}
    if args.json:
        doctor._print_json({"summary": counts, "checks": [asdict(result) for result in results],
                            "turn_id": run.turn_id, "messages": run.messages, "turn": run.turn})
    else:
        safe_print()
        safe_print("  " + doctor._summary_line(counts["pass"], counts["warn"], counts["fail"], counts["skip"], color))
    return 1 if counts["fail"] else 0
