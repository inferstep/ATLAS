#!/usr/bin/env python3
"""The nightly run on real hardware: the tests that need a real model, and the live client check.

One run, started by a timer on the development server, in a folder of its own
(--dir). Only one run of a folder goes at a time. It:

  1. takes the head of `dev` into <dir>/tree. When that changes this very
     file or one of the five it loads (the judge, the images, the statuses,
     the clients and the queue; the run was started from the tree), the new
     copy does the run;
  2. stops a stack of its own name that an earlier run left;
  3. takes the `dev` images of the model server and of the endpoint from the
     registry under names of its own, so that no tag of the server moves
     (scripts/nightly_images.py), and compares the commit each was built
     from with the head. The images of a push come some minutes after it,
     so the run looks again for a while. When one still differs, the night
     is "not run" and nothing more is done;
  4. takes the lock of the graphics card, and reads what the card holds. A
     night asks a queued job that holds the lock to give way, and waits for
     it (--yield-wait-minutes);
  5. starts a stack under a name of its own, on a loopback port of its own,
     with the model server only;
  6. runs the tests that need a real model, and judges the result file with
     the judge of such runs (scripts/tests_counted.py): every one of them is
     to be collected, to pass, and not to be skipped. It writes one report
     file, <dir>/reports/<start time>/report.json;
  7. keeps the last 200 lines of the model server's log in the report
     folder, and stops its stack. Always: also when a step failed or the
     time ran out. A log that cannot be had changes nothing but a line of
     the report;
  8. runs the live client check (scripts/nightly_clients.py) under the same
     lock: OpenCode and Crush use the endpoint with the real model. It has a
     stack, a time limit and a status of its own, and changes nothing of the
     result of the night.

Steps 1 to 3 need no card. They come before the lock, and the time limit of
the run does not count them: each of their commands has a limit of its own.

When another run holds the lock of the card, or a process holds the card
itself, the report says "not run: the card was in use" and the run ends; for
a lock that stayed held it names the run that held it, and a later look of
the night's hour starts the night again. The lock is the one of
the server's queue of heavy runs, ~/atlas-queue/lock
(scripts/server/atlas_queue.py), so a queued job and the run never hold it at
once. A night asks for the lock as the queue's own nightly does: a job that
yields stops. The night's request keeps back development jobs only. A
development job that sees the request waits before it tries the lock. These
runs do not read the night's request: a queued smoke run and a run that takes
the lock with flock. Either of them can take a freed lock first. The night
waits for the lock until one deadline: --yield-wait-minutes (20 minutes by
default) after the wait starts. If another run takes the lock first, the
night keeps waiting until that deadline. Unlike the queue's nightly, it never
stops a job itself. A run of another kind that uses the card goes through that
queue, or takes the same lock: `flock ~/atlas-queue/lock <command>`. A night
that is itself the command of the queued job that holds the lock (started by
hand through a card booking) uses the card under that lock, and asks no job
to yield.

The run is best effort. A night with no run (the card was in use, the images
were not of the head yet, or the server was off) is not a failure: no check
of the repository waits for it.

The run writes only inside its own folder, and removes nothing: each night
has a folder of its own under reports/. It stops and removes only the
containers of its own compose project.

The stack of the run has no service token: the tests send none. The run does
not start beside a token file in its folder.

The result of a night goes to GitHub as the status `server/nightly` on the
commit that ran: green for passed, red for failed, none for a night that did
not take place. The live client check gives the status `server/clients`: its
result, and none when the check did not run.
The status is written with the key of an app that can only write statuses.
The key is a file of the server (--status-key), outside the folder of the
run. openssl signs with it and gets it as the path of that file: this
script never reads the key. A status that cannot be sent waits in
<dir>/to-send. Sending changes neither the result of a run nor its exit
status.

With --tick the run is one look by the server's timer: it sends what
waits; then it runs the night in its hour, once a day; else it does nothing
and leaves no report. With --tick --look it says what is due and starts
nothing (status 0: a run is due; 3: none). Until the time in the file
<dir>/pause-until, no look starts the night. The rules of a look, the files of
the timer (scripts/server/) and the steps on the server are on the gates
page, docs/project/gates.md, sections "The result on GitHub" and "The timer".
The server only calls out: nothing of this listens.

Exit status: 0 when the run passed, and when it did not run (the card was in
use, the images were not of the head, another run of the folder was going, a
look found nothing due); 1 when it failed; 2 when its settings cannot be used;
3 when a look with --look found nothing due.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import importlib.util
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

PROJECT = "atlas-nightly"
SETTINGS_FILE = "run.env"  # in the folder of the run: the settings that compose reads
# A loopback port of this stack's own, so that it stands beside a stack on the usual ports.
PORTS = {"ATLAS_LLAMA_PORT": 18080}
NOT_RUN = "not run: the card was in use"
STALE = "not run: the images are not of the head of the branch yet"
REPO_URL, BRANCH = "https://github.com/inferstep/ATLAS.git", "dev"
# The steps of a run, as the report names the one that a run ended in. A status names a step only from this list.
STEPS = ("start", "take the head of the branch", "stop a stack that an earlier run left", "read the settings of the server",
         "pull the images", "wait for the images of the head", "take the lock of the card", "read what the card holds",
         "start the stack", "the tests that need a real model", "done")
# What a run gives to the copy of this script that it starts in its place: the start time of the run, and the number
# of the open file that holds the lock of the folder.
STARTED_AGAIN = "ATLAS_NIGHTLY_STARTED_AGAIN"
# The exit status of a look that starts nothing (--look) and found nothing due.
NOTHING_DUE = 3
STAMP = "%Y%m%dT%H%M%SZ"
PAUSE_FILE = "pause-until"  # in the folder of the run: one line, the UTC time at which the pause of the night ends
TIME_FORM = "%Y-%m-%dT%H:%M:%SZ"  # of the times in a report and in the pause file
LONGEST_PAUSE_DAYS = 4  # a typing error in the file cannot switch the night off for good
NEW_COPY_LEFT_NO_REPORT = ("failed: taking the head changed the script of the run, the run started the new copy in its "
                           "place, and that copy left no report")
# The judge of a run of tests that must all run, and the list of such tests: a file beside this one. And the file
# of the images of a run: the run's own names for them, and the room that they need. And the file that keeps and
# sends the statuses of a run on GitHub. And the file that runs the live client check of a night.
# And the server's queue of heavy runs, whose lock is the lock of the card.
JUDGE = Path(__file__).resolve().with_name("tests_counted.py")
IMAGES_FILE = JUDGE.with_name("nightly_images.py")
STATUSES_FILE = JUDGE.with_name("nightly_statuses.py")
CLIENTS_FILE = JUDGE.with_name("nightly_clients.py")
QUEUE_FILE = JUDGE.parent / "server" / "atlas_queue.py"


def load_beside(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


counted, images = load_beside(JUDGE, "atlas_tests_counted"), load_beside(IMAGES_FILE, "atlas_nightly_images")
IMAGES, TAG, OWN_IMAGES = images.IMAGES, images.TAG, images.OWN
statuses = load_beside(STATUSES_FILE, "atlas_nightly_statuses")
queue = load_beside(QUEUE_FILE, "atlas_server_queue")
STATUS = statuses.STATUS
clients = load_beside(CLIENTS_FILE, "atlas_nightly_clients")
# The tests of the run: the group that needs a real model.
TESTS = counted.GROUPS["model"]
# This file and the five it loads as Python read them when the run started.
AS_STARTED = {path: path.read_bytes() for path in (Path(__file__).resolve(), JUDGE, IMAGES_FILE, STATUSES_FILE,
                                                   CLIENTS_FILE, QUEUE_FILE)}


class StepFailed(Exception):
    """A step of the run ended in a way that the run cannot go on from."""


class Halted(Exception):
    """The run has to end now: its time limit was reached, or it was told to stop."""


class NewScript(Exception):
    """Taking the head changed the file of this script. The new copy has to do the run."""


class NotRun(Exception):
    """The run does not take place, and that is no failure. The words are the reason and the way."""


def command(argv: list, limit: float, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    """Run a command with a time limit of its own. Its whole process group ends with it, also when this run is stopped."""
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               start_new_session=True)
    try:
        out, _ = process.communicate(timeout=limit)
    except BaseException:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        raise
    return subprocess.CompletedProcess(argv, process.returncode, out, "")


def ended(what: str, argv: list, limit: float, **where) -> subprocess.CompletedProcess:
    """A command that has to end in its time. Its status is the caller's to read."""
    try:
        return command(argv, limit, **where)
    except subprocess.TimeoutExpired:
        raise StepFailed(f"{what}: no end after {limit:g} s") from None
    except OSError as error:
        raise StepFailed(f"{what}: {argv[0]} could not be started ({error})") from None


