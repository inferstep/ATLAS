"""The held-out evaluation driver (scripts/eval/), on a synthetic toy suite.

Nothing here comes from the held-out suite: the tasks are made up in each
test, and docker is never called.
"""
import json
import os
import subprocess
import sys
import threading
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import driver
import grading as G
import report as R
import suite as S


# --- a toy suite -----------------------------------------------------------------

def make_suite(root: Path, runtime="python3.13", extra=None) -> Path:
    task = root / "tasks" / "t01"
    files = {
        "task.json": json.dumps({"id": "t01", "mode": "work", "runtime": runtime,
                                 "network": False, "grader_timeout_s": 60,
                                 "kind": "cli", "lang": "python"}),
        "prompt.md": "Write answer.txt containing 42.\n",
        "grade": "#!/bin/sh\ngrep -q 42 answer.txt\n",
        "seed/README": "toy\n",
        "controls/pass/answer.txt": "42\n",
        "controls/fail/answer.txt": "41\n",
    }
    files.update(extra or {})
    for rel, text in files.items():
        (task / rel).parent.mkdir(parents=True, exist_ok=True)
        (task / rel).write_text(text)
    manifest = {"suite": "toy", "tasks": [{"id": "t01", "files": {
        rel: S.sha256_file(task / rel) for rel in files}}]}
    (root / "suite.json").write_text(json.dumps(manifest))
    return root


def fake_docker(argv, **kw):
    """Grades like the toy grader would: pass when the copy's answer.txt says 42.
    It also writes into the copy, which must never reach the original."""
    copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
    ok = (copy / "answer.txt").is_file() and "42" in (copy / "answer.txt").read_text()
    (copy / "grader-was-here").write_text("x")
    return subprocess.CompletedProcess(argv, 0 if ok else 1, "found 42" if ok else "no 42", "")


def test_a_frozen_suite_loads(tmp_path):
    tasks = S.load_suite(make_suite(tmp_path))
    assert [t.id for t in tasks] == ["t01"]
    assert tasks[0].prompt.startswith("Write answer.txt")


def test_the_check_gives_the_same_result_for_a_relative_and_an_absolute_path(tmp_path, monkeypatch):
    suite = make_suite(tmp_path / "s")
    monkeypatch.chdir(tmp_path)
    seen = []

    def recording_docker(argv, **kw):
        seen.append(next(a for a in argv if a.endswith(":/grade:ro")))
        return fake_docker(argv, **kw)

    monkeypatch.setattr(driver, "resolve_image", lambda image: "sha256:img")
    monkeypatch.setattr(driver, "check_controls",
                        lambda task, image: G.check_controls(task, image, run=recording_docker))
    # Exit 0: the controls of the toy task separate, from either path.
    assert driver.main(["check", "s", "--image", "img"]) == 0
    assert driver.main(["check", str(suite), "--image", "img"]) == 0
    # The grader is mounted by the same absolute path both times: docker
    # reads a relative host path as a volume name.
    assert len(seen) == 6  # two checks of three controls
    assert len(set(seen)) == 1
    assert Path(seen[0].split(":")[0]).is_absolute()


@pytest.mark.parametrize("tamper, want", [
    pytest.param(lambda t: (t / "prompt.md").write_text("changed\n"),
                 "changed since the freeze: prompt.md", id="a-changed-file"),
    pytest.param(lambda t: (t / "seed" / "extra.py").write_text("x\n"),
                 "added after the freeze: seed/extra.py", id="an-added-file"),
    pytest.param(lambda t: (t / "controls" / "fail" / "answer.txt").unlink(),
                 "missing: controls/fail/answer.txt", id="a-missing-file"),
])
def test_a_suite_that_changed_after_the_freeze_is_refused(tmp_path, tamper, want):
    root = make_suite(tmp_path)
    tamper(root / "tasks" / "t01")
    with pytest.raises(S.SuiteError, match=want):
        S.load_suite(root)


