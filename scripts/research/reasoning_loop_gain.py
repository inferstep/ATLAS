"""Calculate the registered result of the gain round of the reasoning loop check.

The registration is docs/reports/4.0/reasoning-loop-check-gain.md. Both folders are output folders of
scripts/eval/phase0.py with harness arm B. The endpoint of the off folder has the switch ReasoningLoops off,
and the endpoint of the on folder has it on. The output gives counts only, and no text of a record.

Usage: python3 scripts/research/reasoning_loop_gain.py OFF_FOLDER ON_FOLDER
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Optional

from loop_text_check import first_fire, signals

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import (
    SIGNIFICANCE,
    STRATA,
    InputError,
    check_settings,
    delivered,
    read_jsonl,
    sign_test,
    table_header,
    table_row,
)
from phase0_relay import ENGINE_CALL, TOKEN_LIMIT, dicts, read_reply, reply_parts

SUITE = "e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde"
TASKS = 24
SEEDS = (23, 24, 25)
PAIR_ORDER = {
    23: ("off", "on"),
    24: ("on", "off"),
    25: ("off", "on"),
}  # the arms of a pair, in run order
# The setting of the check in services/proxy/internal/gates/reasoning_loop.go.
TAIL_CHARS, RATIO_LIMIT, REPEAT_LIMIT = 1000, 4.75, 56


@dataclass
class Call:
    """One engine call of a client request with tools."""

    generated: (
        int  # the completion tokens of the full reply, as the harness counted them
    )
    finish: str  # the finish reason of the full reply
    before_cut: Optional[
        int
    ]  # the tokens up to the fire of the check. None: the check does not fire


@dataclass
class Request:
    """One client request with tools."""

    calls: list  # its engine calls, in their order
    got_cut_text: bool  # the client got the reply that the check cut


@dataclass
class Run:
    stratum: str
    delivered: bool
    wall_s: float
    started: str
    stop: str
    generated: int  # the completion tokens of all engine calls, also of the requests without tools
    engine_calls: int
    requests: list


def read_call(record: dict) -> Call:
    """Find the fire of the check in the reasoning text of one engine reply. One chunk counts as one token."""
    fragments = []
    tokens_at_fragment = []
    tokens = 0
    for part in reply_parts(record.get("reply", "")):
        for choice in dicts(part.get("choices")):
            delta = choice.get("delta") or {}
            if delta.get("reasoning_content"):
                tokens += 1
                fragments.append(delta["reasoning_content"])
                tokens_at_fragment.append(tokens)
            if delta.get("content") is not None or delta.get("tool_calls"):
                tokens += 1
    fire = first_fire(signals(fragments, TAIL_CHARS), RATIO_LIMIT, REPEAT_LIMIT)
    before_cut = None if fire is None else tokens_at_fragment[fire - 1]
    return Call(
        record.get("completion_tokens") or 0,
        record.get("finish_reason") or "",
        before_cut,
    )


def got_cut_text(client: dict) -> bool:
    """A cut reply has the finish reason length and no prompt count: the engine sends the usage only at the end."""
    usage, finish, _ = read_reply(client.get("reply", ""))
    return finish == "length" and not usage.get("prompt_tokens")


def read_run(row: dict, records: list) -> Run:
    """Reduce one run to its counts. The engine calls of a client request come before the next client request."""
    engine = sorted(
        (r for r in records if r["kind"] == ENGINE_CALL and "call" in r),
        key=lambda r: r["call"],
    )
    clients = sorted(
        (r for r in records if r["kind"] != ENGINE_CALL and "calls_before" in r),
        key=lambda r: r["calls_before"],
    )
    ends = [r["calls_before"] for r in clients[1:]] + [len(engine)]
    requests = []
    for client, end in zip(clients, ends):
        if client["kind"] == "work":
            calls = [read_call(r) for r in engine[client["calls_before"] : end]]
            requests.append(Request(calls, got_cut_text(client)))
    return Run(
        stratum=row["stratum"],
        delivered=delivered(row),
        wall_s=row["wall_s"],
        started=row["started_utc"],
        stop=row["stop"],
        generated=sum(r.get("completion_tokens") or 0 for r in engine),
        engine_calls=len(engine),
        requests=requests,
    )


def read_arm(folder: Path, reference: dict) -> dict:
    """Read one folder. The result has one Run for each task and seed."""
    runs = {}
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        check_settings(row, "B", reference)
        key = row["task"], row["seed"]
        request_file = Path(row["requests_file"])
        if (
            key in runs
            or row["stratum"] not in STRATA
            or request_file.is_absolute()
            or ".." in request_file.parts
        ):
            raise InputError(
                "a row is a duplicate, or has an unknown size group or an invalid request file path"
            )
        runs[key] = read_run(row, read_jsonl(folder / request_file, "request file"))
    return runs


def check_round(off: dict, on: dict) -> None:
    """Stop unless both arms hold the registered runs, and the runs started in the registered order."""
    tasks = {task for task, _ in off}
    registered = {(task, seed) for task in tasks for seed in SEEDS}
    if len(tasks) != TASKS or set(off) != registered or set(on) != registered:
        raise InputError(
            "a run is missing: each arm needs 24 tasks with the seeds 23, 24 and 25"
        )
    if any(off[key].stratum != on[key].stratum for key in registered):
        raise InputError("the arms disagree on the size group of a task")
    starts = sorted(
        [(run.started, key, "off") for key, run in off.items()]
        + [(run.started, key, "on") for key, run in on.items()]
    )
    if len({started for started, _, _ in starts}) != len(starts):
        raise InputError("two runs have the same start time")
    seeds = [seed for _, (_, seed), _ in starts]
    if seeds != sorted(seeds):
        raise InputError("the runs did not start in the registered order of the seeds")
    for (_, first, first_arm), (_, second, second_arm) in zip(
        starts[::2], starts[1::2]
    ):
        if first != second or (first_arm, second_arm) != PAIR_ORDER[first[1]]:
            raise InputError(
                "the runs did not start in the registered order of the pairs"
            )


def calls_of(runs) -> list:
    return [call for run in runs for request in run.requests for call in request.calls]


def cuts_of(runs) -> list:
    return [call for call in calls_of(runs) if call.before_cut is not None]


def repair_calls(request: Request) -> list:
    """The engine calls that the endpoint made after the first cut of a client request."""
    for index, call in enumerate(request.calls):
        if call.before_cut is not None:
            return request.calls[index + 1 :]
    return []


def repair_result(request: Request, call: Call) -> str:
    if call.before_cut is not None:
        return "second cut"
    if call is request.calls[-1] and not request.got_cut_text:
        return "delivered"
    return "not delivered"


def saved_tokens(runs) -> int:
    """The tokens of the full replies after each cut."""
    return sum(call.generated - call.before_cut for call in cuts_of(runs))


def net_saved_tokens(runs) -> int:
    """The saved tokens of the cut calls minus the completion tokens of the loop repair calls."""
    repairs = [
        call
        for run in runs
        for request in run.requests
        for call in repair_calls(request)
    ]
    return saved_tokens(runs) - sum(call.generated for call in repairs)


def print_arms(arms: dict) -> None:
    table_header(
        [
            "Arm",
            "Runs",
            "Delivered",
            *(f"Delivered, {stratum}" for stratum in STRATA),
            "Generated tokens",
            "Generated tokens without the tokens after each cut",
            "Runs at the token limit with a cut",
        ]
    )
    for arm, runs in arms.items():
        runs = list(runs.values())
        by_stratum = [
            sum(r.delivered for r in runs if r.stratum == stratum) for stratum in STRATA
        ]
        generated = sum(r.generated for r in runs)
        # In the off arm no reply was cut, so the two last columns have a value only for the on arm.
        without, at_limit = "n/a", "n/a"
        if arm == "on":
            without = generated - saved_tokens(runs)
            at_limit = sum(r.stop == TOKEN_LIMIT and bool(cuts_of([r])) for r in runs)
        table_row(
            [
                arm,
                len(runs),
                sum(r.delivered for r in runs),
                *by_stratum,
                generated,
                without,
                at_limit,
            ]
        )


def print_fires(arms: dict) -> None:
    """The cut calls of the on arm, and the same check done offline on the replies of the off arm."""
    print()
    table_header(
        [
            "Arm",
            "Engine calls for requests with tools",
            "Calls where the check fires",
            "Full reply ended by itself",
            "Full reply ended at the output limit",
            "Other end",
        ]
    )
    for arm, runs in arms.items():
        ends = [call.finish for call in cuts_of(runs.values())]
        by_itself = sum(end in ("stop", "tool_calls") for end in ends)
        at_limit = ends.count("length")
        table_row(
            [
                arm,
                len(calls_of(runs.values())),
                len(ends),
                by_itself,
                at_limit,
                len(ends) - by_itself - at_limit,
            ]
        )


def print_repairs(on: dict) -> None:
    cut_requests = [
        request
        for run in on.values()
        for request in run.requests
        if any(call.before_cut is not None for call in request.calls)
    ]
    results = [
        repair_result(request, call)
        for request in cut_requests
        for call in repair_calls(request)
    ]
    print()
    table_header(
        [
            "Client requests with a cut",
            "Loop repair calls",
            "Repair delivered",
            "Second cut",
            "Repair not delivered",
            "Requests where the client got the cut text",
        ]
    )
    table_row(
        [
            len(cut_requests),
            len(results),
            results.count("delivered"),
            results.count("second cut"),
            results.count("not delivered"),
            sum(request.got_cut_text for request in cut_requests),
        ]
    )


def compare(off_folder: Path, on_folder: Path) -> str:
    """Print the tables and return the registered result."""
    reference = {
        "suite_sha256": SUITE,
        "model": "default",
        "context_tokens": 32768,
        "output_tokens": 4096,
    }
    arms = {
        "off": read_arm(off_folder, reference),
        "on": read_arm(on_folder, reference),
    }
    off, on = arms["off"], arms["on"]
    print(
        f"Engine calls read: off {sum(r.engine_calls for r in off.values())}, "
        f"on {sum(r.engine_calls for r in on.values())}\n"
    )
    check_round(off, on)
    print_arms(arms)
    print_fires(arms)
    print_repairs(on)

    print()
    table_header(
        [
            "Task",
            "Size",
            "Seconds off",
            "Seconds on",
            "Delivered runs, on minus off",
            "Net saved tokens",
        ]
    )
    delivery, net = [], []
    for number, task in enumerate(sorted({task for task, _ in off}), start=1):
        off_runs = [off[task, seed] for seed in SEEDS]
        on_runs = [on[task, seed] for seed in SEEDS]
        delivery.append(
            sum(r.delivered for r in on_runs) - sum(r.delivered for r in off_runs)
        )
        net.append(net_saved_tokens(on_runs))
        table_row(
            [
                number,
                on_runs[0].stratum,
                round(sum(r.wall_s for r in off_runs), 1),
                round(sum(r.wall_s for r in on_runs), 1),
                delivery[-1],
                net[-1],
            ]
        )

    below = sign_test(-d for d in delivery)
    above = sign_test(delivery)
    saving = sign_test(net)
    print(f"\nDelivery: on below off (p) = {below}, on above off (p) = {above}")
    print(f"Net saved tokens: sum {sum(net)}, above zero by chance (p) = {saving}")
    if below <= SIGNIFICANCE:
        return "HARM"
    return "GAIN" if saving <= SIGNIFICANCE else "NO DIFFERENCE"


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "off", type=Path, help="the output folder of the arm with the switch off"
    )
    parser.add_argument(
        "on", type=Path, help="the output folder of the arm with the switch on"
    )
    args = parser.parse_args(argv)
    try:
        result = compare(args.off, args.on)
    except InputError as error:
        print(f"NO RESULT: {error}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, AttributeError):
        print("NO RESULT: invalid field in a run or request record", file=sys.stderr)
        return 2
    print(f"\nResult: {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