def must(what: str, argv: list, limit: float, **where) -> str:
    """The output of a command that has to pass. A failure names the step, the status and the end of the output."""
    done = ended(what, argv, limit, **where)
    if done.returncode != 0:
        raise StepFailed(f"{what}: status {done.returncode}: {done.stdout.strip()[-400:]}")
    return done.stdout


def kept_open(path: Path, number: int | None):
    """The open file of this number, when it is the lock file: a run keeps it open for the copy that it starts."""
    if number is None:
        return None
    try:
        is_the_lock_file = os.path.samestat(os.fstat(number), os.stat(path))
    except OSError:
        # The number is no open file of this process, or the lock file is not there: the caller opens the file afresh.
        return None
    return os.fdopen(number, "a", encoding="utf-8") if is_the_lock_file else None


@contextlib.contextmanager
def lock(path: Path, kept: int | None = None):
    """Hold a lock file for the block. Gives the open file, or None when another process holds the lock.

    The lock belongs to the open file. A copy of the script that a run starts in its place gets the number of that
    file (`kept`) and goes on holding the same lock, so no other run can take it in between.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with kept_open(path, kept) or open(path, "a", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield None
            return
        try:
            yield handle
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


@contextlib.contextmanager
def halt_on(signum: int, why: str):
    """Raise Halted in the block when the signal comes."""
    def halt(_signum, _frame):
        raise Halted(why)
    old = signal.signal(signum, halt)
    try:
        yield
    finally:
        signal.signal(signum, old)


@contextlib.contextmanager
def time_limit(minutes: float):
    """Raise Halted when the block has run this long."""
    with halt_on(signal.SIGALRM, f"the time limit of {minutes:g} minutes was reached"):
        signal.setitimer(signal.ITIMER_REAL, minutes * 60)
        try:
            yield
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)


def now_in(report: dict, step: str) -> None:
    """Write down the step that the run is in: a run that ends early names it in its result."""
    report["step"] = step


# --- the steps that need no card ---------------------------------------------------------------------------------

def take_head(args) -> str:
    """Move <dir>/tree to the head of the branch and give its commit."""
    tree = args.dir / "tree"
    if not (tree / ".git").exists():
        must("the first copy of the repository", ["git", "clone", "--quiet", "--branch", BRANCH, REPO_URL, str(tree)], 600)
    must("the newest commit of the branch", ["git", "-C", str(tree), "fetch", "--quiet", "origin", BRANCH], 300)
    must("the move to that commit", ["git", "-C", str(tree), "checkout", "--quiet", "--detach", "FETCH_HEAD"], 120)
    return must("the commit of the tree", ["git", "-C", str(tree), "rev-parse", "HEAD"], 30).strip()


def script_changed(args) -> bool:
    """Whether taking the head changed this very file or one of the five it loads: the run was started from the
    tree, and one of the six holds other bytes now."""
    own = Path(__file__).resolve()
    try:
        return (own == (args.dir / "tree" / "scripts" / "nightly_run.py").resolve()
                and any(path.read_bytes() != was for path, was in AS_STARTED.items()))
    except OSError:
        return False


def start_the_new_copy(stamp: str, report: dict, folder: Path, held) -> None:
    """Replace this run by the tree's copy of the script. It gets the same command line, as it was given, and the start time of the run.

    The lock of the folder stays held: its file stays open across the start, and the new copy gets its number.
    """
    report["result"] = NEW_COPY_LEFT_NO_REPORT
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sys.stdout.flush()
    os.set_inheritable(held.fileno(), True)
    # The command line as it was given: the queue compares it (this_run_is_the_holder). sys.orig_argv needs 3.10; the server runs 3.9.
    os.execve(sys.executable, Path("/proc/self/cmdline").read_bytes().split(b"\0")[:-1],
              {**os.environ, STARTED_AGAIN: f"{stamp} {held.fileno()}"})


def stop_a_left_stack(args) -> str:
    """Stop a stack of this run's name that an earlier run left. Gives what was found, in words.

    A run that was killed leaves its stack, and Docker starts that stack again. Only one run of the folder goes at a
    time, so a stack of this name that is there now is such a stack.
    """
    left = must("the look for a stack that an earlier run left",
                ["docker", "ps", "--all", "--quiet", "--filter", f"label=com.docker.compose.project={PROJECT}"], 60).split()
    if not left:
        return "none"
    # Compose reads no file of the stack without the name of the model, so no stop can go without it either.
    model_name(args)
    write_settings(args)
    must("the stop of the stack that an earlier run left", [*compose(args), "down", "--volumes", "--remove-orphans"], 300)
    return f"{len(left)} container(s) of an earlier run were stopped first"


def hold_room(args, step: str, room_gb: float) -> None:
    """End the run as not run when Docker's disk has not the room of a step and the reserve after it."""
    short = images.room_fault(args.docker_folder, room_gb + args.reserve_gb, f"for {step}")
    if short:
        raise NotRun(short)


