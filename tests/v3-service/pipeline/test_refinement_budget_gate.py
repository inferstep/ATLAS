"""Refinement budget gate: the loop runs only when it can afford an iteration.

H200 join: 453/487 refinement entries exhausted their budget with zero
completed iterations while burning ~6 minutes each. Both orchestrators now
estimate one-iteration cost (~3 sequential LLM calls at the observed
per-call latency, conservative 120s floor with no observation) before
entering the loop, and skip straight to the fallback when unaffordable.

Covers the shared helpers (estimate/afford).
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

from stages.refinement_loop import (
    ITERATION_LLM_CALLS,
    MIN_ITERATION_MS,
    can_afford_iteration,
    estimate_iteration_ms,
)


# --- Shared helpers -----------------------------------------------------------

def test_estimate_scales_with_observed_call_latency():
    assert estimate_iteration_ms(10_000.0) == ITERATION_LLM_CALLS * 10_000.0


def test_estimate_falls_back_to_floor_without_observation():
    assert estimate_iteration_ms(0.0) == MIN_ITERATION_MS
    assert estimate_iteration_ms(-5.0) == MIN_ITERATION_MS


def test_afford_boundary():
    assert can_afford_iteration(120_000.0, 120_000.0) is True
    assert can_afford_iteration(119_999.0, 120_000.0) is False
    assert can_afford_iteration(200_000.0, 30_000.0) is True
