"""Score the two product arms of the registered Level 1 masking screen."""
import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sys

from client_results import add_calls, reply_messages

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from experiment_e1 import check_schema, valid_call
from grading import CONCLUSIVE, final_workspace_state
from phase0_compare import (InputError, check_settings, delivered, median_or_none, number,
                            read_jsonl, result_text, table_header, table_row)
from phase0_relay import read_reply
from suite import SuiteError, load_suite, suite_digest

SUITE = "e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde"
DRIVER = "cf10a5b95d4796dd8b36967ad7e1befe73b96d08"
CLIENT = "sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
RUN_ORDER = ((12, False), (12, True), (13, True), (13, False))  # per task: seed and masking switch, in run order
START_FORMAT = "%Y-%m-%dT%H:%M:%SZ"  # the harness writes each start in UTC, to the second


def selected_tasks(tasks):
    """Apply the P0-2 selection to the frozen suite before reading outcomes."""
    ordered = sorted(tasks, key=lambda task: task.id)
    short = [t for t in ordered if t.metadata["stratum"] == "short"]
    medium = [t for t in ordered if t.metadata["stratum"] == "medium"]
    long_sessions = [t for t in ordered if t.metadata["stratum"] == "long" and t.message_count == 3]
    long_others = [t for t in ordered if t.metadata["stratum"] == "long" and t.message_count != 3]
    selected = []
    for group, count in ((short, 4), (medium, 4), (long_sessions, 2), (long_others, 2)):
        if len(group) < count:
            raise InputError("too few tasks for the registered selection")
        selected.extend(group[:count])
    return {t.id: t for t in sorted(selected, key=lambda task: task.id)}


@dataclass
class Arm:
    passed: set = field(default_factory=set)
    wall_seconds: list = field(default_factory=list)
    work_tokens: list = field(default_factory=list)
    refused_runs_by_cause: dict = field(default_factory=dict)
    completed: int = 0
    unverified: int = 0
    invalid: int = 0
    unknown: int = 0
    eligible: int = 0
    changed: int = 0
    starts: list = field(default_factory=list)


def engine_error_cause(engine, row):
    status = engine["status"]
    if row["grade"] != "unverified" or type(status) is not int or not 400 <= status <= 599:
        raise InputError("an engine refusal requires an unverified run and an error status")
    error = json.loads(engine["reply"]).get("error")
    if not isinstance(error, dict) or not any(isinstance(error.get(k), str) and error[k].strip()
                                              for k in ("type", "message")):
        raise InputError("an engine refusal lacks a recorded error")
    # Error messages and custom types can contain private task text.
    kind = error.get("type")
    if kind not in ("exceed_context_size_error", "invalid_request_error", "authentication_error",
                    "permission_error", "not_found_error", "rate_limit_error", "server_error", "unavailable_error"):
        kind = "other engine error"
    return f"HTTP {status} / {kind}"


def score_engine_reply(arm, engine, client, row):
    """Use the engine reply before the relay can withhold or replace it."""
    if engine["status"] != 200:
        cause = engine_error_cause(engine, row)
        arm.refused_runs_by_cause.setdefault(cause, set()).add(row["run"])
        return
    raw = engine["reply"]
    usage, finish, _ = read_reply(raw)
    if not finish or finish != engine["finish_reason"]:
        raise InputError("an engine call lacks a complete reply")
    tokens = engine["prompt_tokens"]
    if engine["usage_valid"] is not True or type(tokens) is not int or tokens < 0 or usage.get("prompt_tokens") != tokens:
        raise InputError("an engine call lacks measured prompt tokens")
    invalid, unknown = reply_counts(raw, finish, client["body"].get("tools", []))
    arm.unknown += unknown
    if client["kind"] == "work":
        arm.invalid += invalid
        arm.work_tokens.append(tokens)


def reply_counts(raw, finish, tools):
    schemas = {tool["function"]["name"]: tool["function"]["parameters"] for tool in tools}
    for schema in schemas.values():
        check_schema(schema)
    calls = {}
    text = []
    for choice, message in reply_messages(raw):
        if choice != 0:
            raise InputError("expected a single engine choice")
        text.append(result_text(message))
        add_calls(choice, message, calls)
    unknown = 0
    invalid = (not calls and not "".join(text).strip()) or (bool(calls) and finish == "length")
    for call in calls.values():
        function = call["function"]
        unknown += function["name"] not in schemas
        function["arguments"] = function["arguments"] or "{}"  # P0-2 treats omitted arguments as an empty object.
        if not valid_call({"type": "function", "function": function}, schemas):
            invalid = True
    return invalid, unknown


