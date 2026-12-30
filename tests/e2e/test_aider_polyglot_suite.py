"""The suite of the Aider Polyglot benchmark: scripts/eval/aider_polyglot_suite.py.
No test uses a model, docker or the network. The exercises here are written for these tests."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "eval"))

import aider_polyglot_suite as suite_builder
from suite import load_suite

IMAGE = "sha256:" + "a" * 64


def checkout(root: Path, files: dict) -> str:
    """Writes the files of a small checkout and commits them. Gives the commit."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    git = ["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "exercises"]):
        subprocess.run(git + command, check=True)
    return subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def files_in(folder: Path) -> list:
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())


def test_the_hash_orders_the_exercises_and_the_next_one_replaces_a_removed_one(tmp_path):
    files = {}
    for name in ("one", "two", "three", "four"):
        folder = f"python/exercises/practice/{name}"
        files[f"{folder}/.meta/config.json"] = json.dumps(
            {"files": {"solution": [f"{name}.py"], "test": [f"{name}_test.py"], "example": [".meta/example.py"]}})
        files[f"{folder}/.meta/example.py"] = "VALUE = 1\n"
        files[f"{folder}/{name}.py"] = "VALUE = 0\n"
        files[f"{folder}/{name}_test.py"] = "def test_value(): pass\n"
    commit = checkout(tmp_path / "set", files)

    # The SHA-256 of "1619:python/<name>" starts with 5e for one, 8f for two, a2 for three and ff for four.
    complete = suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "complete", commit, {"python": 2}, removed={})
    replaced = suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "replaced", commit, {"python": 2},
                                   removed={"python/one": "The untouched files pass."})
    again = suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "again", commit, {"python": 2}, removed={})

    assert complete["tasks"] == ["python-one", "python-two"]
    assert replaced["tasks"] == ["python-two", "python-three"]
    assert (tmp_path / "again" / "suite.json").read_bytes() == (tmp_path / "complete" / "suite.json").read_bytes()
    assert again == complete


def test_a_java_task_shows_the_model_no_test_and_no_reference(tmp_path):
    folder = "java/exercises/practice/double"
    commit = checkout(tmp_path / "set", {
        f"{folder}/.meta/config.json": json.dumps({"files": {
            "solution": ["src/main/java/Twice.java"], "test": ["src/test/java/TwiceTest.java"],
            "example": [".meta/src/reference/java/Twice.java", ".meta/src/reference/java/Helper.java"],
            "editor": ["src/main/java/Number.java"], "invalidator": ["build.gradle"]}}),
        f"{folder}/.meta/src/reference/java/Twice.java": "class Twice { /* reference */ }\n",
        f"{folder}/.meta/src/reference/java/Helper.java": "class Helper {}\n",
        f"{folder}/.docs/instructions.md": "# Instructions\n\nGive two times the number.\n",
        f"{folder}/.docs/instructions.append.md": "# More\n\nUse whole numbers.\n",
        f"{folder}/.docs/introduction.md": "# Introduction\n\nNumbers grow.\n",
        f"{folder}/.docs/hints.md": "Add the number to itself.\n",
        f"{folder}/.approaches/plus.md": "n + n\n",
        f"{folder}/build.gradle": "plugins {}\n",
        f"{folder}/gradlew": "#!/bin/sh\n",
        f"{folder}/src/main/java/Twice.java": "class Twice {}\n",
        f"{folder}/src/main/java/Number.java": "class Number {}\n",
        f"{folder}/src/test/java/TwiceTest.java":
            "class TwiceTest {\n    @Test\n    void one() {}\n\n    @Disabled(\"Remove to run test\")\n    @Test\n    void two() {}\n}\n",
    })

    suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "suite", commit, {"java": 1}, removed={})

    task = tmp_path / "suite" / "tasks" / "java-double"
    assert files_in(task / "seed") == ["build.gradle", "src/main/java/Number.java", "src/main/java/Twice.java"]
    assert (task / "prompt.md").read_text() == (
        "# Introduction\n\nNumbers grow.\n\n# Instructions\n\nGive two times the number.\n\n"
        "# More\n\nUse whole numbers.\n\n"
        "Change these files in the work folder: `src/main/java/Twice.java`.\n"
        "Keep the names of the functions and classes that exist.\n"
        "Use the standard libraries only. Do not install a package.\n")
    assert json.loads((task / "task.json").read_text()) == {
        "id": "java-double", "mode": "work", "network": False, "lang": "java", "image": IMAGE,
        "limit_calls": 36, "limit_generated_tokens": 13000, "grader_timeout_s": 300,
        "protected": ["src/test", "build.gradle", "src/main/java/Number.java"]}
    assert files_in(task / "controls" / "pass") == ["src/main/java/Helper.java", "src/main/java/Twice.java"]
    assert (task / "controls" / "pass" / "src/main/java/Twice.java").read_text() == "class Twice { /* reference */ }\n"
    assert (task / "controls" / "fail" / "src/main/java/Twice.java").read_text() == "class Twice {}\n"
    assert (task / "grader" / "src/test/java/TwiceTest.java").read_text() == (
        "class TwiceTest {\n    @Test\n    void one() {}\n\n    @Test\n    void two() {}\n}\n")
    assert [loaded.id for loaded in load_suite(tmp_path / "suite")] == ["java-double"]


