"""Tests for the graph-backed symbol neighborhood (#39 point 4)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

import graph
from graph.extract import available as extraction_available

pytestmark = pytest.mark.skipif(not extraction_available(),
                                reason="tree-sitter Python grammar not installed")

# main -> service.run -> load -> read; process is a sibling consumer of load.
PROJECT = {
    "app.py": (
        "from svc import load, read, process\n\n"
        "def main():\n"
        "    rows = load(read())\n"
        "    return process(rows)\n"
    ),
    "svc.py": (
        "def read():\n    return []\n\n"
        "def load(data):\n    return clean(data)\n\n"
        "def clean(data):\n    return data\n\n"
        "def process(rows):\n    return rows\n"
    ),
}


class TestSymbolNeighborhood:
    def test_callers_callees_impact(self):
        nb = graph.symbol_neighborhood(PROJECT, "load")
        assert nb["symbol"] == "load"
        assert "svc.py" in nb["defined_in"]
        assert "main" in nb["callers"]
        assert "clean" in nb["callees"]
        # impact = transitive callers; main reaches load
        assert "main" in nb["impact"]

    def test_unknown_symbol_empty(self):
        nb = graph.symbol_neighborhood(PROJECT, "nope")
        assert nb["callers"] == []
        assert nb["callees"] == []
        assert nb["impact"] == []
        assert nb["defined_in"] == []

    def test_prebuilt_graph_reused(self):
        # A prebuilt graph is used as it is: the file map is not read again
        # (here it is empty), and the answer is the same as building one.
        g = graph.build_graph(PROJECT)
        assert (graph.symbol_neighborhood({}, "load", graph=g)
                == graph.symbol_neighborhood(PROJECT, "load"))
