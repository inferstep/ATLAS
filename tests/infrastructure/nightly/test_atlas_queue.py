"""The queue of the heavy runs on the development server (scripts/server/atlas_queue.py).

Most cases run the queue as the server does, as a process, with a queue folder of its own in tmp_path; the
commands it runs are short shell lines that write down what they saw. A poll is a tenth of a second.

No case lets the queue signal a process group named by a note: the cases of the nightly's stop call the helper
in this process, with a stand-in for os.killpg, and every note names a throwaway sleeping group, never group 1.
The only real signals are the ones a queue run sends to its own command's group, which it made itself.
"""
import fcntl
import json
import os
import select
import signal
import subprocess
import sys
import time
from argparse import Namespace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import atlas_queue
import nightly_run

QUEUE = Path(atlas_queue.__file__)
# A command that writes "started", and "stopped" when SIGTERM comes, and otherwise runs on.
RUNS_UNTIL_STOPPED = 'trap "echo stopped > stopped; exit 0" TERM; touch started; while true; do sleep 0.1; done'


def start_queue(tmp_path, role, *options, command):
    return subprocess.Popen([sys.executable, str(QUEUE), role, "--queue", str(tmp_path / "q"),
                             "--poll-seconds", "0.1", *options, "--", "sh", "-c", command],
                            cwd=tmp_path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


@pytest.fixture
def sleeping_group():
    """A throwaway process group that only sleeps, for a note to name."""
    sleeper = subprocess.Popen(["sleep", "60"], start_new_session=True)
    yield sleeper
    sleeper.kill()
    sleeper.wait()


def hold_the_lock(tmp_path, note):
    """Hold the queue's lock in this test, beside the note that a holder writes. Gives the open lock file."""
    (tmp_path / "q").mkdir(exist_ok=True)
    handle = open(tmp_path / "q" / "lock", "a")
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    (tmp_path / "q" / "holder.json").write_text(json.dumps(note))
    return handle


def lock_is_free(tmp_path):
    with open(tmp_path / "q" / "lock", "a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True


def wait_for(path, seconds=10):
    end = time.monotonic() + seconds
    while not path.exists():
        assert time.monotonic() < end, f"{path.name} did not appear"
        time.sleep(0.05)


def test_a_job_runs_holding_the_lock_with_its_note_and_then_frees_both(tmp_path):
    job = start_queue(tmp_path, "dev", "--what", "a fault run", command=(
        'until [ -s q/holder.json ]; do sleep 0.05; done; '  # the queue writes its note just after it starts the job
        'cat q/holder.json > note.json; echo "$ATLAS_QUEUE_CPUS $(nice)" > limits.txt; exit 3'))

    assert job.wait(timeout=20) == 3
    note = json.loads((tmp_path / "note.json").read_text())
    assert note["what"] == "a fault run"
    assert note["yields"] is True
    assert note["command"][:2] == ["sh", "-c"]
    assert note["process_group"] > 1
    # Six of the server's eight CPUs for its containers, and nice 10 for the job itself.
    assert (tmp_path / "limits.txt").read_text() == "6 10\n"
    assert lock_is_free(tmp_path)
    assert not (tmp_path / "q" / "holder.json").exists()


def test_a_job_waits_while_another_run_holds_the_queue(tmp_path, sleeping_group):
    held = hold_the_lock(tmp_path, {"what": "the nightly run", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": False})
    job = start_queue(tmp_path, "dev", command="touch ran")

    time.sleep(1)
    assert job.poll() is None
    assert not (tmp_path / "ran").exists()
    held.close()
    assert job.wait(timeout=20) == 0
    assert (tmp_path / "ran").exists()


def test_the_nightly_asks_a_job_to_yield_and_the_job_stops_its_command(tmp_path):
    job = start_queue(tmp_path, "dev", command=RUNS_UNTIL_STOPPED)
    wait_for(tmp_path / "started")

    nightly = start_queue(tmp_path, "nightly", command='echo "$ATLAS_QUEUE_LATE_MINUTES" > late.txt')

    assert nightly.wait(timeout=20) == 0
    assert "asked for it" in nightly.stdout.read()
    assert job.wait(timeout=20) == 0
    assert (tmp_path / "stopped").read_text() == "stopped\n"
    assert (tmp_path / "late.txt").read_text() == "0\n"
    # The nightly's request ends with it.
    assert lock_is_free(tmp_path)
    assert not (tmp_path / "q" / "yield").exists()


def test_a_job_stops_its_command_when_it_is_told_to_stop(tmp_path):
    # SIGHUP is what a dropped ssh sends; the command runs in a group of its own and must not run on unqueued.
    job = start_queue(tmp_path, "dev", command=RUNS_UNTIL_STOPPED)
    wait_for(tmp_path / "started")

    job.send_signal(signal.SIGHUP)

    assert job.wait(timeout=20) == 0
    assert (tmp_path / "stopped").read_text() == "stopped\n"
    assert lock_is_free(tmp_path)


def test_the_nightly_runs_nothing_and_ends_with_status_75_when_a_stuck_holder_keeps_the_queue(tmp_path,
                                                                                         sleeping_group):
    # The note names a command the group does not run, so the nightly refuses to signal it. After its waits the
    # holder still holds the lock, and the nightly gives up: it never uses the card beside another run.
    held = hold_the_lock(tmp_path, {"what": "a stuck job", "command": ["not", "this"],
                                    "process_group": sleeping_group.pid, "yields": True})

    nightly = start_queue(tmp_path, "nightly", "--yield-wait-minutes", "0.01", "--stop-wait-minutes", "0.01",
                          command="touch nightly-started")

    assert nightly.wait(timeout=20) == 75
    output = nightly.stdout.read()
    assert "does not run the noted command" in output
    assert "the nightly gives up" in output
    assert "not started" in output
    assert not (tmp_path / "nightly-started").exists()
    assert not (tmp_path / "q" / "yield").exists()
    held.close()


def test_a_yield_request_older_than_12_hours_is_ignored(tmp_path):
    (tmp_path / "q").mkdir()
    asked = datetime.now(timezone.utc) - timedelta(hours=13)
    (tmp_path / "q" / "yield").write_text(asked.isoformat(timespec="seconds") + "\n")

    job = start_queue(tmp_path, "dev", command="sleep 0.5; touch ran")

    assert job.wait(timeout=20) == 0
    assert (tmp_path / "ran").exists()


def test_the_nightly_stops_a_holder_that_does_not_yield_after_its_wait(tmp_path, sleeping_group):
    held = hold_the_lock(tmp_path, {"what": "a stuck job", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": True})
    sent = []

    handle = atlas_queue.wait_for_the_lock(tmp_path / "q", "nightly", None, poll_s=0.05, yield_wait_s=0.2,
                                           stop_wait_s=0.2, kill=lambda group, signum: sent.append((group, signum)))

    assert handle is None
    assert sent == [(sleeping_group.pid, signal.SIGTERM)]
    held.close()


def test_the_nightly_never_stops_a_smoke_run_and_goes_before_a_waiting_job(tmp_path, sleeping_group):
    held = hold_the_lock(tmp_path, {"what": "the smoke run", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": False})
    nightly = start_queue(tmp_path, "nightly", "--yield-wait-minutes", "0.01", command="sleep 1; touch nightly-done")
    wait_for(tmp_path / "q" / "yield")
    job = start_queue(tmp_path, "dev", command="test -e nightly-done && touch ran-after-the-nightly")

    time.sleep(1.5)
    assert sleeping_group.poll() is None
    assert nightly.poll() is None
    assert job.poll() is None
    held.close()

    assert nightly.wait(timeout=20) == 0
    assert (tmp_path / "nightly-done").exists()
    assert job.wait(timeout=20) == 0
    assert (tmp_path / "ran-after-the-nightly").exists()


@pytest.mark.parametrize("group, command, refused_because", [
    (1, ["init"], "no job runs in it"),
    (0, ["x"], "no job runs in it"),
    (None, ["x"], "no job runs in it"),
    ("own", ["x"], "this run's own"),
    ("sleeper", ["another", "command"], "does not run the noted command"),
    ("ended", ["sleep", "60"], "does not run the noted command"),
])
def test_the_nightly_refuses_to_signal_a_group_the_note_cannot_name_safely(sleeping_group, group, command,
                                                                          refused_because):
    if group == "own":
        group = os.getpgrp()
        # In a container the tests can run in group 1, and the first rule refuses it.
        refused_because = refused_because if group > 1 else "no job runs in it"
    elif group == "sleeper":
        group = sleeping_group.pid
    elif group == "ended":
        ended = subprocess.Popen(["sleep", "60"], start_new_session=True)
        ended.kill()
        ended.wait()
        group = ended.pid
    sent = []

    done = atlas_queue.stop_the_holder({"process_group": group, "command": command},
                                       kill=lambda group, signum: sent.append((group, signum)))

    assert done.startswith("refused")
    assert refused_because in done
    assert sent == []


@pytest.mark.parametrize("role, options", [
    ("smoke", ["--wait-minutes", "0"]),
    ("dev", ["--floor-gib", "1000000"]),
    ("dev", ["--home-floor-gib", "1000000"]),
], ids=["a smoke run whose wait has ended", "a job when / is too full", "a job when the home folder is too full"])
def test_a_run_that_cannot_start_runs_nothing_and_ends_with_status_75(tmp_path, sleeping_group, role, options):
    held = hold_the_lock(tmp_path, {"what": "a job", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": True})

    run = start_queue(tmp_path, role, *options, command="touch ran")

    assert run.wait(timeout=20) == 75
    assert "not started" in run.stdout.read()
    assert not (tmp_path / "ran").exists()
    held.close()


def test_a_running_job_stops_when_a_disk_falls_under_its_floor(tmp_path, monkeypatch, capsys):
    # The queue's own handlers of SIGTERM, SIGHUP and SIGINT stay out of this test's process.
    monkeypatch.setattr(atlas_queue.signal, "signal", lambda *_: None)
    (tmp_path / "q").mkdir()

    status = atlas_queue.run_holding_the_queue(tmp_path / "q", ["sleep", "60"], ["sleep", "60"], "a job", None,
                                               True, 0.1, {str(tmp_path): 10**18}, dict(os.environ))

    assert status == 128 + signal.SIGTERM
    assert f'"{tmp_path}" has less than' in capsys.readouterr().out


def test_the_nightly_run_and_a_queued_job_never_hold_the_lock_of_the_card_at_once(tmp_path, monkeypatch):
    # Each takes its lock at its default place in the home folder, as on the server. A queued job may use the card.
    monkeypatch.setenv("HOME", str(tmp_path))
    the_nightlys_lock = nightly_run.parse(["--dir", str(tmp_path)]).queue / "lock"

    job = subprocess.Popen([sys.executable, str(QUEUE), "dev", "--poll-seconds", "0.1", "--", "sh", "-c",
                            "touch started; sleep 3"], cwd=tmp_path)
    wait_for(tmp_path / "started")
    with nightly_run.lock(the_nightlys_lock) as held:
        assert held is None
    assert job.wait(timeout=20) == 0

    with nightly_run.lock(the_nightlys_lock) as held:
        assert held is not None
        smoke = subprocess.run([sys.executable, str(QUEUE), "smoke", "--wait-minutes", "0", "--", "touch", "ran"],
                               cwd=tmp_path, timeout=20)
    assert smoke.returncode == atlas_queue.NOT_STARTED
    assert not (tmp_path / "ran").exists()


TIMER_TAKE_THE_CARD = """
import argparse, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import nightly_run
args = argparse.Namespace(queue=Path(sys.argv[2]), yield_wait_minutes=float(sys.argv[3]))
held = nightly_run.take_the_card(args, {"mode": "night"})
if held is None:
    sys.exit(75)
with held:
    Path(sys.argv[4]).write_text("acquired\\n", encoding="utf-8")
"""


def start_timer_take_the_card(tmp_path, wait_minutes, marker_name="timer-ran"):
    scripts_dir = str(Path(nightly_run.__file__).resolve().parent)
    return subprocess.Popen(
        [sys.executable, "-c", TIMER_TAKE_THE_CARD, scripts_dir, str(tmp_path / "q"),
         str(wait_minutes), str(tmp_path / marker_name)],
        cwd=tmp_path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )


def wait_for_output(process, needle, seconds=15):
    deadline = time.monotonic() + seconds
    seen = []
    while time.monotonic() < deadline:
        ready, _, _ = select.select([process.stdout], [], [], 0.1)
        if not ready:
            assert process.poll() is None, f"process exited early ({process.returncode}): {''.join(seen)}"
            continue
        line = process.stdout.readline()
        if not line:
            break
        seen.append(line)
        if needle in line:
            return "".join(seen)
    raise AssertionError(f"{needle!r} did not appear in output: {''.join(seen)}")


def stop_processes(*processes):
    for proc in processes:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)


@pytest.mark.parametrize("leaver", ["timer", "queue"])
def test_a_remaining_overnight_request_survives_when_the_other_overnight_caller_ends(tmp_path, sleeping_group, leaver):
    q = tmp_path / "q"
    held = hold_the_lock(tmp_path, {"what": "a smoke run", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": False})
    nightly = timer = dev = None
    try:
        nightly = start_queue(tmp_path, "nightly", command="touch nightly-ran")
        timer = start_timer_take_the_card(tmp_path, wait_minutes=0.04 if leaver == "timer" else 1)
        wait_for_output(nightly, "asked for it")
        wait_for_output(timer, "asked for it")

        if leaver == "timer":
            assert timer.wait(timeout=20) == atlas_queue.NOT_STARTED
            assert nightly.poll() is None
            survivor, marker = nightly, tmp_path / "nightly-ran"
        else:
            nightly.send_signal(signal.SIGTERM)
            assert nightly.wait(timeout=20) == 128 + signal.SIGTERM
            assert timer.poll() is None
            survivor, marker = timer, tmp_path / "timer-ran"

        assert atlas_queue.a_yield_request_stands(q)
        asked = datetime.fromisoformat((q / "yield").read_text(encoding="utf-8").strip())
        assert atlas_queue.now() - asked < atlas_queue.YIELD_REQUEST_LIFETIME

        dev = start_queue(tmp_path, "dev", command="touch dev-ran")
        time.sleep(0.5)
        assert dev.poll() is None
        assert not (tmp_path / "dev-ran").exists()

        held.close()
        held = None

        assert survivor.wait(timeout=20) == 0
        assert marker.exists()
        assert dev.wait(timeout=20) == 0
        assert (tmp_path / "dev-ran").exists()
        assert not atlas_queue.a_yield_request_stands(q)
        assert not (q / "yield").exists()
    finally:
        if held is not None:
            held.close()
        stop_processes(nightly, timer, dev)


def test_cleanup_by_a_caller_that_never_published_a_request_leaves_other_requests_intact(tmp_path, sleeping_group):
    q = tmp_path / "q"
    held = hold_the_lock(tmp_path, {"what": "a smoke run", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": False})
    nightly = None
    try:
        nightly = start_queue(tmp_path, "nightly", command="touch nightly-ran")
        wait_for_output(nightly, "asked for it")

        # Both calls give up before publishing a request: neither may erase the waiting nightly's request.
        assert nightly_run.take_the_card(Namespace(queue=q, yield_wait_minutes=0), {"mode": "night"}) is None
        assert nightly_run.take_the_card(Namespace(queue=q, yield_wait_minutes=1), {"mode": "one commit"}) is None
        assert atlas_queue.a_yield_request_stands(q)
        assert (q / "yield").exists()

        held.close()
        held = None
        assert nightly.wait(timeout=20) == 0
        assert (tmp_path / "nightly-ran").exists()
        assert not (q / "yield").exists()
    finally:
        if held is not None:
            held.close()
        stop_processes(nightly)


def test_a_night_that_is_the_command_of_the_queued_job_uses_the_card_under_that_jobs_lock(tmp_path):
    # As a card booking runs a night by hand: the queue's dev job holds the lock, and its command is the night itself.
    # The night may wait a whole minute, so a request to yield would stop the job's command before it ends.
    scripts_dir = str(Path(nightly_run.__file__).resolve().parent)
    job = subprocess.run([sys.executable, str(QUEUE), "dev", "--queue", str(tmp_path / "q"), "--poll-seconds", "0.1",
                          "--", sys.executable, "-c", TIMER_TAKE_THE_CARD, scripts_dir, str(tmp_path / "q"), "1",
                          str(tmp_path / "night-ran")], cwd=tmp_path, capture_output=True, text=True, timeout=30)

    assert job.returncode == 0, job.stdout + job.stderr
    assert (tmp_path / "night-ran").read_text() == "acquired\n"
    assert not (tmp_path / "q" / "yield").exists()


def test_a_stale_yield_request_cannot_hide_a_fresh_one(tmp_path, sleeping_group):
    q = tmp_path / "q"
    held = hold_the_lock(tmp_path, {"what": "a smoke run", "command": ["sleep", "60"],
                                    "process_group": sleeping_group.pid, "yields": False})
    stale = (datetime.now(timezone.utc) - timedelta(hours=13)).isoformat(timespec="seconds") + "\n"
    (q / "yield").write_text(stale, encoding="utf-8")
    (q / "yield.requests").mkdir(exist_ok=True)
    (q / "yield.requests" / "stale-caller").write_text(stale, encoding="utf-8")
    assert not atlas_queue.a_yield_request_stands(q)

    nightly = None
    try:
        nightly = start_queue(tmp_path, "nightly", command="touch nightly-ran")
        wait_for_output(nightly, "asked for it")

        assert atlas_queue.a_yield_request_stands(q)
        asked = datetime.fromisoformat((q / "yield").read_text(encoding="utf-8").strip())
        assert atlas_queue.now() - asked < timedelta(minutes=1)

        held.close()
        held = None
        assert nightly.wait(timeout=20) == 0
        assert (tmp_path / "nightly-ran").exists()
        assert not (q / "yield").exists()
    finally:
        if held is not None:
            held.close()
        stop_processes(nightly)