def test_only_an_exercise_with_an_interface_file_shows_that_text_in_its_prompt(tmp_path, monkeypatch):
    files = {}
    for name in ("one", "two"):
        folder = f"python/exercises/practice/{name}"
        files[f"{folder}/.meta/config.json"] = json.dumps(
            {"files": {"solution": [f"{name}.py"], "test": [f"{name}_test.py"], "example": [".meta/example.py"]}})
        files[f"{folder}/.meta/example.py"] = "VALUE = 1\n"
        files[f"{folder}/.docs/instructions.md"] = "# Instructions\n\nGive the value.\n"
        files[f"{folder}/{name}.py"] = "VALUE = 0\n"
        files[f"{folder}/{name}_test.py"] = "def test_value(): pass\n"
    commit = checkout(tmp_path / "set", files)
    (tmp_path / "interfaces").mkdir()
    (tmp_path / "interfaces" / "python-one.md").write_text("# Interface that the tests use\n\n`VALUE` is a number.\n")
    monkeypatch.setattr(suite_builder, "INTERFACES", tmp_path / "interfaces")

    suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "suite", commit, {"python": 2}, removed={})

    tasks = tmp_path / "suite" / "tasks"
    assert (tasks / "python-one" / "prompt.md").read_text() == (
        "# Instructions\n\nGive the value.\n\n"
        "# Interface that the tests use\n\n`VALUE` is a number.\n\n"
        "Change these files in the work folder: `one.py`.\n"
        "Keep the names of the functions and classes that exist.\n"
        "Use the standard libraries only. Do not install a package.\n")
    assert (tasks / "python-two" / "prompt.md").read_text() == (
        "# Instructions\n\nGive the value.\n\n"
        "Change these files in the work folder: `two.py`.\n"
        "Keep the names of the functions and classes that exist.\n"
        "Use the standard libraries only. Do not install a package.\n")


