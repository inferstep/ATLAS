"""Count how often the early rule of the candidate step fires on stored changes, and if the change is wrong then.

docs/reports/4.0/early-rule-count.md registers the rules. TestEarlyRuleReplay in services/proxy/internal/candidates
makes the file of the changes. That test is only under the tag research/4.0/candidate-step.
The output holds totals only, because the records are private.

    early_rule_count.py rule CHANGES RULE_RESULT
    early_rule_count.py states RULE_RESULT LEVEL1 MASKING_ON MASKING_OFF NEW_TASKS
"""
import argparse
import contextlib
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "v3-service"))
sys.path.insert(0, str(ROOT / "scripts" / "eval"))

os.environ["ATLAS_V3_TELEMETRY_DIR"] = "off"  # the service then keeps no file of a private change
for upstream in ("ATLAS_INFERENCE_URL", "ATLAS_LENS_URL", "ATLAS_SANDBOX_URL"):
    os.environ[upstream] = "http://127.0.0.1:9"  # nothing answers there, so no request leaves this program

import adapters
from grading import FAIL, PASS, GraderState, final_workspace_state
from phase0_compare import delivered, read_jsonl
from pipeline import V3PipelineService, _build_problem_from_request

# The groups of the changes, in the order of the page.
NO_REQUEST = "a, no V3 request"
TURN = "b, after a failed check"
NOT_PYTHON = "c, first reply, not Python"
NOT_HARD = "d, first reply, Python, not hard"
FIRES = "e, hard first reply: the rule fires"
GROUPS = (NO_REQUEST, TURN, NOT_PYTHON, NOT_HARD, FIRES)

# The reasons of a hard reply, in the order in which the service looks for them.
LOST_NAME = "lost top-level name"
PARSE = "parse check"
KNOWN_ERROR = "known input or screen error"
NAME_CHECK = "name check"
REASONS = (LOST_NAME, PARSE, KNOWN_ERROR, NAME_CHECK)

# Each input with the SHA-256 of its runs.jsonl.
INPUTS = {
    "level1": "592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7",
    "masking_on": "02474382f7c983aeabb5b63a9da51786f2ffd49a44ed2b7eb833f775f704c79b",
    "masking_off": "e14f4e0e3534de4d026cf262222b22da68f347de94f5fd6fd244b6ce8e027a02",
    "new_tasks": "e136ac0fdd5a3089f614e683c888770c686a1923bf86928a0010dda9d4a634e9",
}
DECIDING_INPUTS = ("level1", "new_tasks")

# An input shows percentages only when the rule fires on this many changes, in this many tasks.
MIN_CHANGES, MIN_TASKS = 10, 4


class CountError(Exception):
    """A fault that stops the count. Its text holds no private data."""


# --- The command rule ---------------------------------------------------------


def refuse_model_call(*_args, **_kwargs):
    raise adapters.BudgetExhausted("the count makes no model call")


def service_events(request):
    """The events of the V3 service for one request, as services/v3-service/main.py runs it.
    Each model call is an error."""
    events = []

    def keep_event(stage, detail="", **data):
        events.append((stage, detail, data))

    context = request.get("project_context", {})
    problem = _build_problem_from_request(request["file_path"], request["baseline_code"], context,
                                          "", "", [], request.get("user_message", ""))
    with mock.patch.object(adapters.LLMAdapter, "_send", refuse_model_call), \
            contextlib.redirect_stdout(None):
        V3PipelineService().run(
            problem=problem, task_id="early-rule-count", progress_callback=keep_event, files=dict(context),
            file_path=request["file_path"], baseline_code=request["baseline_code"],
            stages=request.get("stages"), first_reply=request["first_reply"], limits=request.get("limits"))
    return events


