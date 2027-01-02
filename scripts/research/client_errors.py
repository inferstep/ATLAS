"""Count the runs that ended with an error, by round, arm, task group and cause. It prints totals only.

It also gives the result of Level 1 against the bare engine with and without the pairs of these runs.
docs/reports/4.0/client-errors-and-arm-parity.md defines each term and holds the results.

Usage: python3 client_errors.py ROUND FOLDER
       python3 client_errors.py GF-1612 FIRST_CALIBRATION SECOND_CALIBRATION
ROUND is a name of ROUNDS, and FOLDER is the unpacked archive of that round. Run it with Python 3.13.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import partial
from multiprocessing import get_context
from pathlib import Path

from client_results import user_kind
from evidence_chain_round import client_requests
from level_1_against_bare import (
    CUT, MEASURES, RATE, add_tasks, bootstrap, interval, longest_cut_sequence, percent, read_call)
from phase0_compare import delivered, read_jsonl, table_header, table_row
from phase0_relay import USAGE_UNKNOWN, gpu_seconds, is_context_refusal

# round -> arm -> folder with the file runs.jsonl
ROUNDS = {
    "GF-895": {"bare": "a", "level1": "b"},
    "GF-1199": {"bare": "records/a", "level1": "records/b"},
    "GF-1437": {"bare": "bare", "level1": "level1", "chain": "chain"},
    "GF-1498": {"bare": "graded/bare", "level1": "graded/off", "layer1": "graded/layer1"},
    "GF-1587": {"bare": "bare", "level1": "level1", "integrated": "integrated"},
}
# (runs, delivered runs, errors) of the published pages
PUBLISHED = {
    ("GF-895", "bare"): (72, 44, 2), ("GF-895", "level1"): (72, 38, 3),
    ("GF-1199", "bare"): (144, 81, 8), ("GF-1199", "level1"): (144, 84, 7),
    ("GF-1437", "bare"): (300, 190, 6), ("GF-1437", "level1"): (300, 198, 0),
    ("GF-1587", "bare"): (236, 153, 7), ("GF-1587", "level1"): (236, 174, 0), ("GF-1587", "integrated"): (236, 179, 1),
}
CUT_REPLIES, SUMMARY_LIMIT, WRONG_SUMMARY = "three cut replies in sequence", "summary at the output limit", "missing or wrong summary"
TOO_LONG, NO_TOKEN_COUNT = "too long request (old harness rule)", "missing token count"
INFRASTRUCTURE, NOT_KNOWN = "infrastructure fault", "not known"
CAUSES = (CUT_REPLIES, SUMMARY_LIMIT, WRONG_SUMMARY, TOO_LONG, NO_TOKEN_COUNT, INFRASTRUCTURE, NOT_KNOWN)
HARNESS_CAUSES = (TOO_LONG, NO_TOKEN_COUNT)
GROUPS = ("short", "medium", "long, one message", "session script")


@dataclass
class Run:
    row: dict
    cause: str         # a name of CAUSES, or "" for a run with no error
    client_ends: list  # how each reply to a work request of the client ended
    gpu_s: float
    generated: Counter = field(default_factory=Counter)  # see generated_tokens

    @property
    def group(self):
        if self.row["messages"] > 1:
            return "session script"
        return "long, one message" if self.row["stratum"] == "long" else self.row["stratum"]


def is_summary_request(request):
    message = request["body"]["messages"][-1]
    return message["role"] == "user" and user_kind(message["content"]) in ("summary request", "summary retry")


def error_cause(row, records):
    """Give the cause of an error from the last request of the client that got a reply."""
    if row["status"] == "ok":
        return ""
    requests = client_requests(records)
    if not requests or requests[-1]["status"] >= 500:
        return INFRASTRUCTURE
    last = requests[-1]
    if is_context_refusal(last["status"], last.get("reply", "")):
        return TOO_LONG
    if row["stop"] == USAGE_UNKNOWN:
        return NO_TOKEN_COUNT
    if not row["error"].startswith("the client exited"):
        return NOT_KNOWN
    if is_summary_request(last):
        return SUMMARY_LIMIT if last["finish_reason"] == CUT else WRONG_SUMMARY
    # The client can make a summary between two cut replies. It does not count the cut replies from zero again.
    ends = [request["finish_reason"] for request in requests if not is_summary_request(request)]
    if ends[-3:] == [CUT] * 3:
        return CUT_REPLIES
    return NOT_KNOWN


def generated_tokens(records):
    """Count the generated tokens of all engine calls, and the engine calls that the output limit cut."""
    found = Counter()
    for call in (read_call(record, ()) for record in records if "call" in record):
        found["all tokens"] += call.generated
        if call.end == CUT:
            tools = "with tools" if call.tools else "no tools"
            found[f"cut calls, {tools}"] += 1
            found[f"cut tokens, {tools}"] += call.generated
    return found


def read_run(folder, row):
    records = read_jsonl(folder / row["requests_file"], "request file")
    client_ends = [request["finish_reason"] for request in client_requests(records)]
    return Run(row, error_cause(row, records), client_ends, gpu_seconds(records), generated_tokens(records))


def read_arm(folder, pool, keep=lambda row: True):
    rows = [row for row in read_jsonl(folder / "runs.jsonl", "runs file") if keep(row)]
    return list(pool.map(partial(read_run, folder), rows, chunksize=8))


def print_errors(title, columns):
    """Print the errors of each column by group and cause. columns gives for each column title its runs."""
    print(f"\n### {title}\n")
    table_header(["Group", "Cause", *columns])
    counts = {name: Counter((run.group, run.cause) for run in runs if run.cause) for name, runs in columns.items()}
    for group in GROUPS:
        for cause in CAUSES:
            cells = [count[group, cause] for count in counts.values()]
            if any(cells):
                table_row([group, cause, *cells])
    table_row(["all", "all", *(count.total() for count in counts.values())])
    table_row(["runs", "", *map(len, columns.values())])


def print_cut_replies(arms):
    """Show the cut replies, also in the runs that did not end with an error."""
    print("\n### Cut replies that the client got\n")
    table_header(["Arm", "Cut replies", "Runs with no cut reply", "Longest sequence 1", "2", "3 or more",
                  "3 or more and no error"])
    for arm, runs in arms.items():
        longest = Counter(min(longest_cut_sequence(run.client_ends), 3) for run in runs)
        survived = sum(longest_cut_sequence(run.client_ends) >= 3 and not run.cause for run in runs)
        table_row([arm, sum(run.client_ends.count(CUT) for run in runs), *(longest[n] for n in range(4)), survived])


def print_generated_tokens(arms):
    """Show how many of the generated tokens are in engine calls that the output limit cut. A title call has no tools."""
    print("\n### Engine calls that the output limit cut, and generated tokens\n")
    names = ("cut calls, with tools", "cut tokens, with tools", "cut calls, no tools", "cut tokens, no tools", "all tokens")
    table_header(["Arm", *names])
    for arm, runs in arms.items():
        table_row([arm, *(sum(run.generated[name] for run in runs) for name in names)])


def task_totals(pairs, affected_counts_as_delivered=False):
    """Give (totals of bare, totals of level1) of each task."""
    tasks = {}
    for bare, level1 in pairs:
        totals = tasks.setdefault(bare.row["task"], [Counter(), Counter()])
        for total, run in zip(totals, (bare, level1)):
            is_delivered = delivered(run.row) or (affected_counts_as_delivered and run is bare and bool(run.cause))
            total.update(runs=1, delivered=int(is_delivered), gpu_s=run.gpu_s)
    return list(tasks.values())


def print_sensitivity(bare, level1):
    """Compare Level 1 with the bare engine for each way to treat the pairs with an error."""
    partner = {(run.row["task"], run.row["seed"]): run for run in level1}
    pairs = [(run, partner[run.row["task"], run.row["seed"]]) for run in bare]
    views = {
        "all pairs (primary)": task_totals(pairs),
        "without the pairs with an error": task_totals([pair for pair in pairs if not any(run.cause for run in pair)]),
        "without the pairs with a harness cause": task_totals(
            [pair for pair in pairs if not any(run.cause in HARNESS_CAUSES for run in pair)]),
        "each bare run with an error counts as delivered": task_totals(pairs, affected_counts_as_delivered=True),
    }
    print("\n### Level 1 against bare\n")
    table_header(["Pairs in the calculation", "Pairs", "Delivered bare", "Delivered level1", "Delivery rate, difference",
                  "95 % interval", RATE, "95 % interval"])
    rate = "Delivery rate, difference"
    for view, tasks in views.items():
        base, new = add_tasks(tasks)
        draws = bootstrap(tasks, [rate, RATE])
        table_row([view, base["runs"], base["delivered"], new["delivered"], percent(MEASURES[rate](base, new)),
                   interval(draws[rate]), percent(MEASURES[RATE](base, new)), interval(draws[RATE])])

    print("\nThe other run of each pair with an error:\n")
    table_header(["Arm with the error", "Cause", "Pairs", "Delivered by the other arm"])
    for arm, side in (("bare", 0), ("level1", 1)):
        affected = [pair for pair in pairs if pair[side].cause]
        for cause in CAUSES:
            others = [pair[1 - side] for pair in affected if pair[side].cause == cause]
            if others:
                table_row([arm, cause, len(others), sum(delivered(run.row) for run in others)])


def read_calibration(first, second, pool):
    """Give the 400 runs of the second calibration. It reuses the short tasks and the session scripts of the first one."""
    runs = read_arm(first / "round", pool, lambda row: row["stratum"] == "short" or row["messages"] > 1)
    return runs + read_arm(second / "long/round", pool) + read_arm(second / "medium/round", pool)


def check_published(name, arms):
    """Stop when a total is not the published one."""
    for arm, runs in arms.items():
        found = len(runs), sum(delivered(run.row) for run in runs), sum(bool(run.cause) for run in runs)
        if found != PUBLISHED.get((name, arm), found):
            sys.exit(f"{name}, {arm}: {found} differs from the published {PUBLISHED[name, arm]}")


def main():
    name, folders = sys.argv[1], [Path(folder) for folder in sys.argv[2:]]
    with ProcessPoolExecutor(3, mp_context=get_context("fork")) as pool:
        if name == "GF-1612":
            runs = read_calibration(*folders, pool)
            main_set = json.loads((folders[1] / "selection/main-set.json").read_text(encoding="utf-8"))
            print_errors(f"Errors of {name}", {
                "all tasks": runs, "main set": [run for run in runs if run.row["task"] in main_set]})
            print_cut_replies({"bare": runs})
            return
        # The runs of GF-1587 with the seed 92 were not in its result.
        arms = {arm: read_arm(folders[0] / folder, pool, lambda row: row["seed"] != 92)
                for arm, folder in ROUNDS[name].items()}
    check_published(name, arms)
    print_errors(f"Errors of {name}", arms)
    print_cut_replies(arms)
    print_generated_tokens(arms)
    print_sensitivity(arms["bare"], arms["level1"])


if __name__ == "__main__":
    main()
