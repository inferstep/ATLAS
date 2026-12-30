"""Grade a workspace with a task's grader, in a container with no network."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Optional

PASS, FAIL, GRADER_ERROR = "pass", "fail", "grader_error"
TIMEOUT_EXIT = 124  # what coreutils `timeout` exits with
KILLED_EXIT = 137   # what it exits with after the kill signal
KILL_AFTER_S = 5    # a grader that does not stop at its time limit gets the kill signal after this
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

    @property
    def grader_state(self) -> GraderState:
        return LEGACY_STATES[self.outcome]


def build_workspace(task, dest: Path, overlay: Optional[Path] = None) -> None:
    """dest holds the task's seed, with the overlay's files on top."""
    dest.mkdir(parents=True, exist_ok=True)
    for src in (task.seed, overlay):
        if src is not None and src.is_dir():
            shutil.copytree(src, dest, dirs_exist_ok=True)


def grade(task, workspace: Path, image: str, run=subprocess.run) -> Grade:
    """The task's grader on a copy of the workspace, so it cannot change the original."""
    return copy_to_grade(task, workspace, image, run)()


def copy_to_grade(task, workspace: Path, image: str, run=subprocess.run):
    """Copy the workspace now. Give the function that runs the grader on the
    copy and then removes the copy: call it one time. The copy is fast and the
    grader is slow, so a caller can keep the state of one moment and grade it later."""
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
        restore_protected(protected, task.seed, copy)
    except OSError as e:  # shutil.Error too: one task's copy must not stop the block
        if tmp is not None:
            tmp.cleanup()
        not_copied = Grade(GRADER_ERROR, f"the workspace could not be copied: {str(e)[:200]}")
        return lambda: not_copied

    def grade_the_copy() -> Grade:
        try:
            return run_grader(task, copy, image, run)
        finally:
            tmp.cleanup()
    return grade_the_copy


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
        if original.is_dir():
            shutil.copytree(original, copy / path)
        elif original.exists():
            (copy / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, copy / path)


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
    """A throwaway container from the image of the task, or else from the sandbox image: no network, the caller's
    uid, the copy at /w, the grader (and its data, if any) read-only. Its name
    is the name of the copy's temporary folder, which no other grade has."""
    argv = ["docker", "run", "--rm", "--network", "none", "--name", copy.parent.name,
            "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{copy}:/w", "-v", f"{task.grader}:/grade:ro"]
    data = task.dir / "grader"
    if data.is_dir():
        argv += ["-v", f"{data}:/grader:ro"]
    return argv + ["-w", "/w", "--entrypoint", "timeout", task.image or image,
                   "-k", str(KILL_AFTER_S), str(task.grader_timeout_s), "/grade", "/w"]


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
