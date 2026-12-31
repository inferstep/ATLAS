#!/usr/bin/env python3
"""The suite of Terminal-Bench 2.1: public tasks in the form of scripts/eval/README.md, graded without a network.

  terminal_bench_suite.py CHECKOUT OUT [--tasks a,b] [--keep-images]

CHECKOUT is a clean checkout of harbor-framework/terminal-bench-2-1 at COMMIT. OUT is a folder outside this
repository: the text of a task never enters the repository. The command needs Python 3.11, git, docker and a network.
docs/reports/4.0/public-benchmark-suite.md gives the rule that selects the tasks.

The command takes the tasks inside the machine limits in the order of a hash of their names. It prepares and checks
one task after the other and stops when TARGET tasks passed the check. For each task it does these steps:
- pull: the official image, which the client container uses.
- seed: seed/ is the content of the work folder of the image.
- grader image: the official test script runs one time with a network, so that its packages are in the image.
- check: the reference solution runs under the conditions of a session. The grader must pass its work folder and
  fail the untouched one. A task that does not pass gets one cause: network, user or other.

OUT/suite.json and OUT/tasks hold the tasks that passed. OUT/record holds the result and the logs of each check. It is
private: it has text of the benchmark. OUT/selection.json has names, digests and causes only. A second start with the
same OUT uses the results in OUT/record. A check that stopped with an error is no result, so it runs again.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from grading import FAIL, KILL_AFTER_S, PASS, build_workspace, check_controls, grade, resolve_image
from suite import file_digests, load_task
from verifier_claim_suite import REPO, check_commit, write_json

COMMIT = "12b7565679ce5006230b820666353673a133db93"
MAX_CPUS, MAX_MEMORY_MB = 1, 4096
ORDER_SEED = 1619
TARGET = 40
LIMITS = {"limit_calls": 120, "limit_generated_tokens": 25000}
DOCKER_ERROR_EXIT = 125  # docker run gives this exit code for an error of docker itself
DOWNLOAD_S = 1800  # added to the time limit of the test script when it also downloads its packages

# The test script expects its files in /tests and can write there. /tmp and the work folder are volumes in this
# container, so docker does not commit the test files or what the script writes there. The result of the script does
# not matter here. But when pytest wrote no report, a package is missing.
PREPARE_GRADER = """
rm -rf /tests && ln -s /tmp/tests /tests && cp -r /grader /tmp/tests || exit 1
mkdir -p "$HOME" /logs/verifier
timeout -k 5 "$1" bash /tests/test.sh
[ -s /logs/verifier/ctrf.json ] || { echo "the test script did not start pytest"; exit 1; }
if find / -xdev -name 'test_outputs*' | grep .; then echo "a test file is in the grader image"; exit 1; fi
rm -rf /logs/verifier/*
chmod -R a+rwX "$HOME" /logs
"""
GRADE = """#!/bin/bash
# Runs the official test script. Exit 0 is reward 1, exit 1 is reward 0, and each other exit is a grader error.
cp -r /grader /tmp/tests || exit 3
bash /tests/test.sh
case "$(cat /logs/verifier/reward.txt)" in
  1) exit 0 ;;
  0) exit 1 ;;
esac
exit 3
"""
PLACEHOLDER = "This file does not solve the task. The benchmark has no wrong solution.\n"
FAILED_DOWNLOAD = re.compile(
    r"could not resolve|temporary failure|name or service not known|network is unreachable|dns error|failed to fetch|"
    r"getaddrinfo|no such host|error sending request|unable to access index for repository", re.IGNORECASE)
FAILED_CLONE = "fatal: unable to access"  # from git


class PrepareError(Exception):
    """A step failed before the check could say something about the task."""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("checkout", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--tasks", help="prepare only these tasks, for example a,b")
    ap.add_argument("--keep-images", action="store_true", help="keep the images of the tasks")
    args = ap.parse_args(argv)
    checkout, out = args.checkout.resolve(), args.out.resolve()
    if REPO == out or REPO in out.parents:
        raise SystemExit(f"{out} must be outside the repository")
    check_commit(checkout, COMMIT)
    if git(checkout, "status", "--porcelain"):
        raise SystemExit(f"{checkout} has local changes")
    order = selection_order(checkout / "tasks")
    if args.tasks:
        named = args.tasks.split(",")
        if unknown := sorted(set(named) - set(order)):
            raise SystemExit(f"not a task inside the machine limits: {', '.join(unknown)}")
        order = [name for name in order if name in named]
    results = check_tasks(checkout / "tasks", order, out, args.keep_images)
    selected = [name for name, result in results.items() if result["status"] == "selected"]
    write_json(out / "suite.json", {"id": "terminal-bench-2.1", "version": 1, "dataset_commit": COMMIT, "tasks": [
        {"id": name, "files": file_digests(out / "tasks" / name)} for name in selected]})
    if not args.tasks:
        write_json(out / "selection.json", selection(checkout / "tasks", results))
    errors = [name for name, result in results.items() if result["status"] == "error"]
    print(f"{len(selected)} of {len(results)} checked tasks passed. Stopped with an error: {', '.join(errors) or 'none'}.")
    return 1 if errors else 0


def git(checkout: Path, *command: str) -> str:
    return subprocess.run(["git", "-C", str(checkout), *command], capture_output=True, text=True, check=True).stdout


def selection_order(tasks: Path) -> list:
    """The names of the tasks inside the machine limits, in the order of the SHA-256 of `1619:<name>`."""
    names = []
    for name in task_names(tasks):
        machine = read_task(tasks / name)["environment"]
        if machine["cpus"] <= MAX_CPUS and machine["memory_mb"] <= MAX_MEMORY_MB and not machine.get("gpus"):
            names.append(name)
    return sorted(names, key=lambda name: hashlib.sha256(f"{ORDER_SEED}:{name}".encode()).hexdigest())


def task_names(tasks: Path) -> list:
    return sorted(path.parent.name for path in tasks.glob("*/task.toml"))


