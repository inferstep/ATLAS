"""Give the numbers of the integrated round of the evidence chain, for one arm or for a base arm and a chain arm.

docs/reports/4.0/evidence-chain.md, section "What the integrated round reports", defines the numbers (a) to (h).
The classes of the test results come from the private blind classifier, which runs pytest on each starting
workspace. So run this in the client image, with Python 3.13 and pytest. The log is the log of the endpoint of the arm.

Usage: python3 evidence_chain_round.py CLASSIFIER_FOLDER SUITE_FOLDER BASE_FOLDER [--base-log LOG]
           [--chain-folder FOLDER --chain-log LOG] [--sources]
--sources prints only how many runs or records have the field of each number. It prints no number and no grade.
"""
import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "eval"))

import client_fact_rules as rules
import client_results as p0
import evidence_chain_count as chain
from evidence_chain_early_check import prompt_tokens_read, remove_variables
from phase0_compare import delivered

V3_HEADER = "x-atlas-v3-invocation-id"
NOTE = re.compile(r"(?:^|\n\n)ATLAS note: changed files: [^\n]*\Z")
NO_TEST_IN_NOTE = "No test command was recognized after the last change."
LOG_FIELD = re.compile(r'(\w+)=("(?:\\.|[^"\\])*"|\S*)')
NO_RESULT = ("service_failed", "client_left")  # The endpoint got no result from V3, so its log line has no usage.


@dataclass
class Run:
    row: dict      # its line in runs.jsonl
    records: list  # its request records, with no variable before a program name in the client requests
    turns: list    # the turns of evidence_chain_count.py


