"""symbols.structural_score: the counts that it reports, and what it gives for a star import, for no project
symbols and for a candidate that it cannot read."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

import symbols


def test_the_score_counts_the_calls_the_definitions_and_the_imports():
    code = "import os\n\n\ndef helper():\n    return os.getcwd()\n\n\nhelper()\nmissing()\nmissing()\n"

    score = symbols.structural_score(set(), code)

    assert score == {"ok": True, "n_calls_total": 3, "n_unresolved": 1, "unresolved_calls": ["missing"],
                     "wildcard_imports": False, "n_local_defs": 1, "n_imports": 1}


def test_a_star_import_leaves_no_call_unresolved():
    score = symbols.structural_score(set(), "from helpers import *\n\nmissing()\n")

    assert score["wildcard_imports"] is True
    assert score["unresolved_calls"] == []
    assert score["n_unresolved"] == 0


def test_no_project_symbols_can_be_given_as_none():
    score = symbols.structural_score(None, "missing()\n")

    assert score["unresolved_calls"] == ["missing"]


def test_a_candidate_that_is_not_text_is_not_ok():
    score = symbols.structural_score(set(), None)

    assert score["ok"] is False
    assert score["error"].startswith("candidate not utf-8: ")


def test_a_reader_that_raises_is_reported_as_a_failed_parse(monkeypatch):
    def raises(source):
        raise RuntimeError("boom")
    monkeypatch.setattr(symbols, "_extract_python_imports", raises)

    score = symbols.structural_score(set(), "missing()\n")

    assert score == {"ok": False, "error": "parse failed: RuntimeError: boom"}


def test_the_calls_are_the_calls_of_a_plain_name():
    # k() is found inside g's arguments; obj.method() is an attribute call.
    code = "def f():\n    g(k())\n    obj.method()\n    h(x)\n"
    assert sorted(symbols._extract_python_call_targets(code.encode("utf-8"))) == ["g", "h", "k"]