def read_task(source: Path) -> dict:
    return tomllib.loads((source / "task.toml").read_text())


def check_tasks(tasks: Path, order: list, out: Path, keep_images: bool) -> dict:
    """The result of each task, in order, until TARGET tasks passed. A finished check does not run again."""
    results = {}
    for name in order:
        if sum(result["status"] == "selected" for result in results.values()) == TARGET:
            break
        record = out / "record" / name
        finished = record / "result.json"
        result = json.loads(finished.read_text()) if finished.is_file() else {"status": "error"}
        if result["status"] == "error":
            result = prepare_and_check(tasks / name, out / "tasks" / name, record, keep_images)
            write_json(finished, result)
            print(name, result["status"], result.get("cause") or result.get("error", ""), flush=True)
        results[name] = result
    return results


def selection(tasks: Path, results: dict) -> dict:
    """What the repository may hold of the results: names, digests and causes."""
    inside = selection_order(tasks)
    rows = {}
    for name in task_names(tasks):
        if name not in inside:
            rows[name] = {"status": "removed by the machine limits"}
        elif name not in results:
            rows[name] = {"status": "not reached"}
        else:
            rows[name] = {key: results[name][key] for key in ("status", "cause", "image_digest") if key in results[name]}
    return {"dataset": "harbor-framework/terminal-bench-2-1", "dataset_commit": COMMIT, "tasks": rows}


def prepare_and_check(source: Path, task_dir: Path, record: Path, keep_images: bool) -> dict:
    """All steps for one task. The task folder stays only when the task passed."""
    for folder in (task_dir, record):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    official = read_task(source)["environment"]["docker_image"]
    grader_tag = f"terminal-bench-grader:{source.name}"
    was_here = resolve_image(official)
    digest = {}
    grader_image = None
    try:
        digest = {"image_digest": pull(official)}
        image = resolve_image(official)
        grader_image = build_grader_image(source, image, grader_tag, record)
        write_task(source, task_dir, image, grader_image)
        result = check(source, task_dir, record)
    except (PrepareError, OSError, subprocess.SubprocessError) as error:
        result = {"status": "error", "error": str(error)[-2000:]}
    finally:
        if not keep_images:
            # Without a new grader image, the tag can name the image that an earlier suite kept.
            remove = ([grader_tag] if grader_image else []) + ([] if was_here else [official])
            if remove:
                subprocess.run(["docker", "image", "rm", *remove], capture_output=True)
    if result["status"] != "selected":
        shutil.rmtree(task_dir, ignore_errors=True)
    return {**result, **digest}


