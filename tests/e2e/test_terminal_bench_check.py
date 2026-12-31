"""The data file of the Terminal-Bench 2.1 check (scripts/eval/terminal_bench_check.py) from invented records.

No text here comes from the benchmark. Each test writes small result files in the form of Harbor 0.32.0.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "eval"))

import terminal_bench_check as check

NOTE = {"cause": "lost package", "correction": "none", "evidence": "step 2 fails", "solution": "a mirror, 0 dollars"}


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A git checkout with the one task `sort-lines`, and COMMIT set to its commit."""
    root = tmp_path / "checkout"
    task = root / "tasks" / "sort-lines"
    task.mkdir(parents=True)
    (task / "task.toml").write_text("[environment]\ncpus = 2\nmemory_mb = 4096\n")
    git = ["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.com"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "tasks"], check=True)
    commit = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    monkeypatch.setattr(check, "COMMIT", commit)
    return root


@pytest.fixture
def records(tmp_path):
    """The records of a check before its first trial: the lock file of Harbor, the image and empty notes."""
    root = tmp_path / "records"
    (root / "jobs").mkdir(parents=True)
    (root / "images").mkdir()
    (root / "jobs" / "lock.json").write_text(json.dumps({"harbor": {"version": "0.32.0"}}))
    (root / "jobs" / "result.json").write_text(json.dumps({"n_total_trials": 2}))
    (root / "images" / "sort-lines.json").write_text(json.dumps(
        [{"RepoDigests": ["example/sort-lines@sha256:abc"], "Config": {"User": ""}}]))
    write_notes(root, {})
    return root


def write_notes(records, tasks):
    (records / "notes.json").write_text(json.dumps({"machine": "8 processors, 32 GB", "tasks": tasks}))


def write_trial(records, agent, hour, reward, error=None, environment=None):
    """One trial that starts at the given hour. The agent needs 60 seconds and the grader 30 seconds."""
    trial = records / "jobs" / f"{agent}-{hour}"
    trial.mkdir()
    (trial / "result.json").write_text(json.dumps({
        "task_name": "example/sort-lines",
        "task_id": {"path": "tasks/sort-lines"},
        "config": {"timeout_multiplier": 1.0, "agent_timeout_multiplier": None, "environment": environment or {}},
        "agent_info": {"name": agent},
        "verifier_result": None if reward is None else {"rewards": {"reward": reward}},
        "exception_info": error and {"exception_type": error},
        "started_at": f"2027-01-01T{hour:02}:00:00Z",
        "agent_execution": {"started_at": f"2027-01-01T{hour:02}:01:00Z", "finished_at": f"2027-01-01T{hour:02}:02:00Z"},
        "verifier": {"started_at": f"2027-01-01T{hour:02}:02:00Z", "finished_at": f"2027-01-01T{hour:02}:02:30Z"},
    }))


def run_check(checkout, records):
    out = records / "out.json"
    assert check.main([str(checkout), str(records), str(out)]) == 0
    return json.loads(out.read_text())


def test_a_task_passes_when_both_conditions_are_met(checkout, records):
    write_trial(records, "oracle", 1, reward=1.0)
    write_trial(records, "nop", 2, reward=0.0)

    data = run_check(checkout, records)

    assert data["harbor_version"] == "0.32.0"
    assert data["machine"] == "8 processors, 32 GB"
    assert (data["first_check"], data["last_check"]) == ("2027-01-01T01:00:00Z", "2027-01-01T02:00:00Z")
    assert data["tasks"] == {"sort-lines": {
        "status": "passed", "image_digest": "sha256:abc", "cpus": 2, "memory_mb": 4096, "user": "root", "tries": 1,
        "cause": None, "correction": None,
        "official_solution": {"reward": 1.0, "harbor_error": None, "started_at": "2027-01-01T01:00:00Z",
                              "agent_seconds": 60, "grading_seconds": 30, "tries": 1},
        "untouched_state": {"reward": 0.0, "harbor_error": None, "started_at": "2027-01-01T02:00:00Z",
                            "agent_seconds": 60, "grading_seconds": 30, "tries": 1},
    }}


def test_a_task_is_excluded_when_the_official_solution_fails(checkout, records):
    write_trial(records, "oracle", 1, reward=0.0)
    write_trial(records, "oracle", 2, reward=0.0)
    write_trial(records, "nop", 3, reward=0.0)
    write_notes(records, {"sort-lines": NOTE})

    row = run_check(checkout, records)["tasks"]["sort-lines"]

    assert (row["status"], row["tries"], row["cause"]) == ("excluded", 2, "lost package")
    assert row["solution"] == "a mirror, 0 dollars"


def test_a_task_is_excluded_when_the_untouched_state_passes(checkout, records):
    write_trial(records, "oracle", 1, reward=1.0)
    write_trial(records, "nop", 2, reward=1.0)
    write_trial(records, "nop", 3, reward=1.0)
    write_notes(records, {"sort-lines": NOTE})

    assert run_check(checkout, records)["tasks"]["sort-lines"]["status"] == "excluded"


def test_a_missing_reward_file_is_a_failure(checkout, records):
    write_trial(records, "oracle", 1, reward=None, error="RewardFileNotFoundError")
    write_trial(records, "oracle", 2, reward=None, error="RewardFileNotFoundError")
    write_trial(records, "nop", 3, reward=0.0)
    write_notes(records, {"sort-lines": NOTE})

    row = run_check(checkout, records)["tasks"]["sort-lines"]

    assert row["status"] == "excluded"
    assert row["official_solution"]["reward"] is None
    assert row["official_solution"]["harbor_error"] == "RewardFileNotFoundError"


def test_a_pass_of_the_second_try_says_so(checkout, records):
    write_trial(records, "oracle", 1, reward=0.0)
    write_trial(records, "oracle", 2, reward=1.0)
    write_trial(records, "nop", 3, reward=0.0)

    with pytest.raises(SystemExit, match="notes.json needs cause, correction for sort-lines"):
        run_check(checkout, records)

    write_notes(records, {"sort-lines": {"cause": "download stopped", "correction": "none, second try"}})
    row = run_check(checkout, records)["tasks"]["sort-lines"]

    assert (row["status"], row["tries"], row["correction"]) == ("passed", 2, "none, second try")


def test_a_failed_task_needs_a_second_try(checkout, records):
    write_trial(records, "oracle", 1, reward=0.0)
    write_trial(records, "nop", 2, reward=0.0)
    write_notes(records, {"sort-lines": NOTE})

    with pytest.raises(SystemExit, match="sort-lines did not pass and has one try only"):
        run_check(checkout, records)


def test_a_task_with_no_result_stops_the_command(checkout, records):
    write_trial(records, "oracle", 1, reward=1.0)

    with pytest.raises(SystemExit, match="sort-lines has no result of the agent nop"):
        run_check(checkout, records)


def test_a_changed_limit_stops_the_command(checkout, records):
    write_trial(records, "oracle", 1, reward=1.0, environment={"override_memory_mb": 8192})

    with pytest.raises(SystemExit, match="does not have the official limits: override_memory_mb"):
        run_check(checkout, records)