def test_a_runtime_the_sandbox_lacks_is_refused(tmp_path):
    suite = make_suite(tmp_path, runtime="cobol")
    with pytest.raises(S.SuiteError, match="runtime 'cobol'"):
        S.load_suite(suite)


IMAGE_ID = "sha256:" + "ab" * 32


def test_a_task_with_its_own_image_needs_no_runtime(tmp_path):
    suite = make_suite(tmp_path, extra={"task.json": json.dumps({"id": "t01", "image": IMAGE_ID})})

    [task] = S.load_suite(suite)

    assert (task.image, task.limit_generated_tokens, task.protected) == (IMAGE_ID, None, ())


@pytest.mark.parametrize("fields, error", [
    ({"image": "debian:bookworm"}, "t01: image must be"),
    ({"image": "ab" * 32}, "t01: image must be"),
    ({"image": "sha256:" + "AB" * 32}, "t01: image must be"),
    ({"image": IMAGE_ID + "0"}, "t01: image must be"),
    ({"image": ""}, "t01: image must be"),
    ({"image": None}, "t01: image must be"),
    ({"limit_generated_tokens": 0}, "t01: limit_generated_tokens must be"),
    ({"limit_generated_tokens": 1.5}, "t01: limit_generated_tokens must be"),
    ({"limit_generated_tokens": True}, "t01: limit_generated_tokens must be"),
    ({"protected": "tests"}, "t01: protected must be"),
    ({"protected": [7]}, "t01: protected must be"),
    ({"protected": [""]}, "t01: protected must be"),
    ({"protected": ["."]}, "t01: protected must be"),
    ({"protected": ["/etc/passwd"]}, "t01: protected must be"),
    ({"protected": ["../t02"]}, "t01: protected must be"),
    ({"protected": ["tests/../../t02"]}, "t01: protected must be"),
    ({"grader_image": "debian:bookworm"}, "t01: grader_image must be"),
    ({"grader_image": None}, "t01: grader_image must be"),
    ({"work_folder": "app"}, "t01: work_folder must be"),
    ({"work_folder": ""}, "t01: work_folder must be"),
    ({"work_folder": 7}, "t01: work_folder must be"),
    ({"work_folder": "/"}, "t01: work_folder must be"),
    ({"work_folder": "//"}, "t01: work_folder must be"),
    ({"work_folder": "/app/../etc"}, "t01: work_folder must be"),
    ({"work_folder": "/app:ro"}, "t01: work_folder must be"),
    ({"work_folder": "/app,readonly"}, "t01: work_folder must be"),
    # A work folder in one of these would hide what the harness mounts there.
    ({"work_folder": "/config"}, "t01: work_folder must be"),
    ({"work_folder": "/relay/work"}, "t01: work_folder must be"),
    ({"work_folder": "/grade"}, "t01: work_folder must be"),
    ({"work_folder": "/grader/work"}, "t01: work_folder must be"),
    ({"work_folder": "/phase0-client"}, "t01: work_folder must be"),
    ({"work_folder": "//tmp/work"}, "t01: work_folder must be"),
])
def test_a_wrong_image_limit_or_protected_path_is_refused_with_the_task_name(tmp_path, fields, error):
    suite = make_suite(tmp_path, extra={"task.json": json.dumps({"id": "t01", "runtime": "go", **fields})})

    with pytest.raises(S.SuiteError, match=error):
        S.load_suite(suite)


# --- grading ---------------------------------------------------------------------

@pytest.mark.parametrize("code, outcome", [
    pytest.param(0, G.PASS, id="exit-0-passes"),
    pytest.param(1, G.FAIL, id="exit-1-fails"),
    pytest.param(2, G.GRADER_ERROR, id="exit-2-is-a-grader-error"),
    pytest.param(124, G.GRADER_ERROR, id="exit-124-timeout-is-a-grader-error"),
])
def test_only_exit_0_and_1_grade_the_work(code, outcome):
    assert G.outcome_of(code, "reason\n", "", 60).outcome == outcome


