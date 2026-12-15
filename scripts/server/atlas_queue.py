#!/usr/bin/env python3
"""One queue for the heavy runs on the development server.

Every heavy run takes one lock: the nightly run, the smoke run, and each development job (a planted-fault run,
a full test suite). The lock is a flock on <queue>/lock, so a run that crashes frees it by itself. The holder
writes a note beside it, <queue>/holder.json: what runs, its command, its process group, since when, when it
expects to end, and whether it yields. The nightly signals a holder's group only when that group's leader still
runs the noted command, and never a group of 1 or less or its own: a wrong note cannot stop another process.

The lock is also the lock of the graphics card: scripts/nightly_run.py takes <queue>/lock itself (its --queue) before
it uses the card, so a queued job never holds the card beside a nightly or smoke run. Its timer starts it directly,
not through this queue. A run that is itself the command of the job that holds the lock (a night started by hand
through a card booking) finds that with this_run_is_the_holder below, and uses the card under the job's lock.
A night of nightly_run.py waits for the lock with wait_for_the_lock below, so it asks a job to yield as the nightly
does here; it never stops a job itself, and when the job has not yielded in its wait it skips the night.

Only a development job reads the nightly's request, so the request keeps back development jobs only:
  - The nightly: when the lock is held, it asks for the queue (it records its own request under
    <queue>/yield.requests and keeps <queue>/yield at the freshest live time). A development
    job that sees the request waits before it tries the lock. A queued smoke run does not read the request. It can take
    a freed lock before the nightly looks again. The nightly then waits for that short run. A job that yields and holds
    the lock gets up to 20 minutes; then the nightly stops the holder's process group itself with SIGTERM and waits up
    to 2 more minutes. When the holder still holds the lock then, the nightly runs nothing and ends with status 75: it
    never uses the card beside another run.
    It never stops a smoke run, which is short and bounded. Its request stands until its wait ends; a request older
    than 12 hours comes from a nightly run that crashed, and is ignored.
  - The smoke: it waits for the lock as many minutes as it is given, and then gives up until its next look.
    It does not wait for the nightly's request.
  - A development job: it waits for the lock, and for no request of the nightly to stand, and never stops
    another run. It runs with nice, and it stops its own command with SIGTERM when the nightly asks it to
    yield, when the free space of "/" (Docker's data) or of the home folder (the records of the bookings)
    falls under its floor, or when it gets SIGTERM, SIGHUP (a dropped ssh) or SIGINT itself. A planted-fault
    run then ends cleanly: it removes its containers and its copy, and writes the records it did not run.

nice reaches only the job's own process, not the containers it starts: Docker runs those, and their limit is
each container's --cpus. A job is given ATLAS_QUEUE_CPUS (6 of the server's 8) in its environment, for the
limits of its own containers.

usage: atlas_queue.py <nightly|smoke|dev> [options] -- <command> [arguments...]
  --queue DIR            the queue's folder (default: ~/atlas-queue)
  --what TEXT            what runs, for the note (default: the command)
  --expected-minutes N   how long it expects to run, for the note
  --wait-minutes N       smoke: how long it waits for the lock (default: no limit)
  --floor-gib N          dev: the least free space it leaves on "/" (default 6: the nightly's 5 and 1)
  --home-floor-gib N     dev: the least free space it leaves in the home folder (default 2: room for the
                         writes that go on after the jobs stop)
  --poll-seconds N, --yield-wait-minutes N, --stop-wait-minutes N   the waits (defaults 5, 20, 2)
The status is the command's, or 75 when the command did not start (the lock stayed held, or a disk was too full).
The nightly gives its command ATLAS_QUEUE_LATE_MINUTES, the minutes it waited for the lock, for its report.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

NOT_STARTED = 75
JOB_CPUS = 6
STOPPING_SIGNALS = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
YIELD_REQUEST_LIFETIME = timedelta(hours=12)
YIELD_REQUESTS_DIR = "yield.requests"


def now() -> datetime:
    return datetime.now(timezone.utc)


def try_to_take(lock_path: Path):
    """The open lock file when this process now holds the lock, or None when another run holds it."""
    handle = open(lock_path, "a", encoding="utf-8")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def _read_timestamp(path: Path) -> datetime | None:
    try:
        asked = datetime.fromisoformat(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    return asked if asked.tzinfo is not None else None


@contextlib.contextmanager
def _yield_state_lock(queue: Path):
    """Serialize updates to per-caller yield requests and the shared <queue>/yield timestamp."""
    with open(queue / "yield.lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _sync_yield_file(queue: Path, reference_time: datetime) -> None:
    """Refresh <queue>/yield from the live per-caller requests, pruning expired or unreadable entries."""
    requests_dir = queue / YIELD_REQUESTS_DIR
    freshest: datetime | None = None
    if requests_dir.is_dir():
        for entry in list(requests_dir.iterdir()):
            asked = _read_timestamp(entry)
            if asked is None or reference_time - asked >= YIELD_REQUEST_LIFETIME:
                entry.unlink(missing_ok=True)
            elif freshest is None or asked > freshest:
                freshest = asked
    if freshest is None:
        (queue / "yield").unlink(missing_ok=True)
        return
    # Written whole, then renamed into place: a reader never sees a missing or half-written timestamp.
    (queue / "yield.new").write_text(freshest.isoformat(timespec="seconds") + "\n", encoding="utf-8")
    os.replace(queue / "yield.new", queue / "yield")


def publish_yield_request(queue: Path, request_id: str) -> None:
    """Record this caller's yield request and update <queue>/yield to the freshest live timestamp."""
    with _yield_state_lock(queue):
        requests_dir = queue / YIELD_REQUESTS_DIR
        requests_dir.mkdir(exist_ok=True)
        asked = now()
        (requests_dir / request_id).write_text(asked.isoformat(timespec="seconds") + "\n", encoding="utf-8")
        _sync_yield_file(queue, asked)


