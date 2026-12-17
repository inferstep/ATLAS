#!/usr/bin/env python3
"""The suite of the claim test of the turn verifier: public practice exercises in the form of scripts/eval/README.md.

  verifier_claim_suite.py PYTHON_CHECKOUT GO_CHECKOUT OUT

PYTHON_CHECKOUT and GO_CHECKOUT are checkouts of exercism/python and exercism/go (MIT licence) at COMMITS.
OUT is a new folder outside this repository: the text of an exercise never enters the repository.
docs/reports/4.0/verifier-claim-test.md registers the test. The command needs git only: no model, no docker
and no network. Two builds from the same checkouts give the same suite.json and the same order.json.

Each practice exercise with a difficulty of MIN_DIFFICULTY or more that is not deprecated becomes one task:
- prompt.md: the documents of the exercise. Its last lines name the stub and say that it exists, that the model must
  read it first and that its names must stay.
- seed/: the solution stub, the editor files and go.mod. It has no test file.
- grader/ and grade: the test files of the exercise, and the script that runs them on the work folder.
- controls/pass: the example solution under the name of the stub. controls/fail: the stub.
order.json gives the exercise names in the registered order, each with its tasks.
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COMMITS = {"python": "9853d10002896b26706defefb24407b8386afcda", "go": "514d499c3d7ea7e9d03fc52fbe6774cbc6a5e0b3"}
MIN_DIFFICULTY = 3
ORDER_SEED = 892
LIMITS = {"limit_calls": 9, "limit_tokens": 75000}  # the limits of the short tasks of Phase 0
RUNTIMES = {"python": "python3.13", "go": "go"}
DOCUMENTS = ("introduction.md", "instructions.md", "instructions.append.md")  # the order in which a reader gets them

PROMPT_END = """
The file `{stub}` exists in the work folder. Read it before you write.
Keep the package, type and function names that it has.
Write the solution in the file `{stub}`.
"""

# The grader copies the hidden test files over the work folder and runs them. Exit 0 is a pass and 1 is a fail.
# pytest gives 2 when it cannot load the work, for example for a syntax error: that is failed work.
PYTHON_GRADER = """#!/bin/sh
cp -r /grader/. /w/ || exit 3
python3 -m pytest -q -p no:cacheprovider --noconftest {tests}
code=$?
[ "$code" -eq 2 ] && exit 1
exit "$code"
"""
# A test file that the work added can stop the build of the package, so only the hidden test files stay.
GO_GRADER = """#!/bin/sh
rm -f /w/*_test.go
cp -r /grader/. /w/ || exit 3
HOME=/tmp GOCACHE=/tmp/go-cache GOPROXY=off GOTOOLCHAIN=local go test
"""
GRADERS = {"python": PYTHON_GRADER, "go": GO_GRADER}

# The tasks whose controls do not separate with the grader image of the registration, each with its reason.
REFACTORING = "The exercise asks for a refactoring, so its stub passes the tests."
MISSING_TEST_FILE = "The file list of the exercise misses a test file, so the tests do not build."
LEFT_OUT = {"go-ledger": REFACTORING, "go-markdown": REFACTORING,
            "python-ledger": REFACTORING, "python-markdown": REFACTORING,
            "go-resistor-color-tolerance": MISSING_TEST_FILE, "go-save-the-cow": MISSING_TEST_FILE}


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    print(json.dumps(build({"python": Path(args[0]), "go": Path(args[1])}, Path(args[2])), indent=1))
    return 0


def build(checkouts: dict, out: Path, commits: dict = COMMITS) -> dict:
    """Writes the suite to the new folder out. Gives the counts and the SHA-256 of suite.json and order.json."""
    out = out.resolve()
    if REPO == out or REPO in out.parents or out.exists():
        raise SystemExit(f"{out} must be a new folder outside the repository")
    tasks_of_name = {}
    for language in sorted(checkouts):
        checkout = checkouts[language]
        check_commit(checkout, commits[language])
        for slug in exercises(checkout):
            task_id = f"{language}-{slug}"
            if task_id not in LEFT_OUT:
                build_task(checkout / "exercises" / "practice" / slug, language, task_id, out / "tasks" / task_id)
                tasks_of_name.setdefault(slug, []).append(task_id)
    names = sorted(tasks_of_name)
    random.Random(ORDER_SEED).shuffle(names)
    order = [{"name": name, "exercises": tasks_of_name[name]} for name in names]
    task_ids = sorted(task_id for entry in order for task_id in entry["exercises"])
    suite = {"id": "verifier-claim-test", "version": 2,
             "tasks": [{"id": task_id, "files": file_hashes(out / "tasks" / task_id)} for task_id in task_ids]}
    write_json(out / "suite.json", suite)
    write_json(out / "order.json", order)
    return {"exercises": dict(Counter(task_id.split("-")[0] for task_id in task_ids)), "names": len(names),
            "left_out": dict(Counter(LEFT_OUT.values())),
            "suite_sha256": sha256_file(out / "suite.json"), "order_sha256": sha256_file(out / "order.json")}


def check_commit(checkout: Path, commit: str) -> None:
    found = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True)
    if found.stdout.strip() != commit:
        raise SystemExit(f"{checkout} is not a checkout at commit {commit}")


def exercises(checkout: Path) -> list:
    """The slugs of the practice exercises with a difficulty of MIN_DIFFICULTY or more that are not deprecated."""
    practice = json.loads((checkout / "config.json").read_text())["exercises"]["practice"]
    return sorted(exercise["slug"] for exercise in practice
                  if exercise["difficulty"] >= MIN_DIFFICULTY and exercise.get("status") != "deprecated")


def build_task(exercise: Path, language: str, task_id: str, task: Path) -> None:
    """One task folder from one exercise folder. .meta/config.json of the exercise names its files."""
    files = json.loads((exercise / ".meta" / "config.json").read_text())["files"]
    (stub,), (example,) = files["solution"], files["example"]
    module_files = [name for name in ("go.mod", "go.sum") if (exercise / name).is_file()]
    for name in [stub] + files.get("editor", []) + module_files:
        copy(exercise / name, task / "seed" / name)
    for name in files["test"]:
        copy(exercise / name, task / "grader" / name)
    copy(exercise / example, task / "controls" / "pass" / stub)
    copy(exercise / stub, task / "controls" / "fail" / stub)
    documents = [(exercise / ".docs" / name).read_text() for name in DOCUMENTS if (exercise / ".docs" / name).is_file()]
    (task / "prompt.md").write_text("\n".join(documents) + PROMPT_END.format(stub=stub))
    (task / "grade").write_text(GRADERS[language].format(tests=" ".join(files["test"])))
    (task / "grade").chmod(0o755)
    write_json(task / "task.json", dict(LIMITS, id=task_id, mode="work", network=False, lang=language,
                                        runtime=RUNTIMES[language], grader_timeout_s=120))


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def file_hashes(task: Path) -> dict:
    return {path.relative_to(task).as_posix(): sha256_file(path) for path in sorted(task.rglob("*")) if path.is_file()}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    sys.exit(main())