def early_rule(request):
    """The group of a first_reply request, and the reason when the rule fires."""
    events = service_events(request)
    stages = [stage for stage, _, _ in events]
    if "phase2_allocated" not in stages:
        raise CountError("the service did not reach its early rule")
    allocated = stages.index("phase2_allocated")
    hard = events[allocated][2]["reason"] != "the first reply is not hard"
    if hard != ("llm_start" in stages):
        raise CountError("the model calls of the service do not agree with its early rule")

    # The later events are about the next candidates.
    checks = {stage: detail for stage, detail, _ in events[:allocated]}
    if checks.get("smoke_check") == "parse check: not_checked":
        if hard:
            raise CountError("the rule fires for a file that is not Python")
        return NOT_PYTHON, None
    if not hard:
        return NOT_HARD, None
    if "role_check" in checks:
        return FIRES, LOST_NAME
    if checks["smoke_check"] == "parse check: failed":
        return FIRES, PARSE
    if "interactive_lint" in checks:
        return FIRES, KNOWN_ERROR
    return FIRES, NAME_CHECK


def group_of(request):
    """The group of one change, and the reason when the rule fires."""
    if request is None:
        return NO_REQUEST, None
    if "turn" in request:
        return TURN, None
    return early_rule(request)


def require_name_checks():
    """Stop when the name checks cannot run: without their parser they refuse no reply and give no error."""
    reply = {"code": "print(total_of([1, 2]))\n", "gates_passed": True}
    if early_rule({"file_path": "total.py", "baseline_code": "", "first_reply": reply}) != (FIRES, NAME_CHECK):
        raise CountError("the name checks of the service do not run here")


def write_rule_result(changes_path, result_path):
    """Write the group and the reason of each change. The result holds no text of a record."""
    require_name_checks()
    with result_path.open("x", encoding="utf-8") as result:
        for change in read_jsonl(changes_path, "file of the changes"):
            group, reason = group_of(change["v3_request"])
            row = {name: change[name] for name in ("input", "run", "request", "first")}
            result.write(json.dumps({**row, "group": group, "reason": reason}) + "\n")


# --- The command states -------------------------------------------------------


def add_states(changes, name, folder, runs_sha):
    """The runs of one input. Each of its changes gets its task and the state of the hidden check after it."""
    manifest = folder / "runs.jsonl"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != runs_sha:
        raise CountError(f"{name}: runs.jsonl is not the registered file")
    runs = read_jsonl(manifest, "runs.jsonl")
    for number, run in enumerate(runs, start=1):
        of_run = [c for c in changes if c["input"] == name and c["run"] == number]
        records = {r["request"]: r for r in read_jsonl(folder / run["requests_file"], "request file")
                   if r["kind"] == "work"}
        for change in of_run:
            grade = records[change["request"]].get("grade") or {}
            change.update(task=run["task"], outcome=grade.get("outcome"), check=grade.get("check"))
        run["groups"] = {c["group"] for c in of_run}
    return runs


def size(changes):
    """The number of changes, with their runs and different tasks."""
    runs = {(c["input"], c["run"]) for c in changes}
    return f"{len(changes)} ({len(runs)}, {len({c['task'] for c in changes})})"


def print_groups(changes):
    """The groups and the reasons, for first and later changes apart."""
    print("\n| Group | First changes | Later changes | All changes |\n| --- | ---: | ---: | ---: |")
    first = [c for c in changes if c["first"]]
    later = [c for c in changes if not c["first"]]
    for group in GROUPS:
        print(f"| {group} |", " | ".join(size([c for c in part if c["group"] == group])
                                         for part in (first, later, changes)), "|")
    for reason in REASONS:
        print(f"| e, by reason: {reason} |", " | ".join(size([c for c in part if c["reason"] == reason])
                                                       for part in (first, later, changes)), "|")
    print(f"| Sum of a to e | {size(first)} | {size(later)} | {size(changes)} |")


def share(part, whole, with_percentage):
    text = f"{len(part)} of {len(whole)}"
    return f"{text} ({100 * len(part) / len(whole):.1f} %)" if with_percentage and whole else text