def result_changed(original, outbound):
    """Only result content can differ between the client and the engine."""
    if len(original) != len(outbound):
        raise InputError("masking changed the number of messages")
    for before, after in zip(original, outbound):
        if before == after:
            continue
        if before["role"] != "tool" or dict(before, content=after["content"]) != after:
            raise InputError("a change outside a tool result body reached the engine")
    return original != outbound


def check_recording(records):
    """Name an unfinished record or a refused engine call before any outcome field is read."""
    for record in records:
        if record.get("unfinished"):
            raise InputError("the relay recording is unfinished")
        if record["kind"] == "engine_call" and "refused" in record:
            raise InputError("the relay refused an engine call at a run limit")


def request_pairs(records, row):
    check_recording(records)
    if not records or len(records) != row["requests"] or any(r["run"] != row["run"] for r in records):
        raise InputError("incomplete or misplaced request records")
    if [r["request"] for r in records] != list(range(1, len(records) + 1)):
        raise InputError("missing or duplicate request number")
    engine_records = [r for r in records if r["kind"] == "engine_call"]
    engines = {r["call"]: r for r in engine_records}
    if len(engine_records) != row["engine_calls"] or len(engine_records) != len(engines):
        raise InputError("missing or duplicate engine call")
    if sorted(engines) != list(range(1, row["calls"] + 1)):
        raise InputError("missing engine call number")
    clients = [r for r in records if r["kind"] in ("work", "side") and "refused" not in r]
    # The relay serializes admissions; a queued side request can arrive before the preceding engine call.
    clients.sort(key=lambda r: r["calls_before"])
    following_counts = [r["calls_before"] for r in clients[1:]] + [len(engines)]
    for client, after in zip(clients, following_counts):
        before = client["calls_before"]
        if after == before and recorded_refusal(client, row):
            yield client, None
        elif after == before + 1:
            yield client, engines.pop(after)
        else:
            raise InputError("missing or extra engine call for a client request")
    if engines:
        raise InputError("an engine call has no client request")


def recorded_refusal(client, row):
    """A documented rejection before inference has no model reply to classify."""
    if row["grade"] != "unverified" or client["status"] not in (400, 413) or not client["withheld"]:
        return False
    return isinstance(json.loads(client["reply"]).get("error"), dict)


def score_requests(arm, records, row, eligible, enabled):
    admitted = set()
    for client, engine in request_pairs(records, row):
        admitted.add(client["request"])
        if engine is None:
            continue
        body = client["body"]
        tools = body.get("tools", [])
        outbound = engine["body"]
        if (client["kind"] == "work") != bool(tools):
            raise InputError("the work request label disagrees with the client tools")
        if tools != outbound.get("tools", []):
            raise InputError("the engine received different client tools")
        changed = result_changed(body["messages"], outbound["messages"])
        if changed and not (enabled and client["request"] in eligible):
            raise InputError("a request changed outside the registered exposure")
        arm.changed += changed
        score_engine_reply(arm, engine, client, row)
    if not eligible <= admitted:
        raise InputError("an eligible request has no client admission")
    arm.eligible += len(eligible)


def check_run(row, task, reference):
    check_settings(row, "B", reference)
    if row["client_image"]["id"] != CLIENT or row["grader_image"]["id"] != GRADER:
        raise InputError("a run used another client or grader")
    if (row["stratum"], row["messages"], row["limit_calls"], row["limit_tokens"]) != (
        task.metadata["stratum"], task.message_count, task.limit_calls, task.limit_tokens
    ):
        raise InputError("a run differs from the registered task")
    if row["status"] not in ("ok", "infra_error") or (row["status"] == "infra_error") != (row["grade"] == "unverified"):
        raise InputError("run status and delivery grade disagree")
    if row["check"] not in ("pass", "fail") or final_workspace_state(row) not in CONCLUSIVE or row["grader_errors"]:
        raise InputError("a grading fault needs review")
    if not math.isfinite(row["wall_s"]) or row["wall_s"] < 0:
        raise InputError("missing elapsed time")


def eligible_requests(note, enabled, reference):
    revision = note["product_commit"]
    if not re.fullmatch("[0-9a-f]{40}", revision) or revision != reference.setdefault("product", revision):
        raise InputError("expected one product revision throughout the screen")
    if note["masking"] is not enabled:
        raise InputError("a run used the wrong masking switch")
    eligible = note["eligible_requests"]
    if not isinstance(eligible, list) or any(type(n) is not int for n in eligible) or len(set(eligible)) != len(eligible):
        raise InputError("invalid list of eligible requests")
    return set(eligible)


def start_time(row):
    """Read the start of a run as a UTC date and time."""
    if "started_utc" not in row:
        raise InputError("a run has no start time")
    try:
        return datetime.strptime(row["started_utc"], START_FORMAT).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise InputError("a run has an invalid start time") from None


