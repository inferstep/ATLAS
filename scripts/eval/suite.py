"""A held-out suite on disk, checked against the manifest it was frozen with."""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Optional

MODES = ("work", "question")
RUNTIMES = ("python3.13", "go", "node")
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
PROMPT_FILENAME = "prompt.md"
# Where the harness puts its own files in a container. A work folder there would hide them.
HARNESS_FOLDERS = tuple(PurePosixPath("/", name)
                        for name in ("config", "relay", "grade", "grader", "phase0-client", "tmp"))
# Keys of the task specification of the 4.0 plan that the harness only carries into its rows.
METADATA_KEYS = ("stratum", "text_tokens", "tokenizer", "reference_files", "early_fact", "unrelated_messages")


class SuiteError(Exception):
    """The suite on disk is malformed, or is not the one that was frozen."""


@dataclass(frozen=True)
class Task:
    id: str
    dir: Path
    mode: str
    runtime: str
    network: bool
    grader_timeout_s: int
    kind: str = ""  # the suite's category; report gives pass rates by kind
    lang: str = ""
    # The fields below are those of the task specification of the 4.0 plan.
    limit_calls: Optional[int] = None   # the most model calls of a run
    limit_tokens: Optional[int] = None  # the most tokens of a run, prompt and output together
    obligations: tuple = ()             # {"name": ..., "message": N}: what the check tests, and from which message
    metadata: dict = field(default_factory=dict)  # the METADATA_KEYS of task.json, for the row of each run
    # A task of a public benchmark brings these.
    image: Optional[str] = None  # the ID of the image that the client and the grader run in
    limit_generated_tokens: Optional[int] = None  # the limit of a run with --generated-token-budget
    protected: tuple = ()        # paths in the work folder that each grade takes from seed/
    work_folder: Optional[str] = None   # the absolute path of the work folder in the client and the grader container
    grader_image: Optional[str] = None  # the ID of the image that only the grader runs in, before `image`

    @property
    def prompt(self) -> str:
        return (self.dir / PROMPT_FILENAME).read_text()

    @property
    def message_count(self) -> int:
        """The user messages of one session: prompt.md and each file of messages/."""
        return 1 + len(_later_messages(self.dir))

    @property
    def messages(self) -> list:
        """The user messages of one session, in order: prompt.md, then
        messages/2.md, messages/3.md and so on."""
        later = [self.dir / "messages" / f"{n}.md" for n in range(2, self.message_count + 1)]
        return [path.read_text(encoding="utf-8") for path in [self.dir / PROMPT_FILENAME, *later]]

    @property
    def seed(self) -> Path:
        return self.dir / "seed"

    @property
    def grader(self) -> Path:
        return self.dir / "grade"

    def control(self, kind: str) -> Path:
        return self.dir / "controls" / kind


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def suite_digest(root: Path) -> str:
    """The SHA-256 of suite.json: which frozen suite a record measured."""
    return sha256_file(root / "suite.json")


def load_suite(root: Path) -> list[Task]:
    """Every task in the suite, after each file is checked against suite.json.

    The root is made absolute here: the grader mounts paths under it with
    `docker run -v`, and docker reads a relative host path as a volume name."""
    root = Path(root).resolve()
    manifest = _read_json(root / "suite.json")
    tasks = [load_task(root / "tasks" / entry["id"], entry)
             for entry in manifest.get("tasks", [])]
    if not tasks:
        raise SuiteError(f"{root / 'suite.json'} lists no tasks")
    return tasks


def load_task(task_dir: Path, entry: dict) -> Task:
    """One task, after its files are checked against its entry in suite.json."""
    _check_frozen(task_dir, entry.get("files") or {})
    meta = _read_json(task_dir / "task.json")
    for name in ("image", "grader_image"):
        if name in meta and not IMAGE_ID.fullmatch(str(meta[name])):
            raise SuiteError(f"task {entry['id']}: {name} must be an image ID, sha256: and 64 lowercase hex digits")
    task = Task(id=str(meta.get("id", "")), dir=task_dir,
                mode=meta.get("mode", "work"), runtime=meta.get("runtime", ""),
                network=meta.get("network", False),
                grader_timeout_s=meta.get("grader_timeout_s", 120),
                kind=meta.get("kind", ""), lang=meta.get("lang", ""),
                limit_calls=meta.get("limit_calls"), limit_tokens=meta.get("limit_tokens"),
                obligations=meta.get("obligations", ()),
                metadata={key: meta.get(key) for key in METADATA_KEYS},
                image=meta.get("image"), limit_generated_tokens=meta.get("limit_generated_tokens"),
                protected=meta.get("protected", ()),
                work_folder=meta.get("work_folder"), grader_image=meta.get("grader_image"))
    _check_task(task, entry["id"])
    return task