def print_states(changes, definition, with_percentage):
    """The state after the changes by one definition of wrong, when the rule fires and when it does not."""
    print(f"\nState by `{definition}`:\n")
    print("| Number | First changes | Later changes | All changes |\n| --- | ---: | ---: | ---: |")
    rows = {}
    for part in ([c for c in changes if c["first"]], [c for c in changes if not c["first"]], changes):
        known = [c for c in part if c[definition] in (PASS, FAIL)]
        wrong = [c for c in known if c[definition] != PASS]
        fires = [c for c in known if c["group"] == FIRES]
        fires_wrong = [c for c in wrong if c["group"] == FIRES]
        for name, value in {
            "The rule fires, wrong": size(fires_wrong),
            "The rule fires, not wrong": size([c for c in fires if c not in fires_wrong]),
            "The rule does not fire, wrong": size([c for c in wrong if c not in fires_wrong]),
            "The rule does not fire, not wrong": size([c for c in known if c not in wrong and c not in fires]),
            "No conclusive state": size([c for c in part if c not in known]),
            "Wrong, of all changes (baseline)": share(wrong, known, with_percentage),
            "Wrong, of the changes on which the rule fires": share(fires_wrong, fires, with_percentage),
            "The rule fires, of all wrong changes": share(fires_wrong, wrong, with_percentage),
        }.items():
            rows.setdefault(name, []).append(value)
    for name, values in rows.items():
        print(f"| {name} |", " | ".join(values), "|")


def failed_at_the_end(run):
    """True for a lost run with the status ok whose hidden tests fail at the end."""
    return not delivered(run) and run["status"] == "ok" and final_workspace_state(run) == GraderState.FAIL


def tasks_with(runs, *groups):
    """The number of different tasks of the runs that have a change in one of the groups."""
    return len({run["task"] for run in runs if run["groups"].intersection(groups)})


def print_states_result(result_path, folders):
    """The totals of each input, then the deciding number N and the numbers beside it."""
    changes = read_jsonl(result_path, "result of the command rule")
    runs = {}
    for (name, runs_sha), folder in zip(INPUTS.items(), folders, strict=True):
        runs[name] = add_states(changes, name, folder, runs_sha)

    print("A cell `3 (2, 1)` is 3 changes in 2 runs of 1 task.")
    for name in INPUTS:
        of_input = [c for c in changes if c["input"] == name]
        fires = [c for c in of_input if c["group"] == FIRES]
        with_percentage = len(fires) >= MIN_CHANGES and len({c["task"] for c in fires}) >= MIN_TASKS
        ends = Counter("delivered" if delivered(run) else "lost" for run in runs[name])
        print(f"\n## {name}\n\n{len(runs[name])} runs of {len({run['task'] for run in runs[name]})} tasks: "
              f"{ends['delivered']} delivered, {ends['lost']} lost, "
              f"{sum(map(failed_at_the_end, runs[name]))} lost with failed hidden tests at the end.")
        print_groups(of_input)
        for definition in ("outcome", "check"):
            print_states(of_input, definition, with_percentage)

    print("\n## Lost runs\n\n| Number of different tasks | Level 1 and new tasks | All inputs |\n| --- | ---: | ---: |")
    both = [run for name in DECIDING_INPUTS for run in runs[name]]
    every = [run for of_input in runs.values() for run in of_input]
    failed = [[run for run in part if failed_at_the_end(run)] for part in (both, every)]
    lost = [[run for run in part if not delivered(run)] for part in (both, every)]
    print("| N: the rule fires in a lost run with failed hidden tests |",
          " | ".join(str(tasks_with(part, FIRES)) for part in failed), "|")
    print("| The rule fires in any lost run |", " | ".join(str(tasks_with(part, FIRES)) for part in lost), "|")
    print("| Group b or group e in any lost run |",
          " | ".join(str(tasks_with(part, TURN, FIRES)) for part in lost), "|")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    rule = commands.add_parser("rule", help="ask the V3 service which changes are hard")
    rule.add_argument("changes", type=Path)
    rule.add_argument("result", type=Path)
    states = commands.add_parser("states", help="join the result with the hidden-check states and print totals")
    states.add_argument("result", type=Path)
    states.add_argument("folders", type=Path, nargs=len(INPUTS), metavar="FOLDER")
    args = parser.parse_args()
    if args.command == "rule":
        write_rule_result(args.changes, args.result)
    else:
        print_states_result(args.result, args.folders)


if __name__ == "__main__":
    main()
