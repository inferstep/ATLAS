"""The data file of the Terminal-Bench checks (scripts/eval/terminal_bench_check.py) from invented records.

No text here comes from the benchmark. Each test writes small result files in the form of Harbor 0.32.0.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "eval"))

import terminal_bench_check as check

SEPARATE_GRADER = """
[environment]
cpus = 2
memory_mb = 4096
storage_mb = 10240
[verifier]
environment_mode = "separate"
[verifier.environment]
cpus = 8
memory_mb = 16384
storage_mb = 20480
"""
GRAPHICS_CARD = """
[environment]
cpus = 4
memory_mb = 16384
storage_mb = 30720
gpus = 1
gpu_types = ["H100"]
[verifier]
environment_mode = "separate"
"""
NOTE = {"cause": "lost package", "correction": "none", "evidence": "step 2 fails", "solution": "a mirror, 0 dollars"}


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A checkout with the one task `sort-lines` in the form of version 2.1."""
    return write_checkout(tmp_path, monkeypatch, {"sort-lines": "[agent]\ntimeout_sec = 900\n[environment]\ncpus = 2\nmemory_mb = 4096\n"})


def write_checkout(tmp_path, monkeypatch, task_files):
    """A git checkout with one task for each entry {name: text of task.toml}. The command accepts its commit."""
    root = tmp_path / "checkout"
    for name, text in task_files.items():
        (root / "tasks" / name).mkdir(parents=True)
        (root / "tasks" / name / "task.toml").write_text(text)
    git = ["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.com"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "tasks"], check=True)
    commit = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    monkeypatch.setitem(check.DATASETS, commit, "example/tasks")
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
        [{"RepoDigests": ["example/sort-lines@sha256:abc"], "Config": {}}]))
    write_notes(root, {})
    return root


def write_notes(records, tasks):
    (records / "notes.json").write_text(json.dumps({"machine": "8 processors, 32 GB", "tasks": tasks}))


def write_trial(records, agent, hour, reward, error=None, environment=None, grading="shared", agent_options=None,
                checksum="c0ffee", task="sort-lines"):
    """One trial that starts at the given hour. Its steps need 20, 60 (agent) and 30 (grader) seconds."""
    trial = records / "jobs" / f"{agent}-{hour}"
    trial.mkdir()
    (trial / "result.json").write_text(json.dumps({
        "task_name": f"example/{task}",
        "task_id": {"path": f"tasks/{task}"},
        "config": {"timeout_multiplier": 1.0, "agent_timeout_multiplier": None, "environment": environment or {},
                   "agent": agent_options or {}},
        "agent_info": {"name": agent},
        "task_checksum": checksum,
        "verifier_environment_mode": grading,
        "environment_setup": {"started_at": f"2027-01-01T{hour:02}:00:00Z",
                              "finished_at": f"2027-01-01T{hour:02}:00:20Z"},
        "verifier_result": None if reward is None else {"rewards": {"reward": reward}},
        "exception_info": error and {"exception_type": error},
        "started_at": f"2027-01-01T{hour:02}:00:00Z",
        "agent_execution": {"started_at": f"2027-01-01T{hour:02}:01:00Z", "finished_at": f"2027-01-01T{hour:02}:02:00Z"},
        "verifier": {"started_at": f"2027-01-01T{hour:02}:02:00Z", "finished_at": f"2027-01-01T{hour:02}:02:30Z"},
    }))


def run_check(checkout, records):
    out = records / "out.json"
    assert check.main(["check", str(checkout), str(records), str(out)]) == 0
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


def test_a_task_with_its_own_grader_passes(tmp_path, monkeypatch, records):
    checkout = write_checkout(tmp_path, monkeypatch, {"sort-lines": SEPARATE_GRADER})
    (records / "images" / "sort-lines.json").write_text(json.dumps(
        [{"Id": "sha256:built", "RepoDigests": [], "Config": {"User": "agent"}}]))
    write_trial(records, "oracle", 1, reward=1.0, grading="separate")
    write_trial(records, "nop", 2, reward=0.0, grading="separate")

    row = run_check(checkout, records)["tasks"]["sort-lines"]

    assert (row["status"], row["user"], row["image_id"]) == ("passed", "agent", "sha256:built")
    assert "image_digest" not in row
    assert (row["cpus"], row["memory_mb"], row["disk_mb"]) == (2, 4096, 10240)
    assert row["grader_resources"] == {"cpus": 8, "memory_mb": 16384, "disk_mb": 20480}
    assert row["task_checksum"] == "c0ffee"
    assert row["environment_seconds"] == {"official_solution": 20, "untouched_state": 20}


