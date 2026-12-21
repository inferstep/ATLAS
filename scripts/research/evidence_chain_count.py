"""Count the client test evidence of stored bare runs, turn by turn. It prints counts only.

docs/reports/4.0/evidence-chain.md defines each term and holds the result.
The classes C1 to C6 come from the private blind classifier (coverage_v4.py and classify_blind.py), which
runs pytest on each starting workspace. So run this in the client image, with Python 3.13 and pytest.

Usage: python3 evidence_chain_count.py RUNS_FOLDER CLASSIFIER_FOLDER SUITE_FOLDER
"""
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import client_fact_rules as rules
import client_results as p0

MEANINGFUL = {"C2", "C3a", "C4"}
SUMMARY_KINDS = {"summary request", "summary retry"}
OTHER_CLIENT_ROWS = ("The previous response was interrupted", "<system-update>")
NO_COLLECTED_TEST = re.compile(
    r"collected 0 items|no tests ran|Ran 0 tests|No module named pytest|command not found|"
    r"ERROR collecting|errors? during collection", re.I)
EXIT_ERROR = re.compile(r"(?:^|\n)Exit code: [1-9]\d*\s*\Z")
# The first alternatives take the text that does not split a command line: here-documents, quotes, redirections and &&.
SHELL_PART = re.compile(
    r"""<<-?\s*(['"]?)(?P<end>\w+)\1.*?\n\s*(?P=end)\b|'[^']*'|"(?:\\.|[^"\\])*"|[<>]&|&>|&&|"""
    r"""(?P<split>\|\||[;|&\n])""", re.S)


@dataclass
class Test:
    call_class: str  # C1 to C6, or "" when the classifier gives no class.
    collected: bool
    failed: bool  # A non-zero exit status that belongs to the test.


@dataclass
class Turn:
    changed: bool = False
    tests: list = field(default_factory=list)
    after_change: list = field(default_factory=list)  # The tests since the last applied change.
    failed_check: bool = False
    claim: bool = False


def last_command(command):
    """Give the part of a command line that sets its exit status."""
    command = command.strip()
    start = 0
    for part in SHELL_PART.finditer(command):
        if part["split"]:
            start = part.end()
    return command[start:]


def read_test(command, text, call_class):
    """Give the test result of a shell call, or None when the command is not a test."""
    if not rules.test_sign(command, text):
        return None
    collected = call_class != "C6" and not NO_COLLECTED_TEST.search(text)
    own_status = bool(rules.test_sign(last_command(command), text))
    return Test(call_class, collected, bool(EXIT_ERROR.search(text)) and own_status)


def row_kind(text):
    return "client row" if text.startswith(OTHER_CLIENT_ROWS) else p0.user_kind(text)


def last_user_rows(messages):
    """Give the user rows after the last assistant or tool row."""
    rows = []
    for message in reversed(messages):
        if message["role"] != "user":
            break
        rows.insert(0, message["content"])
    return rows


def add_result(turn, row, call_class):
    if row.tool in ("write", "edit") and p0.succeeded(row.tool, row.text):
        turn.changed = True
        turn.after_change = []
    elif row.tool == "shell":
        test = read_test(rules.command_text(row.args), row.text, call_class)
        if test:
            turn.tests.append(test)
            turn.after_change.append(test)
            turn.failed_check |= turn.changed and test.collected and test.failed


def read_turns(requests, classes):
    """Split the work requests of one run into turns. classes maps a tool call identifier to its class."""
    turns, seen, last_typed = [], set(), []
    for request in requests:
        messages = request["body"]["messages"]
        # The results in a request belong to the turn before its new typed message.
        for call_id, row in rules.message_rows(messages, {}):
            if call_id not in seen:
                seen.add(call_id)
                add_result(turns[-1], row, classes.get(call_id, ""))
        user_rows = last_user_rows(messages)
        typed = [text for text in user_rows if row_kind(text) == "user"]
        if typed and typed != last_typed:
            turns.append(Turn())
            last_typed = typed
        if any(row_kind(text) in SUMMARY_KINDS for text in user_rows):
            continue
        turns[-1].claim = (turns[-1].changed and request.get("finish_reason") == "stop"
                           and not p0.reply_calls(request["reply"]))
    return turns


def meaningful(tests):
    return any(test.call_class in MEANINGFUL for test in tests)


def before_first_claim(turns):
    """Give the test results of a run up to its first completion claim, or all when it has no claim."""
    tests = []
    for turn in turns:
        tests += turn.tests
        if turn.claim:
            break
    return tests


def count_run(turns):
    changed = [turn for turn in turns if turn.changed]
    claims = [turn for turn in turns if turn.claim]
    tests = [test for turn in turns for test in turn.tests]
    return Counter({
        "runs": 1,
        "runs with no completion claim": not claims,
        "runs with a meaningful result before the first claim": meaningful(before_first_claim(turns)),
        "runs with a failed check": any(turn.failed_check for turn in turns),
        "turns": len(turns),
        "turns with a change": len(changed),
        "turns with a change, no test command after the last change": sum(not turn.after_change for turn in changed),
        "turns with a change, a collected test after the last change":
            sum(any(test.collected for test in turn.after_change) for turn in changed),
        "turns with a failed check": sum(turn.failed_check for turn in turns),
        "claims": len(claims),
        "claims after a meaningful result": sum(meaningful(turn.after_change) for turn in claims),
        "claims after a collected test": sum(any(test.collected for test in turn.after_change) for turn in claims),
        "test results": len(tests),
        "test results with no collected test": sum(not test.collected for test in tests),
        "test results with no class": sum(not test.call_class for test in tests),
    })


def main():
    runs_folder, classifier_folder, suite = (Path(folder) for folder in sys.argv[1:4])
    sys.path.insert(0, str(classifier_folder))
    import coverage_v4  # The private classifier. Its reader drops each field of a hidden check.
    blind = coverage_v4.cb

    v4_tasks = set(coverage_v4.V4_FORM)
    specs = blind.build_task_specs(suite, set(), v4_tasks)
    totals = Counter()
    for line in (runs_folder / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        run = blind.load_json_blind(line)
        records = [blind.load_json_blind(record)
                   for record in (runs_folder / run["requests_file"]).read_text(encoding="utf-8").splitlines()]
        observations = coverage_v4.test_observations(run, records, specs[run["task"]], any_exit_status=True)
        classes = {seen["tool_call_id"]: seen["class"] for seen in observations}
        # A request that the harness refused has no status and no reply.
        requests = [record for record in records if record["kind"] == "work" and "status" in record]
        turns = read_turns(requests, classes)
        totals.update(count_run(turns))
        totals["runs with another number of turns than sent messages"] += len(turns) != run["messages_sent"]
        totals["test results of the classifier"] += len(classes)
    print(json.dumps(totals, indent=1))


if __name__ == "__main__":
    main()
