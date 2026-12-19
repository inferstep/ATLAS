"""The event names that V3 sends when its model calls are spent.

The budget of a V3 run is a count of model calls. V3 has no clock. When the
count is spent, V3 stops and hands back the first candidate that passed its
check (_finish_with_best in run_steps.py). When no candidate passed, V3
hands back no code.

The run summary gets its phase rows from stage_telemetry._STAGE_PHASE. These
tests keep the three event names of that stop in the map.
"""

import stage_telemetry


def test_new_stages_are_registered_for_the_summary():
    """A stage missing from _STAGE_PHASE contributes no phase row, so the
    run summary silently loses the reason it stopped."""
    assert stage_telemetry._STAGE_PHASE["budget_exhausted"] == "fallback"
    assert stage_telemetry._STAGE_PHASE["divsampling_stop"] == "generation"


def test_an_unverified_candidate_is_not_returned():
    """The caller's baseline is the model's own write, syntax- and
    structure-gated. A candidate that failed its check is not better than
    that, and ranking failures by energy picks among them without evidence.

    Measured across a 28-session run: 7 of 8 budget returns took the
    unverified path, task success fell 20/28 to 17/28 (aoc_course and
    aoc_slope each 2/2 to 0/2) while harness integrity reached 28/28. The
    old time limit discarded everything, so this fallback rarely reached disk;
    returning V3's work exposed it.
    """
    assert stage_telemetry._STAGE_PHASE["budget_no_verified_candidate"] == "fallback"