def test_the_grader_runs_sealed(tmp_path):
    task = S.load_suite(make_suite(tmp_path))[0]
    argv = G.grader_argv(task, tmp_path / "copy", "sandbox:x")
    assert argv[:4] == ["docker", "run", "--rm", "--network"]
    assert argv[4] == "none"
    assert f"{task.grader}:/grade:ro" in argv
    assert argv[-6:] == ["sandbox:x", "-k", "5", "60", "/grade", "/w"]


def test_grading_uses_a_copy_and_leaves_the_workspace_alone(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "answer.txt").write_text("42\n")
    assert G.grade(task, ws, "img", run=fake_docker).outcome == G.PASS
    assert not (ws / "grader-was-here").exists()


def test_the_grader_of_a_task_with_its_own_image_starts_from_that_image(tmp_path):
    suite = make_suite(tmp_path, extra={"task.json": json.dumps({"id": "t01", "image": IMAGE_ID})})
    [task] = S.load_suite(suite)

    argv = G.grader_argv(task, tmp_path / "copy", "sandbox:x")

    assert argv[-6:] == [IMAGE_ID, "-k", "5", "120", "/grade", "/w"]


def test_the_grader_image_goes_before_the_image_and_the_grader_works_in_the_work_folder(tmp_path):
    grader_image = "sha256:" + "cd" * 32
    [task] = S.load_suite(make_suite(tmp_path, extra={"task.json": json.dumps(
        {"id": "t01", "image": IMAGE_ID, "grader_image": grader_image, "work_folder": "/app", "grader_timeout_s": 60})}))

    argv = G.grader_argv(task, tmp_path / "copy", "sandbox:x")

    assert f"{tmp_path / 'copy'}:/app" in argv
    assert argv[argv.index("-w"):] == [
        "-w", "/app", "--entrypoint", "timeout", grader_image, "-k", "5", "60", "/grade", "/app"]


def files_below(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): p.read_text() for p in folder.rglob("*") if p.is_file()}


def test_the_grader_gets_the_original_protected_files_and_the_work_folder_stays_as_it_is(tmp_path):
    suite = make_suite(tmp_path / "s", extra={
        "task.json": json.dumps({"id": "t01", "runtime": "go",
                                 "protected": ["check.py", "gone.py", "tests", "conftest.py"]}),
        "seed/check.py": "original", "seed/gone.py": "original", "seed/tests/test_a.py": "original"})
    [task] = S.load_suite(suite)
    work = tmp_path / "work"
    G.build_workspace(task, work)
    (work / "check.py").write_text("edited")
    (work / "gone.py").unlink()
    (work / "tests" / "test_a.py").write_text("edited")
    (work / "tests" / "added.py").write_text("added")
    (work / "conftest.py").write_text("planted")  # seed/ has no conftest.py
    (work / "answer.txt").write_text("42")
    before = files_below(work)
    graded = {}

    def docker(argv, **kw):
        copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
        graded.update(files_below(copy))
        return fake_docker(argv, **kw)

    assert G.grade(task, work, "img", run=docker).outcome == G.PASS
    assert graded == {"README": "toy\n", "answer.txt": "42", "check.py": "original", "gone.py": "original",
                      "tests/test_a.py": "original"}
    assert files_below(work) == before


