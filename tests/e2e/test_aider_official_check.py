"""The check of the Aider Polyglot exercises: scripts/eval/aider_official_check.py.
No test uses a container, a model or the network. The exercises here are written for these tests.
Each test gives its own function in place of run_unit_tests of Aider: None is a pass, a text is the failed output."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import aider_official_check as official_check


def write_files(folder: Path, files: dict) -> None:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)


def test_a_reference_that_passes_and_untouched_files_that_fail_give_a_passed_row(tmp_path):
    exercise = tmp_path / "set" / "python" / "exercises" / "practice" / "double"
    write_files(exercise, {
        ".meta/config.json": json.dumps({"files": {
            "solution": ["double.py"], "test": ["double_test.py"], "example": [".meta/example.py"]}}),
        ".meta/example.py": "solved", "double.py": "empty", "double_test.py": "tests"})

    def run_unit_tests(exercises, copy, log, test_files):
        assert (exercises / Path(*copy.parts[-4:]) / test_files[0]).read_text() == "tests"
        return None if (copy / "double.py").read_text() == "solved" else "1 failed"

    row = official_check.check_exercise(tmp_path / "set", "python", "double", tmp_path / "logs", run_unit_tests)

    reference_seconds, untouched_seconds = row.pop("reference_seconds"), row.pop("untouched_seconds")
    assert reference_seconds >= 0
    assert untouched_seconds >= 0
    assert row == {"name": "python/double", "reference": "passed", "untouched": "failed", "checks": 1,
                   "status": "passed"}
    assert (exercise / "double.py").read_text() == "empty"


def test_a_reference_that_fails_is_a_fault_after_a_second_check(tmp_path):
    write_files(tmp_path / "set" / "python" / "exercises" / "practice" / "double", {
        ".meta/config.json": json.dumps({"files": {
            "solution": ["double.py"], "test": ["double_test.py"], "example": [".meta/example.py"]}}),
        ".meta/example.py": "solved", "double.py": "empty", "double_test.py": "tests"})

    row = official_check.check_exercise(tmp_path / "set", "python", "double", tmp_path / "logs",
                                        lambda *args: "1 failed")

    assert (row["reference"], row["untouched"]) == ("failed", "failed")
    assert (row["status"], row["checks"]) == ("fault", 2)


def test_untouched_files_that_pass_are_a_fault(tmp_path):
    write_files(tmp_path / "set" / "go" / "exercises" / "practice" / "count", {
        ".meta/config.json": json.dumps({"files": {
            "solution": ["count.go"], "test": ["count_test.go"], "example": [".meta/example.go"]}}),
        ".meta/example.go": "solved", "count.go": "empty", "count_test.go": "no test"})

    row = official_check.check_exercise(tmp_path / "set", "go", "count", tmp_path / "logs", lambda *args: None)

    assert (row["reference"], row["untouched"]) == ("passed", "passed")
    assert (row["status"], row["checks"]) == ("fault", 2)


def test_each_reference_file_replaces_its_own_solution_file(tmp_path):
    write_files(tmp_path / "set" / "rust" / "exercises" / "practice" / "sum", {
        ".meta/config.json": json.dumps({"files": {
            "solution": ["src/lib.rs", "Cargo.toml"], "test": ["tests/sum.rs"], "example": [".meta/example.rs"]}}),
        ".meta/example.rs": "solved", ".meta/Cargo-example.toml": "packages of the reference",
        "src/lib.rs": "empty", "Cargo.toml": "no packages", "tests/sum.rs": "tests"})
    tested = []

    def run_unit_tests(exercises, copy, log, test_files):
        tested.append([(copy / "src/lib.rs").read_text(), (copy / "Cargo.toml").read_text()])
        return None if len(tested) == 1 else "1 failed"

    row = official_check.check_exercise(tmp_path / "set", "rust", "sum", tmp_path / "logs", run_unit_tests)

    assert tested == [["solved", "packages of the reference"], ["empty", "no packages"]]
    assert row["status"] == "passed"


def test_the_data_file_needs_a_row_for_each_exercise_and_a_cause_for_each_fault(tmp_path, monkeypatch):
    monkeypatch.setattr(official_check, "COUNTS", {"go": 2})
    (tmp_path / "go.jsonl").write_text('{"name": "go/count", "status": "fault"}\n')

    with pytest.raises(SystemExit, match="go has 1 rows and needs 2"):
        official_check.merge(tmp_path, tmp_path / "data.json")

    with (tmp_path / "go.jsonl").open("a") as rows:
        rows.write('{"name": "go/add", "status": "passed"}\n')
    monkeypatch.setattr(official_check, "CAUSES", {})
    with pytest.raises(KeyError, match="go/count"):
        official_check.merge(tmp_path, tmp_path / "data.json")

    monkeypatch.setattr(official_check, "CAUSES", {"go/count": "The test file has no test."})
    official_check.merge(tmp_path, tmp_path / "data.json")
    assert json.loads((tmp_path / "data.json").read_text()) == [
        {"name": "go/add", "status": "passed", "cause": ""},
        {"name": "go/count", "status": "fault", "cause": "The test file has no test."}]
