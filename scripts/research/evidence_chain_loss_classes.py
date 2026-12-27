"""Split the integrated round of the evidence chain by loss class and by task group. It prints counts only.

docs/reports/4.0/evidence-chain-loss-classes.md defines each term and holds the result.
The classes of the test results come from the private blind classifier, which runs pytest on each starting
workspace. So run this in the client image, with Python 3.13 and pytest.

Usage: python3 evidence_chain_loss_classes.py ROUND CLASSIFIER_FOLDER SUITE_FOLDER
ROUND holds the folders bare, level1 and chain, and the file endpoint-chain.log.
"""
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import client_fact_rules as rules
import client_results as p0
import evidence_chain_count as chain
import evidence_chain_round as chain_round
from grading import GraderState
from phase0_compare import STRATA, measure, table_header, table_row
from status_line_history import STATUS_LINE

LOSS_CLASSES = ERROR, DELIVERED, LIMIT_ON_CORRECT_WORK, FALSE_CLAIM, LIMIT_ON_WRONG_WORK = (
    "error", "delivered", "correct work that a limit ended", "false claim", "limit on wrong work")
LAST_CHECKS = ("none", "no collected test", "failed test", "no class",
               "passed test, meaningful", "passed test, not meaningful")
ACTIONS = ("block", "repair start", "replaced change", "completion note")
HIDDEN_CHECKS = {("fail", "pass"): "failed to passed", ("pass", "fail"): "passed to failed",
                 ("pass", "pass"): "passed both times", ("fail", "fail"): "failed both times", None: "not known"}
PAIRS = {(True, False): "harmed", (False, True): "recovered", (True, True): "delivered in both", (False, False): "in no arm"}
PLACES = AT_ACTION, BEFORE_ACTIONS, NOT_DECIDED = "at an action of the chain", "before each action", "not decided"

# The numbers of docs/reports/4.0/integrated-round-evidence-chain.md for bare, level1 and chain.
PUBLISHED = {
    ERROR: [6, 0, 1], DELIVERED: [190, 198, 201], LIMIT_ON_CORRECT_WORK: [0, 0, 0],
    FALSE_CLAIM: [80, 84, 76], LIMIT_ON_WRONG_WORK: [24, 18, 22],
    "a meaningful result before the first claim": [162, 161, 164], "test results with no class": [24, 17, 106],
    "bare and level1: harmed, recovered": [21, 29], "level1 and chain: harmed, recovered": [14, 17],
    "replaced repairs": [45],
}


@dataclass
class Summary:
    """What the tables need from one run. The request records of the three arms together need too much memory."""
    row: dict
    loss: str
    turns: list
    exchanges: list        # (request identifier, prompt, reply) of each request, with a hash of the two texts
    unclassified: Counter  # the forms of the test results with no class
    meaningful_with_all: bool  # a meaningful result before the first claim, when the classifier selects each test
    actions: set = field(default_factory=set)  # the names from ACTIONS


def loss_class(row, records):
    """Give the first class of the registered calculation that fits the run."""
    run = measure(row, records)
    if run.unverified:
        return ERROR
    if run.delivered:
        return DELIVERED
    if run.grader_state == GraderState.PASS:
        return LIMIT_ON_CORRECT_WORK
    return FALSE_CLAIM if run.false_completion else LIMIT_ON_WRONG_WORK


def after_last_change(turns):
    """Give the test results after the last applied change of the run."""
    tests = []
    for turn in turns:
        tests = list(turn.after_change) if turn.changed else tests + turn.tests
    return tests


def last_check(turns):
    """Name the last test result of a run that the client ended. The last reply of such a run is its last claim."""
    tests = [test for turn in turns for test in turn.tests]
    if not tests:
        return "none"
    last = tests[-1]
    if not last.collected:
        return "no collected test"
    if last.failed:
        return "failed test"
    if not last.call_class:
        return "no class"
    return "passed test, meaningful" if chain.meaningful([last]) else "passed test, not meaningful"


# The test results with no class.

def unclassified_calls(run):
    """Give (command, result text) of each test result with no class."""
    seen, calls = set(), []
    for request in chain_round.client_requests(run.records):
        for call_id, row in rules.message_rows(request["body"]["messages"], {}):
            command = rules.command_text(row.args)
            if call_id not in seen and row.tool == "shell" and chain.read_test(command, row.text, ""):
                calls.append((command, row.text))
            seen.add(call_id)
    # read_turns() walks the same rows in the same order.
    tests = [test for turn in run.turns for test in turn.tests]
    return [call for call, test in zip(calls, tests, strict=True) if not test.call_class]


def command_form(command, text):
    """Name the sign of the frozen test rule, and the place of the test code."""
    if "<<" in command:
        place = "here-document"
    elif " -c " in command:
        place = "inline code"
    else:
        place = "file or program"
    return f"{rules.test_sign(command, text)}, {place}"


