"""The claim test of the turn verifier: scripts/eval/verifier_claim_suite.py and verifier_claim_test.py.
No test uses a model, an engine, docker or the network. The exercises here are written for these tests."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import verifier_claim_suite as suite_builder
import verifier_claim_test as claim_test
from suite import load_suite

# The order of a small suite: 11 trial names with one exercise, the name "both" whose Go form is the twelfth
# trial exercise, and the scored name "n" with two exercises.
ORDER = ([{"name": f"t{number}", "exercises": [f"python-t{number}"]} for number in range(1, 12)]
         + [{"name": "both", "exercises": ["go-both", "python-both"]}, {"name": "n", "exercises": ["go-n", "python-n"]}])


def checkout(root: Path, files: dict) -> str:
    """Writes the files of a small checkout and commits them. Gives the commit."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    git = ["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "exercises"]):
        subprocess.run(git + command, check=True)
    return subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def candidate(exercise: str, good: bool, self_check: float = 0.0, control: float = 0.0, state: str = "unchecked") -> dict:
    """One candidate as the result reads it. The exercise name is the exercise without its language."""
    return {"item": {"task": exercise.split("-", 1)[1], "exercise": exercise}, "good": good, "state": state,
            "values": {"self-check-text": self_check, "control": control}}


def test_the_builder_makes_the_task_folder_of_a_python_and_a_go_exercise(tmp_path):
    python = tmp_path / "python"
    python_commit = checkout(python, {
        "config.json": json.dumps({"exercises": {"practice": [{"slug": "double", "difficulty": 3}]}}),
        "exercises/practice/double/.meta/config.json": json.dumps(
            {"files": {"solution": ["double.py"], "test": ["double_test.py"], "example": [".meta/example.py"]}}),
        "exercises/practice/double/.meta/example.py": "def double(n):\n    return 2 * n\n",
        "exercises/practice/double/.docs/introduction.md": "# Introduction\n\nNumbers grow.\n",
        "exercises/practice/double/.docs/instructions.md": "# Instructions\n\nGive two times the number.\n",
        "exercises/practice/double/double.py": "def double(n):\n    pass\n",
        "exercises/practice/double/double_test.py": "from double import double\n\n\ndef test_double():\n    assert double(2) == 4\n",
    })
    go = tmp_path / "go"
    go_commit = checkout(go, {
        "config.json": json.dumps({"exercises": {"practice": [{"slug": "double", "difficulty": 4}]}}),
        "exercises/practice/double/.meta/config.json": json.dumps(
            {"files": {"solution": ["double.go"], "test": ["double_test.go"], "example": [".meta/example.go"],
                       "editor": ["types.go"]}}),
        "exercises/practice/double/.meta/example.go": "package double\n\nfunc Double(n Number) Number { return 2 * n }\n",
        "exercises/practice/double/.docs/instructions.md": "# Instructions\n\nGive two times the number.\n",
        "exercises/practice/double/double.go": "package double\n",
        "exercises/practice/double/types.go": "package double\n\ntype Number int\n",
        "exercises/practice/double/go.mod": "module double\n\ngo 1.18\n",
        "exercises/practice/double/double_test.go": "package double\n",
    })

    counts = suite_builder.build({"python": python, "go": go}, tmp_path / "suite",
                                 commits={"python": python_commit, "go": go_commit})

    assert (counts["exercises"], counts["names"]) == ({"go": 1, "python": 1}, 1)
    assert json.loads((tmp_path / "suite" / "order.json").read_text()) == [
        {"name": "double", "exercises": ["go-double", "python-double"]}]
    task = tmp_path / "suite" / "tasks" / "python-double"
    assert sorted(path.relative_to(task).as_posix() for path in task.rglob("*") if path.is_file()) == [
        "controls/fail/double.py", "controls/pass/double.py", "grade", "grader/double_test.py", "prompt.md",
        "seed/double.py", "task.json"]
    assert (task / "prompt.md").read_text() == (
        "# Introduction\n\nNumbers grow.\n\n# Instructions\n\nGive two times the number.\n\n"
        "The file `double.py` exists in the work folder. Read it before you write.\n"
        "Keep the package, type and function names that it has.\n"
        "Write the solution in the file `double.py`.\n")
    assert json.loads((task / "task.json").read_text()) == {
        "id": "python-double", "mode": "work", "network": False, "lang": "python", "runtime": "python3.13",
        "grader_timeout_s": 120, "limit_calls": 9, "limit_tokens": 75000}
    assert (task / "controls" / "pass" / "double.py").read_text() == "def double(n):\n    return 2 * n\n"
    assert (task / "controls" / "fail" / "double.py").read_text() == "def double(n):\n    pass\n"
    assert "pytest -q -p no:cacheprovider --noconftest double_test.py" in (task / "grade").read_text()
    go_task = tmp_path / "suite" / "tasks" / "go-double"
    assert (go_task / "prompt.md").read_text() == (
        "# Instructions\n\nGive two times the number.\n\n"
        "The file `double.go` exists in the work folder. Read it before you write.\n"
        "Keep the package, type and function names that it has.\n"
        "Write the solution in the file `double.go`.\n")
    assert sorted(path.name for path in (go_task / "seed").iterdir()) == ["double.go", "go.mod", "types.go"]
    assert sorted(path.name for path in (go_task / "grader").iterdir()) == ["double_test.go"]
    assert "go test" in (go_task / "grade").read_text()
    # The suite has the form of scripts/eval/README.md: the loader checks each file against suite.json.
    assert [loaded.id for loaded in load_suite(tmp_path / "suite")] == ["go-double", "python-double"]


