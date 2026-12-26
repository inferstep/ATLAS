"""The event names that V3 sends when its model calls are spent.

The budget of a V3 run is a count of model calls. V3 has no clock. When the
count is spent before a repair starts, V3 stops and hands back no code
(_out_of_calls in run_steps.py).

The run summary gets its phase rows from stage_telemetry._STAGE_PHASE. A
stage that is not in the map contributes no row, so the summary silently
loses the reason that the run stopped.
"""

import pytest

import stage_telemetry


@pytest.mark.parametrize("stage", ["budget_exhausted", "budget_no_verified_candidate"])
def test_the_stop_of_a_spent_budget_is_registered_for_the_summary(stage):
    assert stage_telemetry._STAGE_PHASE[stage] == "fallback"