def test_a_shared_grading_container_stops_the_command_for_a_task_with_its_own_grader(tmp_path, monkeypatch, records):
    checkout = write_checkout(tmp_path, monkeypatch, {"sort-lines": SEPARATE_GRADER})
    (records / "images" / "sort-lines.json").write_text(json.dumps([{"Id": "sha256:built", "Config": {}}]))
    write_trial(records, "oracle", 1, reward=1.0, grading="shared")
    write_trial(records, "nop", 2, reward=0.0, grading="separate")

    with pytest.raises(SystemExit, match="sort-lines has a result without the separate grading container"):
        run_check(checkout, records)


def test_a_task_that_needs_a_graphics_card_is_not_run(tmp_path, monkeypatch, records, capsys):
    checkout = write_checkout(tmp_path, monkeypatch, {"sort-lines": SEPARATE_GRADER, "train-fast": GRAPHICS_CARD})
    (records / "images" / "sort-lines.json").write_text(json.dumps([{"Id": "sha256:built", "Config": {}}]))
    write_trial(records, "oracle", 1, reward=1.0, grading="separate")
    write_trial(records, "nop", 2, reward=0.0, grading="separate")
    write_notes(records, {"train-fast": {"cause": "no H100", "evidence": "gpus = 1", "solution": "rent, 5 dollars"}})

    tasks = run_check(checkout, records)["tasks"]

    assert tasks["sort-lines"]["status"] == "passed"
    assert tasks["train-fast"] == {
        "status": "not_run", "cpus": 4, "memory_mb": 16384, "disk_mb": 30720, "gpus": 1, "gpu_types": ["H100"],
        "grader_resources": None, "cause": "no H100", "correction": None, "evidence": "gpus = 1",
        "solution": "rent, 5 dollars",
    }
    assert "1 of 2 tasks passed the check" in capsys.readouterr().out


def test_a_result_of_a_graphics_card_task_stops_the_command(tmp_path, monkeypatch, records):
    checkout = write_checkout(tmp_path, monkeypatch, {"sort-lines": GRAPHICS_CARD})
    write_trial(records, "oracle", 1, reward=1.0, grading="separate")

    with pytest.raises(SystemExit, match="sort-lines needs a graphics card, and the records have a result for it"):
        run_check(checkout, records)


def test_a_changed_time_limit_of_the_agent_stops_the_command(checkout, records):
    write_trial(records, "oracle", 1, reward=1.0, agent_options={"override_timeout_sec": 60})

    with pytest.raises(SystemExit, match="does not have the official limits: override_timeout_sec"):
        run_check(checkout, records)


def test_a_note_cannot_set_a_measured_field(checkout, records):
    write_trial(records, "oracle", 1, reward=0.0)
    write_trial(records, "oracle", 2, reward=0.0)
    write_trial(records, "nop", 3, reward=0.0)
    write_notes(records, {"sort-lines": NOTE | {"status": "passed"}})

    with pytest.raises(SystemExit, match="notes.json must not set status for sort-lines"):
        run_check(checkout, records)


def test_an_earlier_try_with_another_grading_mode_stops_the_command(tmp_path, monkeypatch, records):
    checkout = write_checkout(tmp_path, monkeypatch, {"sort-lines": SEPARATE_GRADER})
    (records / "images" / "sort-lines.json").write_text(json.dumps([{"Id": "sha256:built", "Config": {}}]))
    write_trial(records, "oracle", 1, reward=0.0, grading="shared")
    write_trial(records, "oracle", 2, reward=1.0, grading="separate")
    write_trial(records, "nop", 3, reward=0.0, grading="separate")

    with pytest.raises(SystemExit, match="sort-lines has a result without the separate grading container"):
        run_check(checkout, records)