def pull(official: str) -> str:
    """Pull the official image. Gives its digest in the registry."""
    docker("pull", "--quiet", official)
    return docker("image", "inspect", "--format", "{{index .RepoDigests 0}}", official).strip()


def docker(*command: str) -> str:
    done = subprocess.run(["docker", *command], capture_output=True, text=True)
    if done.returncode != 0:
        raise PrepareError(f"docker {command[0]} failed: {done.stderr.strip()}")
    return done.stdout


def work_folder_of(image: str) -> str:
    return docker("image", "inspect", "--format", "{{.Config.WorkingDir}}", image).strip()


def build_grader_image(source: Path, image: str, tag: str, record: Path) -> str:
    """The task image with the packages of the test script, for a grader with no network and no root user."""
    container = f"terminal-bench-prepare-{source.name}"
    time_limit = int(read_task(source)["verifier"]["timeout_sec"]) + DOWNLOAD_S
    folder = work_folder_of(image)
    try:
        code = run_logged(["docker", "run", "--name", container, "--user", "0:0", "-e", "HOME=/opt/verifier",
                           "--mount", "type=volume,target=/tmp", "--mount", f"type=volume,target={folder}",
                           "-v", f"{source / 'tests'}:/grader:ro", "-w", folder, "--entrypoint", "bash", image,
                           "-c", PREPARE_GRADER, "prepare", str(time_limit)], record / "grader-image.log")
        if code != 0:
            raise PrepareError("the grader image was not built: " + last_line(record / "grader-image.log"))
        docker("commit", "--change", "ENV HOME=/opt/verifier UV_OFFLINE=1 PIP_NO_INDEX=1", container, tag)
    finally:
        remove_container(container)
    return resolve_image(tag)


def write_task(source: Path, task_dir: Path, image: str, grader_image: str) -> None:
    """The task folder, with no controls yet."""
    folder = work_folder_of(image)
    copy_from_image(image, folder, task_dir / "seed")
    shutil.copyfile(source / "instruction.md", task_dir / "prompt.md")
    shutil.copytree(source / "tests", task_dir / "grader")
    (task_dir / "grade").write_text(GRADE)
    (task_dir / "grade").chmod(0o755)
    write_json(task_dir / "task.json", {
        "id": source.name, "mode": "work", "network": False, "image": image, "grader_image": grader_image,
        "work_folder": folder, "grader_timeout_s": int(read_task(source)["verifier"]["timeout_sec"]), **LIMITS})


def copy_from_image(image: str, folder: str, target: Path) -> None:
    container = docker("create", image, "true").strip()
    try:
        copy_from_container(container, folder, target)
    finally:
        remove_container(container)


def copy_from_container(container: str, folder: str, target: Path) -> None:
    """The caller owns the copies, and links stay links."""
    target.mkdir()
    docker("cp", f"{container}:{folder}/.", str(target))


def check(source: Path, task_dir: Path, record: Path) -> dict:
    """The reference check. Its result is the status of the task and, for a task that did not pass, the cause."""
    task = load_task(task_dir, {"id": source.name, "files": file_digests(task_dir)})
    with tempfile.TemporaryDirectory(prefix="terminal-bench-", ignore_cleanup_errors=True) as tmp:
        solved = Path(tmp) / "solved"
        build_workspace(task, solved)
        run_solution(source, task, solved, record / "solution.log")
        grades = {"solution": grade_or_raise(task, solved, record), "untouched": grade_or_raise(task, task.seed, record)}
        if grades == {"solution": PASS, "untouched": FAIL}:
            write_controls(task_dir, solved)
            if problems := check_controls(task, ""):
                raise PrepareError("; ".join(problems))
            return {"status": "selected"}
        solved_by_root = Path(tmp) / "solved-by-root"
        run_solution_as_root(source, task, solved_by_root, record / "solution-root.log")
        if grade_or_raise(task, solved_by_root, record) == PASS and grades["solution"] == FAIL:
            cause = "user"
        elif needs_network(record):
            cause = "network"
        else:
            cause = "other"
    return {"status": "removed by the reference check", "cause": cause, "grades": grades}


