"""Hand-calculated cases for the separate check of the proof-run power."""

import importlib.util
import math
import random
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts/research/proof_run_power_check.py"
spec = importlib.util.spec_from_file_location("proof_run_power_check", SCRIPT)
check = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = check
spec.loader.exec_module(check)


def task(bare_delivered, atlas_delivered, bare_claims=0, atlas_claims=0, seeds=2):
    """One task with its delivered runs and false claims. Each delivered run declares success."""
    return (
        check.Arm(bare_delivered, seeds - bare_delivered, bare_claims, bare_claims + bare_delivered),
        check.Arm(atlas_delivered, seeds - atlas_delivered, atlas_claims, atlas_claims + atlas_delivered),
    )


def test_normal_interval():
    # Mean 0.5, standard deviation 1 / sqrt(3), standard error 1 / sqrt(12).
    low, mean, high = check.normal_interval([0, 0, 1, 1])
    assert mean == 0.5
    assert high - mean == pytest.approx(1.96 / math.sqrt(12))
    assert mean - low == pytest.approx(1.96 / math.sqrt(12))


def test_sum_distribution_of_two_coins():
    assert check.sum_distribution((0, [0.5, 0.5]), 2) == (0, [0.25, 0.5, 0.25])


def test_bootstrap_interval_of_two_tasks():
    # One seed, one task with +1 and one with 0. The bootstrap mean is 0, 0.5 or 1 with 1/4, 1/2 and 1/4.
    shares = check.share_of_differences([task(0, 1, seeds=1), task(0, 0, seeds=1)], seeds=1)
    distribution = check.sum_distribution(shares, 2)
    assert check.percentile_interval(distribution, tasks=2, seeds=1) == (0, 1)


def proof_run(short, regression):
    """Short has the given tasks. Each medium and long task goes from 0 to 1 or 2 delivered runs of 2."""
    gains = [task(0, 1 + number % 2) for number in range(120)]
    return [short, gains[:50], gains[50:]], regression


def test_rule_passes_when_each_condition_holds():
    short = [task(0, 1 + number % 2) for number in range(40)]
    result = check.judge(*proof_run(short, [task(1, 1)] * 32), seeds=2)
    assert all(result[name] for name in ("i", "ii", "iii_interval", "iv", "v_present", "v_two_part"))
    assert not result["stop_plug_in"]
    assert result["complete_present"]
    assert result["complete_two_part"]


def test_conditions_one_and_two_fail_without_a_gain():
    even = [task(0, 1), task(1, 0)]
    result = check.judge([even * 20, even * 25, even * 35], [task(1, 1)] * 32, seeds=2)
    assert not result["i"]
    assert not result["ii"]


def test_condition_three_forms_differ_for_a_short_loss():
    # 6 of 40 tasks lose 1 run of 2: the measured loss is 7.5 points.
    short = [task(1, 0)] * 6 + [task(1, 1)] * 34
    result = check.judge(*proof_run(short, [task(1, 1)] * 32), seeds=2)
    assert not result["iii_interval"]
    assert not result["iii_minus_5"]
    assert result["iii_minus_10"]
    assert not result["complete_two_part"]
    assert result["complete_two_part_minus_10"]


@pytest.mark.parametrize(("lost_runs", "passes"), [(3, True), (4, False)])
def test_condition_four_limit(lost_runs, passes):
    # 32 tasks with 2 seeds are 64 runs. 3 lost runs are 4.7 points and 4 are 6.25 points.
    regression = [task(2, 1)] * lost_runs + [task(2, 2)] * (32 - lost_runs)
    result = check.judge(*proof_run([task(1, 1)] * 40, regression), seeds=2)
    assert result["iv"] is passes


@pytest.mark.parametrize(("tasks", "seeds", "allowed"), [
    # 5 % of 96, 160, 93 and 155 runs is 4.8, 8, 4.65 and 7.75.
    (check.REGRESSION_TASKS, 3, 4),
    (check.REGRESSION_TASKS, 5, 8),
    (check.REVISED_REGRESSION_TASKS, 3, 4),
    (check.REVISED_REGRESSION_TASKS, 5, 7),
])
def test_condition_four_allowed_net_loss(tasks, seeds, allowed):
    assert check.exact_regression(0.0, 0.0, seeds, regression_tasks=tasks)["allowed_net_loss"] == allowed