def pull_images(args, report: dict, services=tuple(IMAGES)) -> dict:
    """Bring the registry's image of each service under this run's own name, and give, for each service, its digest
    and the commit it was built from. No tag of the server moves, and the run keeps one set (scripts/nightly_images.py)."""
    found, removed = images.take(args.dir, services, must, ended, StepFailed, lambda step, room: hold_room(args, step, room))
    report.setdefault("images_removed", {}).update(removed)
    return found


def stale_images(images: dict, head: str) -> list:
    """The images that were not built from the head, each with the commit it names."""
    return [f"{about['image']} was built from {about['commit'][:12] or 'no named commit'}"
            for about in images.values() if about["commit"] != head]


def images_of_the_head(args, report: dict) -> None:
    """Pull the images until each was built from the head, or the wait is over.

    The images of a push come some minutes after it, and a newer push can end their build. So the run looks ten more
    times, and takes the head again each time.
    """
    looks = 10 if args.image_wait_minutes > 0 else 0
    pause = args.image_wait_minutes * 60 / 10
    for look in range(looks + 1):
        now_in(report, "pull the images")
        report["images"] = pull_images(args, report)
        report["stale"] = stale_images(report["images"], report["commit"])
        report["waited_for_images"] = f"{look * pause:g} s"
        if not report["stale"] or look == looks:
            return
        now_in(report, "wait for the images of the head")
        time.sleep(pause)
        now_in(report, "take the head of the branch")
        report["commit"] = take_head(args)


