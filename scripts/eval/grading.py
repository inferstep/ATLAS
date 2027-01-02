"""Grade a workspace with a task's grader, in a container with no network."""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Optional

PASS, FAIL, GRADER_ERROR = "pass", "fail", "grader_error"
TIMEOUT_EXIT = 124  # what coreutils `timeout` exits with
KILLED_EXIT = 137   # what it exits with after the kill signal
KILL_AFTER_S = 5    # a grader that does not stop at its time limit gets the kill signal after this
DIGEST_BLOCK = 1 << 20  # bytes of a file that the comparison of two copies reads at one time
OUTPUT_CAP = 1_000_000  # characters of grader output kept per session
START_AND_REMOVAL_S = 300  # docker can need 90 s to start a container and 30 s to remove it under a disk write load


class GraderState(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNCHECKED = "UNCHECKED"          # No check was requested for this result.
    INDETERMINATE = "INDETERMINATE"  # A requested check gave no trustworthy verdict.


LEGACY_STATES = {PASS: GraderState.PASS, FAIL: GraderState.FAIL, GRADER_ERROR: GraderState.INDETERMINATE}
CONCLUSIVE = (GraderState.PASS, GraderState.FAIL)


class GradeRecordError(ValueError):
    """A grading diagnostic that contains no private record data."""


def read_grader_state(record: dict, field: str) -> Optional[GraderState]:
    """Read the explicit state and cross-check the old verdict for the same check."""
    state = None
    if "grader_state" in record:
        try:
            state = GraderState(record["grader_state"])
        except ValueError:
            raise GradeRecordError("unknown grader_state") from None
    outcome = record.get(field)
    if outcome is None or (field == "grade" and outcome == "unverified"):
        return state  # An absent verdict alone gives no evidence that a check was requested.
    if not isinstance(outcome, str) or outcome not in LEGACY_STATES:
        raise GradeRecordError("unknown check outcome")
    legacy = LEGACY_STATES[outcome]
    if state is not None and state != legacy:
        raise GradeRecordError("grader_state disagrees with the recorded check")
    return legacy


def final_workspace_state(row: dict) -> Optional[GraderState]:
    """A Phase 0 delivery can fail or be unverified even when the workspace passes."""
    delivery = row["grade"]
    state = read_grader_state(row, "check")
    if state is None and "check" not in row and delivery in (PASS, GRADER_ERROR):
        state = LEGACY_STATES[delivery]
    if delivery not in (*LEGACY_STATES, "unverified"):
        raise GradeRecordError("unknown delivery grade")
    if delivery == PASS and state != GraderState.PASS:
        raise GradeRecordError("passing delivery lacks a passing final check")
    if delivery == FAIL and state is not None and state not in CONCLUSIVE:
        raise GradeRecordError("failed delivery disagrees with the final check")
    if delivery == GRADER_ERROR and state != GraderState.INDETERMINATE:
        raise GradeRecordError("delivery grader error disagrees with the final check")
    return state


@dataclass(frozen=True)
class Grade:
    outcome: str      # PASS, FAIL or GRADER_ERROR
    reason: str       # the grader's first line, or why it could not grade
    output: str = ""  # the grader's whole output, for the private record
    reused: bool = False  # the grade of an equal copy that was checked before: no grader ran

    @property
    def grader_state(self) -> GraderState:
        return LEGACY_STATES[self.outcome]


def build_workspace(task, dest: Path, overlay: Optional[Path] = None) -> None:
    """dest holds the task's seed, with the overlay's files on top."""
    dest.mkdir(parents=True, exist_ok=True)
    for src in (task.seed, overlay):
        if src is not None and src.is_dir():
            make_room(src, dest)
            shutil.copytree(src, dest, symlinks=True, dirs_exist_ok=True)


def make_room(src: Path, dest: Path) -> None:
    """Remove from dest what src replaces. A copy onto a link would write to the
    target of the link, which can be a file outside dest."""
    for path in sorted(src.rglob("*")):  # a folder comes before its content
        old = dest / path.relative_to(src)
        if old.is_symlink() or old.is_file():
            old.unlink()
        elif old.is_dir() and (path.is_symlink() or not path.is_dir()):
            shutil.rmtree(old)


def grade(task, workspace: Path, image: str, run=subprocess.run) -> Grade:
    """The task's grader on a copy of the workspace, so it cannot change the original."""
    return copy_to_grade(task, workspace, image, run)()


def copy_to_grade(task, workspace: Path, image: str, run=subprocess.run, checks=None):
    """Copy the workspace now. Give the function that runs the grader on the
    copy and then removes the copy: call it one time. The copy is fast and the
    grader is slow, so a caller can keep the state of one moment and grade it later.
    `checks` is the RunChecks of the run, when the grade of an equal copy can be used again."""
    tmp = None
    try:
        tmp = tempfile.TemporaryDirectory(prefix="eval-grade-")
        copy = Path(tmp.name) / "w"
        # Links stay links, as the sandbox saw them: the host never follows
        # one out of the workspace, and a dangling one is part of the work.
        protected = {PurePosixPath(p) for p in task.protected}

        def protected_names(folder, names):
            place = Path(folder).relative_to(workspace)
            return [name for name in names if PurePosixPath(place / name) in protected]

        shutil.copytree(workspace, copy, symlinks=True, ignore=protected_names)
    except OSError as e:  # shutil.Error too: one task's copy must not stop the block
        if tmp is not None:
            tmp.cleanup()
        not_copied = copy_error(e)
        return lambda: not_copied

    def restore_and_grade() -> Grade:
        try:
            restore_protected(protected, task.seed, copy)
        except OSError as e:
            return copy_error(e)
        with checks.count_grader() if checks else nullcontext():
            return run_grader(task, copy, image, run)

    def grade_the_copy() -> Grade:
        try:
            return checks.check(copy, restore_and_grade) if checks else restore_and_grade()
        finally:
            tmp.cleanup()
    return grade_the_copy


def copy_error(error: OSError) -> Grade:
    return Grade(GRADER_ERROR, f"the workspace could not be copied: {str(error)[:200]}")


def restore_protected(protected: set, seed: Path, copy: Path) -> None:
    """Put each protected path from seed/ into the copy, which has none of them.
    A protected path that seed/ does not have stays absent."""
    for path in protected:
        if protected.intersection(path.parents):
            continue  # a protected folder brings all that is in it
        for folder in [copy / parent for parent in reversed(path.parents)]:  # from the top of the copy down
            if folder.is_symlink() or folder.is_file():
                folder.unlink()  # the session put it in the way: a link can point out of the copy
            elif folder.is_dir():
                folder.chmod(folder.stat().st_mode | 0o700)  # the session can have made it read-only
        original = seed / path
        if original.is_symlink() or original.is_file():
            (copy / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, copy / path, follow_symlinks=False)
        elif original.is_dir():
            shutil.copytree(original, copy / path, symlinks=True)


class RunChecks:
    """The checks of the work folder of one run. The model call waits for each check, so a copy
    that is equal to the last graded copy gets that grade again and no grader runs. A check that
    still runs has no grade yet, so an equal copy that arrives meanwhile starts its own grader."""

    def __init__(self):
        self.reuse = True         # the caller sets it to False before the check of the final work folder
        self.lock = threading.Lock()  # two requests can arrive together; held for each use of the fields below
        self.graded_digest = None  # of the last copy with a verdict
        self.last_grade = None    # the grade of that copy
        self.started = 0          # the number of graders that started
        self.running = []         # the start time of each of them that did not end
        self.ended_s = 0.0        # the seconds of those that ended

    def check(self, copy: Path, grade_the_copy) -> Grade:
        """The stored grade of an equal copy, or the grade that grade_the_copy() gives now. The copy
        must not have its protected files yet: they are always the same, and their restore changes folder times."""
        digest = digest_or_none(copy) if self.reuse else None
        with self.lock:
            if self.reuse and digest is not None and digest == self.graded_digest:
                return replace(self.last_grade, reused=True)
        grade = grade_the_copy()
        with self.lock:
            if digest is not None and grade.outcome != GRADER_ERROR:
                self.graded_digest, self.last_grade = digest, grade
        return grade

    @contextmanager
    def count_grader(self):
        """Count one grader from now to the end of the with block."""
        started = time.monotonic()
        with self.lock:
            self.started += 1
            self.running.append(started)
        try:
            yield
        finally:
            with self.lock:
                self.running.remove(started)
                self.ended_s += time.monotonic() - started

    def totals(self) -> dict:
        """The two fields of the run row. A grader that still runs counts, with its seconds until now."""
        now = time.monotonic()
        with self.lock:
            seconds = self.ended_s + sum(now - started for started in self.running)
            return {"grader_runs": self.started, "grader_s": round(seconds, 3)}


def digest_or_none(folder: Path) -> Optional[str]:
    """None when a part of the folder cannot be read: the caller then runs the grader, as without a comparison."""
    try:
        return folder_digest(folder)
    except (OSError, MemoryError):
        return None


def folder_digest(folder: Path) -> str:
    """The SHA-256 of the path, type, mode and modification time of each entry, the bytes of each
    file and the target of each link. An entry that cannot be read raises OSError."""
    digest = hashlib.sha256()
    waiting = [folder]
    while waiting:
        path = waiting.pop()
        info = path.lstat()
        content = hashlib.sha256()
        if stat.S_ISDIR(info.st_mode):
            waiting += sorted(path.iterdir())
        elif stat.S_ISLNK(info.st_mode):
            content.update(os.fsencode(os.readlink(path)))
        else:
            with open(path, "rb") as file:
                while block := file.read(DIGEST_BLOCK):  # a file can be larger than the free memory
                    content.update(block)
        entry = (os.fsencode(path.relative_to(folder)), info.st_mode, info.st_mtime_ns, content.digest())
        digest.update(repr(entry).encode())
    return digest.hexdigest()


def run_grader(task, copy: Path, image: str, run) -> Grade:
    try:
        # errors="replace": a grader that prints bytes that are not text is still graded
        p = run(grader_argv(task, copy, image), capture_output=True, text=True, errors="replace",
                timeout=task.grader_timeout_s + KILL_AFTER_S + START_AND_REMOVAL_S)
    except subprocess.TimeoutExpired:
        not_removed = remove_container(copy.parent.name, run)
        return Grade(GRADER_ERROR, f"the grader container outlived {task.grader_timeout_s} s{not_removed}")
    except OSError as e:
        return Grade(GRADER_ERROR, f"the grader could not start: {e}")
    g = outcome_of(p.returncode, p.stdout, p.stderr, task.grader_timeout_s)
    return Grade(g.outcome, g.reason, full_output(p.stdout, p.stderr))


def remove_container(name: str, run) -> str:
    """Stop and remove a grader container that outlived its time limit. Give
    "" or, for the reason of the grade, why the container can still run."""
    try:
        p = run(["docker", "rm", "-f", name], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return f"; docker did not remove the container {name}: {e}"
    if p.returncode != 0 and "No such container" not in (p.stderr or ""):
        return f"; docker did not remove the container {name}: {(p.stderr or '').strip()[:200]}"
    return ""


def full_output(stdout: str, stderr: str) -> str:
    """stdout, then stderr under a marker, cut at OUTPUT_CAP with a note."""
    text = (stdout or "") + (f"\n[stderr]\n{stderr}" if stderr else "")
    if len(text) > OUTPUT_CAP:
        return text[:OUTPUT_CAP] + f"\n[cut: the grader wrote {len(text)} characters]"
    return text


def resolve_image(image: str, run=subprocess.run) -> str:
    """The image's content ID (sha256:...), so every grade in a block uses one
    image even if its tag moves; "" when docker does not know it."""
    try:
        p = run(["docker", "image", "inspect", "--format", "{{.Id}}", image],
                capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    out = (p.stdout or "").strip()
    return out if p.returncode == 0 and out.startswith("sha256:") else ""


def grader_argv(task, copy: Path, image: str) -> list:
    """A throwaway container from the grader image or the image of the task, or else from the sandbox image: no network,
    the caller's uid, the copy at the work folder of the task or at /w, the grader (and its data, if any) read-only.
    Its name is the name of the copy's temporary folder, which no other grade has."""
    folder = task.work_folder or "/w"
    argv = ["docker", "run", "--rm", "--network", "none", "--name", copy.parent.name,
            "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{copy}:{folder}", "-v", f"{task.grader}:/grade:ro"]
    data = task.dir / "grader"
    if data.is_dir():
        argv += ["-v", f"{data}:/grader:ro"]
    return argv + ["-w", folder, "--entrypoint", "timeout", task.grader_image or task.image or image,
                   "-k", str(KILL_AFTER_S), str(task.grader_timeout_s), "/grade", folder]


def outcome_of(code: int, stdout: str, stderr: str, timeout_s: int) -> Grade:
    """Exit 0 passes and 1 fails. Anything else says nothing about the work."""
    line = _first_line(stdout) or _first_line(stderr)
    if code == 0:
        return Grade(PASS, line)
    if code == 1:
        return Grade(FAIL, line)
    if code == TIMEOUT_EXIT:
        return Grade(GRADER_ERROR, f"the grader ran past {timeout_s} s")
    if code == KILLED_EXIT:
        return Grade(GRADER_ERROR, f"the grader was killed: it gets a kill signal {KILL_AFTER_S} s after its {timeout_s} s")
    return Grade(GRADER_ERROR, f"the grader exited {code}: {line}")


def check_controls(task, image: str, run=subprocess.run) -> list:
    """Why this task's grader cannot be trusted, if it can't: its reference
    must pass, and its plausible wrong answer and its untouched seed must fail."""
    problems = []
    for name, overlay, want in (("controls/pass", task.control("pass"), PASS),
                                ("controls/fail", task.control("fail"), FAIL),
                                ("the untouched seed", None, FAIL)):
        if overlay is not None and not overlay.is_dir():
            problems.append(f"{task.id}: no {name}")
            continue
        with tempfile.TemporaryDirectory(prefix="eval-control-") as tmp:
            ws = Path(tmp) / "w"
            build_workspace(task, ws, overlay=overlay)
            got = grade(task, ws, image, run)
        if got.outcome != want:
            problems.append(f"{task.id}: {name} graded {got.outcome} ({got.reason})")
    return problems


def _first_line(text: str) -> str:
    for line in (text or "").splitlines():
        if line.strip():
            return line.strip()[:200]
    return ""