@pytest.mark.parametrize("in_the_way", ["link", "file", "read-only folder", "nothing"])
def test_what_the_session_puts_above_a_protected_file_does_not_stop_the_restore(tmp_path, in_the_way):
    suite = make_suite(tmp_path / "s", extra={
        "task.json": json.dumps({"id": "t01", "runtime": "go", "protected": ["tests/unit/test_a.py"]}),
        "seed/tests/unit/test_a.py": "original"})
    [task] = S.load_suite(suite)
    outside = tmp_path / "outside"
    (outside / "unit").mkdir(parents=True)
    (outside / "unit" / "test_a.py").write_text("outside")
    work = tmp_path / "work"
    work.mkdir()
    if in_the_way == "link":
        (work / "tests").symlink_to(outside)
    elif in_the_way == "file":
        (work / "tests").write_text("a file")
    elif in_the_way == "read-only folder":
        (work / "tests" / "unit").mkdir(parents=True)
        (work / "tests" / "unit").chmod(0o500)
    graded = {}

    def docker(argv, **kw):
        copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
        graded["is_link"] = (copy / "tests").is_symlink()
        graded["text"] = (copy / "tests" / "unit" / "test_a.py").read_text()
        return fake_docker(argv, **kw)

    assert G.grade(task, work, "img", run=docker).outcome == G.FAIL  # no answer.txt
    assert graded == {"is_link": False, "text": "original"}
    assert files_below(outside) == {"unit/test_a.py": "outside"}


def make_work_folder(folder: Path) -> Path:
    folder.mkdir()
    (folder / "answer.txt").write_text("42\n")
    (folder / "notes.txt").write_text("a note\n")
    (folder / "link").symlink_to("answer.txt")
    return folder


def test_an_unchanged_work_folder_starts_the_grader_one_time(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    folder = make_work_folder(tmp_path / "ws")
    grader_calls = []

    def docker(argv, **kw):
        grader_calls.append(argv)
        return fake_docker(argv, **kw)

    checks = G.RunChecks()
    first = G.copy_to_grade(task, folder, "img", docker, checks)()
    second = G.copy_to_grade(task, folder, "img", docker, checks)()

    assert len(grader_calls) == checks.totals()["grader_runs"] == 1
    assert (first.outcome, first.reused) == (G.PASS, False)
    assert (second.outcome, second.reason, second.reused) == (first.outcome, first.reason, True)


@pytest.mark.parametrize("change", [
    pytest.param(lambda folder: (folder / "answer.txt").write_text("41\n"), id="file-content"),
    pytest.param(lambda folder: (folder / "new.txt").write_text(""), id="new-file"),
    pytest.param(lambda folder: (folder / "notes.txt").unlink(), id="deleted-file"),
    pytest.param(lambda folder: (folder / "notes.txt").chmod(0o755), id="file-mode"),
    pytest.param(lambda folder: os.utime(folder / "notes.txt", (1, 1)), id="modification-time"),
    pytest.param(lambda folder: ((folder / "link").unlink(), (folder / "link").symlink_to("notes.txt")), id="link-target"),
])
def test_a_changed_work_folder_starts_the_grader_again(tmp_path, change):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    folder = make_work_folder(tmp_path / "ws")
    times_before = {path: path.lstat().st_mtime_ns for path in [folder, *folder.iterdir()]}
    checks = G.RunChecks()
    G.copy_to_grade(task, folder, "img", fake_docker, checks)()

    change(folder)
    # Only the change itself can start the grader again, and not a new modification time beside it.
    for path, time_ns in times_before.items():
        if path.name != "notes.txt" and path.exists():
            os.utime(path, ns=(time_ns, time_ns), follow_symlinks=False)
    again = G.copy_to_grade(task, folder, "img", fake_docker, checks)()

    assert checks.totals()["grader_runs"] == 2
    assert again.reused is False


def test_an_unchanged_work_folder_with_a_protected_file_starts_the_grader_one_time(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s", extra={
        "task.json": json.dumps({"id": "t01", "runtime": "go", "protected": ["tests/test_a.py"]}),
        "seed/tests/test_a.py": "original"}))[0]
    folder = tmp_path / "ws"
    G.build_workspace(task, folder)

    checks = G.RunChecks()
    G.copy_to_grade(task, folder, "img", fake_docker, checks)()
    second = G.copy_to_grade(task, folder, "img", fake_docker, checks)()

    assert checks.totals()["grader_runs"] == 1
    assert second.reused is True