def before_the_card(args, report: dict, first_start: bool) -> None:
    """The steps that need no card: the head, a stack that was left, the images. No lock is held and no limit runs."""
    now_in(report, "take the head of the branch")
    report["commit"] = take_head(args)
    if first_start and script_changed(args):
        raise NewScript
    now_in(report, "stop a stack that an earlier run left")
    report["left_stack"] = stop_a_left_stack(args)
    now_in(report, "read the settings of the server")
    check_settings(args)
    images_of_the_head(args, report)


# --- the steps that need the card --------------------------------------------------------------------------------

def card_use() -> tuple:
    """What the graphics card holds now: whether a process computes on it, and the amount in words.

    A stack that simply runs holds the card and takes no lock. A card that cannot be read counts as free, and the
    words say why it was not read.
    """
    try:
        done = command(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], 60)
    except (subprocess.TimeoutExpired, OSError) as error:
        return False, f"not read: nvidia-smi gave no answer ({error})"
    if done.returncode != 0:
        return False, f"not read: nvidia-smi ended with status {done.returncode}"
    rows = [row for row in (line.split(",") for line in done.stdout.splitlines()) if len(row) == 2 and row[0].strip().isdigit()]
    if not rows:
        return False, "no process computes on it"
    amount = sum(int(row[1]) for row in rows if row[1].strip().isdigit())
    return True, f"{len(rows)} process(es) hold {amount} MiB"


def compose(args) -> list:
    """The start of every compose command of this run: its own project, its own settings file, the tree's file."""
    tree = args.dir / "tree"
    files = [part for name in ["docker-compose.yml", *args.compose_file] for part in ("-f", str(tree / name))]
    # The file of the run's own image names comes last, so it holds. The run writes that file itself.
    files += ["-f", str(args.own_images)] if args.own_images else []
    return ["docker", "compose", "-p", PROJECT,
            "--project-directory", str(tree), "--env-file", str(args.dir / SETTINGS_FILE), *files]


def as_compose_reads(value: str) -> str:
    """The value of a line of a settings file as compose reads it: without its quotes, and without a comment after it."""
    value = value.strip()
    if value[:1] in ("'", '"'):
        end = value.find(value[0], 1)
        return value[1:end] if end > 0 else value[1:]
    return re.split(r"\s#", value, maxsplit=1)[0].strip()


def setting(args, key: str) -> str:
    """The last value of a key in <dir>/nightly.env as compose reads it, or nothing when the file gives the key none."""
    base = args.dir / "nightly.env"
    if not base.is_file():
        raise StepFailed(f"{base} is not there. It holds the settings of the model for this server (ATLAS_MODELS_DIR, "
                         "ATLAS_MODEL_FILE, ATLAS_MODEL_NAME and the sizes). Fix: write it once, from the .env of the "
                         "stack that runs on this server.")
    given = re.findall(rf"^[ \t]*(?:export[ \t]+)?{key}[ \t]*=(.*)$", base.read_text(encoding="utf-8"), re.M)
    return as_compose_reads(given[-1]) if given else ""


def model_name(args) -> str:
    """The name of the model of this server, from <dir>/nightly.env. One of the tests compares the served model with
    it, and skips without it."""
    base = args.dir / "nightly.env"
    name = setting(args, "ATLAS_MODEL_NAME")
    if not name:
        raise StepFailed(f"{base} has no line `ATLAS_MODEL_NAME=<name>`. The model server does not start without the name "
                         "of its model, and a test compares the served model with it. Fix: add the line, from the .env "
                         "of the stack that runs on this server.")
    return name


def check_settings(args) -> None:
    """The settings of the server that the run's stack needs, read once before an image is pulled.

    A left stack is stopped before this: its stop needs none of these but the name of the model.
    """
    model_name(args)
    token = args.dir / "secrets" / "service-token"
    if token.exists():
        raise StepFailed(f"{token} is there. With a token file the model server asks for the token, and the tests "
                         "send none, so most tests would be refused. Fix: remove that file.")