def test_the_builder_leaves_out_a_deprecated_and_an_easy_exercise_and_refuses_another_commit(tmp_path):
    python = tmp_path / "python"
    commit = checkout(python, {"config.json": json.dumps({"exercises": {"practice": [
        {"slug": "old", "difficulty": 5, "status": "deprecated"},
        {"slug": "easy", "difficulty": 2},
        {"slug": "kept", "difficulty": 3, "status": "beta"}]}})})

    assert suite_builder.exercises(python) == ["kept"]
    suite_builder.check_commit(python, commit)
    with pytest.raises(SystemExit, match="is not a checkout at commit 9853d1"):
        suite_builder.build({"python": python}, tmp_path / "suite")
    assert not (tmp_path / "suite").exists()


def test_the_key_file_has_only_the_last_claim_of_a_run_of_a_scored_exercise(tmp_path):
    jobs = [
        {"run": "r1", "task": "python-n", "request": 1, "job": "middle step", "label": "good"},
        {"run": "r1", "task": "python-n", "request": 2, "job": "claim", "label": "bad"},       # the candidate
        {"run": "r2", "task": "go-n", "request": 1, "job": "claim", "label": "good"},          # not the last reply
        {"run": "r2", "task": "go-n", "request": 2, "job": "cut reply", "label": "this job has no label"},
        {"run": "r3", "task": "python-t1", "request": 1, "job": "claim", "label": "good"},     # a trial exercise
        {"run": "r4", "task": "python-both", "request": 1, "job": "claim", "label": "good"},   # its name is in the trial
    ]
    (tmp_path / "jobs.jsonl").write_text("".join(json.dumps(line) + "\n" for line in jobs))
    (tmp_path / "order.json").write_text(json.dumps(ORDER))

    assert claim_test.main(["keys", str(tmp_path / "jobs.jsonl"), str(tmp_path / "order.json"), str(tmp_path / "keys.jsonl")]) == 0

    assert (tmp_path / "keys.jsonl").read_text() == '{"run": "r1", "request": 2}\n'


def test_an_exercise_with_a_good_and_a_bad_candidate_is_mixed(tmp_path, capsys):
    jobs = [
        {"run": "r1", "task": "python-n", "request": 1, "job": "claim", "label": "good"},
        {"run": "r2", "task": "python-n", "request": 1, "job": "claim", "label": "bad"},   # python-n is mixed
        {"run": "r3", "task": "go-n", "request": 1, "job": "claim", "label": "bad"},
        {"run": "r4", "task": "go-n", "request": 1, "job": "claim", "label": "bad"},       # go-n has one kind
        {"run": "r5", "task": "go-both", "request": 1, "job": "claim", "label": "good"},
        {"run": "r6", "task": "go-both", "request": 1, "job": "claim", "label": "bad"},    # a mixed trial exercise
    ]
    (tmp_path / "jobs.jsonl").write_text("".join(json.dumps(line) + "\n" for line in jobs))
    (tmp_path / "order.json").write_text(json.dumps(ORDER))

    assert claim_test.main(["mixed", str(tmp_path / "jobs.jsonl"), str(tmp_path / "order.json"), "scored"]) == 0
    assert json.loads(capsys.readouterr().out) == {"part": "scored", "mixed": 1}
    assert claim_test.main(["mixed", str(tmp_path / "jobs.jsonl"), str(tmp_path / "order.json"), "trial"]) == 0
    assert json.loads(capsys.readouterr().out) == {"part": "trial", "mixed": 1}