def test_condition_five_counts_claims_among_failed_and_declared_runs():
    arms = [check.Arm(delivered=1, failed=1, false_claims=1, declared=2), check.Arm(0, 2, 0, 0)]
    rate_b, rate_c = check.false_completion_rates(arms)
    assert rate_b == pytest.approx(1 / 3)
    assert rate_c == pytest.approx(1 / 2)


def test_condition_five_finds_an_atlas_that_claims_more():
    tasks = [task(0, 0, bare_claims=0, atlas_claims=1)] * 80 + [task(0, 0)] * 80
    result = check.judge([tasks[:40], tasks[40:90], tasks[90:]], [task(1, 1)] * 32, seeds=2)
    assert not result["v_present"]
    assert not result["v_two_part"]


def test_conditional_power_is_one_half_at_the_limit():
    # A small spread makes 5 points the limit. The measured and the future gain are both 5 points.
    differences = [0.04, 0.06] * 40
    assert check.conditional_power(differences, 0.05) == pytest.approx(0.5)


def test_errored_runs_are_not_delivered_and_make_no_claim():
    arm = check.draw_arm(random.Random(1), seeds=3, rate=1.0, error_rate=1.0, claim_rate=1.0)
    assert arm == check.Arm(delivered=0, failed=3, false_claims=0, declared=0)


def test_normal_failures_can_claim():
    arm = check.draw_arm(random.Random(1), seeds=3, rate=0.0, error_rate=0.0, claim_rate=1.0)
    assert arm == check.Arm(delivered=0, failed=3, false_claims=3, declared=3)


def test_lost_runs_add_to_the_errors():
    # 10 % errors, and 50 % of the runs are lost: 1 - 0.9 * 0.5.
    assert check.with_lost_runs((0.10,), 0.50) == pytest.approx((0.55,))


def test_descriptive_numbers():
    # Four tasks with 3 seeds.
    numbers = check.descriptive_numbers(bare=[0, 0, 1, 3], atlas=[0, 2, 0, 3], seeds=3)
    assert numbers["solved_bare"] == 2
    assert numbers["solved_atlas"] == 2
    assert numbers["only_bare"] == 1
    assert numbers["only_atlas"] == 1
    assert numbers["each_time_bare"] == numbers["each_time_atlas"] == 1
    assert [numbers[f"delivered_{k}_atlas"] for k in range(4)] == [2, 0, 1, 1]


def test_model_gives_the_main_set_its_bare_rate_and_gain():
    table = check.joint_counts(index=0, part="main", gain=0.10, gain_variance=0.012, seeds=3)
    bare = sum(a * sum(row) for a, row in enumerate(table)) / 3
    atlas = sum(b * chance for row in table for b, chance in enumerate(row)) / 3
    assert bare == pytest.approx(0.25, abs=1e-4)
    assert atlas == pytest.approx(0.35, abs=1e-4)


def test_an_impossible_gain_is_refused():
    with pytest.raises(ValueError):
        check.beta_shape(0.99, 0.048)


def test_mean_over_tasks_and_over_strata():
    # 40 short tasks with 20 points: 800 / 160 = 5 over the tasks, and 20 / 3 over the three strata.
    assert check.mean_over_tasks_and_over_strata((0.20, 0.0, 0.0, 0.0)) == {"over_tasks": 0.05, "over_strata": 0.0667}


def test_revised_cost():
    # 10 runs of 5.52 minutes are 0.92 hours, and 1.01 hours with the reserve.
    assert check.revised_cost(5) == {"fewer_runs": 10, "fewer_home_hours": 1.01}


def test_symmetric_model_has_the_stated_gain_variance_and_no_better_arm():
    spread = check.fit_symmetric_spread(0.0, 1.5, 0.012)
    points = check.symmetric_points(0.0, 1.5, spread)
    assert sum(weight * gain for _, gain, weight in points) == pytest.approx(0, abs=1e-9)
    assert sum(weight * gain**2 for _, gain, weight in points) == pytest.approx(0.012, abs=1e-6)