def score_arm(folder, enabled, tasks, reference):
    rows = read_jsonl(folder / "runs.jsonl", "runs file")
    notes = read_jsonl(folder / "masking.jsonl", "masking evidence index")
    by_run = {note["run"]: note for note in notes}
    expected = {(task, seed) for task in tasks for seed in (12, 13)}
    if len(rows) != len(expected) or {(r["task"], r["seed"]) for r in rows} != expected:
        raise InputError("the arm lacks the registered task and seed pairs")
    if len(by_run) != len(notes) or set(by_run) != {r["run"] for r in rows}:
        raise InputError("missing or duplicate masking evidence")

    arm = Arm()
    for row in rows:
        task, seed = row["task"], row["seed"]
        check_run(row, tasks[task], reference)
        arm.starts.append((start_time(row), (task, seed, enabled)))
        name = f"{task}-B-s{seed}"
        if row["run"] != name or row["requests_file"] != f"requests/{name}.jsonl":
            raise InputError("a run points to another recording")
        note = by_run[name]
        eligible = eligible_requests(note, enabled, reference)
        records = read_jsonl(folder / row["requests_file"], "relay recording")
        score_requests(arm, records, row, eligible, enabled)
        arm.wall_seconds.append(row["wall_s"])
        arm.completed += row["status"] == "ok"
        if row["grade"] == "unverified":
            if not note.get("review", "").strip():
                raise InputError("an unverified run lacks a failure review")
            arm.unverified += 1
        if delivered(row):
            arm.passed.add((task, seed))
    return arm


def check_order(starts, tasks):
    """Raise unless the runs of both arms started in the registered order."""
    ordered = sorted(starts, key=lambda start: start[0])
    times = [when for when, _ in ordered]
    if len(set(times)) != len(times):
        raise InputError("two runs have the same start time")
    expected = [(task, seed, enabled) for task in sorted(tasks) for seed, enabled in RUN_ORDER]
    if [identity for _, identity in ordered] != expected:
        raise InputError("the runs did not start in the registered order")


def compare(tasks, off_folder, on_folder):
    reference = {"suite_sha256": SUITE, "model": "default", "context_tokens": 32768, "output_tokens": 4096}
    reference["driver commit"] = DRIVER
    off = score_arm(off_folder, False, tasks, reference)
    on = score_arm(on_folder, True, tasks, reference)
    check_order(off.starts + on.starts, tasks)
    table_header(["Masking", "Invalid first replies", "Unknown calls", "Completed", "Delivered",
                  "Unverified", "Eligible", "Changed", "Work prompt tokens (sum)", "Median work prompt tokens",
                  "Median run seconds", "Runs with engine refusals"])
    for label, arm in (("off", off), ("on", on)):
        refused_runs = set().union(*arm.refused_runs_by_cause.values())
        table_row([label, arm.invalid, arm.unknown, arm.completed, len(arm.passed), arm.unverified,
                   arm.eligible, arm.changed, sum(arm.work_tokens), number(median_or_none(arm.work_tokens)),
                   number(median_or_none(arm.wall_seconds)), len(refused_runs)])
    causes = off.refused_runs_by_cause.keys() | on.refused_runs_by_cause.keys()
    if causes:
        print()
        table_header(["Engine refusal cause", "Off runs", "On runs"])
        for cause in sorted(causes):
            table_row([cause, len(off.refused_runs_by_cause.get(cause, ())),
                       len(on.refused_runs_by_cause.get(cause, ()))])
    print(f"Delivered in both {len(on.passed & off.passed)}, off only {len(off.passed - on.passed)}, "
          f"on only {len(on.passed - off.passed)}, neither {24 - len(on.passed | off.passed)}.")
    if not on.changed:
        return "INCONCLUSIVE (zero masking exposure)"
    if on.invalid > off.invalid or len(off.passed) - len(on.passed) >= 3:
        return "HARM"
    return "WITHIN THE NO-HARM MARGIN"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path, help="the private frozen development suite")
    parser.add_argument("off", type=Path)
    parser.add_argument("on", type=Path)
    args = parser.parse_args()
    try:
        if suite_digest(args.suite) != SUITE:
            raise InputError("incorrect development suite")
        tasks = selected_tasks(load_suite(args.suite))
        result = compare(tasks, args.off, args.on)
    except InputError as error:
        print(f"INCONCLUSIVE: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SuiteError):
        print("INCONCLUSIVE: malformed or missing evidence", file=sys.stderr)
        return 2
    print(result)
    return 0 if result == "WITHIN THE NO-HARM MARGIN" else 1


if __name__ == "__main__":
    sys.exit(main())
