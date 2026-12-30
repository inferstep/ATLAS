"""Graph-backed context builder for symbol injection (#39 point 4).

`symbol_neighborhood` returns a named symbol's graph neighborhood so context
injection can pull in the structurally related code instead of name-matched
snippets. It reuses the native analyses; no new traversal logic.
"""

from __future__ import annotations

from typing import Dict

from . import analyses


def _project_graph(file_map: Dict[str, str]):
    from . import build_graph
    return build_graph(file_map)


def symbol_neighborhood(
    file_map: Dict[str, str], symbol: str, max_items: int = 10, graph=None
) -> dict:
    """The graph neighborhood of `symbol`: direct callers, direct callees, the
    transitive impact set (everything that can reach it), and the files that
    define it. Empty lists when the symbol isn't in the graph.

    Pass a prebuilt `graph` to neighborhood many symbols without rebuilding the
    project graph per symbol (the caller should build it once)."""
    if graph is None:
        graph = _project_graph(file_map)
    defined_files = sorted({d.file for d in graph.defines if d.name == symbol})
    return {
        "symbol": symbol,
        "defined_in": defined_files,
        "callers": analyses.callers(graph, symbol)[:max_items],
        "callees": analyses.callees(graph, symbol)[:max_items],
        "impact": analyses.impact(graph, symbol)[:max_items],
    }
