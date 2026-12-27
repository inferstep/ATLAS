"""Run the repeated text check on a change in a temporary Git repository."""

import subprocess
import sys
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[3] / "scripts/ci/repeated_text.py"
SETTINGS = """\
sonar.exclusions=tests/**,**/*.png
sonar.issue.ignore.multicriteria=frozen,password
sonar.issue.ignore.multicriteria.frozen.ruleKey=python:S1192
sonar.issue.ignore.multicriteria.frozen.resourceKey=scripts/frozen.py
sonar.issue.ignore.multicriteria.password.ruleKey=python:S2068
sonar.issue.ignore.multicriteria.password.resourceKey=scripts/other_rule.py
"""


def git(repository, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], cwd=repository, check=True)


@pytest.fixture
def repository(tmp_path):
    """A repository with one commit, which holds only the Sonar settings."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "sonar-project.properties").write_text(SETTINGS, encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path


def run_check(repository, base="HEAD"):
    return subprocess.run([sys.executable, CHECK, "--base", base], cwd=repository, capture_output=True, text=True,
                          check=False)


@pytest.mark.parametrize("source, finding", [
    pytest.param('a = "x y z"\nb = "x y z"\nc = ["x y z"]\n', '"x y z" occurs 3 times (lines 1, 2, 3)',
                 id="five characters"),
    pytest.param('a = b"x y z"\nb = b"x y z"\nc = b"x y z"\n', 'b"x y z" occurs 3 times (lines 1, 2, 3)',
                 id="bytes"),
    pytest.param('a = "a.json"\nb = "a.json"\nc = "a.json"\n', '"a.json" occurs 3 times (lines 1, 2, 3)',
                 id="more than one word"),
    pytest.param('a = "%d files"\nb = "%d files"\nc = "%d files"\n', '"%d files" occurs 3 times (lines 1, 2, 3)',
                 id="a format with other letters"),
    pytest.param('a = "#12345"\nb = "#12345"\nc = "#12345"\n', '"#12345" occurs 3 times (lines 1, 2, 3)',
                 id="not a colour: five digits"),
    pytest.param('a = "a b".join(["not found"])\nb = "not found"\nc = f(x="not found")\n',
                 '"not found" occurs 3 times (lines 1, 2, 3)', id="a list, a value and an argument"),
    pytest.param('a: str = "not found"\ndef f(b: str = "not found") -> str:\n    return "not found"\n',
                 '"not found" occurs 3 times (lines 1, 2, 3)', id="values beside type annotations"),
    pytest.param('a = ("not "\n     "found")\nb = ("not "  # why\n         "found")\nc = "not " "found"\n',
                 '"not ""found" occurs 3 times (lines 1, 3, 5)', id="adjacent texts are one text"),
    pytest.param('a = """not\nfound"""\nb = """not\nfound"""\nc = """not\nfound"""\n',
                 '"""not\\nfound""" occurs 3 times (lines 1, 3, 5)', id="a text of two lines"),
    pytest.param('é = ["é", "not found", "not found", "not found"]\n',
                 '"not found" occurs 3 times (lines 1, 1, 1)', id="after a letter that is not ASCII"),
])
def test_a_text_that_occurs_three_times_is_a_finding(repository, source, finding):
    (repository / "scripts/x.py").write_text(source, encoding="utf-8")

    result = run_check(repository)

    assert result.stdout == f"scripts/x.py:1: {finding}\n"
    assert result.returncode == 1


@pytest.mark.parametrize("source", [
    pytest.param('a = "not found"\nb = "not found"\n', id="two times"),
    pytest.param('a = "x yz"\nb = "x yz"\nc = "x yz"\n', id="four characters"),
    pytest.param(r'a = "x\ty\n"' + "\n" + r'b = "x\ty\n"' + "\n" + r'c = "x\ty\n"' + "\n",
                 id="four characters after the escapes are read"),
    pytest.param('a = "not-found_1"\nb = "not-found_1"\nc = "not-found_1"\n', id="one word"),
    pytest.param('a = "%Y-%m-%d %H:%M"\nb = "%Y-%m-%d %H:%M"\nc = "%Y-%m-%d %H:%M"\n', id="a format"),
    pytest.param('a = "#12aBcD"\nb = "#12aBcD"\nc = "#12aBcD"\n', id="a colour"),
    pytest.param("a = \"not found\"\nb = \"not found\"\nc = 'not found'\n", id="other quotes"),
    pytest.param('a = "not found"\nb = "not found"\nc = r"not found"\n', id="other prefix"),
    pytest.param('a = "not found"\nb = "not found"\nc = f"not found"\n', id="an f-string"),
    pytest.param("a = 'not found'\nb = 'not found'\nc = f\"{g('not found')}\"\n", id="a text in an f-string"),
    pytest.param('a = "not found"\nb = "not found"\nc = "not found" f"{a}"\n', id="a text joined to an f-string"),
    pytest.param('"""not found"""\ndef f():\n    """not found"""\nclass C:\n    """not found"""\n', id="docstrings"),
    pytest.param('a = "not found"\nb = "not found"\n"not found"\n', id="a statement that is a text"),
    pytest.param('@f("not found")\ndef a(): pass\n@f("not found")\nclass B: pass\n@f("not found")\nasync def c(): pass\n',
                 id="decorators"),
    pytest.param('def f(a: "list[int]", *b: "list[int]", c: "list[int]"): pass\n', id="argument annotations"),
    pytest.param('def a() -> "list[int]": pass\ndef b() -> "list[int]": pass\nasync def c() -> "list[int]": pass\n',
                 id="return annotations"),
    pytest.param('a: "list[int]" = 1\nb: "list[int]" = 2\nc: "list[int]"\n', id="variable annotations"),
])
def test_a_text_that_the_rule_does_not_count_is_no_finding(repository, source):
    (repository / "scripts/x.py").write_text(source, encoding="utf-8")

    result = run_check(repository)

    assert result.stdout == "repeated_text: nothing found\n"
    assert result.returncode == 0


@pytest.mark.skipif(sys.version_info < (3, 10), reason="Python 3.9 has no match statement")
def test_a_case_pattern_does_not_count_and_the_code_of_the_case_counts(repository):
    (repository / "scripts/pattern.py").write_text(
        'a = "not found"\nb = "not found"\nmatch a:\n    case "not found":\n        pass\n', encoding="utf-8")
    (repository / "scripts/body.py").write_text(
        'a = "not found"\nmatch a:\n    case b if b == "not found":\n        c = "not found"\n', encoding="utf-8")

    result = run_check(repository)

    assert result.stdout == 'scripts/body.py:1: "not found" occurs 3 times (lines 1, 3, 4)\n'


def test_an_old_repeated_text_is_a_finding_only_when_the_change_adds_a_place(repository):
    old = 'a = "not found"\nb = "not found"\nc = "not found"\n'
    (repository / "scripts/x.py").write_text(old, encoding="utf-8")
    git(repository, "add", ".")
    git(repository, "commit", "-q", "-m", "old text")

    (repository / "scripts/x.py").write_text(old + "d = 1\n", encoding="utf-8")
    assert run_check(repository).returncode == 0

    (repository / "scripts/x.py").write_text(old + 'd = "not found"\n', encoding="utf-8")
    result = run_check(repository)
    assert result.stdout == 'scripts/x.py:1: "not found" occurs 4 times (lines 1, 2, 3, 4)\n'
    assert result.returncode == 1


def test_an_edit_of_the_last_line_of_a_long_text_touches_the_text(repository):
    text = '"""not\nfound"""'
    (repository / "scripts/x.py").write_text(f'a = {text}\nb = {text}\nc = """not\nhere"""\n', encoding="utf-8")
    git(repository, "add", ".")
    git(repository, "commit", "-q", "-m", "two places")

    (repository / "scripts/x.py").write_text(f"a = {text}\nb = {text}\nc = {text}\n", encoding="utf-8")

    result = run_check(repository)
    assert result.stdout == 'scripts/x.py:1: """not\\nfound""" occurs 3 times (lines 1, 3, 5)\n'


def test_a_renamed_file_and_a_deleted_file_give_no_finding(repository):
    old = 'a = "not found"\nb = "not found"\nc = "not found"\n'
    (repository / "scripts/renamed.py").write_text(old, encoding="utf-8")
    (repository / "scripts/deleted.py").write_text("d = 1\n", encoding="utf-8")
    git(repository, "add", ".")
    git(repository, "commit", "-q", "-m", "old text")

    git(repository, "mv", "scripts/renamed.py", "scripts/new_name.py")
    git(repository, "rm", "-q", "scripts/deleted.py")

    result = run_check(repository)
    assert result.stdout == "repeated_text: nothing found\n"
    assert result.stderr == ""


@pytest.mark.parametrize("path, status", [
    pytest.param("scripts/x.py", 1, id="a file that Sonar reads"),
    pytest.param("tests/helper.py", 0, id="a path in sonar.exclusions"),
    pytest.param("scripts/frozen.py", 0, id="a path with an exception for this rule"),
    pytest.param("scripts/other_rule.py", 1, id="a path with an exception for another rule"),
    pytest.param("scripts/test_x.py", 0, id="a file whose name starts with test"),
])
def test_the_check_reads_the_files_that_the_rule_reads(repository, path, status):
    (repository / path).write_text('a = "not found"\nb = "not found"\nc = "not found"\n', encoding="utf-8")

    assert run_check(repository).returncode == status


def test_a_file_that_does_not_parse_gives_no_traceback(repository):
    (repository / "scripts/x.py").write_text("def f(:\n", encoding="utf-8")

    result = run_check(repository)

    assert result.returncode == 0
    assert result.stderr == ""


def test_a_base_that_git_does_not_know_stops_the_check(repository):
    result = run_check(repository, "no-such-commit")

    assert result.returncode == 2
    assert result.stderr.startswith("repeated_text: Git cannot read the change against 'no-such-commit': fatal:")