def read_runs(folder, classifier, specs):
    """Read each run of an arm. The classifier gets no grade, because its reader drops the grades."""
    runs = []
    for line in (folder / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["task"] not in specs:
            sys.exit(f"the task {row['task']} has no class definition")
        lines = (folder / row["requests_file"]).read_text(encoding="utf-8").splitlines()
        blind_records = [classifier.cb.load_json_blind(record) for record in lines]
        observations = classifier.test_observations(
            classifier.cb.load_json_blind(line), blind_records, specs[row["task"]], any_exit_status=True)
        classes = {seen["tool_call_id"]: seen["class"] for seen in observations}
        records = [json.loads(record) for record in lines]
        requests = client_requests(records)
        remove_variables(requests)
        runs.append(Run(row, records, chain.read_turns(requests, classes)))
    return runs


def client_requests(records):
    """Give the work requests with a reply. A request that the harness refused has no status."""
    return [record for record in records if record["kind"] == "work" and "status" in record]


def model_calls(run):
    """Give the model calls with a full reply: the calls of the endpoint, or of the client when there is no endpoint."""
    kind = "engine_call" if run.row["engine_door"] else "work"
    return [record for record in run.records if record["kind"] == kind and record.get("status") == 200]


def from_v3(record):
    return any(name.lower() == V3_HEADER for name in record["headers"])


def starts_test(record, results):
    """Tell if the reply of a model call starts a test command. results holds the text of each tool result."""
    calls = {}
    for choice, message in p0.reply_messages(record["reply"]):
        p0.add_calls(choice, message, calls)
    # remove_variables reads the calls of a message.
    message = {"tool_calls": [call for call in calls.values() if call["function"]["name"] == "shell"]}
    remove_variables([{"body": {"messages": [message]}}])
    return any(rules.test_sign(rules.command_text(p0.arguments(call)), results.get(call["id"], ""))
               for call in message["tool_calls"])


def check_tokens(run):
    """Give the generated tokens of the model calls that start a test command. A call of V3 counts as a repair."""
    results = {message["tool_call_id"]: message["content"] for request in client_requests(run.records)
               for message in request["body"]["messages"] if message["role"] == "tool"}
    tokens = 0
    for record in model_calls(run):
        if not from_v3(record) and starts_test(record, results):
            if record.get("completion_tokens") is None:
                sys.exit(f"{run.row['run']}, request {record['request']}: the model call has no completion_tokens")
            tokens += record["completion_tokens"]
    return tokens


def read_log(path):
    """Give the fields of each log line of the endpoint about a block, a note or a repair."""
    lines = []
    for text in path.read_text(encoding="utf-8").splitlines():
        fields = {name: value.strip('"') for name, value in LOG_FIELD.findall(text)}
        if " candidate request " in text:
            fields["stage"] = "repair"
        if fields.get("stage") in ("repair", "work_state", "completion_note"):
            lines.append(fields)
    return lines


def join_log(runs, log):
    """Give (run, request record, log line) for each log line of a request of these runs."""
    requests = {}
    for run in runs:
        for record in client_requests(run.records):
            if record["status"] == 200 and "request_id" not in record:
                sys.exit(f"{run.row['run']}, request {record['request']}: the record has no request_id, "
                         "so no log line can be joined to it")
            requests[record.get("request_id")] = run, record
    return [(*requests[line["request_id"]], line) for line in log if line["request_id"] in requests]


def last_note(run):
    """Give the last completion note that the client got, or "" when it got none."""
    for request in reversed(client_requests(run.records)):
        text = "".join(message.get("content") or "" for _, message in p0.reply_messages(request["reply"])
                       ) if request["status"] == 200 else ""
        if note := NOTE.search(text):
            return note[0]
    return ""


def checks_around(record):
    """Give the outcome of the hidden check before the reply and after its actions, or None when one is not known."""
    outcomes = [record.get(name, {}).get("outcome") for name in ("observed", "grade")]
    return outcomes if set(outcomes) <= {"pass", "fail"} else None


def count_arm(runs, joined):
    """Give each number of one arm. joined is None when the arm has no log: its numbers of the log are missing."""
    totals = sum((chain.count_run(run.turns) for run in runs), Counter())
    not_delivered = [run for run in runs if not delivered(run.row)]
    notes = [last_note(run) for run in runs if delivered(run.row)]
    counts = {
        "runs": len(runs),
        "(a) runs with a meaningful result before the first claim": int(totals["runs with a meaningful result before the first claim"]),
        "(b) test results": totals["test results"],
        "(b) test results with no collected test": totals["test results with no collected test"],
        "test results with no class, not meaningful": totals["test results with no class"],
        "(c) generated tokens of the model calls that start a test": sum(check_tokens(run) for run in runs),
        "(d) prompt tokens that the engine read": sum(
            prompt_tokens_read(record["reply"]) for run in runs for record in model_calls(run)),
        "(d) of these, in calls with no tools, for example for a title": sum(
            prompt_tokens_read(record["reply"]) for run in runs for record in model_calls(run)
            if not record["body"].get("tools") and not from_v3(record)),
        "(g) runs not delivered": len(not_delivered),
        "(g) turns with a failed check in these runs": sum(turn.failed_check for run in not_delivered for turn in run.turns),
        "(h) delivered runs with a completion note": sum(note != "" for note in notes),
        "(h) of these, the last note says that no test was recognized": sum(note.endswith(NO_TEST_IN_NOTE) for note in notes),
    }
    repairs = [(record, line) for _, record, line in joined or [] if line["stage"] == "repair"]
    # shortcut: two repairs of one request have the same two hidden checks, split them when one request has both.
    checks = [checks_around(record) for record, line in repairs if line["outcome"] == "replaced"]
    from_log = {
        "(c) generated tokens of the repairs": sum(int(line["usage"]) for _, line in repairs if line["outcome"] not in NO_RESULT),
        "(c) repairs whose generated tokens are not known": sum(line["outcome"] in NO_RESULT for _, line in repairs),
        "(f) repairs that replaced a change": len(checks),
        "(f) of these, the hidden check passed before and failed after": checks.count(["pass", "fail"]),
        "(f) of these, a hidden check is not known": checks.count(None),
    }
    return counts | (from_log if joined is not None else dict.fromkeys(from_log, "missing"))


def count_pairs(base, chain_runs, joined):
    """Compare the runs with the same task and seed. joined is None when the chain arm has no log."""
    by_pair = {(run.row["task"], run.row["seed"]): run.row for run in base}
    pairs = [(by_pair[run.row["task"], run.row["seed"]], run.row) for run in chain_runs]
    harmed = [on["run"] for off, on in pairs if delivered(off) and not delivered(on)]
    acted = {run.row["run"] for run, _, line in joined or []
             if line["stage"] == "repair" or (line["stage"] == "work_state" and line["outcome"] == "added")}
    return {
        "(e) pairs": len(pairs),
        "(e) harmed pairs: delivered in the base arm only": len(harmed),
        "(e) of these, with a block or a repair in the log":
            "missing" if joined is None else sum(name in acted for name in harmed),
        "(e) opposite pairs: delivered in the chain arm only": sum(delivered(on) and not delivered(off) for off, on in pairs),
    }


def has_timings(record):
    try:
        prompt_tokens_read(record["reply"])
    except ValueError:
        return False
    return True


def count_sources(runs, joined):
    """Give for each number how many runs or records have its field. No line depends on the value of a grade."""
    calls = [record for run in runs for record in model_calls(run)]
    requests = [record for run in runs for record in client_requests(run.records) if record["status"] == 200]
    tests = [test for run in runs for turn in run.turns for test in turn.tests]
    lines = [(record, line) for _, record, line in joined or []]
    repairs = [(record, line) for record, line in lines if line["stage"] == "repair"]
    replaced = [record for record, line in repairs if line["outcome"] == "replaced"]

    def share(items, has_field):
        return f"{sum(map(has_field, items))} of {len(items)}"

    sources = {
        "(a) runs with a client request and a turn": share(runs, lambda run: bool(run.turns)),
        "(b) test results with a class": share(tests, lambda test: test.call_class != ""),
        "(c) model calls with completion_tokens": share(calls, lambda call: call.get("completion_tokens") is not None),
        "(d) model calls with timings.prompt_n": share(calls, has_timings),
        "(d) model calls of V3": sum(map(from_v3, calls)),
        "(e), (g) and (h) runs with a status and a grade": share(runs, lambda run: bool(run.row["status"] and run.row["grade"])),
        "(h) runs with a completion note": share(runs, lambda run: last_note(run) != ""),
    }
    from_log = {
        "(e) and (f) client requests with request_id": share(requests, lambda request: "request_id" in request),
        "(e) blocks in the log, for each outcome": outcomes(line for _, line in lines if line["stage"] == "work_state"),
        "(h) notes in the log": sum(line["stage"] == "completion_note" for _, line in lines),
        "(c) and (f) repairs in the log, for each outcome": outcomes(line for _, line in repairs),
        "(c) repairs with usage": share(repairs, lambda repair: repair[1]["outcome"] not in NO_RESULT and "usage" in repair[1]),
        "(f) replaced repairs with the hidden check before and after": share(replaced, lambda record: checks_around(record) is not None),
    }
    return sources | (from_log if joined is not None else dict.fromkeys(from_log, "missing"))


def outcomes(lines):
    counts = Counter(line["outcome"] for line in lines)
    return ", ".join(f"{name} {count}" for name, count in sorted(counts.items())) or "0"


def print_counts(title, counts):
    print(title)
    for name, value in counts.items():
        print(f"  {name}: {value}")


def load_classifier(folder, suite):
    """Give the private classifier and its class definitions for each task of the suite."""
    sys.path.insert(0, str(folder))
    import coverage_v4 as classifier
    tasks = {task["id"] for task in json.loads((suite / "suite.json").read_text(encoding="utf-8"))["tasks"]}
    v4_tasks = set(classifier.V4_FORM)
    return classifier, classifier.cb.build_task_specs(suite, tasks - v4_tasks, tasks & v4_tasks)


def print_arm(title, runs, log_path, sources):
    """Print the numbers of one arm, or their sources. Give the log lines joined to its runs, or None with no log."""
    if log_path is None:
        joined = None
    else:
        log = read_log(log_path)
        joined = join_log(runs, log)
    print_counts(title, count_sources(runs, joined) if sources else count_arm(runs, joined))
    if joined is not None:
        print(f"  log lines of a request that is in no run: {len(log) - len(joined)}")
    return joined


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("classifier", "suite", "base_folder"):
        parser.add_argument(name, type=Path)
    for name in ("--base-log", "--chain-folder", "--chain-log"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--sources", action="store_true")
    args = parser.parse_args()

    classifier, specs = load_classifier(args.classifier, args.suite)
    base = read_runs(args.base_folder, classifier, specs)
    print_arm("base", base, args.base_log, args.sources)
    if args.chain_folder is None:
        return
    chain_runs = read_runs(args.chain_folder, classifier, specs)
    if {(run.row["task"], run.row["seed"]) for run in base} != {(run.row["task"], run.row["seed"]) for run in chain_runs}:
        sys.exit("the two arms do not hold the same tasks and seeds")
    joined = print_arm("chain", chain_runs, args.chain_log, args.sources)
    if not args.sources:
        print_counts("pairs", count_pairs(base, chain_runs, joined))


if __name__ == "__main__":
    main()