def withdraw_yield_request(queue: Path, request_id: str | None) -> None:
    """Remove only this caller's yield request and keep <queue>/yield alive for any remaining caller."""
    if not request_id:
        return
    with _yield_state_lock(queue):
        try:
            (queue / YIELD_REQUESTS_DIR / request_id).unlink()
        except FileNotFoundError:
            return
        _sync_yield_file(queue, now())


def a_yield_request_stands(queue: Path) -> bool:
    """Whether the nightly's request for the queue stands. One older than 12 hours is from a crashed nightly."""
    asked = _read_timestamp(queue / "yield")
    if asked is None:
        return False
    return now() - asked < YIELD_REQUEST_LIFETIME


def read_note(queue: Path) -> dict:
    try:
        return json.loads((queue / "holder.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_note(queue: Path, what: str, command: list, process_group: int, expected_minutes: float | None,
               yields: bool) -> None:
    since = now()
    note = {"what": what, "command": command, "process_group": process_group,
            "since": since.isoformat(timespec="seconds"),
            "expected_end": (since + timedelta(minutes=expected_minutes)).isoformat(timespec="seconds")
            if expected_minutes else None, "yields": yields}
    # Written whole, then renamed into place: a reader never finds half a note.
    (queue / "holder.json.new").write_text(json.dumps(note) + "\n", encoding="utf-8")
    os.replace(queue / "holder.json.new", queue / "holder.json")


def leader_command(group: int) -> list | None:
    """The command line of a process group's leader, or None when it cannot be read (no such process)."""
    try:
        raw = Path(f"/proc/{group}/cmdline").read_bytes()
    except OSError:
        return None
    return [part.decode("utf-8", "replace") for part in raw.split(b"\0")[:-1]]


def this_run_is_the_holder(queue: Path) -> bool:
    """True when the holder's note names this process's own group, and that group's leader runs the noted command:
    this run is the queued job's own command, so it uses the card under the job's lock. It only reads."""
    holder = read_note(queue)
    own_group = os.getpgrp()
    return holder.get("process_group") == own_group and leader_command(own_group) == holder.get("command")


def stop_the_holder(holder: dict, kill=os.killpg) -> str:
    """Send SIGTERM to the holder's process group, unless the note cannot name it safely. Gives what was done."""
    group = holder.get("process_group")
    if not isinstance(group, int) or group <= 1:
        return f"refused to stop process group {group!r}: no job runs in it"
    if group == os.getpgrp():
        return f"refused to stop process group {group}: it is this run's own"
    if leader_command(group) != holder.get("command"):
        return f"refused to stop process group {group}: it does not run the noted command"
    kill(group, signal.SIGTERM)
    return f"stopped process group {group}"


def wait_for_the_lock(queue: Path, role: str, give_up_at: datetime | None, poll_s: float,
                      yield_wait_s: float, stop_wait_s: float, kill=os.killpg):
    """Take the lock, waiting as the role may. The open lock file, or None when the wait gave up."""
    asked_at = stopped_at = None
    request_id = None
    try:
        while True:
            handle = None if role == "dev" and a_yield_request_stands(queue) else try_to_take(queue / "lock")
            if handle is not None:
                return handle
            if give_up_at is not None and now() >= give_up_at:
                return None
            holder = read_note(queue)
            if role == "nightly" and asked_at is None:
                request_id = f"{os.getpid()}-{uuid.uuid4().hex}"
                publish_yield_request(queue, request_id)
                asked_at = time.monotonic()
                print(f"the queue is held ({holder.get('what')}): asked for it", flush=True)
            elif role == "nightly" and holder.get("yields"):
                if stopped_at is None and time.monotonic() - asked_at >= yield_wait_s:
                    print(f"the job did not yield in time: {stop_the_holder(holder, kill)}", flush=True)
                    stopped_at = time.monotonic()
                elif stopped_at is not None and time.monotonic() - stopped_at >= stop_wait_s:
                    print("the stopped job still holds the queue: the nightly gives up", flush=True)
                    return None
            time.sleep(poll_s)
    finally:
        withdraw_yield_request(queue, request_id)


def a_full_disk(floors: dict) -> str | None:
    """The first folder whose free space is under its floor, as a sentence for the log, or None."""
    for folder, floor_bytes in floors.items():
        if shutil.disk_usage(folder).free < floor_bytes:
            return f'"{folder}" has less than {floor_bytes / 1024**3:g} GiB free'
    return None


def run_holding_the_queue(queue: Path, command: list, leader: list, what: str, expected_minutes: float | None,
                          yields: bool, poll_s: float, floors: dict, environment: dict) -> int:
    """Run the command in a process group of its own, and write the note of the holder. A job that yields
    is stopped with SIGTERM when the nightly asks for the queue, or when a disk falls under its floor. The status
    is the command's, or 128 and the signal's number when a signal ended it."""
    child = subprocess.Popen(command, start_new_session=True, env=environment)
    write_note(queue, what, leader, child.pid, expected_minutes, yields)
    stopping = False

    def stop(why: str) -> None:
        nonlocal stopping
        if not stopping:
            print(f"stopping the job: {why}", flush=True)
            os.killpg(child.pid, signal.SIGTERM)
            stopping = True

    for signum in STOPPING_SIGNALS:
        signal.signal(signum, lambda *_: stop("this queue run was told to stop"))
    try:
        while child.poll() is None:
            if yields and a_yield_request_stands(queue):
                stop("the nightly run asks for the queue")
            elif full := a_full_disk(floors):
                stop(full)
            time.sleep(poll_s)
    finally:
        (queue / "holder.json").unlink(missing_ok=True)
    return child.returncode if child.returncode >= 0 else 128 - child.returncode


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description="One queue for the heavy runs on the development server.")
    parser.add_argument("role", choices=["nightly", "smoke", "dev"])
    parser.add_argument("--queue", type=Path, default=Path.home() / "atlas-queue")
    parser.add_argument("--what")
    parser.add_argument("--expected-minutes", type=float)
    parser.add_argument("--wait-minutes", type=float)
    parser.add_argument("--floor-gib", type=float, default=6)
    parser.add_argument("--home-floor-gib", type=float, default=2)
    parser.add_argument("--poll-seconds", type=float, default=5)
    parser.add_argument("--yield-wait-minutes", type=float, default=20)
    parser.add_argument("--stop-wait-minutes", type=float, default=2)
    # The options come before "--", and the command after it.
    if "--" not in argv or argv.index("--") == len(argv) - 1:
        parser.error("give the command after --")
    split = argv.index("--")
    args = parser.parse_args(argv[:split])
    command = argv[split + 1:]
    what = args.what or " ".join(command)
    args.queue.mkdir(parents=True, exist_ok=True)
    floors = {}
    if args.role == "dev":
        floors = {"/": int(args.floor_gib * 1024**3), str(Path.home()): int(args.home_floor_gib * 1024**3)}
    if full := a_full_disk(floors):
        print(f"not started: {full}", flush=True)
        return NOT_STARTED

    # A stop that comes while the run waits ends it through wait_for_the_lock's finally.
    for signum in STOPPING_SIGNALS:
        signal.signal(signum, lambda signum, _frame: sys.exit(128 + signum))
    return wait_and_run(args, command, what, floors)


def wait_and_run(args, command: list, what: str, floors: dict) -> int:
    asked = now()
    give_up_at = None
    if args.role == "smoke" and args.wait_minutes is not None:
        give_up_at = asked + timedelta(minutes=args.wait_minutes)
    handle = wait_for_the_lock(args.queue, args.role, give_up_at, args.poll_seconds,
                               args.yield_wait_minutes * 60, args.stop_wait_minutes * 60)
    if handle is None:
        print(f"not started: the queue stayed held until {now():%H:%M}Z", flush=True)
        return NOT_STARTED

    environment = dict(os.environ)
    # nice runs the command in its own place, so the group's leader runs the command itself.
    leader = command
    if args.role == "dev":
        command = ["nice", "-n", "10", *command]
        environment["ATLAS_QUEUE_CPUS"] = str(JOB_CPUS)
    if args.role == "nightly":
        late = int((now() - asked).total_seconds() // 60)
        environment["ATLAS_QUEUE_LATE_MINUTES"] = str(late)
        if late:
            print(f"started {late} min late (the queue was held)", flush=True)
    try:
        return run_holding_the_queue(args.queue, command, leader, what, args.expected_minutes, args.role == "dev",
                                     args.poll_seconds, floors, environment)
    finally:
        handle.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
