"""scripts/research/proof_run_power.py on made-up inputs. No test uses a model or a private record."""
import random
import sys
from dataclasses import replace
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import proof_run_power as power


def test_equal_arms_give_a_difference_near_zero_and_almost_never_pass():
    equal_arms = replace(power.PRESENT, gain=(0, 0, 0, 0))

    result = power.simulate(equal_arms, runs=500)

    assert result["mean_measured_gain"] == pytest.approx(0, abs=0.5)
    assert result["rates"]["complete"] < 0.03


def test_the_mean_measured_gain_is_the_true_gain():
    ten_points = replace(power.PRESENT, gain=(10, 10, 10, 10))

    result = power.simulate(ten_points, runs=500)

    assert result["mean_measured_gain"] == pytest.approx(10, abs=0.5)


def test_a_gain_of_exactly_five_points_passes():
    assert power.gain_is_five_points(difference=24, runs=480)
    assert not power.gain_is_five_points(difference=23, runs=480)


def test_a_loss_of_exactly_five_points_in_the_regression_group_passes():
    assert power.loss_is_at_most_five_points(difference=-9, runs=180)
    assert not power.loss_is_at_most_five_points(difference=-10, runs=180)


def test_an_equal_false_completion_rate_passes():
    assert power.false_completion_not_higher(claims_a=30, failed_a=60, claims_b=20, failed_b=40)
    assert not power.false_completion_not_higher(claims_a=30, failed_a=60, claims_b=21, failed_b=40)


def test_a_look_stops_for_no_gain_and_never_for_a_large_gain():
    looks = [{"short": 10}]
    no_gain = {"short": [1, -1] * 10}
    large_gain = {"short": [1] * 20}

    assert power.stops(no_gain, looks, tasks=20)
    assert not power.stops(large_gain, looks, tasks=20)


def test_the_fast_interval_is_near_the_bootstrap():
    differences = [1, 0, 0, -1, 1, 1, 0, 0] * 20

    low, high = power.normal_interval(differences)

    assert power.bootstrap_interval(differences, random.Random(1)) == pytest.approx((low, high), abs=0.02)


def test_the_calibration_moves_easy_tasks_out_of_the_main_set():
    effect = power.selection_effect(candidate_rate=40)

    assert effect["main_set"] < 40 < effect["regression_group"]


def test_the_same_random_seed_gives_the_same_result():
    first = power.simulate(power.PRESENT, runs=50)
    second = power.simulate(power.PRESENT, runs=50)

    assert first == second


def test_the_denominator_can_change_the_result_of_condition_v():
    # Each task has 2 runs: (delivered A, delivered B, false completions A, false completions B).
    outcomes = [(0, 1, 1, 1), (1, 2, 1, 0)] * 10

    result = power.other_conditions(outcomes, declared=[(0, 1), (1, 2)] * 10, seeds=2)

    assert result["all runs | not higher"]  # 10 of 40 is not higher than 20 of 40.
    assert not result["failed runs | not higher"]  # 10 of 10 is higher than 20 of 30.
    assert result["declared successes | not higher"]  # 10 of 40 is not higher than 20 of 30.
    assert not result["both parts"]  # The rate of the failed runs is 33 points higher.


def test_a_difference_of_exactly_5_points_is_at_most_5_points():
    # Each task has 1 run that both arms fail. Arm A has 3 false completions in 20 runs, and arm B has 4 or 5.
    at_limit = [(0, 0, int(task < 3), int(task < 4)) for task in range(20)]
    above_limit = [(0, 0, int(task < 3), int(task < 5)) for task in range(20)]

    form = "failed runs | at most 5 points higher"

    assert power.other_conditions(at_limit, declared=[(0, 0)] * 20, seeds=1)[form]
    assert not power.other_conditions(above_limit, declared=[(0, 0)] * 20, seeds=1)[form]


def test_the_two_parts_can_pass_a_rise_of_7_points():
    # 160 tasks with 5 runs in each arm. Each arm declares 4 of 5 deliveries.
    both_deliver = [(5, 5, 0, 0)] * 60
    only_b_delivers = [(0, 5, 3, 0)] * 10
    both_fail = [(0, 0, 3, 3)] * 36 + [(0, 0, 3, 4)] * 29 + [(0, 0, 4, 4)] * 25
    declared = [(4, 4)] * 60 + [(0, 4)] * 10 + [(0, 0)] * 90

    result = power.other_conditions(both_deliver + only_b_delivers + both_fail, declared, seeds=5)

    # Arm A claims completion in 325 of 500 failed runs (65 %), and arm B in 324 of 450 (72 %).
    assert result["both parts"]


def test_the_other_rates_do_not_change_the_present_rule():
    present = power.simulate(power.PRESENT, runs=50)["rates"]
    extended = power.simulate(power.PRESENT, runs=50, declared_rates=(0.8, 0.8))["rates"]

    assert {name: extended[name] for name in present} == present
    assert extended["v | failed runs | not higher"] == present["v"]