@pytest.mark.parametrize("changed_folder", ["tests", "package"])
def test_a_new_folder_time_starts_the_grader_again_also_for_the_folder_of_a_protected_file(tmp_path, changed_folder):
    task = S.load_suite(make_suite(tmp_path / "s", extra={
        "task.json": json.dumps({"id": "t01", "runtime": "go", "protected": ["tests/test_a.py"]}),
        "seed/tests/test_a.py": "original", "seed/package/a.py": "a = 1\n"}))[0]
    folder = tmp_path / "ws"
    G.build_workspace(task, folder)
    checks = G.RunChecks()
    G.copy_to_grade(task, folder, "img", fake_docker, checks)()

    os.utime(folder / changed_folder, (1, 1))
    again = G.copy_to_grade(task, folder, "img", fake_docker, checks)()

    assert checks.totals()["grader_runs"] == 2
    assert again.reused is False


def test_two_equal_copies_whose_checks_overlap_start_two_graders(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    folder = make_work_folder(tmp_path / "ws")
    both_graders_run = threading.Barrier(2, timeout=30)

    def docker(argv, **kw):
        both_graders_run.wait()  # no grader ends before the other one started
        return fake_docker(argv, **kw)

    checks = G.RunChecks()
    overlapping = [G.copy_to_grade(task, folder, "img", docker, checks) for _ in range(2)]
    with ThreadPoolExecutor() as threads:
        grades = list(threads.map(lambda grade_the_copy: grade_the_copy(), overlapping))
    later = G.copy_to_grade(task, folder, "img", docker, checks)()

    assert [grade.reused for grade in grades] == [False, False]
    assert later.reused is True  # now there is a completed grade
    assert checks.totals()["grader_runs"] == 2


@pytest.mark.parametrize("error", [PermissionError("no access"), MemoryError()])
def test_a_folder_that_cannot_be_compared_is_graded_each_time(tmp_path, monkeypatch, error):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    folder = make_work_folder(tmp_path / "ws")

    def fails(path):
        raise error
    monkeypatch.setattr(G.Path, "iterdir", fails)  # only the comparison lists folders with it
    checks = G.RunChecks()
    grades = [G.copy_to_grade(task, folder, "img", fake_docker, checks)() for _ in range(2)]

    assert [(grade.outcome, grade.reused) for grade in grades] == [(G.PASS, False)] * 2
    assert checks.totals()["grader_runs"] == 2


def test_the_comparison_does_not_read_a_large_file_into_memory(tmp_path):
    (tmp_path / "large.bin").write_bytes(bytes(16 * G.DIGEST_BLOCK))

    tracemalloc.start()
    G.folder_digest(tmp_path)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert peak < 4 * G.DIGEST_BLOCK


def test_a_grader_error_is_not_reused(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    folder = make_work_folder(tmp_path / "ws")
    exit_codes = [3, 0]  # the grader breaks one time, and then it passes the same folder

    def docker(argv, **kw):
        return subprocess.CompletedProcess(argv, exit_codes.pop(0), "", "")

    checks = G.RunChecks()
    first = G.copy_to_grade(task, folder, "img", docker, checks)()
    second = G.copy_to_grade(task, folder, "img", docker, checks)()

    assert [first.outcome, second.outcome] == [G.GRADER_ERROR, G.PASS]
    assert second.reused is False


def test_a_failed_restore_of_a_protected_file_is_an_error_and_counts_no_grader(tmp_path, monkeypatch):
    task = S.load_suite(make_suite(tmp_path / "s", extra={
        "task.json": json.dumps({"id": "t01", "runtime": "go", "protected": ["tests/test_a.py"]}),
        "seed/tests/test_a.py": "original"}))[0]
    folder = make_work_folder(tmp_path / "ws")

    def failed_restore(*_):
        raise PermissionError("no access to tests/test_a.py")

    monkeypatch.setattr(G, "restore_protected", failed_restore)
    checks = G.RunChecks()
    grade = G.copy_to_grade(task, folder, "img", fake_docker, checks)()

    assert (grade.outcome, grade.reason) == (G.GRADER_ERROR, "the workspace could not be copied: no access to tests/test_a.py")
    assert checks.totals() == {"grader_runs": 0, "grader_s": 0}


def test_the_grader_seconds_do_not_include_the_restore_of_the_protected_files(tmp_path, monkeypatch):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    folder = make_work_folder(tmp_path / "ws")
    clock = SimpleNamespace(now=100.0)

    def restore_of_five_seconds(*_):
        clock.now += 5

    def grader_of_two_seconds(argv, **kw):
        clock.now += 2
        return fake_docker(argv, **kw)

    monkeypatch.setattr(G, "time", SimpleNamespace(monotonic=lambda: clock.now))
    monkeypatch.setattr(G, "restore_protected", restore_of_five_seconds)
    checks = G.RunChecks()
    G.copy_to_grade(task, folder, "img", grader_of_two_seconds, checks)()

    assert checks.totals() == {"grader_runs": 1, "grader_s": 2.0}


def test_a_link_in_the_seed_stays_a_link_in_the_work_folder(tmp_path):
    [task] = S.load_suite(make_suite(tmp_path / "s"))
    seed = task.seed
    (seed / "relative").symlink_to("README")
    (seed / "dangling").symlink_to("not-there")
    (seed / "replaced").symlink_to("README")
    overlay = tmp_path / "overlay"
    overlay.mkdir()
    (overlay / "replaced").write_text("a file")

    G.build_workspace(task, tmp_path / "work", overlay=overlay)

    assert (tmp_path / "work" / "relative").readlink() == Path("README")
    assert (tmp_path / "work" / "dangling").readlink() == Path("not-there")
    # The overlay replaces the link. It does not write through the link into README.
    assert not (tmp_path / "work" / "replaced").is_symlink()
    assert (tmp_path / "work" / "replaced").read_text() == "a file"
    assert (tmp_path / "work" / "README").read_text() == "toy\n"


def test_a_link_that_changed_after_the_freeze_is_refused(tmp_path):
    root = make_suite(tmp_path)
    link = root / "tasks" / "t01" / "seed" / "link"
    link.symlink_to("not-there")
    manifest = {"tasks": [{"id": "t01", "files": S.file_digests(root / "tasks" / "t01")}]}
    (root / "suite.json").write_text(json.dumps(manifest))
    assert [task.id for task in S.load_suite(root)] == ["t01"]

    link.unlink()
    link.symlink_to("README")

    with pytest.raises(S.SuiteError, match="changed since the freeze: seed/link"):
        S.load_suite(root)


def test_a_dangling_link_is_graded_as_a_link(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "answer.txt").write_text("42\n")
    (ws / "gone").symlink_to(tmp_path / "nowhere")
    seen = {}

    def docker(argv, **kw):
        copy = Path(next(a.split(":")[0] for a in argv if a.endswith(":/w")))
        seen["link"] = (copy / "gone").is_symlink()
        return fake_docker(argv, **kw)
    assert G.grade(task, ws, "img", run=docker).outcome == G.PASS
    assert seen["link"]


def test_a_workspace_that_cannot_be_copied_is_a_grader_error(tmp_path, monkeypatch):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]

    def fails(*a, **k):
        raise G.shutil.Error([("src", "dst", "unreadable")])
    monkeypatch.setattr(G.shutil, "copytree", fails)
    got = G.grade(task, tmp_path, "img", run=fake_docker)
    assert got.grader_state == "INDETERMINATE"
    assert "could not be copied" in got.reason


def test_a_grader_that_cannot_start_has_no_verdict(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "suite"))[0]

    def unavailable(argv, **kwargs):
        raise OSError("no container runtime")

    grade = G.grade(task, task.seed, "img", run=unavailable)
    assert grade.grader_state == "INDETERMINATE"
    assert "could not start" in grade.reason