def test_an_earlier_try_with_other_task_files_stops_the_command(checkout, records):
    write_trial(records, "oracle", 1, reward=0.0, checksum="older")
    write_trial(records, "oracle", 2, reward=1.0)
    write_trial(records, "nop", 3, reward=0.0)
    write_notes(records, {"sort-lines": {"cause": "download stopped", "correction": "none, second try"}})

    with pytest.raises(SystemExit, match="the results of sort-lines come from different task files"):
        run_check(checkout, records)


@pytest.fixture
def two_tasks(tmp_path, monkeypatch):
    """A checkout with the tasks `count-words` and `sort-lines`, for the command `score`."""
    task_file = "[agent]\ntimeout_sec = 900\n[environment]\ncpus = 2\nmemory_mb = 4096\n"
    return write_checkout(tmp_path, monkeypatch, {"count-words": task_file, "sort-lines": task_file})


def run_score(checkout, records, capsys, repeats=1):
    assert check.main(["score", str(checkout), str(records / "jobs"), str(repeats)]) == 0
    return json.loads(capsys.readouterr().out.splitlines()[-1])


def test_the_score_counts_the_successful_runs_of_all_repeats(two_tasks, records, capsys):
    write_trial(records, "terminus-2", 1, reward=1.0, task="sort-lines")
    write_trial(records, "terminus-2", 2, reward=1.0, task="sort-lines")
    write_trial(records, "terminus-2", 3, reward=1.0, task="count-words")
    write_trial(records, "terminus-2", 4, reward=0.0, task="count-words")

    assert run_score(two_tasks, records, capsys, repeats=2) == {
        "planned_runs": 4, "successful_runs": 3, "runs_without_result": 0, "runs_without_reward": 0, "score": 0.75}


def test_reward_0_is_a_failure_in_the_score(two_tasks, records, capsys):
    write_trial(records, "terminus-2", 1, reward=1.0, task="sort-lines")
    write_trial(records, "terminus-2", 2, reward=0.0, task="count-words")

    assert run_score(two_tasks, records, capsys)["score"] == 0.5


def test_an_error_with_no_reward_stays_in_the_divisor(two_tasks, records, capsys):
    write_trial(records, "terminus-2", 1, reward=1.0, task="sort-lines")
    write_trial(records, "terminus-2", 2, reward=None, error="VerifierTimeoutError", task="count-words")

    result = run_score(two_tasks, records, capsys)

    assert (result["planned_runs"], result["runs_without_reward"], result["score"]) == (2, 1, 0.5)


def test_a_missing_run_stays_in_the_divisor(two_tasks, records, capsys):
    write_trial(records, "terminus-2", 1, reward=1.0, task="sort-lines")

    result = run_score(two_tasks, records, capsys)

    assert (result["planned_runs"], result["runs_without_result"], result["score"]) == (2, 1, 0.5)


def test_an_excluded_task_stays_in_the_divisor(checkout, records, capsys):
    write_trial(records, "oracle", 1, reward=0.0)
    write_trial(records, "oracle", 2, reward=0.0)
    write_trial(records, "nop", 3, reward=0.0)
    write_notes(records, {"sort-lines": NOTE})
    assert run_check(checkout, records)["tasks"]["sort-lines"]["status"] == "excluded"
    arm = records / "arm"
    (arm / "jobs").mkdir(parents=True)
    write_trial(arm, "terminus-2", 4, reward=0.0)

    result = run_score(checkout, arm, capsys)

    assert (result["planned_runs"], result["score"]) == (1, 0.0)


def test_more_results_than_planned_runs_stop_the_score(two_tasks, records):
    write_trial(records, "terminus-2", 1, reward=0.0, task="sort-lines")
    write_trial(records, "terminus-2", 2, reward=1.0, task="sort-lines")

    with pytest.raises(SystemExit, match="sort-lines has 2 results for 1 planned runs"):
        check.main(["score", str(two_tasks), str(records / "jobs"), "1"])


def test_the_score_accepts_only_the_time_limit_of_aa(two_tasks, records, capsys):
    write_trial(records, "terminus-2", 1, reward=1.0, agent_options={"override_timeout_sec": 7200})
    assert run_score(two_tasks, records, capsys)["score"] == 0.5

    write_trial(records, "terminus-2", 2, reward=1.0, agent_options={"override_timeout_sec": 9000}, task="count-words")
    with pytest.raises(SystemExit, match="does not have the official limits: override_timeout_sec"):
        check.main(["score", str(two_tasks), str(records / "jobs"), "1"])
