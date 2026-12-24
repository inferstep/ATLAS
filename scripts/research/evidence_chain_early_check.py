"""Count the early check of the evidence chain: the same runs with the switch off and with the switch on.

docs/reports/4.0/evidence-chain-early-check.md holds the rules and the result. The script reads no grade and prints counts only.

Usage: python3 evidence_chain_early_check.py OFF_FOLDER ON_FOLDER
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import client_results as p0
import evidence_chain_count as chain

CHANGED = "turns with a change"
TESTED = "turns with a change, a collected test after the last change"
SHOWN = ("runs", "turns", CHANGED, TESTED, "turns with a failed check", "runs with a failed check",
         "test results", "test results with no collected test",
         "generated tokens", "engine requests", "prompt tokens read, not from the cache")
# One or more NAME=value words before a program name. The frozen rule does not find `PYTHONPATH=. pytest`.
VARIABLES = re.compile(r"""(^|[;&|(\n]\s*)(?:\w+=(?:'[^']*'|"[^"]*"|[^\s'";&|])*[ \t]+)+""")


def remove_variables(requests):
    """Remove the variables before each program name from the shell commands in the messages."""
    for request in requests:
        for message in request["body"]["messages"]:
            for call in message.get("tool_calls") or []:
                arguments = p0.arguments(call)
                if isinstance(arguments.get("command"), str):
                    arguments["command"] = VARIABLES.sub(r"\1", arguments["command"])
                    call["function"]["arguments"] = json.dumps(arguments)


def prompt_tokens_read(reply):
    """Give the prompt tokens that the engine read for one reply and did not take from its cache."""
    frames = [line[5:].strip() for line in reply.splitlines() if line.startswith("data:")]
    for frame in reversed(frames or [reply]):
        if frame != "[DONE]" and "timings" in (answer := json.loads(frame)):
            return answer["timings"]["prompt_n"]
    raise ValueError("an engine reply has no timings")


def count_records(records):
    """Count one run from its request records."""
    # A request that the harness refused has no status and no reply.
    requests = [record for record in records if record["kind"] == "work" and "status" in record]
    remove_variables(requests)
    counts = chain.count_run(chain.read_turns(requests, {}))
    for record in records:
        # The request for a title has no tools.
        if record["kind"] == "engine_call" and record.get("status") == 200 and record["body"].get("tools"):
            counts["engine requests"] += 1
            counts["prompt tokens read, not from the cache"] += prompt_tokens_read(record["reply"])
    return counts


def count_folder(folder):
    """Count all runs of one position. Give the names of the runs also."""
    totals, names = Counter(), []
    for line in (folder / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        run = json.loads(line)
        lines = (folder / run["requests_file"]).read_text(encoding="utf-8").splitlines()
        totals.update(count_records([json.loads(record) for record in lines]))
        totals["generated tokens"] += run["generated_tokens"]
        names.append(run["run"])
    return totals, sorted(names)


def passes(off, on):
    """The fixed rule: the share with the switch on is 50 % or more, and not lower than the share with the switch off."""
    # Whole numbers, so no rounding decides. A position with no change has no share: on, it fails; off, it sets no limit.
    return on[CHANGED] > 0 and 2 * on[TESTED] >= on[CHANGED] and on[TESTED] * off[CHANGED] >= off[TESTED] * on[CHANGED]


def main():
    off, off_runs = count_folder(Path(sys.argv[1]))
    on, on_runs = count_folder(Path(sys.argv[2]))
    if off_runs != on_runs:
        sys.exit("the two folders do not hold the same runs")
    for name in SHOWN:
        print(f"{name}: off {off[name]}, on {on[name]}")
    print("the check passes" if passes(off, on) else "the check fails")


if __name__ == "__main__":
    main()
