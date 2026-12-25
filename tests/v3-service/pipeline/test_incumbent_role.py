"""#259: a replacement keeps the role of the file it replaces.

Measured on the fc8321d smoke runs: for `test_stats.py`, V3's winner was a
module of median() implementations. It ran without error, so it passed; the
selection preferred it; the proxy delivered it over the model's test file. The
file's `test_mean` and `test_median` were gone and running it tested nothing.
Another winner renamed store.py's `FILE_PATH`, which the rest of the program
imports.

The role is the file's top-level names: every def, class and assignment it
binds, and every name it imports from another project file. A candidate that
drops one fails verification, on every path that can hand code back.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import pipeline as P
import scoring
import symbols

TEST_FILE = (
    "from stats import mean, median\n"
    "\n"
    "\n"
    "def test_mean():\n"
    "    assert mean([1, 2, 3]) == 2.0\n"
    "\n"
    "\n"
    "def test_median():\n"
    "    assert median([1, 3, 2]) == 2\n"
    "\n"
    "\n"
    "if __name__ == \"__main__\":\n"
    "    test_mean()\n"
    "    test_median()\n"
    "    print(\"ok\")\n"
)

# The shape the smoke runs delivered: module code, no tests.
MODULE_CODE = (
    "import math\n"
    "\n"
    "\"\"\"Small statistics helpers.\"\"\"\n"
    "\n"
    "\n"
    "def mean(values):\n"
    "    return sum(values) / len(values)\n"
    "\n"
    "\n"
    "def median(values):\n"
    "    s = sorted(values)\n"
    "    return s[len(s) // 2]\n"
)

PROJECT = {"stats.py": "def mean(values):\n    return sum(values) / len(values)\n"}


# ---------------------------------------------------------------------------
# The comparison itself
# ---------------------------------------------------------------------------

def test_module_code_for_a_test_file_drops_the_tests_and_the_imports():
    dropped = symbols.dropped_top_level_names(TEST_FILE, MODULE_CODE,
                                              "test_stats.py", PROJECT)
    assert dropped == ["mean (imported from stats)",
                       "median (imported from stats)",
                       "test_mean", "test_median"]


def test_a_script_with_no_definitions_keeps_its_project_imports():
    """multiturn_stats: a test script is imports plus a main block."""
    script = ("from stats import mean, median\n\n"
              "if __name__ == '__main__':\n"
              "    print(mean([1, 2, 3]), median([1, 2, 3]))\n")
    assert symbols.dropped_top_level_names(script, MODULE_CODE, "test_stats.py",
                                           PROJECT) == [
        "mean (imported from stats)", "median (imported from stats)"]


def test_a_renamed_constant_is_dropped():
    store = 'import os\n\nFILE_PATH = "todos.json"\n\n\ndef load_todos():\n    pass\n'
    renamed = store.replace("FILE_PATH", "DEFAULT_FILE")
    assert symbols.dropped_top_level_names(store, renamed, "store.py") == ["FILE_PATH"]


def test_an_edit_that_keeps_every_name_drops_nothing():
    better = TEST_FILE.replace("== 2.0", "== 2") + "\n\ndef test_even():\n    pass\n"
    assert symbols.dropped_top_level_names(TEST_FILE, better, "test_stats.py",
                                           PROJECT) == []


def test_imports_from_outside_the_project_may_come_and_go():
    before = "import os\nimport sys\nfrom collections import Counter\n\ndef main():\n    pass\n"
    after = "def main():\n    pass\n"
    assert symbols.dropped_top_level_names(before, after, "solve.py", PROJECT) == []


def test_a_project_name_defined_locally_instead_is_dropped():
    """Same name, different binding: the file stopped using stats.py."""
    before = "from stats import mean\n\nprint(mean([1, 2]))\n"
    after = "def mean(v):\n    return sum(v) / len(v)\n\nprint(mean([1, 2]))\n"
    assert symbols.dropped_top_level_names(before, after, "check.py", PROJECT) == [
        "mean (imported from stats)"]


def test_project_module_names_drop_only_a_leading_dot_slash():
    """#277: `lstrip("./")` also ate the dot of a hidden directory."""
    names = symbols._project_module_names(["./pkg/util.py", "././pkg/helpers.py", ".hidden/x.py"])
    assert {"pkg.util", "util", "pkg.helpers", "helpers"} <= names
    assert "hidden.x" not in names


def test_project_modules_resolve_through_packages_and_relative_imports():
    before = ("import pkg.util\nfrom .helpers import tidy\n"
              "from pkg.util import parse as p\n")
    files = {"pkg/util.py": "", "pkg/helpers.py": ""}
    assert symbols.dropped_top_level_names(before, "", "pkg/cli.py", files) == [
        "p (imported from pkg.util)", "pkg (imported from pkg.util)",
        "tidy (imported from .helpers)"]