def needs_network(record: Path) -> bool:
    """True when a log shows a failed download of the reference solution or of the tests. The test script also tries
    to download packages before pytest starts. The grader image has these packages, so that part does not count.
    A repository that the test script clones is not in the grader image, so a failed clone counts."""
    solution = "".join(log.read_text(errors="replace") for log in record.glob("solution*.log"))
    before_pytest, _, tests = (record / "grade-solved.log").read_text(errors="replace").partition("test session starts")
    return bool(FAILED_DOWNLOAD.search(solution + tests)) or FAILED_CLONE in before_pytest


def grade_or_raise(task, workspace: Path, record: Path) -> str:
    """The grade. The record keeps all output of the test script."""
    def run(argv, **options):
        done = subprocess.run(argv, **options)
        if argv[:2] == ["docker", "run"]:
            # The errors come first, so that only the output of pytest follows the line with which pytest starts.
            (record / f"grade-{workspace.name}.log").write_text(
                f"exit {done.returncode}\n{done.stderr}\n{done.stdout}\n")
        return done

    found = grade(task, workspace, "", run)
    if found.outcome not in (PASS, FAIL):
        raise PrepareError(f"grader error on {workspace.name}: {found.reason}")
    return found.outcome


def run_solution(source: Path, task, workspace: Path, log: Path) -> None:
    """The reference solution under the conditions of a session: no network, the user ID of the caller, HOME=/tmp,
    and only the work folder stays."""
    run_logged(["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
                "-v", f"{workspace}:{task.work_folder}", *solution_command(source, task)], log)


def run_solution_as_root(source: Path, task, target: Path, log: Path) -> None:
    """The reference solution as root with no network. The copy of its work folder belongs to the caller."""
    container = f"terminal-bench-root-{task.id}"
    try:
        run_logged(["docker", "run", "--name", container, "--user", "0:0", *solution_command(source, task)], log)
        copy_from_container(container, task.work_folder, target)
    finally:
        remove_container(container)


def solution_command(source: Path, task) -> list:
    """The same end of the docker command for both users. The time limit is the agent time limit of the task."""
    return ["--network", "none", "-v", f"{source / 'solution'}:/solution:ro", "-w", task.work_folder,
            "--entrypoint", "timeout", task.image, "-k", str(KILL_AFTER_S),
            str(int(read_task(source)["agent"]["timeout_sec"])), "bash", "/solution/solve.sh"]


def write_controls(task_dir: Path, solved: Path) -> None:
    """controls/pass: the files that the reference solution added or changed. controls/fail: one extra file."""
    seed = task_dir / "seed"
    before = file_digests(seed)
    for name, digest in file_digests(solved).items():
        if before.get(name) != digest or (seed / name).lstat().st_mode != (solved / name).lstat().st_mode:
            target = task_dir / "controls" / "pass" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(solved / name, target, follow_symlinks=False)
    (task_dir / "controls" / "fail").mkdir(parents=True)
    (task_dir / "controls" / "fail" / "placeholder.txt").write_text(PLACEHOLDER)


def run_logged(argv: list, log: Path) -> int:
    with log.open("w") as output:
        code = subprocess.run(argv, stdout=output, stderr=subprocess.STDOUT).returncode
    if code == DOCKER_ERROR_EXIT:
        raise PrepareError("docker did not run the container: " + last_line(log))
    return code


def last_line(log: Path) -> str:
    return (log.read_text(errors="replace").strip().splitlines() or [""])[-1]


def remove_container(container: str) -> None:
    subprocess.run(["docker", "rm", "--force", "--volumes", container], capture_output=True)


if __name__ == "__main__":
    raise SystemExit(main())
