#!/usr/bin/env python3
"""The data file of the check of all tasks of Terminal-Bench 2.1 or 4.1 under the official conditions.

  terminal_bench_check.py CHECKOUT RECORDS OUT

Harbor runs the check on a rented machine, and scripts/eval/README.md gives its commands. This command only reads the
records and writes the file OUT. It starts no container and needs Python 3.11 and git.

CHECKOUT is a checkout of one of the DATASETS at its commit. RECORDS holds:
- jobs/: the job folders of Harbor. The agent `oracle` runs the official solution, and the agent `nop` does nothing.
- images/TASK.json: the output of `docker image inspect` for the image of each task.
- notes.json: written by hand. {"machine": TEXT, "tasks": {TASK: {"cause": TEXT, "correction": TEXT}}} has an entry
  for each task that is excluded or that needed a second try. An excluded task also has "evidence" and "solution".
  A task that needs a graphics card has "cause", "evidence" and "solution".

A note can have only the fields cause, correction, evidence and solution. Each try of a task must have the grading
mode of the task and the same task files.

A task has the status `passed` only when the official solution got reward 1 and the untouched state got reward 0. The
last try of each agent counts. A task that needs a graphics card is `not_run` and has no reward. Each other task is
`excluded`. All tasks stay in the file and in the total.
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from datetime import datetime
from pathlib import Path

from terminal_bench_suite import git
from verifier_claim_suite import write_json

DATASETS = {
    "12b7565679ce5006230b820666353673a133db93": "harbor-framework/terminal-bench-2-1",
    "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440": "harbor-framework/terminal-bench",
}
AGENTS = {"oracle": "official_solution", "nop": "untouched_state"}
NOTE_FIELDS = {"cause", "correction", "evidence", "solution"}


def seconds(timing: dict | None) -> int | None:
    """The length of one step of a trial. Harbor gives no times for a step that did not start or did not end."""
    if not timing or not timing["started_at"] or not timing["finished_at"]:
        return None
    return round((datetime.fromisoformat(timing["finished_at"])
                  - datetime.fromisoformat(timing["started_at"])).total_seconds())


def check_official_limits(path: Path, config: dict) -> None:
    """Stop when the options of Harbor changed a resource or a time limit of the task."""
    changed = [name for part in ("environment", "agent", "verifier") for name, value in config.get(part, {}).items()
               if name.startswith(("override_", "max_timeout")) and value]
    changed += [name for name, value in config.items() if name.endswith("_multiplier") and value not in (None, 1)]
    if changed:
        raise SystemExit(f"{path} does not have the official limits: {', '.join(changed)}")


def read_trials(jobs: Path) -> dict:
    """The results of Harbor for each (task, agent), in the order of their start."""
    trials = {}
    for path in sorted(jobs.rglob("result.json")):
        result = json.loads(path.read_text())
        if "task_name" not in result:
            continue  # the summary of a job
        check_official_limits(path, result["config"])
        task = Path(result["task_id"]["path"]).name
        trials.setdefault((task, result["agent_info"]["name"]), []).append(result)
    for results in trials.values():
        results.sort(key=lambda result: result["started_at"])
    return trials


def harbor_version(jobs: Path) -> str:
    locks = [json.loads(path.read_text()) for path in jobs.rglob("lock.json")]
    versions = {lock["harbor"]["version"] for lock in locks if "harbor" in lock}
    if len(versions) != 1:
        raise SystemExit(f"the jobs need one version of Harbor, and they have {sorted(versions)}")
    return versions.pop()


def condition(results: list) -> dict:
    """The facts of the last try. The reward is null when Harbor found no valid reward file."""
    last = results[-1]
    rewards = (last["verifier_result"] or {}).get("rewards") or {}
    return {
        "reward": rewards.get("reward"),
        "harbor_error": last["exception_info"] and last["exception_info"]["exception_type"],
        "started_at": last["started_at"],
        "agent_seconds": seconds(last["agent_execution"]),
        "grading_seconds": seconds(last["verifier"]),
        "tries": len(results),
    }


def resources(environment: dict) -> dict:
    return {"cpus": environment["cpus"], "memory_mb": environment["memory_mb"], "disk_mb": environment["storage_mb"]}


def check_same_conditions(task: str, config: dict, results: list) -> None:
    """Stop when a try, also one that does not decide the status, had another grading mode or other task files."""
    mode = config.get("verifier", {}).get("environment_mode", "shared")
    if any(result["verifier_environment_mode"] != mode for result in results):
        raise SystemExit(f"{task} has a result without the {mode} grading container")
    if len({result["task_checksum"] for result in results}) != 1:
        raise SystemExit(f"the results of {task} come from different task files")


def separate_grading_facts(task: str, config: dict, image: dict, results: list) -> dict:
    """The facts of a task that Harbor builds from its files and grades in a second container (version 4.1)."""
    grader = config["verifier"].get("environment")
    return {
        "image_id": image["Id"],
        "task_checksum": results[0]["task_checksum"],
        "disk_mb": config["environment"]["storage_mb"],
        "grader_resources": grader and resources(grader),
        "environment_seconds": {name: seconds(result["environment_setup"])
                                for name, result in zip(AGENTS.values(), results)},
    }


def with_note(task: str, row: dict, note: dict, needed: list) -> dict:
    """The row with the text that a person wrote for it in notes.json."""
    if unknown := sorted(set(note) - NOTE_FIELDS):
        raise SystemExit(f"notes.json must not set {', '.join(unknown)} for {task}")
    missing = [name for name in needed if name not in note]
    if missing:
        raise SystemExit(f"notes.json needs {', '.join(missing)} for {task}")
    return row | {"cause": None, "correction": None} | note


def not_run_row(task: str, config: dict, trials: dict, note: dict) -> dict:
    """The row of a task that needs a graphics card. A result on a different card does not count as a check."""
    if any((task, agent) in trials for agent in AGENTS):
        raise SystemExit(f"{task} needs a graphics card, and the records have a result for it")
    environment, grader = config["environment"], config["verifier"].get("environment")
    row = {
        "status": "not_run",
        **resources(environment),
        "gpus": environment["gpus"],
        "gpu_types": environment["gpu_types"],
        "grader_resources": grader and resources(grader) | {"gpus": grader.get("gpus", 0)},
    }
    return with_note(task, row, note, ["cause", "evidence", "solution"])


def build_row(task: str, checkout: Path, records: Path, trials: dict, note: dict) -> dict:
    config = tomllib.loads((checkout / "tasks" / task / "task.toml").read_text())
    environment = config["environment"]
    if environment.get("gpus"):
        return not_run_row(task, config, trials, note)

    image = json.loads((records / "images" / f"{task}.json").read_text())[0]
    row = {
        "cpus": environment["cpus"],
        "memory_mb": environment["memory_mb"],
        "user": image["Config"].get("User") or "root",
    }
    for agent, name in AGENTS.items():
        if (task, agent) not in trials:
            raise SystemExit(f"{task} has no result of the agent {agent}")
        row[name] = condition(trials[task, agent])
    check_same_conditions(task, config, [result for agent in AGENTS for result in trials[task, agent]])
    if config.get("verifier", {}).get("environment_mode") == "separate":
        row |= separate_grading_facts(task, config, image, [trials[task, agent][-1] for agent in AGENTS])
    else:
        row["image_digest"] = image["RepoDigests"][0].split("@")[1]

    row["tries"] = max(row[name]["tries"] for name in AGENTS.values())
    passed = row["official_solution"]["reward"] == 1 and row["untouched_state"]["reward"] == 0
    row["status"] = "passed" if passed else "excluded"

    needed = []
    if not passed or row["tries"] > 1:
        needed += ["cause", "correction"]
    if not passed:
        needed += ["evidence", "solution"]
        if row["tries"] < 2:
            raise SystemExit(f"{task} did not pass and has one try only")
    return with_note(task, row, note, needed)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("records", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    commit = git(args.checkout, "rev-parse", "HEAD").strip()
    if commit not in DATASETS:
        raise SystemExit(f"{args.checkout} is not a checkout at a commit of DATASETS")

    names = sorted(path.parent.name for path in args.checkout.glob("tasks/*/task.toml"))
    trials = read_trials(args.records / "jobs")
    notes = json.loads((args.records / "notes.json").read_text())
    unknown = ({task for task, _ in trials} | set(notes["tasks"])) - set(names)
    if unknown:
        raise SystemExit(f"the dataset does not have these tasks: {', '.join(sorted(unknown))}")

    tasks = {name: build_row(name, args.checkout, args.records, trials, notes["tasks"].get(name, {}))
             for name in names}
    starts = sorted(result["started_at"] for results in trials.values() for result in results)
    write_json(args.out, {
        "dataset": DATASETS[commit],
        "dataset_commit": commit,
        "harbor_version": harbor_version(args.records / "jobs"),
        "machine": notes["machine"],
        "first_check": starts[0],
        "last_check": starts[-1],
        "tasks": tasks,
    })
    passed = sum(row["status"] == "passed" for row in tasks.values())
    print(f"{passed} of {len(tasks)} tasks passed the check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
