#!/usr/bin/env python3
"""The engineering trial of the Aider Polyglot benchmark: 40 public exercises in the form of scripts/eval/README.md.

  aider_polyglot_suite.py CHECKOUT IMAGE_ID OUT

The trial supports no external claim. The external evaluation uses the official program: aider_official_check.py.

CHECKOUT is a checkout of Aider-AI/polyglot-benchmark at COMMIT.
IMAGE_ID is the ID of the image that scripts/eval/aider-polyglot/Dockerfile builds.
OUT is a new folder outside this repository: the text of an exercise never enters the repository.
docs/reports/4.0/public-benchmark-suite.md has the rule that selects the exercises. The command needs git only:
no model, no docker and no network. Two builds from the same checkout and image ID give the same suite.json.

Each selected exercise becomes one task:
- prompt.md: the documents of the exercise, then its interface text, then the files to change. Only an exercise with
  a file in scripts/eval/aider-polyglot/interfaces/ has an interface text. We wrote these texts.
- seed/: the solution files, and the files that the build needs. It has no test file.
- grader/ and grade: the test files of the exercise, and the script that runs them on the work folder.
- controls/pass: the reference solution under the names of the solution files. controls/fail: the untouched files.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from verifier_claim_suite import DOCUMENTS, REPO, check_commit, copy, file_hashes, sha256_file, write_json

COMMIT = "7e0611e77b54e2dea774cdc0aa00cf9f7ed6144f"
COUNTS = {"cpp": 5, "go": 7, "java": 8, "javascript": 9, "python": 6, "rust": 5}
LIMITS = {"limit_calls": 36, "limit_generated_tokens": 13000}
# One file <language>-<exercise>.md for each exercise whose tests need a fact that its documents and start files lack.
INTERFACES = REPO / "scripts" / "eval" / "aider-polyglot" / "interfaces"

# The exercises that the control check removed before any model run, each with its reason.
REMOVED = {
    "go/counter": "The untouched files pass, because the test file has no test. The build of the reference fails.",
    "javascript/ledger": "The untouched files pass, because the exercise asks for a refactoring.",
}

# The files that the build needs and that are not solution files. The Gradle wrapper is left out: it downloads
# Gradle, and a run has no network. The image has the same Gradle version.
BUILD_FILES = {"cpp": ["CMakeLists.txt"], "go": ["go.mod"], "java": ["build.gradle"],
               "javascript": ["babel.config.js", "package.json"], "python": [], "rust": []}
# The files and the folders that hold the tests of an exercise.
TEST_PATHS = {"cpp": ["*_test.cpp", "test"], "go": ["*_test.go"], "java": ["src/test"],
              "javascript": ["*.spec.js"], "python": ["*_test.py"], "rust": ["tests"]}

PROMPT_END = """
Change these files in the work folder: {files}.
Keep the names of the functions and classes that exist.
Use the standard libraries only. Do not install a package.
"""

# Exit 0: the tests pass. Exit 1: a test fails, the work does not build, or the official limit of 3 minutes is over.
# Another code: a step before the tests failed, so there is no verdict.
GRADE_START = """#!/bin/sh
export HOME=/tmp
"""
GRADE = {
    # CMakeLists.txt takes the names of the source files from the name of the folder. The build runs the tests.
    "cpp": """cp -r /grader/. /w/ && cp -r /w /tmp/{name} || exit 3
timeout -k 5 180 sh -c 'cmake -S /tmp/{name} -B /tmp/build -DEXERCISM_RUN_ALL_TESTS=ON && make -C /tmp/build' || exit 1
""",
    # Go runs each test file that it finds, so only the test files of the exercise stay.
    "go": """find /w -name '*_test.go' -delete && cp -r /grader/. /w/ || exit 3
GOPROXY=off GOTOOLCHAIN=local timeout -k 5 180 go test ./... || exit 1
""",
    "java": """cp -r /grader/. /w/ || exit 3
timeout -k 5 180 gradle --no-daemon --offline test || exit 1
""",
    "javascript": """cp -r /grader/. /w/ || exit 3
timeout -k 5 180 jest --config '{{}}' --rootDir /w --runTestsByPath {tests} || exit 1
""",
    "python": """cp -r /grader/. /w/ || exit 3
timeout -k 5 180 python3 -m pytest -q -p no:cacheprovider --noconftest -c /dev/null --rootdir /w {tests} || exit 1
""",
    "rust": """cp -r /grader/. /w/ || exit 3
