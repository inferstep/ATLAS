"""The adapter of Terminal-Bench 2.1 (scripts/eval/terminal_bench_suite.py) on invented tasks.

No text here comes from the benchmark. A small program with the name docker stands in for docker, so the tests
need no docker and no network.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "eval"))

import suite
import terminal_bench_suite as adapter

# Each image has the work folder /app with the file README and a link to it. A reference solution runs on this
# machine, with AS_ROOT=yes for the root user. The grader passes a work folder whose answer.txt says 42.
FAKE_DOCKER = r'''#!/usr/bin/env python3
import hashlib, json, os, subprocess, sys
from pathlib import Path

state = Path(__file__).parent
argv = sys.argv[1:]
with (state / "calls.jsonl").open("a") as calls:
    print(json.dumps(argv), file=calls)
present = state / "images"
present.mkdir(exist_ok=True)

def image_file(name):
    return present / hashlib.sha256(name.encode()).hexdigest()

def volume(target):
    return next(Path(a.split(":")[0]) for a in argv if a.endswith(":" + target))

if argv[0] == "pull":
    if "no-registry" in argv[-1]:
        sys.exit("the registry gives no answer")
    image_file(argv[-1]).touch()
elif argv[:2] == ["image", "inspect"]:
    name, field = argv[-1], argv[3]
    if "WorkingDir" in field:
        print("/app")
    elif not image_file(name).exists():
        sys.exit("No such image")
    elif "RepoDigests" in field:
        print(name.split(":")[0] + "@sha256:" + "d" * 64)
    else:
        print("sha256:" + image_file(name).name)
elif argv[:2] == ["image", "rm"]:
    for name in argv[2:]:
        image_file(name).unlink(missing_ok=True)
elif argv[0] == "commit":
    image_file(argv[-1]).touch()
elif argv[0] == "create":
    print("new-container")
elif argv[0] == "cp":
    target = Path(argv[2])
    (target / "README").write_text("read me\n")
    (target / "link").symlink_to("README")
    root_work = state / "root-work"
    if "terminal-bench-root" in argv[1] and (root_work / "answer.txt").exists():
        (target / "answer.txt").write_text((root_work / "answer.txt").read_text())
elif argv[0] == "run" and "prepare" in argv:
    if (volume("/grader:ro") / "no-pytest").exists():
        print("the test script did not start pytest")
        sys.exit(1)
elif argv[0] == "run" and "/solution/solve.sh" in argv:
    as_root = argv[argv.index("--user") + 1] == "0:0"
    work = state / "root-work" if as_root else volume("/app")
    work.mkdir(exist_ok=True)
    (work / "answer.txt").unlink(missing_ok=True)
    script = volume("/solution:ro") / "solve.sh"
    sys.exit(subprocess.run(["bash", str(script)], cwd=work,
                            env={**os.environ, "AS_ROOT": "yes" if as_root else "no"}).returncode)
elif argv[0] == "run" and "/grade" in argv:
    answer = volume("/app") / "answer.txt"
    text = answer.read_text().strip() if answer.exists() else ""
    print("Temporary failure resolving 'packages.example.org'", file=sys.stderr)  # each test script tries a download
    if text == "clone":
        print("fatal: unable to access 'https://example.org/repository/'", file=sys.stderr)
    print("==== test session starts ====")
    if text == "data":
        print("getaddrinfo failed for data.example.org")
    sys.exit({"42": 0, "crash": 3}.get(text, 1))
'''

SOLVES = "echo 42 > answer.txt\n"
NEEDS_ROOT = 'if [ "$AS_ROOT" = yes ]; then echo 42 > answer.txt; fi\n'
NEEDS_NETWORK = "echo 'curl: (6) Could not resolve host: example.org'\n"
R_NEEDS_NETWORK = "echo 'Warning: unable to access index for repository https://example.org'\n"
SOLVES_NOTHING = "echo 41 > answer.txt\n"
TESTS_NEED_NETWORK = "echo data > answer.txt\n"
TESTS_CLONE_A_REPOSITORY = "echo clone > answer.txt\n"
STOPS_THE_GRADER = "echo crash > answer.txt\n"


@pytest.fixture
def calls(tmp_path, monkeypatch):
    """Puts the stand-in for docker on PATH. Gives a function that reads the docker commands so far."""
    program = tmp_path / "bin" / "docker"
    program.parent.mkdir()
    program.write_text(FAKE_DOCKER)
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{program.parent}{os.pathsep}{os.environ['PATH']}")
    log = program.parent / "calls.jsonl"
    return lambda: [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def make_checkout(root: Path, monkeypatch, solutions: dict, machine: str = "cpus = 1\nmemory_mb = 2048\ngpus = 0\n",
                  registry: str = "example") -> Path:
    """A git checkout with one invented task for each entry of solutions, and COMMIT set to its commit."""
    for name, solution in solutions.items():
        files = {"instruction.md": f"Write the answer of {name}.\n",
                 "task.toml": f'[verifier]\ntimeout_sec = 60.0\n[agent]\ntimeout_sec = 90.0\n'
                              f'[environment]\ndocker_image = "{registry}/{name}:1"\n{machine}',
                 "tests/test.sh": "echo invented\n", "tests/test_outputs.py": "# invented\n",
                 "solution/solve.sh": solution}
        for path, text in files.items():
            (root / "tasks" / name / path).parent.mkdir(parents=True, exist_ok=True)
            (root / "tasks" / name / path).write_text(text)
    commit_all(root, monkeypatch)
    return root


def commit_all(root: Path, monkeypatch) -> None:
    for command in (["init", "-q"], ["add", "."],
                    ["-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "tasks"]):
        subprocess.run(["git", "-C", str(root), *command], check=True)
    monkeypatch.setattr(adapter, "COMMIT", adapter.git(root, "rev-parse", "HEAD").strip())


# --- which tasks, in which order ------------------------------------------------------

def test_the_order_is_the_hash_of_the_seed_and_the_name(tmp_path, monkeypatch):
    checkout = make_checkout(tmp_path, monkeypatch, {"red": SOLVES, "green": SOLVES, "blue": SOLVES})

    order = adapter.selection_order(checkout / "tasks")

    assert order == sorted(["red", "green", "blue"],
                           key=lambda name: hashlib.sha256(f"1619:{name}".encode()).hexdigest())


@pytest.mark.parametrize("machine, kept", [
    ("cpus = 1\nmemory_mb = 4096\ngpus = 0\n", ["red"]),
    ("cpus = 2\nmemory_mb = 4096\ngpus = 0\n", []),
    ("cpus = 1\nmemory_mb = 4097\ngpus = 0\n", []),
    ("cpus = 1\nmemory_mb = 4096\ngpus = 1\n", []),
])
def test_only_tasks_inside_the_machine_limits_are_kept(tmp_path, monkeypatch, machine, kept):
    checkout = make_checkout(tmp_path, monkeypatch, {"red": SOLVES}, machine)

    assert adapter.selection_order(checkout / "tasks") == kept


def test_the_selection_stops_when_enough_tasks_passed(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES, "green": SOLVES, "blue": SOLVES})
    monkeypatch.setattr(adapter, "TARGET", 2)

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 0

    first, second, third = adapter.selection_order(checkout / "tasks")
    assert [task.id for task in suite.load_suite(tmp_path / "out")] == [first, second]
    rows = json.loads((tmp_path / "out" / "selection.json").read_text())["tasks"]
    assert rows[first] == {"status": "selected", "image_digest": f"example/{first}@sha256:{'d' * 64}"}
    assert rows[third] == {"status": "not reached"}


# --- what the command refuses ---------------------------------------------------------

def test_a_checkout_at_another_commit_is_refused(tmp_path, monkeypatch):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})
    monkeypatch.setattr(adapter, "COMMIT", "0" * 40)

    with pytest.raises(SystemExit, match="is not a checkout at commit 0000"):
        adapter.main([str(checkout), str(tmp_path / "out")])


def test_a_checkout_with_local_changes_is_refused(tmp_path, monkeypatch):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})
    (checkout / "tasks" / "red" / "instruction.md").write_text("changed\n")

    with pytest.raises(SystemExit, match="has local changes"):
        adapter.main([str(checkout), str(tmp_path / "out")])


def test_an_output_folder_in_the_repository_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="must be outside the repository"):
        adapter.main([str(tmp_path), str(adapter.REPO / "suite")])


def test_a_name_outside_the_machine_limits_is_refused(tmp_path, monkeypatch):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})

    with pytest.raises(SystemExit, match="not a task inside the machine limits: pink"):
        adapter.main([str(checkout), str(tmp_path / "out"), "--tasks", "red,pink"])


# --- a prepared task ------------------------------------------------------------------

def test_a_prepared_task_has_the_official_text_image_and_limits(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 0

    task = tmp_path / "out" / "tasks" / "red"
    meta = json.loads((task / "task.json").read_text())
    images = [meta.pop("image"), meta.pop("grader_image")]
    assert images == ["sha256:" + hashlib.sha256(name).hexdigest()
                      for name in (b"example/red:1", b"terminal-bench-grader:red")]
    assert meta == {"id": "red", "mode": "work", "network": False, "work_folder": "/app", "grader_timeout_s": 60,
                    "limit_calls": 120, "limit_generated_tokens": 25000}
    assert (task / "prompt.md").read_bytes() == (checkout / "tasks" / "red" / "instruction.md").read_bytes()
    assert sorted(path.name for path in (task / "seed").iterdir()) == ["README", "link"]
    assert (task / "seed" / "link").readlink() == Path("README")
    assert sorted(path.name for path in (task / "grader").iterdir()) == ["test.sh", "test_outputs.py"]
    # The solution added answer.txt. The benchmark has no wrong solution, so controls/fail is one extra file.
    assert [path.name for path in (task / "controls" / "pass").iterdir()] == ["answer.txt"]
    assert [path.name for path in (task / "controls" / "fail").iterdir()] == ["placeholder.txt"]


def test_the_reference_solution_runs_as_a_session_does(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})

    adapter.main([str(checkout), str(tmp_path / "out")])

    [solution] = [call for call in calls() if "/solution/solve.sh" in call]
    assert solution[solution.index("--network") + 1] == "none"
    assert solution[solution.index("--user") + 1] == f"{os.getuid()}:{os.getgid()}"
    assert solution[solution.index("-e") + 1] == "HOME=/tmp"
    assert solution[-5:] == ["-k", "5", "90", "bash", "/solution/solve.sh"]


@pytest.mark.parametrize("reward, code", [("1", 0), ("0", 1), ("0.5", 3), (None, 3)])
def test_the_grader_gives_an_error_for_a_missing_or_unknown_reward(tmp_path, reward, code):
    (tmp_path / "grader").mkdir()
    write_reward = "" if reward is None else f"echo {reward} > {tmp_path}/logs/verifier/reward.txt\n"
    (tmp_path / "grader" / "test.sh").write_text(write_reward)
    (tmp_path / "logs" / "verifier").mkdir(parents=True)
    script = adapter.GRADE
    for path in ("/grader", "/tmp/tests", "/tests/test.sh", "/logs/verifier"):
        script = script.replace(f" {path}", f" {tmp_path}{path.replace('/tmp/tests', '/tests')}")

    assert subprocess.run(["bash", "-c", script], capture_output=True).returncode == code


# --- the reference check --------------------------------------------------------------

@pytest.mark.parametrize("solution, cause", [
    (NEEDS_ROOT, "user"), (NEEDS_NETWORK, "network"), (R_NEEDS_NETWORK, "network"), (TESTS_NEED_NETWORK, "network"),
    (TESTS_CLONE_A_REPOSITORY, "network"), (SOLVES_NOTHING, "other")])
def test_a_task_that_its_reference_does_not_solve_is_removed_with_one_cause(
        tmp_path, monkeypatch, calls, solution, cause):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": solution})

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 0

    row = json.loads((tmp_path / "out" / "selection.json").read_text())["tasks"]["red"]
    assert (row["status"], row["cause"]) == ("removed by the reference check", cause)
    assert json.loads((tmp_path / "out" / "suite.json").read_text())["tasks"] == []
    assert not (tmp_path / "out" / "tasks" / "red").exists()


def test_a_grader_error_is_no_result_and_the_next_start_checks_again(tmp_path, monkeypatch, calls, capsys):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": STOPS_THE_GRADER})

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 1
    assert "Stopped with an error: red." in capsys.readouterr().out
    pulls = sum(call[0] == "pull" for call in calls())
    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 1

    assert sum(call[0] == "pull" for call in calls()) == pulls + 1
    result = json.loads((tmp_path / "out" / "record" / "red" / "result.json").read_text())
    error = "grader error on solved: the grader exited 3: ==== test session starts ===="
    assert result == {"status": "error", "error": error, "image_digest": "example/red@sha256:" + "d" * 64}


def test_a_failed_pull_is_no_result(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES}, registry="no-registry")

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 1

    result = json.loads((tmp_path / "out" / "record" / "red" / "result.json").read_text())
    assert result == {"status": "error", "error": "docker pull failed: the registry gives no answer"}


def test_a_test_script_that_does_not_start_is_no_result(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})
    (checkout / "tasks" / "red" / "tests" / "no-pytest").write_text("")
    commit_all(checkout, monkeypatch)

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 1

    result = json.loads((tmp_path / "out" / "record" / "red" / "result.json").read_text())
    assert result["error"] == "the grader image was not built: the test script did not start pytest"


# --- a second start, and the images ---------------------------------------------------

def test_a_second_start_repeats_no_finished_check(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES, "green": SOLVES_NOTHING})
    adapter.main([str(checkout), str(tmp_path / "out")])
    first_calls = calls()
    first = [(tmp_path / "out" / name).read_text() for name in ("suite.json", "selection.json")]

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 0

    assert calls() == first_calls
    assert [(tmp_path / "out" / name).read_text() for name in ("suite.json", "selection.json")] == first


def test_the_images_of_a_task_are_removed_after_its_check(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})

    adapter.main([str(checkout), str(tmp_path / "out")])

    assert [call for call in calls() if call[:2] == ["image", "rm"]] == [
        ["image", "rm", "terminal-bench-grader:red", "example/red:1"]]


def test_an_image_that_was_there_before_stays(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES})
    subprocess.run(["docker", "pull", "example/red:1"], check=True)

    adapter.main([str(checkout), str(tmp_path / "out")])

    assert [call for call in calls() if call[:2] == ["image", "rm"]] == [
        ["image", "rm", "terminal-bench-grader:red"]]


def test_named_tasks_can_keep_their_images(tmp_path, monkeypatch, calls):
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES, "green": SOLVES})

    assert adapter.main([str(checkout), str(tmp_path / "out"), "--tasks", "green", "--keep-images"]) == 0

    assert [task.id for task in suite.load_suite(tmp_path / "out")] == ["green"]
    assert not [call for call in calls() if call[:2] == ["image", "rm"]]


@pytest.mark.parametrize("registry, error", [
    ("no-registry", "docker pull failed"), ("example", "the grader image was not built")])
def test_a_failed_pull_or_build_keeps_the_grader_image_of_an_earlier_suite(
        tmp_path, monkeypatch, calls, registry, error):
    earlier = make_checkout(tmp_path / "earlier", monkeypatch, {"red": SOLVES})
    assert adapter.main([str(earlier), str(tmp_path / "kept"), "--tasks", "red", "--keep-images"]) == 0
    kept = adapter.resolve_image("terminal-bench-grader:red")
    assert kept
    checkout = make_checkout(tmp_path / "bench", monkeypatch, {"red": SOLVES}, registry=registry)
    (checkout / "tasks" / "red" / "tests" / "no-pytest").write_text("")  # the build of the grader image fails
    commit_all(checkout, monkeypatch)

    assert adapter.main([str(checkout), str(tmp_path / "out")]) == 1

    result = json.loads((tmp_path / "out" / "record" / "red" / "result.json").read_text())
    assert result["error"].startswith(error)
    assert adapter.resolve_image("terminal-bench-grader:red") == kept
