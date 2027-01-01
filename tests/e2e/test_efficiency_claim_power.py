"""scripts/research/efficiency_claim_power.py: how often the proposed efficiency claim passes when it is false."""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import efficiency_claim_power as power

# The rule gives 2.5 %. The simulation of 5,000 runs can be off by about 0.6 points.
FALSE_PASS_LIMIT = 0.032


@pytest.mark.parametrize("noise", power.NOISE.values(), ids=power.NOISE)
def test_a_true_loss_equal_to_the_margin_rarely_passes(noise):
    results = power.simulate(noise, rounds=5_000)

    # Atlas loses exactly 3 points and saves 15 % of the GPU seconds. The compute part passes, the claim must not.
    delivery, compute, both = power.pass_shares(results, change=-0.03, saving=0.15)

    assert compute > 0.99
    assert 0.01 < delivery < FALSE_PASS_LIMIT
    assert both < FALSE_PASS_LIMIT


@pytest.mark.parametrize("noise", power.NOISE.values(), ids=power.NOISE)
def test_more_deliveries_with_equal_gpu_seconds_are_no_saving(noise):
    results = power.simulate(noise, rounds=5_000)

    # Atlas delivers 10 points more and uses the same GPU seconds. It has more deliveries for each GPU hour.
    delivery, compute, both = power.pass_shares(results, change=0.10, saving=0)

    assert delivery > 0.99
    assert compute < FALSE_PASS_LIMIT
    assert both < FALSE_PASS_LIMIT


def test_the_compute_part_needs_a_useful_saving_and_an_interval_above_zero():
    assert power.compute_passes(saving=0.06, error=0.02)
    assert not power.compute_passes(saving=0.04, error=0.001)   # certain, but too small to be useful
    assert not power.compute_passes(saving=0.06, error=0.04)    # useful, but not certain


def test_the_bootstrap_over_tasks_gives_about_the_same_shares():
    noise = power.NOISE["development"]

    # A true gain of 5 points with a saving of 10 % passes in most runs. A loss equal to the margin does not.
    ends = power.bootstrap_ends(noise, rounds=100, draws=200)

    assert power.bootstrap_shares(ends, change=0.05, saving=0.10)[2] > 0.85
    assert power.bootstrap_shares(ends, change=-0.03, saving=0.0)[2] < 0.05


def test_a_look_stops_a_run_without_a_gain_and_continues_a_run_with_a_gain():
    no_gain = [0.3, -0.3] * 80
    clear_gain = [0.5, -0.2] * 80

    assert power.stops(no_gain, done=80, expected=None, limit=0.10)
    assert not power.stops(clear_gain, done=80, expected=None, limit=0.10)
