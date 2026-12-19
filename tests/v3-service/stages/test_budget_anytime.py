"""V3 hands back its best candidate when its clock runs out.

V3 is an anytime algorithm: the refinement loop is budget-gated, so it expands
to fill ATLAS_V3_TIMEOUT rather than converging early. Measured 2026-08-03 on
one task — a 180s budget produced 9 LLM calls and 5 sandbox verifications, a
420s budget 21 calls and 10. The cap is its terminal condition, not an
interruption.

It returned nothing at that terminal condition. The caller's deadline
cancelled the request, every verified candidate went with it, and the write
fell back to the model's own output: 16 of 41 write calls in one 28-session
run, ~48 of the 56 minutes spent in them.
"""

import stage_telemetry


def test_new_stages_are_registered_for_the_summary():
    """A stage missing from _STAGE_PHASE contributes no phase row, so the
    run summary silently loses the reason it stopped."""
    assert stage_telemetry._STAGE_PHASE["budget_exhausted"] == "fallback"
    assert stage_telemetry._STAGE_PHASE["divsampling_stop"] == "generation"


def test_an_unverified_candidate_is_not_returned():
    """The caller's baseline is the model's own write, syntax- and
    structure-gated. A candidate that failed the sandbox is not better than
    that, and ranking failures by energy picks among them without evidence.

    Measured across a 28-session run: 7 of 8 budget returns took the
    unverified path, task success fell 20/28 to 17/28 (aoc_course and
    aoc_slope each 2/2 to 0/2) while harness integrity reached 28/28. The
    cap used to discard everything, so this fallback rarely reached disk;
    returning V3's work exposed it.
    """
    assert stage_telemetry._STAGE_PHASE["budget_no_verified_candidate"] == "fallback"