def write_settings(args) -> dict:
    """Write <dir>/run.env: the server's own settings for the model, then this run's port, folder and image tag."""
    base = args.dir / "nightly.env"
    (args.dir / "secrets").mkdir(parents=True, exist_ok=True)
    # The model server runs as the user that the compose file gives it, here the user of this run.
    own = {**PORTS, "ATLAS_IMAGE_TAG": TAG, "ATLAS_SECRETS_DIR": str(args.dir / "secrets"),
           "ATLAS_PROXY_UID": os.getuid(), "ATLAS_PROXY_GID": os.getgid()}
    lines = [base.read_text(encoding="utf-8").rstrip("\n"), "# The settings of the nightly run. They come last, so they hold."]
    (args.dir / SETTINGS_FILE).write_text("\n".join(lines + [f"{key}={value}" for key, value in own.items()]) + "\n", encoding="utf-8")
    return own


def start_stack(args) -> None:
    must("the start of the stack", [*compose(args), "up", "-d", "--wait", "--wait-timeout", str(args.start_seconds),
                                    "llama-server"], args.start_seconds + 120)


def stop_stack(args, report: dict) -> None:
    """Stop this run's own stack and remove its containers. It is called at the end of every run that took the card."""
    if not (args.dir / SETTINGS_FILE).is_file() or not (args.dir / "tree" / "docker-compose.yml").is_file():
        report["stack_stopped"] = "there was none: the run ended before its settings were written"
        return
    try:
        done = command([*compose(args), "down", "--volumes", "--remove-orphans"], 300)
        report["stack_stopped"] = "yes" if done.returncode == 0 else f"no: status {done.returncode}: {done.stdout.strip()[-300:]}"
    except (subprocess.TimeoutExpired, OSError) as error:
        report["stack_stopped"] = f"no: {error}"
    if report["stack_stopped"] != "yes":
        # A stack that still runs holds the card, so this is the first thing the result says.
        report["result"] = f"failed: the stack was not stopped ({report['stack_stopped'][4:]}); before that: {report.get('result')}"


def save_logs(args, report: dict, folder: Path) -> None:
    """Keep the last lines of the model server's log in the report folder: the stop that follows removes them. Best
    effort: a log that cannot be had is a line in the report, and the run's result and status stay as they are."""
    if not (args.dir / SETTINGS_FILE).is_file() or not (args.dir / "tree" / "docker-compose.yml").is_file():
        return
    try:
        done = command([*compose(args), "logs", "--no-color", "--tail", "200", "llama-server"], 60)
        if done.returncode == 0:
            (folder / "llama-server.log").write_text(done.stdout, encoding="utf-8")
        else:
            report["logs_not_saved"] = [f"llama-server: status {done.returncode}"]
    except Exception as error:  # a stop, a time-out or a full disk: the stack still has to be stopped next
        report["logs_not_saved"] = [f"llama-server: {error!r}"]


def run_environment(args) -> dict:
    """What the tests get: where the model server is, and the name of the model that it serves."""
    return {**os.environ, "LLAMA_URL": f"http://127.0.0.1:{PORTS['ATLAS_LLAMA_PORT']}", "ATLAS_MODEL_NAME": model_name(args),
            "PYTHONDONTWRITEBYTECODE": "1"}


def model_tests(args, folder: Path) -> dict:
    """Run the tests that need a real model. Gives the numbers of the result file, as the judge of such runs reads them."""
    result = folder / "tests.xml"
    settings = must("read the model server's launch settings",
                    [*compose(args), "exec", "-T", "llama-server", "printenv", "CONTEXT_LENGTH", "PARALLEL_SLOTS"], 30)
    # Compose can print warnings before the two values from the container.
    context, slots = settings.splitlines()[-2:]
    env = {**run_environment(args), "ATLAS_CTX_SIZE": context, "ATLAS_PARALLEL_SLOTS": slots}
    done = command([args.python, "-m", "pytest", "-m", "integration", *TESTS.files, "-q", "-p", "no:cacheprovider",
                    f"--junitxml={result}"], args.test_seconds, cwd=args.dir / "tree", env=env)
    (folder / "tests.log").write_text(done.stdout, encoding="utf-8")
    try:
        numbers = counted.read(result.read_text(encoding="utf-8"))
    except (OSError, counted.Unreadable):
        raise StepFailed(f"the tests left no result (status {done.returncode}): {done.stdout.strip()[-400:]}") from None
    return {"expected": TESTS.expected, **numbers}


def with_the_card(args, report: dict, folder: Path) -> None:
    """The steps that need the card, in order: the stack of the model server, then the tests."""
    now_in(report, "start the stack")
    write_settings(args)
    # The stack runs the images under this run's own names.
    args.own_images = folder / "own-images.yml"
    args.own_images.write_text(images.compose_file(), encoding="utf-8")
    start_stack(args)
    now_in(report, "the tests that need a real model")
    report["tests"] = model_tests(args, folder)
    now_in(report, "done")