def test_each_language_protects_its_tests_and_its_build_files(tmp_path):
    cpp, go, javascript, rust = (f"{language}/exercises/practice/add-one" for language in ("cpp", "go", "javascript", "rust"))
    commit = checkout(tmp_path / "set", {
        # The C++ reference is a header only. The config does not name the folder test/.
        f"{cpp}/.meta/config.json": json.dumps({"files": {
            "solution": ["add_one.cpp", "add_one.h"], "test": ["add_one_test.cpp"], "example": [".meta/example.h"]}}),
        f"{cpp}/.meta/example.h": "// reference\n",
        f"{cpp}/CMakeLists.txt": "# build\n",
        f"{cpp}/add_one.cpp": "",
        f"{cpp}/add_one.h": "// start\n",
        f"{cpp}/add_one_test.cpp": "// test\n",
        f"{cpp}/test/tests-main.cpp": "// main\n",
        # The Go config names the file of test cases as an editor file.
        f"{go}/.meta/config.json": json.dumps({"files": {
            "solution": ["add_one.go"], "test": ["add_one_test.go"], "example": [".meta/example.go"],
            "editor": ["cases_test.go"]}}),
        f"{go}/.meta/example.go": "package addone // reference\n",
        f"{go}/add_one.go": "package addone\n",
        f"{go}/add_one_test.go": "package addone\n",
        f"{go}/cases_test.go": "package addone\n",
        f"{go}/go.mod": "module addone\n",
        f"{javascript}/.meta/config.json": json.dumps({"files": {
            "solution": ["add-one.js"], "test": ["add-one.spec.js"], "example": [".meta/proof.ci.js"]}}),
        f"{javascript}/.meta/proof.ci.js": "// reference\n",
        f"{javascript}/add-one.js": "// start\n",
        f"{javascript}/add-one.spec.js": "test('a', () => {});\nxtest('b', () => {});\ntest.skip('c', () => {});\n",
        f"{javascript}/babel.config.js": "",
        f"{javascript}/package.json": "{}\n",
        f"{rust}/.meta/config.json": json.dumps({"files": {
            "solution": ["src/lib.rs", "Cargo.toml"], "test": ["tests/add-one.rs"], "example": [".meta/example.rs"]}}),
        f"{rust}/.meta/example.rs": "// reference\n",
        f"{rust}/Cargo.toml": "[package]\n",
        f"{rust}/src/lib.rs": "// start\n",
        f"{rust}/tests/add-one.rs": "// test\n",
        f"{rust}/tests/more/case.rs": "// case\n",
    })

    suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "suite", commit,
                        {"cpp": 1, "go": 1, "javascript": 1, "rust": 1}, removed={})

    tasks = tmp_path / "suite" / "tasks"
    protected = {task.lang: task.protected for task in load_suite(tmp_path / "suite")}
    assert {language: sorted(paths) for language, paths in protected.items()} == {
        "cpp": ["CMakeLists.txt", "add_one_test.cpp", "test"],
        "go": ["add_one_test.go", "cases_test.go", "go.mod"],
        "javascript": ["add-one.spec.js", "babel.config.js", "package.json"],
        "rust": ["tests"]}
    assert files_in(tasks / "cpp-add-one" / "seed") == ["CMakeLists.txt", "add_one.cpp", "add_one.h"]
    assert files_in(tasks / "go-add-one" / "seed") == ["add_one.go", "go.mod"]
    assert files_in(tasks / "javascript-add-one" / "seed") == ["add-one.js", "babel.config.js", "package.json"]
    assert files_in(tasks / "rust-add-one" / "seed") == ["Cargo.toml", "src/lib.rs"]
    assert files_in(tasks / "cpp-add-one" / "controls" / "pass") == ["add_one.h"]
    assert files_in(tasks / "rust-add-one" / "controls" / "pass") == ["src/lib.rs"]
    assert files_in(tasks / "cpp-add-one" / "grader") == ["add_one_test.cpp", "test/tests-main.cpp"]
    assert files_in(tasks / "go-add-one" / "grader") == ["add_one_test.go", "cases_test.go"]
    assert files_in(tasks / "rust-add-one" / "grader") == ["tests/add-one.rs", "tests/more/case.rs"]
    assert (tasks / "javascript-add-one" / "grader" / "add-one.spec.js").read_text() == (
        "test('a', () => {});\ntest('b', () => {});\ntest('c', () => {});\n")


def test_the_builder_refuses_another_commit_and_a_folder_that_it_must_not_write(tmp_path):
    commit = checkout(tmp_path / "set", {"python/exercises/practice/one/one.py": ""})
    (tmp_path / "old").mkdir()

    with pytest.raises(SystemExit, match="is not a checkout at commit 7e0611e77b54e2dea774cdc0aa00cf9f7ed6144f"):
        suite_builder.build(tmp_path / "set", IMAGE, tmp_path / "new")
    for out in (tmp_path / "old", REPO / "new-suite"):
        with pytest.raises(SystemExit, match="must be a new folder outside the repository"):
            suite_builder.build(tmp_path / "set", IMAGE, out, commit)