def meaningful_with_all_tests(run, commands, classifier, spec):
    """Tell if a meaningful result comes before the first claim when the classifier also selects these commands."""
    blind = classifier.cb.load_json_blind
    select = classifier.cb.is_test_cmd
    classifier.cb.is_test_cmd = lambda command, wide=False: command in commands or select(command, wide)
    try:
        observations = classifier.test_observations(
            blind(json.dumps(run.row)), [blind(json.dumps(record)) for record in run.records], spec, any_exit_status=True)
    finally:
        classifier.cb.is_test_cmd = select
    classes = {seen["tool_call_id"]: seen["class"] for seen in observations}
    turns = chain.read_turns(chain_round.client_requests(run.records), classes)
    return chain.meaningful(chain.before_first_claim(turns))


# The first difference of two runs.

def exchange(request):
    """Give the request identifier, and a hash of what the model read and of what it wrote.
    The hashes leave out the call identifiers, the completion note and the status lines of the endpoint.
    The model does not write them, and a status line can hold a time."""
    prompt = [(message["role"], chain_round.NOTE.sub("", message.get("content") or ""),
               [call["function"] for call in message.get("tool_calls") or []]) for message in request["body"]["messages"]]
    parts = [message for _, message in p0.reply_messages(request["reply"])] if request["status"] == 200 else []
    thinking, content = ("".join(part.get(name) or "" for part in parts) for name in ("reasoning_content", "content"))
    calls = p0.reply_calls(request["reply"]) if parts else []
    reply = STATUS_LINE.sub("", thinking), chain_round.NOTE.sub("", content), calls
    return request.get("request_id"), hash(repr(prompt)), hash(repr(reply))


def first_difference(base, on, acted):
    """Tell where a run of the chain first differs from its pair.
    acted holds the requests that a block or a repair changed."""
    after_action = False
    for (_, base_prompt, base_reply), (request_id, prompt, reply) in zip(base, on):
        if prompt != base_prompt:  # The client does not see the block. So this difference is in a tool result.
            return NOT_DECIDED if after_action else BEFORE_ACTIONS
        if reply != base_reply and request_id in acted:
            return AT_ACTION
        if reply != base_reply:
            return NOT_DECIDED if after_action else BEFORE_ACTIONS
        after_action |= request_id in acted
    return NOT_DECIDED


# The reading of the records.

def summarize(run, classifier, spec):
    calls = unclassified_calls(run)
    commands = {command for command, _ in calls}
    return Summary(run.row, loss_class(run.row, run.records), run.turns,
                   [exchange(request) for request in chain_round.client_requests(run.records)],
                   Counter(command_form(*call) for call in calls),
                   meaningful_with_all_tests(run, commands, classifier, spec))


def read_actions(joined):
    """Give the actions of each run, the requests that a block or a repair changed, and (request, hidden checks) of each
    replaced repair. joined is the result of join_log()."""
    actions, acted, repairs = {}, set(), []
    for run, record, line in joined:
        names = actions.setdefault(run.row["run"], set())
        if line["stage"] == "completion_note":
            names.add("completion note")
        elif line["stage"] == "work_state" and line["outcome"] == "added":
            names.add("block")
            acted.add(line["request_id"])
        elif line["stage"] == "repair":
            names.add("repair start")
            if line["outcome"] == "replaced":
                names.add("replaced change")
                acted.add(line["request_id"])
                repairs.append((line["request_id"], chain_round.checks_around(record)))
    return actions, acted, repairs


def task_groups(summaries, classifier, specs):
    """Give the tasks of each group of the round."""
    rows = {run.row["task"]: run.row for run in summaries}
    groups = {name: {task for task, row in rows.items() if row["stratum"] == name} for name in STRATA}
    groups["session scripts"] = {task for task, row in rows.items() if row["messages"] > 1}
    with_test = {task for task in rows if classifier.starting_test_class(specs[task]) == "C2"}
    new = set(classifier.V4_FORM)
    return groups | {"with a meaningful starting test": with_test, "the others": rows.keys() - with_test,
                     "older": rows.keys() - new, "new": rows.keys() & new}


def compare_pairs(base, on):
    """Give (name from PAIRS, base run, other run) of the runs with the same task and seed."""
    by_pair = {(run.row["task"], run.row["seed"]): run for run in base}
    pairs = [(by_pair[run.row["task"], run.row["seed"]], run) for run in on]
    return [(PAIRS[off.loss == DELIVERED, run.loss == DELIVERED], off, run) for off, run in pairs]


# The tables.

def share(items, holds):
    return f"{sum(map(holds, items))}/{len(items)}"