def test_names_bound_only_in_the_main_block_are_not_the_role():
    before = ("def main():\n    pass\n\n"
              "if __name__ == '__main__':\n    args = 1\n    main()\n")
    after = "def main():\n    args = 1\n\n\nmain()\n"
    assert symbols.dropped_top_level_names(before, after, "cli.py") == []


def test_subscript_and_attribute_targets_bind_no_name():
    before = "import config\nconfig.DEBUG = True\nTABLE = {}\nTABLE['a'] = 1\n"
    after = "TABLE = {'a': 1}\n"
    assert symbols.dropped_top_level_names(before, after, "settings.py") == []


def test_each_top_level_statement_gives_its_names_and_how_it_binds_them():
    module = ("import os.path as p\n"
              "from helpers import *\n"
              "from . import tidy\n"
              "async def serve():\n    pass\n"
              "class Model:\n    pass\n"
              "LIMIT: int = 3\n"
              "declared_only: str\n"
              "first, second = 1, 2\n")

    assert symbols._python_top_level_bindings(module) == {
        "p": "import:os.path", "tidy": "import:.", "serve": "def", "Model": "class",
        "LIMIT": "assign", "first": "assign", "second": "assign"}


def test_a_candidate_that_python_cannot_encode_reports_nothing():
    lone_surrogate = chr(0xD800)

    assert symbols.dropped_top_level_names("X = 1\n", f'X = "{lone_surrogate}"\n', "settings.py") == []


def test_a_byte_order_mark_does_not_hide_a_dropped_name():
    before = "def keep():\n    pass\n\n\ndef other():\n    pass\n"
    after = "def other():\n    pass\n"
    assert symbols.dropped_top_level_names(before, "\ufeff" + after, "app.py") == ["keep"]
    assert symbols.dropped_top_level_names("\ufeff" + before, after, "app.py") == ["keep"]


def test_unparseable_sides_and_other_languages_report_nothing():
    assert symbols.dropped_top_level_names(TEST_FILE, "def broken(:\n",
                                           "test_stats.py", PROJECT) == []
    assert symbols.dropped_top_level_names("def broken(:\n", MODULE_CODE,
                                           "test_stats.py", PROJECT) == []
    assert symbols.dropped_top_level_names("function f() {}\n", "",
                                           "app.js", {}) == []


# ---------------------------------------------------------------------------
# The pipeline holds every repair to it
# ---------------------------------------------------------------------------

# The test file with an indentation slip, so the parse check fails it
# ("unexpected indent"). It is the failed attempt of each turn.
SLIPPED_FILE = TEST_FILE.replace("    test_median()", "     test_median()")


def _repair_with(monkeypatch, repair, **request):
    """One PR-CoT turn after SLIPPED_FILE. The stage gives `repair`."""
    monkeypatch.setenv("ATLAS_V3_TELEMETRY_DIR", "off")
    monkeypatch.setattr(scoring, "classify_task_type", lambda problem: "algorithmic")
    service = P.V3PipelineService()
    service.pr_cot = SimpleNamespace(
        repair=lambda problem, code, error, llm_call, task_id, max_repairs:
            SimpleNamespace(repairs=[repair], total_tokens=0))
    return service.run("In stats.py, add median(); then verify it works.", task_id="gen-test_stats",
                       turn={"start_stage": "pr_cot",
                             "failures": [{"code": SLIPPED_FILE, "error": "unexpected indent"}]},
                       **request)


def test_module_code_cannot_replace_a_test_file(monkeypatch):
    """The #259 case: the repair is module code that parses. It drops the
    tests of the file, so no code comes back and the caller keeps its file."""
    result = _repair_with(monkeypatch, MODULE_CODE, files=dict(PROJECT),
                          file_path="test_stats.py", baseline_code=TEST_FILE)

    assert result["code"] == ""
    assert result["phase_solved"] == "no_replacement"
    checks = [e for e in result["events"] if e["stage"] == "role_check"]
    assert "test_mean" in checks[0]["data"]["dropped"]


def test_a_repair_that_keeps_the_names_can_still_win(monkeypatch):
    """The check does not freeze the file. A repair that keeps every name wins."""
    kept = TEST_FILE.replace('print("ok")', 'print("all tests passed")')

    result = _repair_with(monkeypatch, kept, files=dict(PROJECT),
                          file_path="test_stats.py", baseline_code=TEST_FILE)

    assert result["passed"] is True
    assert result["code"] == kept


def test_without_a_submitted_file_there_is_no_role_to_keep(monkeypatch):
    """A request with no file text has no role; nothing is checked against one."""
    result = _repair_with(monkeypatch, MODULE_CODE, files={}, file_path="stats_mod.py", baseline_code="")

    assert not [e for e in result["events"] if e["stage"] == "role_check"]
    assert result["code"] == MODULE_CODE
