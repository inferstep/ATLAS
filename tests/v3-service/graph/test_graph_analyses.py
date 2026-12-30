"""Conformance suite for the native call-graph analyses (issue #39, Phase 0).

Includes a golden-parity test whose expected values were captured by running
chiasmus's own `src/graph/native-analyses.ts` (the code this is ported from) on
the identical graph via `npx tsx`. Divergence flags a behavioral fork.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "v3-service"))

from graph.types import (
    CallsFact, CodeGraph, DefinesFact, ExportsFact,
)
from graph import analyses


def _graph():
    # Same graph the chiasmus golden was captured on: main->helper->leaf, an
    # orphan, and a self-recursive function.
    return CodeGraph(
        defines=[
            DefinesFact("a.py", "main", "function", 1),
            DefinesFact("a.py", "helper", "function", 2),
            DefinesFact("a.py", "leaf", "function", 3),
            DefinesFact("a.py", "orphan", "function", 4),
            DefinesFact("a.py", "recurse", "function", 5),
        ],
        calls=[
            CallsFact("main", "helper"),
            CallsFact("helper", "leaf"),
            CallsFact("recurse", "recurse"),
        ],
        exports=[ExportsFact("a.py", "main")],
    )


class TestGoldenParity:
    """Expected values captured from chiasmus native-analyses.ts via npx tsx."""

    def test_matches_chiasmus(self):
        g = _graph()
        assert analyses.callers(g, "leaf") == ["helper"]
        assert analyses.callees(g, "main") == ["helper"]
        # Order matters: chiasmus emits impact in BFS discovery order.
        assert analyses.impact(g, "leaf") == ["helper", "main"]


class TestDeterminism:
    """First-seen edge order must drive the impact order, matching
    chiasmus (golden captured via npx tsx). Guards against Python set reordering."""

    def test_impact_bfs_discovery_order(self):
        # rev[T] first-seen = [B, C]; then D (via B), E (via C).
        g = CodeGraph(calls=[
            CallsFact("B", "T"), CallsFact("C", "T"),
            CallsFact("D", "B"), CallsFact("E", "C"),
        ])
        assert analyses.impact(g, "T") == ["B", "C", "D", "E"]


class TestImpact:
    def test_impact_of_a_function_nobody_calls_is_empty(self):
        assert analyses.impact(_graph(), "main") == []

    def test_a_recursive_function_is_its_own_caller(self):
        assert analyses.impact(_graph(), "recurse") == ["recurse"]


class TestNamespacedTargets:
    """A bare `f` names both `a/f` and `b/f`; `a/f` calls `b/f`, and `x` calls `a/f`."""

    GRAPH = CodeGraph(calls=[CallsFact("x", "a/f"), CallsFact("a/f", "b/f")])

    def test_the_impact_of_a_bare_name_leaves_out_its_other_targets(self):
        assert analyses.impact(self.GRAPH, "f") == ["x"]