def check_cells(runs):
    """Give the cells of one row of a check table."""
    changed = [run for run in runs if any(turn.changed for turn in run.turns)]
    cells = [len(runs), sum(not any(turn.claim for turn in run.turns) for run in runs)]
    for tests in ([chain.before_first_claim(run.turns) for run in runs], [after_last_change(run.turns) for run in changed]):
        cells += [share(tests, bool), share(tests, lambda results: any(test.collected for test in results)),
                  share(tests, chain.meaningful)]
    return cells


def print_checks(title, rows):
    print(f"\n### {title}\n")
    table_header(["Runs", "Number", "No claim", "Before the first claim: started", "collected", "meaningful",
                  "After the last change: started", "collected", "meaningful"])
    for name, runs in rows.items():
        table_row([name, *check_cells(runs)])


def print_columns(title, rows, columns):
    """Print a table of counts. columns gives a Counter for each column title."""
    print(f"\n### {title}\n")
    table_header(["", *columns])
    for row in rows:
        table_row([row, *(counts[row] for counts in columns.values())])


def print_actions(runs):
    print("\n### Actions of the chain by loss class\n")
    table_header(["Runs of chain", "Number", *ACTIONS, "none"])
    for loss in LOSS_CLASSES:
        of_class = [run.actions for run in runs if run.loss == loss]
        table_row([loss, len(of_class), *(sum(action in actions for actions in of_class) for action in ACTIONS),
                   sum(not actions for actions in of_class)])


def check_published(arms, repairs):
    """Stop when a total is not the published one."""
    totals = {loss: [sum(run.loss == loss for run in runs) for runs in arms.values()] for loss in LOSS_CLASSES}
    totals["a meaningful result before the first claim"] = [
        sum(chain.meaningful(chain.before_first_claim(run.turns)) for run in runs) for runs in arms.values()]
    totals["test results with no class"] = [sum(run.unclassified.total() for run in runs) for runs in arms.values()]
    for base, on in (("bare", "level1"), ("level1", "chain")):
        names = [name for name, _, _ in compare_pairs(arms[base], arms[on])]
        totals[f"{base} and {on}: harmed, recovered"] = [names.count("harmed"), names.count("recovered")]
    totals["replaced repairs"] = [len(repairs)]
    print_columns("Published totals", totals, {"This count": totals, "Published": PUBLISHED})
    if totals != PUBLISHED:
        sys.exit("a total differs from the published one")


def main():
    round_folder, classifier_folder, suite = (Path(folder) for folder in sys.argv[1:4])
    classifier, specs = chain_round.load_classifier(classifier_folder, suite)
    arms = {}
    for name in ("bare", "level1", "chain"):
        runs = chain_round.read_runs(round_folder / name, classifier, specs)
        arms[name] = [summarize(run, classifier, specs[run.row["task"]]) for run in runs]
    # runs holds the arm chain here.
    log = chain_round.read_log(round_folder / "endpoint-chain.log")
    actions, acted, repairs = read_actions(chain_round.join_log(runs, log))
    for run in arms["chain"]:
        run.actions = actions.get(run.row["run"], set())
    check_published(arms, repairs)

    groups = task_groups(arms["bare"], classifier, specs)
    for name, runs in arms.items():
        print_checks(f"Checks in {name} by loss class",
                     {loss: [run for run in runs if run.loss == loss] for loss in LOSS_CLASSES} | {"all": runs})
        print_checks(f"Checks in {name} by task group",
                     {group: [run for run in runs if run.row["task"] in tasks] for group, tasks in groups.items()})

    forms = {name: sum((run.unclassified for run in runs), Counter()) for name, runs in arms.items()}
    print_columns("Test results with no class", sorted(set().union(*forms.values())), forms)
    for name, runs in arms.items():
        print(f"\n{name}: runs with a meaningful result before the first claim when the classifier selects each test: "
              f"{sum(run.meaningful_with_all for run in runs)}")

    print_actions(arms["chain"])
    print_columns("Hidden check before and after the replaced repairs", HIDDEN_CHECKS.values(),
                  {"Repairs": Counter(HIDDEN_CHECKS[tuple(checks) if checks else None] for _, checks in repairs)})
    print(f"\nRequests with a replaced repair: {len({request_id for request_id, _ in repairs})}")
    print_columns("Last check before a false claim", LAST_CHECKS, {
        name: Counter(last_check(run.turns) for run in runs if run.loss == FALSE_CLAIM) for name, runs in arms.items()})

    places = {place: Counter() for place in PLACES}
    for name, off, on in compare_pairs(arms["level1"], arms["chain"]):
        places[first_difference(off.exchanges, on.exchanges, acted)][name] += 1
    print_columns("First difference of the pairs of level1 and chain", PAIRS.values(), places)


if __name__ == "__main__":
    main()