def test_a_grader_container_that_outlives_its_time_limit_is_removed_by_its_name(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    calls = []
    run_timeouts = []

    def docker(argv, **kw):
        calls.append(argv)
        if argv[:2] == ["docker", "run"]:
            run_timeouts.append(kw["timeout"])
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return subprocess.CompletedProcess(argv, 0, "", "")

    got = G.grade(task, task.seed, "img", run=docker)

    assert got.grader_state == "INDETERMINATE"
    assert got.reason
    assert run_timeouts == [365]
    run, remove = calls
    assert remove == ["docker", "rm", "-f", run[run.index("--name") + 1]]


def test_a_grader_container_that_docker_cannot_remove_is_named_in_the_grade(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]

    def docker(argv, **kw):
        if argv[:2] == ["docker", "run"]:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return subprocess.CompletedProcess(argv, 1, "", "permission denied")

    got = G.grade(task, task.seed, "img", run=docker)

    assert got.outcome == G.GRADER_ERROR
    assert "outlived 60 s; docker did not remove the container eval-grade-" in got.reason
    assert got.reason.endswith("permission denied")


def test_a_grader_that_does_not_stop_at_its_time_limit_gets_a_kill_signal(tmp_path):
    task = S.load_suite(make_suite(tmp_path / "s"))[0]
    argv = G.grader_argv(task, tmp_path / "copy", "sandbox:x")

    # `timeout -k 5 60` sends the kill signal 5 s after the time limit, and then exits 137.
    assert argv[argv.index("timeout"):] == ["timeout", "sandbox:x", "-k", "5", "60", "/grade", "/w"]
    assert G.outcome_of(137, "", "", 60).outcome == G.GRADER_ERROR


def test_controls_that_do_not_separate_are_named(tmp_path):
    root = make_suite(tmp_path, extra={"controls/fail/answer.txt": "42\n"})
    task = S.load_suite(root)[0]
    assert G.check_controls(task, "img", run=fake_docker) == [
        "t01: controls/fail graded pass (found 42)"]


def test_a_grader_that_passes_the_untouched_seed_is_named(tmp_path):
    # The seed has the answer already. The two overlays still separate.
    root = make_suite(tmp_path, extra={"seed/answer.txt": "42\n"})
    task = S.load_suite(root)[0]
    assert G.check_controls(task, "img", run=fake_docker) == [
        "t01: the untouched seed graded pass (found 42)"]


# --- the report ------------------------------------------------------------------

def test_wilson_matches_a_known_interval():
    lo, hi = R.wilson(71, 84)
    assert (round(lo, 3), round(hi, 3)) == (0.753, 0.907)


def _rec(task, rep, status, grade, reason="x"):
    return {"task": task, "rep": rep, "status": status, "reason": reason, "grade": grade}


def test_the_summary_counts_false_completions_and_keeps_no_task_text():
    recs = [_rec("t1", 1, "completed", G.PASS), _rec("t1", 2, "completed", G.FAIL),
            _rec("t2", 1, "stopped", G.PASS), _rec("t3", 1, "completed", G.GRADER_ERROR)]
    s = R.arm_summary(recs)
    assert (s["graded"], s["passed"], s["grader_errors"]) == (3, 2, 1)
    assert (s["completed"], s["false_completed"], s["passed_not_completed"]) == (2, 1, 1)
    assert s["tasks_whose_repeats_disagree"] == 1
    assert "t1" not in json.dumps(s)
    assert "t2" not in json.dumps(s)


def test_report_excludes_non_verdicts_from_rates_and_comparisons(tmp_path, capsys):
    row = {"task": "private task", "status": "completed", "reason": "private ending", "grade_output": "private output"}
    rows = [dict(row, grade="pass"), dict(row, grade="fail"), dict(row, grader_state="UNCHECKED"),
            dict(row, grade="grader_error", grader_state="INDETERMINATE")]
    mixed, excluded = tmp_path / "mixed", tmp_path / "excluded"
    mixed.write_text("".join(json.dumps(r) + "\n" for r in rows))
    excluded.write_text("".join(json.dumps(r) + "\n" for r in rows[2:]))

    assert driver.main(["report", str(mixed), "--against", str(excluded)]) == 0
    output = capsys.readouterr().out
    assert "private" not in output
    comparison = json.loads(output)
    arm = comparison["atlas"]
    assert (arm["sessions"], arm["graded"], arm["passed"], arm["failed"]) == (4, 2, 1, 1)
    assert (arm["unchecked"], arm["indeterminate"], arm["pass_rate"]["rate"]) == (1, 1, 0.5)
    assert arm["false_completed_rate"] == arm["pass_rate"]
    assert arm["false_completed"] == 1
    other = comparison["baseline"]
    assert (other["sessions"], other["unchecked"], other["indeterminate"]) == (2, 1, 1)
    assert other["pass_rate"] == {"n": 0, "k": 0, "rate": None, "ci95": None}
    assert other["false_completed"] == 0
    assert "pass_rate_difference" not in comparison


@pytest.mark.parametrize(("fields", "error"), [
    ({"grade": "fail", "grader_state": "private value"}, "unknown grader_state"),
    ({"grade": "fail", "grader_state": "PASS"}, "disagrees"),
    ({"grade": "private value"}, "unknown check outcome"),
])
def test_report_rejects_bad_state_without_quoting_the_record(tmp_path, capsys, fields, error):
    path = tmp_path / "runs.jsonl"
    path.write_text(json.dumps(fields) + "\n")
    assert driver.main(["report", str(path)]) == 2
    printed = capsys.readouterr()
    assert error in printed.err
    assert "private" not in printed.err
    assert not printed.out


def test_the_report_gives_pass_rates_by_kind():
    recs = [dict(_rec("t1", 1, "completed", G.PASS), kind="cli"),
            dict(_rec("t2", 1, "completed", G.FAIL), kind="cli"),
            dict(_rec("t3", 1, "completed", G.PASS), kind="web"),
            _rec("t4", 1, "completed", G.PASS)]
    by_kind = R.arm_summary(recs)["pass_rate_by_kind"]
    assert {k: (v["k"], v["n"]) for k, v in by_kind.items()} == {
        "cli": (1, 2), "web": (1, 1), "unlabelled": (1, 1)}
    assert "t1" not in json.dumps(by_kind)


def test_the_arms_are_compared_with_an_interval():
    # Newcombe (1998), Statistics in Medicine 17:873, example (a), method 10:
    # 56/70 against 48/80 has the interval 0.0524 to 0.3339.
    a = [_rec(f"t{i}", 1, "completed", G.PASS if i < 56 else G.FAIL) for i in range(70)]
    b = [_rec(f"t{i}", 1, "completed", G.PASS if i < 48 else G.FAIL) for i in range(80)]
    d = R.compare(a, b)["pass_rate_difference"]
    assert d["estimate"] == 0.2
    assert d["ci95"] == [0.0524, 0.3339]


# --- the driver ------------------------------------------------------------------

def test_a_grader_image_docker_does_not_know_is_refused_before_any_check(tmp_path, monkeypatch):
    def unknown(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, "", "No such image")
    assert G.resolve_image("sandbox:gone", run=unknown) == ""
    graded = []
    monkeypatch.setattr(driver, "resolve_image", lambda image: "")
    monkeypatch.setattr(driver, "check_controls", lambda t, image: graded.append(image) or [])
    assert driver.main(["check", str(make_suite(tmp_path)), "--image", "sandbox:gone"]) == 2
    assert graded == []


def test_the_grader_output_is_kept_whole_up_to_the_cap():
    assert G.full_output("a\nb\n", "warn\n") == "a\nb\n\n[stderr]\nwarn\n"
    big = G.full_output("x" * (G.OUTPUT_CAP + 5), "")
    assert big.startswith("x" * 10)
    assert big.endswith(f"[cut: the grader wrote {G.OUTPUT_CAP + 5} characters]")


def test_an_unknown_task_id_is_refused(tmp_path):
    tasks = S.load_suite(make_suite(tmp_path))
    with pytest.raises(S.SuiteError, match="not in the suite: t99"):
        driver.select(tasks, "t01,t99")
