#!/usr/bin/env python3
"""The data file of the timed sample of Terminal-Bench 2.1, and the forecast for the full run.

  terminal_bench_forecast.py data RECORDS CHECKOUT OUT
  terminal_bench_forecast.py forecast DATA

`data` writes one row for each run of the sample: times, model calls, tokens and the reason of the end. It reads no
reward. RECORDS holds:
- jobs/TASK.ARM/: the job folders of Harbor. The time of a run and of its steps comes from there.
- logs/TASK.ARM.log: the debug log of Harbor in UTC. It gives the start and the end of each model call.
- engine.log: the log of the engine with the timestamps of Docker. It gives the tokens of each model call, also of a
  call that Harbor does not count because its reply was cut.
- notes.json: written by hand. {"rental": {...}, "budget": {...}, "faults": {"TASK.ARM": TEXT}}.
CHECKOUT is the checkout of the tasks.

`forecast` prints the forecast by the formula of docs/reports/4.0/public-benchmark-suite.md. It needs only DATA.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from statistics import mean, stdev

from terminal_bench_check import aa_agent_seconds
from verifier_claim_suite import write_json

ARMS = ("bare", "atlas")
SEEDS = 3
SLOTS = 2
RESERVE = 0.10
T_95 = {12: 2.201}  # the 97.5 % point of the t distribution for the 12 tasks of the sample
TRIAL_CALLS = 120
TRIAL_TOKENS = 25_000
CLOCK_TOLERANCE = 3.0  # seconds: the two computers have their own clocks
HALF_SECOND = 0.5  # the client log cuts a time to its whole second, thus the middle of this second is the best estimate


def unix(text: str) -> float:
    """The time of a UTC timestamp. Docker writes nine digits after the point, and Python reads six."""
    return datetime.fromisoformat(re.sub(r"(\.\d{6})\d*Z?$|Z$", r"\1", text) + "+00:00").timestamp()


def client_calls(log: str) -> list:
    """Each model call of one run: [start, end, HTTP status]. A call that the client stopped has no end and status."""
    calls = []
    for line in log.splitlines():
        found = re.match(r"\[(\S+ \S+) - openai\._base_client:\d+ - DEBUG\] "
                         r"(Sending HTTP Request: POST|HTTP Response: POST (\d+))", line)
        if not found:
            continue
        if found[3]:
            calls[-1][1:] = [unix(found[1]) + HALF_SECOND, int(found[3])]
        else:
            calls.append([unix(found[1]) + HALF_SECOND, None, None])
    return calls


def engine_requests(log: str) -> list:
    """Each request that the engine worked on, with its start, its end and its tokens."""
    # A request that is too long for the context gets a task number, but the engine does no work on it.
    refused = set(re.findall(r"send_error: task id = (\d+)", log))
    requests = {}
    for line in log.splitlines():
        found = re.search(r"task (\d+) \| ", line)
        if not found:
            continue
        time = unix(line.split(" ", 1)[0])
        if "processing task" in line:
            requests[found[1]] = {"start": time, "end": None, "input_tokens": 0, "generated_tokens": 0}
        elif tokens := re.search(r"\|\s+eval time =.*/\s*(\d+) tokens|n_gen =\s*(\d+)", line):
            requests[found[1]]["generated_tokens"] = int(tokens[1] or tokens[2])
        elif tokens := re.search(r"stop processing: n_tokens = (\d+)", line):
            request = requests[found[1]]
            request["end"] = time
            # The engine does not count the last generated token in n_tokens.
            request["input_tokens"] = int(tokens[1]) + 1 - request["generated_tokens"]
    return [request for task, request in requests.items() if task not in refused]


def take_request(call: list, requests: list) -> dict:
    """Remove and return the engine request of a client call: the one with the nearest start and end."""
    start, end, _ = call

    def distance(request: dict) -> float:
        return abs(request["start"] - start) + (abs(request["end"] - end) if end else 0)

    nearest = min(requests, key=distance, default=None)
    if nearest is None or distance(nearest) > CLOCK_TOLERANCE:
        raise SystemExit(f"the engine log has no request for the model call at {start}")
    requests.remove(nearest)
    return nearest


def trial_limit_time(requests: list) -> float | None:
    """The time when a run reaches 120 model calls or 25,000 generated tokens. The tokens count evenly over a call."""
    generated = 0
    for number, request in enumerate(requests, start=1):
        left = TRIAL_TOKENS - generated
        if request["generated_tokens"] >= left:
            return request["start"] + (request["end"] - request["start"]) * left / request["generated_tokens"]
        if number == TRIAL_CALLS:
            return request["end"]
        generated += request["generated_tokens"]
    return None


def step_seconds(step: dict | None) -> float:
    if not step or not step["finished_at"]:
        return 0.0
    return unix(step["finished_at"]) - unix(step["started_at"])


def read_result(job: Path) -> dict:
    results = [json.loads(path.read_text()) for path in job.glob("*/result.json")]
    if len(results) != 1:
        raise SystemExit(f"{job} has {len(results)} results, and it must have 1")
    return results[0]


def end_reason(result: dict) -> str:
    if result["exception_info"]:
        return result["exception_info"]["exception_type"]
    episodes = result["agent_result"]["metadata"]["n_episodes"]
    return "episode limit" if episodes >= 250 else "client finished"


def build_row(name: str, records: Path, requests: list, fault: str | None) -> dict:
    """The row of one run. It removes the engine requests of this run from `requests`."""
    result = read_result(records / "jobs" / name)
    calls = client_calls((records / "logs" / f"{name}.log").read_text())
    own = [take_request(call, requests) for call in calls if call[2] in (200, None)]
    agent = step_seconds(result["agent_execution"])
    limit_time = trial_limit_time(own)
    at_limits = agent if limit_time is None else min(agent, limit_time - unix(result["agent_execution"]["started_at"]))
    task, arm = name.rsplit(".", 1)
    return {
        "task": task,
        "arm": arm,
        "started_at": result["started_at"],
        "total_seconds": round(step_seconds(result), 1),
        "setup_seconds": round(step_seconds(result["environment_setup"]) + step_seconds(result["agent_setup"]), 1),
        "agent_seconds": round(agent, 1),
        "agent_seconds_at_trial_limits": round(at_limits, 1),
        "grading_seconds": round(step_seconds(result["verifier"]), 1),
        "model_calls": len(calls),
        "refused_calls": sum(call[2] == 400 for call in calls),
        "input_tokens": sum(request["input_tokens"] for request in own),
        "generated_tokens": sum(request["generated_tokens"] for request in own),
        "end": end_reason(result),
        "fault": fault,
    }


def write_data(records: Path, checkout: Path, out: Path) -> None:
    notes = json.loads((records / "notes.json").read_text())
    requests = engine_requests((records / "engine.log").read_text(errors="replace"))
    names = sorted(path.name for path in (records / "jobs").iterdir())
    rows = [build_row(name, records, requests, notes["faults"].get(name)) for name in names]
    tasks = sorted(path.parent.name for path in checkout.glob("tasks/*/task.toml"))
    for row in rows:
        config = tomllib.loads((checkout / "tasks" / row["task"] / "task.toml").read_text())
        row["task_limit_seconds"] = config["agent"]["timeout_sec"]
    write_json(out, {
        "rental": notes["rental"],
        "budget": notes["budget"],
        "full_set": {"tasks": len(tasks), "agent_limit_seconds": sum(aa_agent_seconds(checkout, t) for t in tasks)},
        "runs": sorted(rows, key=lambda row: row["started_at"]),
    })
    print(f"{len(rows)} runs, {len(requests)} engine requests belong to no run")


def case_seconds(row: dict, case: str) -> float:
    """The time of a run in one case. Only the time of the agent changes."""
    agent = {
        "a": row["agent_seconds_at_trial_limits"],
        "b": row["agent_seconds"],
        "b2": min(row["agent_seconds"], row["task_limit_seconds"]),
    }[case]
    return row["total_seconds"] - row["agent_seconds"] + agent


def pair_seconds(runs: list, case: str) -> list:
    """The time of both arms together for each task."""
    pairs = {}
    for row in runs:
        pairs.setdefault(row["task"], {})[row["arm"]] = case_seconds(row, case)
    for task, pair in pairs.items():
        if set(pair) != set(ARMS):
            raise SystemExit(f"{task} does not have one run in each arm")
    return [sum(pair.values()) for pair in pairs.values()]


def dollars(run_hours: float, rental: dict) -> float:
    return (run_hours * (1 + RESERVE) + rental["setup_hours"]) * rental["dollars_per_hour"]


def answer(low_cost: float, high_cost: float, money: float, proof_run: list) -> str:
    """low_cost is the central value of the forecast, and high_cost is the high end of its interval."""
    if high_cost + max(proof_run) <= money:
        return "fits"
    if low_cost + min(proof_run) > money:
        return "does not fit"
    return "not certain"


def print_forecast(data: dict) -> None:
    runs, rental, budget, full = data["runs"], data["rental"], data["budget"], data["full_set"]
    hours_per_pair_second = full["tasks"] * SEEDS / SLOTS / 3600
    costs = {}
    for case in ("a", "b", "b2"):
        pairs = pair_seconds(runs, case)
        center = mean(pairs)
        margin = T_95[len(pairs)] * stdev(pairs) / len(pairs) ** 0.5
        for name, seconds in (("low end", center - margin), ("central", center), ("high end", center + margin)):
            hours = max(0.0, seconds) * hours_per_pair_second
            costs[case, name] = dollars(hours, rental)
            print(f"case {case}, {name}: {hours:.1f} h of runs, {hours * RESERVE:.1f} h reserve, "
                  f"{rental['setup_hours']:.2f} h setup, {costs[case, name]:.2f} dollars")
    other_seconds = mean(row["total_seconds"] - row["agent_seconds"] for row in runs)
    limit_hours = (full["agent_limit_seconds"] + full["tasks"] * other_seconds) * len(ARMS) * SEEDS / SLOTS / 3600
    print(f"upper limit: {limit_hours:.1f} h of runs, {limit_hours * RESERVE:.1f} h reserve, "
          f"{rental['setup_hours']:.2f} h setup, {dollars(limit_hours, rental):.2f} dollars")
    money = budget["limit_dollars"] - budget["spent_dollars"]
    for seeds, proof_run in budget["proof_run_dollars"].items():
        result = answer(costs["b", "central"], costs["b", "high end"], money, proof_run)
        print(f"proof run with {seeds} seeds: {money - proof_run[1]:.2f} to {money - proof_run[0]:.2f} dollars are left, "
              f"and the full run {result}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    data = commands.add_parser("data", help="write the data file of the sample")
    data.add_argument("records", type=Path)
    data.add_argument("checkout", type=Path)
    data.add_argument("out", type=Path)
    forecast = commands.add_parser("forecast", help="print the forecast for the full run")
    forecast.add_argument("data", type=Path)
    args = parser.parse_args(argv)
    if args.command == "data":
        write_data(args.records, args.checkout, args.out)
    else:
        print_forecast(json.loads(args.data.read_text()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