CARGO_TARGET_DIR=/tmp/target timeout -k 5 180 cargo test -- --include-ignored || exit 1
""",
}


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    print(json.dumps(build(Path(args[0]), args[1], Path(args[2])), indent=1))
    return 0


def build(checkout: Path, image: str, out: Path, commit: str = COMMIT, counts: dict = COUNTS,
          removed: dict = REMOVED) -> dict:
    """Writes the suite to the new folder out. Gives the task IDs and the SHA-256 of suite.json."""
    out = out.resolve()
    if REPO == out or REPO in out.parents or out.exists():
        raise SystemExit(f"{out} must be a new folder outside the repository")
    check_commit(checkout, commit)
    task_ids = []
    for language, count in counts.items():
        for name in select(checkout, language, removed)[:count]:
            task_ids.append(f"{language}-{name}")
            build_task(checkout / language / "exercises" / "practice" / name, language, image, out / "tasks" / task_ids[-1])
    write_json(out / "suite.json", {
        "id": "aider-polyglot", "version": 2,
        "tasks": [{"id": task_id, "files": file_hashes(out / "tasks" / task_id)} for task_id in task_ids]})
    return {"tasks": task_ids, "suite_sha256": sha256_file(out / "suite.json")}


def select(checkout: Path, language: str, removed: dict) -> list:
    """The exercises of a language in the order of the registered hash, without the removed ones."""
    names = [folder.name for folder in (checkout / language / "exercises" / "practice").iterdir()]
    names.sort(key=lambda name: hashlib.sha256(f"1619:{language}/{name}".encode()).hexdigest())
    return [name for name in names if f"{language}/{name}" not in removed]


def build_task(exercise: Path, language: str, image: str, task: Path) -> None:
    """One task folder from one exercise folder. .meta/config.json of the exercise names its files."""
    files = json.loads((exercise / ".meta" / "config.json").read_text())["files"]
    solution = files["solution"]
    tests = sorted(path for pattern in TEST_PATHS[language] for path in exercise.glob(pattern))
    test_paths = [path.relative_to(exercise).as_posix() for path in tests]
    # Some Go exercises list a test file as an editor file.
    fixed_files = BUILD_FILES[language] + [name for name in files.get("editor", []) if name not in test_paths]

    for name in solution + fixed_files:
        copy(exercise / name, task / "seed" / name)
    for name in solution:
        copy(exercise / name, task / "controls" / "fail" / name)
    for name in files["example"]:
        copy(exercise / name, task / "controls" / "pass" / reference_target(name, language, solution))
    for path in tests:
        for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if file.is_file():
                copy_test(file, language, task / "grader" / file.relative_to(exercise))

    documents = [(exercise / ".docs" / name).read_text() for name in DOCUMENTS if (exercise / ".docs" / name).is_file()]
    interface = INTERFACES / f"{task.name}.md"
    if interface.is_file():
        documents.append(interface.read_text())
    names = ", ".join(f"`{name}`" for name in solution)
    (task / "prompt.md").write_text("\n".join(documents) + PROMPT_END.format(files=names))
    (task / "grade").write_text(GRADE_START + GRADE[language].format(name=exercise.name, tests=" ".join(test_paths)))
    (task / "grade").chmod(0o755)
    write_json(task / "task.json", dict(LIMITS, id=task.name, mode="work", network=False, lang=language, image=image,
                                        protected=test_paths + fixed_files, grader_timeout_s=300))


def reference_target(example: str, language: str, solution: list) -> str:
    """The name in the work folder of one reference file."""
    if language == "java":  # a reference can have more classes than the untouched files
        return "src/main/java/" + Path(example).name
    (target,) = [name for name in solution if Path(name).suffix == Path(example).suffix]
    return target


def copy_test(source: Path, language: str, target: Path) -> None:
    """Copies a test file. The exercises disable most Java and JavaScript tests: the copy runs all of them."""
    copy(source, target)
    if language == "java":
        target.write_text(re.sub(r"^[ \t]*@Disabled.*\n", "", source.read_text(), flags=re.MULTILINE))
    elif language == "javascript":
        target.write_text(re.sub(r"\b(xtest|test\.skip)\(", "test(", source.read_text()))


if __name__ == "__main__":
    sys.exit(main())
