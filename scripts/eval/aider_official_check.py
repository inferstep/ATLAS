#!/usr/bin/env python3
"""The check of the 225 Aider Polyglot exercises with the test function of the official benchmark program.

  aider_official_check.py check LANGUAGE OUT [EXERCISE...]
  aider_official_check.py merge OUT DATA_FILE

`check` runs in the container of scripts/eval/aider-polyglot/Dockerfile.official. It tests each exercise two times:
with its reference solution and with its untouched files. It adds one row for each exercise to OUT/LANGUAGE.jsonl and
skips the exercises that have a row. OUT/logs gets the test output. It has text of the tests, so keep it private.
`merge` writes the rows of all languages to DATA_FILE, with the cause of each fault. It stops if an exercise has no row
or if a fault has no cause.

An exercise passes the check if its reference solution passes the tests and its untouched files fail them.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aider_polyglot_suite import reference_target

EXERCISES = Path("/benchmarks/polyglot-benchmark")
OFFICIAL_PROGRAM = "/aider/benchmark"
COUNTS = {"cpp": 26, "go": 39, "java": 47, "javascript": 49, "python": 34, "rust": 30}

# The cause of each fault, found in the test output.
REFACTORING = "The exercise asks for a refactoring of code that already passes the tests, so the untouched files pass."
CAUSES = {
    "go/counter": "The test file has no test function, so go test passes with the untouched files and with each solution that compiles.",
    "go/ledger": REFACTORING,
    "go/markdown": REFACTORING,
    "java/ledger": REFACTORING,
    "java/tree-building": REFACTORING,
    "javascript/ledger": REFACTORING,
}


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) >= 3 and args[0] == "check" and args[1] in COUNTS:
        check(args[1], Path(args[2]), args[3:])
    elif len(args) == 3 and args[0] == "merge":
        merge(Path(args[1]), Path(args[2]))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


def check(language: str, out: Path, names: list) -> None:
    """Checks the named exercises of one language, or all of them."""
    sys.path.insert(0, OFFICIAL_PROGRAM)
    from benchmark import run_unit_tests  # only the container has it

    rows = out / f"{language}.jsonl"
    done = {row["name"] for row in read_rows(rows)} if rows.exists() else set()
    folder = EXERCISES / language / "exercises" / "practice"
    for name in names or sorted(path.name for path in folder.iterdir()):
        if f"{language}/{name}" in done:
            continue
        row = check_exercise(EXERCISES, language, name, out / "logs", run_unit_tests)
        with rows.open("a") as file:
            file.write(json.dumps(row) + "\n")


def check_exercise(exercises: Path, language: str, name: str, logs: Path, run_unit_tests) -> dict:
    """The row of one exercise. A fault gets a second check, and the row then has the result of the second one."""
    for checks in (1, 2):
        reference, reference_seconds = run_tests(exercises, language, name, True, logs, run_unit_tests)
        untouched, untouched_seconds = run_tests(exercises, language, name, False, logs, run_unit_tests)
        passed = reference == "passed" and untouched != "passed"
        row = {"name": f"{language}/{name}", "reference": reference, "untouched": untouched,
               "reference_seconds": reference_seconds, "untouched_seconds": untouched_seconds,
               "checks": checks, "status": "passed" if passed else "fault"}
        if passed:
            break
    return row


def run_tests(exercises: Path, language: str, name: str, with_reference: bool, logs: Path, run_unit_tests) -> tuple:
    """Runs the official tests on a new copy of the exercise. Gives the result and the seconds."""
    log = logs / language / f"{name}.{'reference' if with_reference else 'untouched'}.txt"
    log.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        # The official function finds the original test files by the last four parts of this path.
        copy = Path(work) / language / "exercises" / "practice" / name
        shutil.copytree(exercises / language / "exercises" / "practice" / name, copy)
        files = json.loads((copy / ".meta" / "config.json").read_text())["files"]
        if with_reference:
            put_reference(copy, language, files)
        start = time.monotonic()
        try:
            result = "passed" if run_unit_tests(exercises, copy, log, files["test"]) is None else "failed"
        except subprocess.TimeoutExpired:
            result = "timeout"
        return result, round(time.monotonic() - start, 1)


def put_reference(copy: Path, language: str, files: dict) -> None:
    """Writes the reference solution over the solution files."""
    examples = list(files["example"])
    if (copy / ".meta" / "Cargo-example.toml").exists():  # the packages of a Rust reference
        examples.append(".meta/Cargo-example.toml")
    for example in examples:
        shutil.copy(copy / example, copy / reference_target(example, language, files["solution"]))


def merge(out: Path, data_file: Path) -> None:
    rows = []
    for language, count in COUNTS.items():
        found = sorted(read_rows(out / f"{language}.jsonl"), key=lambda row: row["name"])
        if len({row["name"] for row in found}) != count or len(found) != count:
            raise SystemExit(f"{language} has {len(found)} rows and needs {count}")
        rows += found
    for row in rows:
        row["cause"] = CAUSES[row["name"]] if row["status"] == "fault" else ""
    data_file.write_text("[\n" + ",\n".join(json.dumps(row) for row in rows) + "\n]\n")


def read_rows(path: Path) -> list:
    return [json.loads(line) for line in path.read_text().splitlines()]


if __name__ == "__main__":
    sys.exit(main())