def file_digests(task_dir: Path) -> dict:
    """What suite.json freezes of a task: the SHA-256 of each file, and the target text of each link."""
    return {p.relative_to(task_dir).as_posix(): f"link:{os.readlink(p)}" if p.is_symlink() else sha256_file(p)
            for p in sorted(task_dir.rglob("*")) if p.is_symlink() or p.is_file()}


def _check_frozen(task_dir: Path, frozen: dict) -> None:
    """Every frozen file is present and unchanged, and nothing was added."""
    on_disk = file_digests(task_dir)
    added = sorted(set(on_disk) - set(frozen))
    missing = sorted(set(frozen) - set(on_disk))
    changed = sorted(f for f in set(frozen) & set(on_disk) if on_disk[f] != frozen[f])
    problems = ([f"added after the freeze: {f}" for f in added]
                + [f"missing: {f}" for f in missing]
                + [f"changed since the freeze: {f}" for f in changed])
    if problems:
        raise SuiteError(f"task {task_dir.name}: " + "; ".join(problems))


def _check_task(task: Task, listed_id: str) -> None:
    problems = []
    if task.id != listed_id:
        problems.append(f"task.json id {task.id!r} is not the listed {listed_id!r}")
    if task.mode not in MODES:
        problems.append(f"mode {task.mode!r} is not one of {MODES}")
    if not task.image and task.runtime not in RUNTIMES:
        problems.append(f"runtime {task.runtime!r} is not one of {RUNTIMES}")
    if not isinstance(task.network, bool):
        problems.append("network must be true or false")
    if not isinstance(task.grader_timeout_s, int) or task.grader_timeout_s <= 0:
        problems.append("grader_timeout_s must be a positive whole number")
    if not isinstance(task.kind, str) or not isinstance(task.lang, str):
        problems.append("kind and lang must be strings")
    for need in (PROMPT_FILENAME, "grade"):
        if not (task.dir / need).is_file():
            problems.append(f"no {need}")
    problems += _limit_and_message_problems(task)
    problems += _path_problems(task)
    if problems:
        raise SuiteError(f"task {listed_id}: " + "; ".join(problems))


def _limit_and_message_problems(task: Task) -> list:
    """What is wrong in the fields of the task specification of the 4.0 plan."""
    problems = [f"{name} must be a whole number from 1" for name in ("limit_calls", "limit_tokens", "limit_generated_tokens")
                if getattr(task, name) is not None and not _from_one(getattr(task, name))]
    later = _later_messages(task.dir)
    if later != {f"{n}.md" for n in range(2, len(later) + 2)}:
        problems.append(f"messages/ must hold 2.md, 3.md and so on with no gap, but it has {sorted(later)}")
    if not all(_is_obligation(o, task.message_count) for o in _as_list(task.obligations)):
        problems.append('obligations must be a list of {"name": text, "message": the number of a message}')
    return problems


def _as_list(value) -> list:
    return list(value) if isinstance(value, (list, tuple)) else [None]


def _path_problems(task: Task) -> list:
    """What is wrong in the paths of the task: the protected files and the work folder."""
    problems = []
    if not all(_is_path_in_work_folder(p) for p in _as_list(task.protected)):
        problems.append("protected must be a list of relative paths, each with a name and with no '..' part")
    if task.work_folder is not None and not _is_work_folder(task.work_folder):
        problems.append("work_folder must be an absolute path that is not /, with no '..' part, colon or comma, "
                        f"and not in or above {', '.join(map(str, HARNESS_FOLDERS))}")
    return problems


def _is_path_in_work_folder(value) -> bool:
    if not isinstance(value, str) or "\0" in value:
        return False
    path = PurePosixPath(value)  # "" and "." have no parts
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts


def _is_work_folder(value) -> bool:
    if not isinstance(value, str) or not value.startswith("/") or any(c in value for c in ":,\0"):
        return False
    path = PurePosixPath("/" + value.lstrip("/"))  # pathlib keeps two slashes at the start
    if path == PurePosixPath("/") or ".." in path.parts:
        return False
    return not any(path == folder or path in folder.parents or folder in path.parents for folder in HARNESS_FOLDERS)


def _is_obligation(value, message_count: int) -> bool:
    return (isinstance(value, dict) and isinstance(value.get("name"), str)
            and _from_one(value.get("message")) and value["message"] <= message_count)


def _from_one(value) -> bool:
    return type(value) is int and value >= 1  # type(): true is no number here


def _later_messages(task_dir: Path) -> set:
    """The file names in messages/: the user messages after prompt.md."""
    folder = task_dir / "messages"
    return {p.name for p in folder.iterdir()} if folder.is_dir() else set()


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise SuiteError(f"cannot read {path}: {e}") from e