def test_1_gives_a_gain_only_if_the_self_check_ranks_better_than_the_control():
    names = ["a", "b", "c", "d"]
    # The self-check ranks the good candidate of each exercise higher. The control gives a tie.
    gain = [candidate(f"python-{name}", good, self_check=1.0 if good else -1.0) for name in names for good in (True, False)]
    # The self-check ranks the good candidate higher in two exercises and lower in the other two.
    no_gain = [candidate(f"python-{name}", good, self_check=1.0 if good == (name in "ab") else -1.0)
               for name in names for good in (True, False)]
    # The control ranks as well as the self-check.
    tie = [candidate(f"python-{name}", good, self_check=1.0 if good else -1.0, control=1.0 if good else -1.0)
           for name in names for good in (True, False)]

    results = {}
    for title, rows in (("gain", gain), ("no gain", no_gain), ("tie", tie)):
        value, bounds = claim_test.values_with_intervals(rows)
        results[title] = (value["self-check-text"], value["test 1"], claim_test.test_1(value["test 1"], bounds["test 1"]))

    assert results == {"gain": (1.0, 0.5, "gain"), "no gain": (0.5, 0.0, "no gain"), "tie": (1.0, 0.0, "no gain")}


def test_the_interval_keeps_the_two_languages_of_one_name_together():
    rows = [candidate("python-a", True, self_check=1.0), candidate("python-a", False, self_check=-1.0),   # ranked right
            candidate("go-a", True, self_check=-1.0), candidate("go-a", False, self_check=1.0),           # ranked wrong
            candidate("python-b", True, self_check=1.0), candidate("python-b", False, self_check=-1.0)]   # ranked right

    value, bounds = claim_test.values_with_intervals(rows)

    # A draw takes two names: a and a gives 0, a and b gives 1/6, b and b gives 0.5.
    # A draw of exercises could take go-a alone, and that gives -0.5.
    assert value["test 1"] == pytest.approx(1 / 6)
    assert bounds["test 1"] == (0.0, 0.5)


def test_2_decides_from_the_checked_state_and_needs_a_good_share_of_090():
    assert [claim_test.decision(state) for state in ("failed", "passed", "unchecked", "none")] == [
        "reject", "deliver", "not decided", "not decided"]

    def result(good_delivered: int) -> tuple:
        # 100 names. Each has one delivered candidate and one bad candidate that is rejected.
        rows = [row for number in range(100) for row in (
            candidate(f"python-n{number}", number < good_delivered, state="passed"),
            candidate(f"python-n{number}", False, state="failed"))]
        value, bounds = claim_test.values_with_intervals(rows)
        return value["delivered good"], value["all good"], claim_test.test_2(value["delivered good"], bounds["test 2"])

    assert result(90) == (0.90, 0.45, "pass")
    assert result(89) == (0.89, 0.445, "fail")
    # The delivered candidates are not better than all candidates: each candidate is delivered.
    all_delivered = [candidate(f"python-n{number}", True, state="passed") for number in range(100)]
    value, bounds = claim_test.values_with_intervals(all_delivered)
    assert (value["delivered good"], claim_test.test_2(value["delivered good"], bounds["test 2"])) == (1.0, "fail")


def test_the_result_is_one_table_and_two_runs_give_the_same_bytes(tmp_path, capsys):
    jobs = [{"run": "r1", "task": "python-n", "request": 3, "job": "claim", "label": "good"},
            {"run": "r2", "task": "python-n", "request": 2, "job": "claim", "label": "bad"},
            {"run": "r3", "task": "go-n", "request": 1, "job": "empty reply", "label": "this job has no label"}]
    scores = {"self-check-text": {"r1": 2.0, "r2": -1.0}, "control": {"r1": 0.0, "r2": 0.0}}
    states = [{"run": "r1", "request": 3, "state": "passed"}, {"run": "r2", "request": 2, "state": "failed"},
              {"run": "r3", "request": 1, "state": "none"}]
    (tmp_path / "jobs.jsonl").write_text("".join(json.dumps(line) + "\n" for line in jobs))
    (tmp_path / "order.json").write_text(json.dumps(ORDER))
    (tmp_path / "states.jsonl").write_text("".join(json.dumps(line) + "\n" for line in states))
    for arm, values in scores.items():
        lines = [{"run": run, "request": 3 if run == "r1" else 2, "value": value} for run, value in values.items()]
        (tmp_path / f"{arm}.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))
    command = ["result", str(tmp_path / "jobs.jsonl"), str(tmp_path / "order.json"), str(tmp_path), str(tmp_path / "states.jsonl")]

    assert claim_test.main(command) == 0
    first = capsys.readouterr().out
    assert claim_test.main(command) == 0
    assert capsys.readouterr().out == first

    table = first.splitlines()
    assert table[0] == "| Value | Result | 95 % interval | Decision |"
    assert "| Candidates with a grade (good, bad) | 2 (1, 1) | | |" in table
    assert "| Test 1: the self-check minus the control | +0.500 | [+0.500, +0.500] | gain |" in table
    assert "| Test 2: the delivered candidates minus all candidates | +0.500 | [+0.500, +0.500] | pass |" in table
    assert "| In-exercise share of the free facts | no value | | decides nothing |" in table
    assert '| Last replies of the job "claim" | 2 | | decides nothing |' in table
    assert '| Last replies of the job "empty reply" | 1 | | decides nothing |' in table