# --- the result --------------------------------------------------------------------------------------------------

def judge(report: dict) -> str:
    """The one line of the result, from what the report holds."""
    if report.get("stale"):
        return f"{STALE} ({'; '.join(report['stale'])})"
    tests = report.get("tests")
    faults = counted.faults(tests, tests["expected"]) if tests else []
    return "failed: " + "; ".join(faults) if faults else "passed"


@contextlib.contextmanager
def failures_into(report: dict):
    """A step that fails ends the block, and the result of the report says why."""
    try:
        yield
    except NewScript:
        raise
    except NotRun as reason:
        report["result"] = f"not run: {reason}"
    except Halted as halted:
        report["result"] = f"failed: {halted}, in the step: {report['step']}"
    except StepFailed as error:
        report["result"] = f"failed: {error}"
    except Exception as error:  # the run still has to stop its stack and write its report
        report["result"] = f"failed: an error of the run itself, in the step: {report['step']}: {error!r}"


def one_night(args, report: dict, folder: Path, first_start: bool) -> None:
    """The whole run. It leaves the one line of its result in the report."""
    with failures_into(report):
        before_the_card(args, report, first_start)
        if report["stale"]:
            report["result"] = judge(report)
    if "result" not in report:
        on_the_card(args, report, folder)


def take_the_card(args, report: dict):
    """The open lock file of the card, or None when the lock stayed held.

    A run that is the command of the queued job that holds the lock uses the card under that lock. Otherwise a night
    asks the queue for the lock, as the queue's own nightly does, and waits up to --yield-wait-minutes for a job to
    give way.
    """
    folder = args.queue
    folder.mkdir(parents=True, exist_ok=True)
    if queue.this_run_is_the_holder(folder):  # started by hand through a card booking: its queued job holds the lock
        report["card_lock"] = f"held by this run's own queue job: {queue.read_note(folder).get('what')}"
        return contextlib.nullcontext()
    # The infinite waits keep the queue's nightly from stopping the job: the run skips the night instead.
    # wait_for_the_lock owns and withdraws only its own request when the wait ends.
    return queue.wait_for_the_lock(folder, "nightly", queue.now() + dt.timedelta(minutes=args.yield_wait_minutes), poll_s=1,
                                   yield_wait_s=math.inf, stop_wait_s=math.inf)


def on_the_card(args, report: dict, folder: Path) -> None:
    """Take the lock of the card, do the steps that need it under the time limit, and stop the stack. Then run the
    live client check under the same lock."""
    now_in(report, "take the lock of the card")
    held = take_the_card(args, report)
    if held is None:
        report["held_by"] = queue.read_note(args.queue).get("what") or "a run that wrote no note in the queue"
        report["result"] = f"{NOT_RUN} (held by {report['held_by']})"
        return
    with held:
        now_in(report, "read what the card holds")
        in_use, report["card"] = card_use()
        if in_use:
            report["result"] = f"{NOT_RUN} ({report['card']})"
            return
        try:
            with failures_into(report), time_limit(args.limit_minutes):
                with_the_card(args, report, folder)
                report["result"] = judge(report)
        finally:
            save_logs(args, report, folder)
            stop_stack(args, report)
        clients.check(args, report, folder, command, f"{OWN_IMAGES}/{{}}:night", statuses.CLIENTS, Halted)


# --- the result on GitHub ----------------------------------------------------------------------------------------

def counts_hold(report: dict) -> bool:
    """Whether the report holds the numbers of a run that passed: every expected test collected and passed, none
    failed and none skipped."""
    tests = report.get("tests") or {}
    whole = bool(tests.get("expected")) and tests.get("expected") == tests.get("collected") == tests.get("passed")
    return whole and tests.get("failed") == 0 and tests.get("skipped") == 0


def status_of(report: dict) -> tuple:
    """The status for the commit that ran, or None with the reason why the run gets none.

    Green only for a run that passed and whose report holds the numbers of a passed run. Red for a run that failed.
    A run that did not take place gets no status. The text has fixed words, numbers and the start time of the run
    in UTC: nothing that a tool, a test or the model wrote. It has no link.
    """
    result, commit = str(report.get("result", "")), str(report.get("commit", ""))
    if report.get("mode") != "night" or not re.fullmatch(r"[0-9a-f]{40}", commit):
        return None, "no status: the report does not say which commit ran"
    if result != "passed" and not result.startswith("failed"):
        return None, "no status: the run did not take place"
    if result == "passed" and not counts_hold(report):
        return None, "no status: the report says passed, and its numbers are not those of a run that passed"
    said = ["passed" if result == "passed" else "failed", f"started {report['started']}", *numbers_of(report)]
    if result != "passed" and counts_hold(report):
        said.append(what_failed(report))
    return {"context": STATUS, "sha": commit, "state": "success" if result == "passed" else "failure",
            "description": "; ".join(said)}, ""


