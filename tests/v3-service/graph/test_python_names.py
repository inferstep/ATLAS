"""The readers in symbols.py that list the names of a Python source: the names that its imports bind, the
top-level definitions, every name that the source binds, and what each reader gives when it cannot parse."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

import symbols


@pytest.mark.parametrize("source, names", [
    pytest.param(b"import os\n", {"os"}, id="import a: a"),
    pytest.param(b"import os.path\n", {"os"}, id="import a.b: a, the name that the statement binds"),
    pytest.param(b"import numpy as np\n", {"np"}, id="import a as b: b"),
    pytest.param(b"import os.path as p\n", {"p"}, id="import a.b as c: c"),
    pytest.param(b"from flask import Flask\n", {"Flask"}, id="from a import b: b"),
    pytest.param(b"from os.path import join\n", {"join"}, id="from a.b import c: c, and not a"),
    pytest.param(b"from . import helpers\n", {"helpers"}, id="from . import b: b"),
    pytest.param(b"from flask import Flask as F\n", {"F"}, id="from a import b as c: c"),
    pytest.param(b"from flask import Flask, request as req\n", {"Flask", "req"}, id="two names in one statement"),
    pytest.param(b"from flask import *\n", {"*"}, id="from a import *: the mark for a star import"),
    pytest.param(b"def load():\n    import json\n    return json\n", {"json"}, id="an import inside a function"),
    pytest.param(b"from x import y.z\n", {"y"}, id="from a import b.c, not valid Python: b, the first part"),
    pytest.param(b"x = 1\n", set(), id="no import: nothing"),
])
def test_an_import_statement_gives_the_names_that_it_binds(source, names):
    assert symbols._extract_python_imports(source) == names


@pytest.mark.parametrize("source", [
    pytest.param(b"def plain():\n    pass\n\n\nclass Model:\n    def method(self):\n        pass\n", id="plain definitions"),
    pytest.param(b"@wrap\ndef decorated():\n    pass\n\n\n@wrap\nclass DecoratedModel:\n    pass\n", id="decorated"),
    pytest.param(b"settings = 1\n\nif settings:\n    def inside_if():\n        pass\n", id="no top-level definition"),
])
def test_the_top_level_definitions_have_the_same_names_as_the_symbol_index(source):
    indexed = {name for name, _kind, _start, _end in symbols._symbol_index_for_python_source(source)}

    assert symbols._extract_python_top_level_defs(source) == indexed


@pytest.mark.parametrize("source, names", [
    pytest.param(b"def run(a, b=g, c: int = h, *args, d: str, **kw):\n    pass\n",
                 {"run", "a", "b", "c", "args", "d", "kw"},
                 id="a function and each kind of parameter, without the default values"),
    pytest.param(b"class Box:\n    pass\n", {"Box"}, id="a class"),
    pytest.param(b"handler = lambda event: event\n", {"handler", "event"}, id="a lambda parameter"),
    pytest.param(b"total += 1\n", {"total"}, id="an augmented assignment"),
    pytest.param(b"if (n := 1):\n    pass\n", {"n"}, id="a walrus"),
    pytest.param(b"def run():\n    global counter\n", {"run", "counter"}, id="a global statement"),
    pytest.param(b"def run():\n    nonlocal counter\n", {"run", "counter"}, id="a nonlocal statement"),
    pytest.param(b"box[0] = 1\n", set(), id="an item assignment binds no name"),
    pytest.param(b"box.size = 1\n", set(), id="an attribute assignment binds no name"),
])
def test_bound_names_are_the_names_that_the_source_binds(source, names):
    assert symbols._extract_python_bound_names(source) == names


@pytest.mark.parametrize("reader, nothing", [
    pytest.param(symbols._extract_python_imports, set(), id="imports"),
    pytest.param(symbols._extract_python_call_targets, [], id="call targets"),
    pytest.param(symbols._extract_python_top_level_defs, set(), id="top-level definitions"),
    pytest.param(symbols._extract_python_bound_names, set(), id="bound names"),
])
def test_without_tree_sitter_each_reader_gives_nothing(monkeypatch, reader, nothing):
    monkeypatch.setattr(symbols, "_STRUCTURAL_EDIT_AVAILABLE", False)

    assert reader(b"import os\n\n\ndef run(x):\n    return os.getcwd(x)\n") == nothing


@pytest.mark.parametrize("reader, nothing", [
    pytest.param(symbols._symbol_index_for_python_source, [], id="symbol index of one source"),
    pytest.param(symbols._extract_python_imports, set(), id="imports"),
    pytest.param(symbols._extract_python_call_targets, [], id="call targets"),
    pytest.param(symbols._extract_python_top_level_defs, set(), id="top-level definitions"),
    pytest.param(symbols._extract_python_bound_names, set(), id="bound names"),
])
def test_when_the_parser_fails_each_reader_gives_nothing(monkeypatch, reader, nothing):
    monkeypatch.setattr(symbols, "_PY_LANG", "not a grammar")

    assert reader(b"import os\n\n\ndef run(x):\n    return os.getcwd(x)\n") == nothing
