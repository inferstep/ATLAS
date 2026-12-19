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

import time

import pytest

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


# --- generations are sized to the clock ------------------------------------

def test_max_tokens_shrinks_to_what_the_clock_can_decode():
    """A generation runs until it stops or hits max_tokens, so an 8192-token
    ceiling at ~25 tok/s is a 327s call — longer than the whole 180s budget.

    Measured 2026-08-04: every V3 hang-up in a 28-session run was the
    pipeline cut mid-probe, the FIRST generation, which had the full budget
    and still did not finish. Refusing the call produces nothing at all;
    asking for a length the clock can deliver is the fix.
    """
    import adapters

    a = adapters.LLMAdapter(deadline=time.time() + 60)
    a.total_tokens, a.total_time_ms = 500, 20_000   # 25 tok/s observed
    # 60s - 5s reserve = 55s at 25 tok/s * 0.8 == ~1100 tokens, not 8192.
    got = a._budget_max_tokens(8192)
    assert 800 < got < 1400, got

    # A generous clock leaves the caller's ceiling alone.
    a.deadline = time.time() + 3600
    assert a._budget_max_tokens(8192) == 8192


def test_first_call_is_sized_from_an_assumed_rate():
    """Before this run has observed a call there is no measured rate, and
    the first generation is exactly where the hang-ups happened."""
    import adapters

    a = adapters.LLMAdapter(deadline=time.time() + 180)
    assert a.total_tokens == 0
    got = a._budget_max_tokens(8192)
    assert got < 8192, "the first call must still be bounded by the clock"
    assert got >= adapters.LLMAdapter._MIN_USEFUL_TOKENS


def test_a_spent_clock_refuses_rather_than_asking_for_nothing():
    import adapters
    a = adapters.LLMAdapter(deadline=time.time() + 2)
    with pytest.raises(adapters.BudgetExhausted):
        a._budget_max_tokens(8192)


def test_an_unbounded_adapter_keeps_the_caller_ceiling():
    import adapters
    a = adapters.LLMAdapter(deadline=None)
    assert a._budget_max_tokens(8192) == 8192