def what_failed(report: dict) -> str:
    """For a failed run whose numbers are those of a run that passed: what failed, in fixed words. The numbers do
    not say it."""
    if str(report.get("stack_stopped", "")).startswith("no"):
        return "the stack was not stopped"
    return "see the report on the server"


def numbers_of(report: dict) -> list:
    """What a status says about the tests of a run, in fixed words and numbers."""
    tests = report.get("tests") or {}
    if not tests:
        return [f"ended in the step: {report.get('step') if report.get('step') in STEPS else 'not named'}"]
    passed, failed, skipped, expected = (int(tests.get(key, 0)) for key in ("passed", "failed", "skipped", "expected"))
    whole = passed == expected == tests.get("collected") and not failed and not skipped
    return [f"{passed} of {expected} tests passed" if whole else f"tests: {passed} passed, {failed} failed, {skipped} skipped of {expected}"]


def to_github(args, report: dict, folder: Path, stamp: str) -> None:
    """Write the report, and send the statuses of the run. Sending never changes the result of the run or stops its
    report: the report is written first, and a status that cannot go out now waits."""
    report["sent"] = "not tried"
    try:
        status, why_none = status_of(report)
        report["status"] = status or why_none
    except Exception as error:  # a report of another shape gets no status, and is written all the same
        status, report["status"] = None, f"no status: an error of the run itself ({type(error).__name__})"
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    clients_status = report.get("clients", {}).get("status")
    report["sent"] = statuses.send_what_waits(args, (status, clients_status), stamp)
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


# --- one look of the timer ----------------------------------------------------------------------------------------

def reports_of(args) -> list:
    """The reports of the newest runs of this folder that can be read, oldest first."""
    found = []
    for path in sorted(args.dir.glob("reports/*/report.json"))[-200:]:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        found += [report] if isinstance(report, dict) else []
    return found


def pause_end(args, now: dt.datetime) -> dt.datetime | None:
    """The end of the pause that goes at this time, or None. A file that cannot be used is not a pause: the night runs."""
    try:
        text = (args.dir / PAUSE_FILE).read_text(encoding="utf-8")
        end = dt.datetime.strptime(text.strip(), TIME_FORM).replace(tzinfo=dt.timezone.utc)
    except FileNotFoundError:
        return None
    except OSError as fault:
        print(f"tick: {PAUSE_FILE} is not used: it cannot be read ({fault.strerror})")
        return None
    except ValueError:
        print(f"tick: {PAUSE_FILE} is not used: it does not hold one UTC time in the form YYYY-MM-DDTHH:MM:SSZ")
        return None
    if end > now + dt.timedelta(days=LONGEST_PAUSE_DAYS):
        print(f"tick: {PAUSE_FILE} is not used: its time is more than {LONGEST_PAUSE_DAYS} days ahead")
        return None
    return end if end > now else None


def what_is_due(args, now: dt.datetime) -> tuple:
    """What this look of the timer runs, and why, in one line: ("night", why) or (None, why not). A look that finds
    too little room on Docker's disk starts nothing: the usual stack is then not stopped. A night is started also
    when the lock of the card is held: its run asks the holder to give way (`take_the_card`)."""
    paused_until = pause_end(args, now)
    if paused_until:
        return None, f"the night is paused until {paused_until.strftime(TIME_FORM)}"
    today = [report for report in reports_of(args) if str(report.get("started", "")).startswith(now.strftime("%Y-%m-%d"))]
    # A night whose lock stayed held through its wait does not count: a later look of its hour starts it again.
    if now.hour != args.night_hour or [report for report in today if report.get("mode") == "night" and "held_by" not in report]:
        return None, "nothing is due"
    wanted = images.room_wanted(args.first_set_gb, args.reserve_gb, ended)
    short = images.room_fault(args.docker_folder, wanted)
    return (None, f"nothing is started: {short}") if short else ("night", "the night is due")


