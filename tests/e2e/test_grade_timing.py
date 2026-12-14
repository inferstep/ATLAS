"""scripts/eval/grade_timing.py, with a fake docker and a fake clock."""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import grade_timing
from suite import Task


def test_timed_grade_splits_the_time_at_the_container_events(tmp_path):
    task = Task(id="t01", dir=tmp_path, mode="work", runtime="go", network=False, grader_timeout_s=600)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    # The clock is read at: the begin, the end of the copy, the start of the
    # event stream, the call of docker run, its return, and the end.
    clock = iter([1000.0, 1002.0, 1002.5, 1003.0, 1620.0, 1621.5]).__next__

    def fake_run(argv, **kwargs):
        assert argv[:2] == ["docker", "run"]
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="")

    class FakeEvents:
        def __init__(self, argv, **kwargs):
            assert argv[:2] == ["docker", "events"]

        def communicate(self, timeout=None):
            return "1007000000000 start\n1612000000000 die\n", None

    got = grade_timing.timed_grade(task, workspace, "img", run=fake_run, popen=FakeEvents, clock=clock)

    assert got == {"grader_timeout_s": 600, "outcome": "fail", "copy_s": 2.0, "start_s": 4.0,
                   "check_s": 605.0, "removal_s": 8.0, "cleanup_s": 1.5, "total_s": 621.5}


def test_timed_grade_counts_the_removal_after_the_time_limit_as_removal(tmp_path):
    task = Task(id="t01", dir=tmp_path, mode="work", runtime="python", network=False, grader_timeout_s=120)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    # The clock is read at: the begin, the end of the copy, the start of the
    # event stream, the call of docker run, its time limit, the return of
    # docker rm, and the end.
    clock = iter([1000.0, 1002.0, 1002.5, 1003.0, 1188.0, 1193.0, 1193.5]).__next__

    def fake_run(argv, **kwargs):
        if argv[:2] == ["docker", "run"]:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        assert argv[:3] == ["docker", "rm", "-f"]
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    class FakeEvents:
        def __init__(self, argv, **kwargs):
            assert argv[:2] == ["docker", "events"]

        def communicate(self, timeout=None):
            # The container dies during docker rm, after the time limit of docker run.
            return "1007000000000 start\n1190000000000 die\n", None

    got = grade_timing.timed_grade(task, workspace, "img", run=fake_run, popen=FakeEvents, clock=clock)

    assert got == {"grader_timeout_s": 120, "outcome": "grader_error", "copy_s": 2.0, "start_s": 4.0,
                   "check_s": 183.0, "removal_s": 3.0, "cleanup_s": 0.5, "total_s": 193.5}