def parse(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dir", type=Path, required=True, help="the folder of the nightly run; it writes nowhere else")
    parser.add_argument("--queue", type=Path, default=Path.home() / "atlas-queue",
                        help="the folder of the server's queue of heavy runs (scripts/server/atlas_queue.py); "
                             "its file lock is the lock of the graphics card")
    parser.add_argument("--python", default=sys.executable, help="a Python that has pytest and httpx")
    parser.add_argument("--yield-wait-minutes", type=float, default=20,
                        help="how long a night waits for a queued job that holds the lock to give way (the queue's own wait)")
    parser.add_argument("--limit-minutes", type=float, default=60, help="the time limit of the stack and the tests")
    parser.add_argument("--image-wait-minutes", type=float, default=20, help="how long the run looks again for the images of the head")
    parser.add_argument("--start-seconds", type=int, default=600, help="how long the stack may take to be healthy")
    parser.add_argument("--test-seconds", type=int, default=600, help="the time limit of the tests")
    parser.add_argument("--compose-file", action="append", default=[], help="one more compose file of the tree, for another backend")
    parser.add_argument("--status-key", type=Path, default=None, help="the file with the key of the app that writes the statuses")
    parser.add_argument("--status-app", default="", help="the client id of that app")
    parser.add_argument("--status-writer", type=int, default=0, help="the id of the account that the statuses of that app are written by")
    parser.add_argument("--tick", action="store_true", help="one look by the timer: send what waits, then run what is due, if anything")
    parser.add_argument("--look", action="store_true", help="with --tick: say what is due and start nothing (status 0: a run is due; 3: none is)")
    parser.add_argument("--night-hour", type=int, default=8, choices=range(24), metavar="0-23", help="the hour, in UTC, in which a look starts the night")
    parser.add_argument("--first-set-gb", type=float, default=images.FIRST_SET_GB,
                        help="the room on Docker's disk, in GB, of the first set of the run's images: wanted free on top of the reserve until the run has pulled each image once")
    parser.add_argument("--reserve-gb", type=float, default=images.RESERVE_GB, help="the free room on Docker's disk, in GB, that a look of the timer wants before every run")
    parser.add_argument("--docker-folder", action="append", default=[], metavar="FOLDER",
                        help="a folder whose disk holds Docker's images; with none, Docker's own folder and the one of containerd")
    parser.set_defaults(own_images=None)
    args = parser.parse_args(argv)
    if args.look and not args.tick:
        parser.error("--look is a look of the timer that starts nothing: give it with --tick")
    return args


def start_time() -> tuple:
    """The start time of the run, whether this is its first start, and the open file of the folder's lock.

    A copy that a run started in its place gets that run's time and the number of the file that holds the lock.
    """
    stamp, number = (os.environ.pop(STARTED_AGAIN, "").split(" ") + [""])[:2]
    try:
        return dt.datetime.strptime(stamp, STAMP).replace(tzinfo=dt.timezone.utc), False, int(number)
    except ValueError:
        return dt.datetime.now(dt.timezone.utc), True, None


def one_look(args, started: dt.datetime):
    """One look of the timer: send what waits, and say what is due. Gives the status to end with now, or None when
    the night starts."""
    # What waits goes out first: a run can take long. A look with nothing to run leaves no report.
    print(f"tick: statuses: {statuses.send_what_waits(args)}")
    mode, why = what_is_due(args, started)
    print(f"tick: {why}")
    if args.look or not mode:
        return NOTHING_DUE if args.look and not mode else 0
    return None


def run(args, started: dt.datetime, first_start: bool, folder: Path, held) -> dict:
    """The run itself, under the lock of the folder: the night, then its report and its status. Gives the report."""
    report = {"started": started.strftime(TIME_FORM), "step": "start", "mode": "night",
              "script": "as it was started" if first_start else "the new copy: taking the head changed the script"}
    folder.mkdir(parents=True, exist_ok=not first_start)
    report["free_gb_before"] = images.free_room(args.docker_folder)[0]
    try:
        with halt_on(signal.SIGTERM, "the run was told to stop"), failures_into(report):
            one_night(args, report, folder, first_start)
    except NewScript:
        start_the_new_copy(started.strftime(STAMP), report, folder, held)
    report["ended"] = dt.datetime.now(dt.timezone.utc).strftime(TIME_FORM)
    report["free_gb_after"] = images.free_room(args.docker_folder)[0]
    to_github(args, report, folder, started.strftime(STAMP))
    return report


def main(argv: list | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parse(argv)
    started, first_start, kept = start_time()
    if not args.dir.is_absolute() or not args.dir.is_dir():
        print(f"nightly run: --dir {args.dir} is not a full path of a folder that is there. Fix: make the folder and "
              "give its full path.", file=sys.stderr)
        return 2
    folder = args.dir / "reports" / started.strftime(STAMP)
    # The lock of the folder comes first: a second run that looked for "a stack that an earlier run left" before it
    # held this lock would stop the stack of a run that is in its middle.
    with lock(args.dir / "run.lock", kept) as alone:
        if not alone:
            print("nightly run: another run of this folder is going. This one did nothing.")
            return NOTHING_DUE if args.look else 0
        if args.tick and first_start:
            ends_with = one_look(args, started)
            if ends_with is not None:
                return ends_with
        report = run(args, started, first_start, folder, alone)
    print(f"nightly run: {report['result']}\nreport: {folder / 'report.json'}\nGitHub: {report['sent']}")
    return 0 if report["result"] == "passed" or report["result"].startswith("not run: ") else 1


if __name__ == "__main__":
    sys.exit(main())
