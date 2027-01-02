#!/usr/bin/env python3
"""Check the power of the 4.0 proof run with code that is separate from proof_run_power*.py.

The model and the terms are in docs/reports/4.0/proof-run-power-check.md. Every run of a simulated
proof run is one random draw. All rates are between 0 and 1, and all gains are parts of 1 (0.05 is 5 points).

    python3 scripts/research/proof_run_power_check.py docs/reports/4.0/data/proof-run-power-check.json
"""

from __future__ import annotations

import bisect
import itertools
import json
import math
import random
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path
from statistics import NormalDist, fmean
from typing import NamedTuple

ROUNDS = 5000
COVERAGE_ROUNDS = 2000
WORKERS = 4
OLD_RESULTS = Path(__file__).parents[2] / "docs/reports/4.0/data/proof-run-power-final.json"

# The order of the four groups everywhere: short, medium, long with one message, session script.
GROUPS = ("short", "medium", "long", "session")
MAIN_TASKS = (40, 50, 50, 20)
REGRESSION_TASKS = (12, 10, 10, 0)
BARE_RATES = (0.25, 0.69, 0.19, 0.0)
# The revised split. Its short main tasks have 18 delivered runs of 80.
# 17 and 20 are the ends of the range that the published totals allowed before the count was confirmed.
REVISED_REGRESSION_TASKS = (11, 10, 10, 0)
REVISED_SHORT_DELIVERED = (17, 18, 20)
CANDIDATE_RATES = (44 / 110, 89 / 120, 39 / 120, 0.0)
DIFFICULTY_SPREADS = (1.3, 1.5, 1.9, None)
# Candidates that the bare arm delivered on both calibration seeds.
DELIVERED_TWICE = (12, 36, 11, 0)
STRATA = ("short", "medium", "long")
STRATUM_TASKS = (40, 50, 70)
LOOKS = ((14, 17, 24), (28, 34, 48))
CENTRAL_SETTINGS = ("uniform 0", "uniform 5", "uniform 10", "gradient 10")

GAIN_VARIANCE = 0.012
FAILED_CLAIM_RATE = 52 / 212
CLAIM_CORRELATION = 0.63
DELIVERED_CLAIM_RATE = 0.76
NO_ERRORS = (0.0, 0.0, 0.0, 0.0)
# 23 of the 320 bare main runs ended with an error: 0 of 80, 9 of 100, 13 of 100 and 1 of 40.
BARE_ERRORS = (0.0, 0.09, 0.13, 0.025)
EASY_RATE = 0.8
CONCENTRATED_RATE = 0.95
# One spread of the logit shift for all groups. It gives the three shifts that the final report prints.
SHARED_SHIFT_SPREAD = 0.626
Z95 = 1.96


# ---------------------------------------------------------------- model of the tasks


def logistic(x):
    return 1 / (1 + math.exp(-x))


def solve(increasing_function, target, low, high):
    """Find x with increasing_function(x) == target by bisection."""
    for _ in range(40):
        middle = (low + high) / 2
        if increasing_function(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def normal_points(steps_per_unit):
    """Points and weights that replace an integral over the standard normal distribution."""
    points = [step / steps_per_unit for step in range(-6 * steps_per_unit, 6 * steps_per_unit + 1)]
    weights = [math.exp(-z * z / 2) for z in points]
    total = sum(weights)
    return [(z, weight / total) for z, weight in zip(points, weights)]


NORMAL_POINTS = normal_points(2)
# The count of the easy tasks has a sharp limit, so it needs closer points.
FINE_POINTS = normal_points(100)


def selection_weight(rate, part, moved_share):
    """Chance that a candidate with this bare rate is in this part after the calibration."""
    if part == "candidates":
        return 1.0
    if part == "regression":
        return rate * rate
    return 1 - moved_share * rate * rate


def difficulty_points(centre, spread, part, moved_share, normal=NORMAL_POINTS):
    """Logits of the bare rate with their weights, for one part of the candidates."""
    points = []
    for z, weight in normal:
        logit = centre + spread * z
        points.append((logit, weight * selection_weight(logistic(logit), part, moved_share)))
    total = sum(weight for _, weight in points)
    return [(logit, weight / total) for logit, weight in points]


def mean_rate(points):
    return sum(weight * logistic(logit) for logit, weight in points)


@lru_cache(maxsize=None)
def fit_centre(bare_rate, spread, part, moved_share):
    """Centre of the difficulty for which this part of the candidates has this bare rate."""
    return solve(lambda centre: mean_rate(difficulty_points(centre, spread, part, moved_share)), bare_rate, -15, 15)


def gain_moments(points, shift, shift_spread):
    """Mean and variance between tasks of the true gain."""
    mean = square = 0.0
    for logit, weight in points:
        bare = logistic(logit)
        for z, shift_weight in NORMAL_POINTS:
            gain = logistic(logit + shift + shift_spread * z) - bare
            mean += weight * shift_weight * gain
            square += weight * shift_weight * gain * gain
    return mean, square - mean * mean


@lru_cache(maxsize=None)
def fit_mean_shift(points, gain, shift_spread):
    """Mean logit shift that gives this mean gain."""
    return solve(lambda shift: gain_moments(points, shift, shift_spread)[0], gain, -15, 15)


@lru_cache(maxsize=None)
def fit_shift(points, gain, gain_variance):
    """Mean and spread of the logit shift that give this mean gain and this variance of the gain."""

    def variance_for(shift_spread):
        return gain_moments(points, fit_mean_shift(points, gain, shift_spread), shift_spread)[1]

    if variance_for(0.0) >= gain_variance:
        return fit_mean_shift(points, gain, 0.0), 0.0
    shift_spread = solve(variance_for, gain_variance, 0, 10)
    return fit_mean_shift(points, gain, shift_spread), shift_spread


def beta_shape(mean, variance):
    """The two parameters of the beta distribution with this mean and variance."""
    size = mean * (1 - mean) / variance - 1
    if size <= 0:
        raise ValueError(f"no rate between 0 and 1 has the mean {mean} and the variance {variance}")
    return mean * size, (1 - mean) * size


@lru_cache(maxsize=None)
def claim_model(mean_a, mean_b):
    """Logit centres of both arms and the spread of the tendency to claim after a failure."""

    def centre_for(mean, spread):
        return fit_centre(mean, spread, "candidates", 0)

    def correlation(spread):
        points = difficulty_points(centre_for(mean_a, spread), spread, "candidates", 0)
        variance = sum(weight * logistic(logit) ** 2 for logit, weight in points) - mean_a**2
        return variance / (mean_a * (1 - mean_a))

    spread = solve(correlation, CLAIM_CORRELATION, 0, 15)
    return centre_for(mean_a, spread), centre_for(mean_b, spread), spread


# ---------------------------------------------------------------- one simulated proof run


@dataclass(frozen=True)
class Cell:
    """One setting of the simulation. Each tuple has one value for each of the four groups."""

    name: str
    seeds: int
    gains: tuple
    gain_variance: float = GAIN_VARIANCE
    bare_rates: tuple = BARE_RATES
    regression_tasks: tuple = REGRESSION_TASKS
    claim_a: float = FAILED_CLAIM_RATE
    claim_b: float = FAILED_CLAIM_RATE
    # Part of the runs that end with an error. Such a run is not delivered and makes no claim.
    errors_a: tuple = NO_ERRORS
    errors_b: tuple = NO_ERRORS
    # (part of the not easy tasks that get the full gain, points that each easy task loses)
    concentrated: tuple | None = None
    shared_spread: bool = False


class Arm(NamedTuple):
    delivered: int
    failed: int
    false_claims: int
    declared: int


class Group(NamedTuple):
    centre: float
    moved_share: float
    shift: float
    shift_spread: float


def moved_share(index):
    """Part of the candidates with 2 of 2 deliveries that the first selection took out of the main set."""
    return REGRESSION_TASKS[index] / DELIVERED_TWICE[index]


def fit_group(cell, index):
    """Model of one group. Session scripts have none, because their bare rate is 0."""
    if GROUPS[index] == "session":
        return None
    share = moved_share(index)
    spread = DIFFICULTY_SPREADS[index]
    centre = fit_centre(cell.bare_rates[index], spread, "main", share)
    if cell.concentrated:
        return Group(centre, share, 0.0, 0.0)
    points = tuple(difficulty_points(centre, spread, "main", share))
    if cell.shared_spread:
        shift = fit_mean_shift(points, cell.gains[index], SHARED_SHIFT_SPREAD)
        return Group(centre, share, shift, SHARED_SHIFT_SPREAD)
    return Group(centre, share, *fit_shift(points, cell.gains[index], cell.gain_variance))


def draw_bare_logit(rng, group, spread, part):
    """Draw a candidate until the calibration puts it in this part."""
    while True:
        logit = rng.gauss(group.centre, spread)
        if rng.random() < selection_weight(logistic(logit), part, group.moved_share):
            return logit


def concentrated_rate(rng, bare, concentrated):
    """Easy tasks lose points, and a part of the other tasks gets the full gain."""
    part, loss = concentrated
    if bare >= EASY_RATE:
        return bare - loss
    return CONCENTRATED_RATE if rng.random() < part else bare


@lru_cache(maxsize=None)
def shared_session_centre(gain):
    def mean_rate_at(centre):
        return sum(weight * logistic(centre + SHARED_SHIFT_SPREAD * z) for z, weight in NORMAL_POINTS)

    return solve(mean_rate_at, gain, -20.0, 20.0)


def draw_session_rate(rng, cell):
    gain = cell.gains[3]
    if cell.concentrated:
        return concentrated_rate(rng, 0.0, cell.concentrated)
    if gain == 0 or cell.gain_variance == 0:
        return gain
    if cell.shared_spread:
        return logistic(rng.gauss(shared_session_centre(gain), SHARED_SHIFT_SPREAD))
    return rng.betavariate(*beta_shape(gain, cell.gain_variance))


def draw_rates(rng, cell, group, index, part):
    """True rates of one task without errors: bare arm, ATLAS arm."""
    if group is None:
        return 0.0, draw_session_rate(rng, cell)
    logit = draw_bare_logit(rng, group, DIFFICULTY_SPREADS[index], part)
    bare = logistic(logit)
    if cell.concentrated:
        return bare, concentrated_rate(rng, bare, cell.concentrated)
    return bare, logistic(logit + rng.gauss(group.shift, group.shift_spread))


def count_hits(rng, runs, rate):
    """Number of runs, each with this chance, that hit."""
    return sum([rng.random() < rate for _ in range(runs)])


def draw_arm(rng, seeds, rate, error_rate, claim_rate):
    """Draw the runs of one task in one arm."""
    errors = count_hits(rng, seeds, error_rate) if error_rate else 0
    delivered = count_hits(rng, seeds - errors, rate)
    normal_failures = seeds - errors - delivered
    false_claims = count_hits(rng, normal_failures, claim_rate)
    declared = false_claims + count_hits(rng, delivered, DELIVERED_CLAIM_RATE)
    return Arm(delivered, seeds - delivered, false_claims, declared)


def draw_task(rng, cell, group, index, part, claims):
    """Draw all runs of one task: (bare arm, ATLAS arm)."""
    rate_a, rate_b = draw_rates(rng, cell, group, index, part)
    centre_a, centre_b, spread = claims
    tendency = rng.gauss(0, spread)
    return (
        draw_arm(rng, cell.seeds, rate_a, cell.errors_a[index], logistic(centre_a + tendency)),
        draw_arm(rng, cell.seeds, rate_b, cell.errors_b[index], logistic(centre_b + tendency)),
    )


def draw_proof_run(rng, cell, groups, claims):
    """Draw the main tasks of each stratum, in the order of the looks, and the regression tasks."""
    drawn = [
        [draw_task(rng, cell, groups[index], index, "main", claims) for _ in range(MAIN_TASKS[index])]
        for index in range(4)
    ]
    long_tasks = drawn[2] + drawn[3]
    rng.shuffle(long_tasks)
    regression = [
        draw_task(rng, cell, groups[index], index, "regression", claims)
        for index in range(4)
        for _ in range(cell.regression_tasks[index])
    ]
    return [drawn[0], drawn[1], long_tasks], regression


# ---------------------------------------------------------------- the pass rule


def task_differences(tasks, seeds):
    return [(arm_b.delivered - arm_a.delivered) / seeds for arm_a, arm_b in tasks]


def stdev(values):
    """Standard deviation with the divisor n - 1. The function of the statistics module is much slower."""
    mean = fmean(values)
    return math.sqrt(max(0.0, math.sumprod(values, values) - len(values) * mean * mean) / (len(values) - 1))


def normal_interval(values):
    """Mean and 95 % interval, with the divisor n - 1."""
    mean = fmean(values)
    half_width = Z95 * stdev(values) / math.sqrt(len(values))
    return mean - half_width, mean, mean + half_width


def ratio(part, whole):
    return part / whole if whole else 0.0


def false_completion_rates(arms):
    """Rate (b): false claims among failed runs. Rate (c): false claims among declared successes."""
    false_claims = sum(arm.false_claims for arm in arms)
    return ratio(false_claims, sum(arm.failed for arm in arms)), ratio(false_claims, sum(arm.declared for arm in arms))


def claim_difference_upper(tasks):
    """Upper end of the 95 % interval of the difference of rate (b), linear approximation over tasks."""
    rates, failed = [], []
    for side in (0, 1):
        arms = [task[side] for task in tasks]
        rates.append(false_completion_rates(arms)[0])
        failed.append(sum(arm.failed for arm in arms))
    if 0 in failed:
        return math.inf
    influence = [
        (arm_b.false_claims - rates[1] * arm_b.failed) / failed[1]
        - (arm_a.false_claims - rates[0] * arm_a.failed) / failed[0]
        for arm_a, arm_b in tasks
    ]
    standard_error = stdev(influence) * math.sqrt(len(tasks))
    return rates[1] - rates[0] + Z95 * standard_error


def conditional_power(differences, future_gain, total=160):
    """Chance that conditions (i) and (ii) hold at the end, when the later tasks have this mean gain."""
    done = len(differences)
    spread = stdev(differences)
    needed = max(Z95 * spread / math.sqrt(total), 0.05)
    expected = (sum(differences) + (total - done) * future_gain) / total
    final_spread = spread * math.sqrt(total - done) / total
    if final_spread == 0:
        return float(expected >= needed)
    return NormalDist().cdf((expected - needed) / final_spread)


def stops_early(strata, seeds, future_gain=None):
    """True when a look stops the run. Without a future gain, the measured gain continues."""
    for look in LOOKS:
        seen = [task for tasks, count in zip(strata, look) for task in tasks[:count]]
        differences = task_differences(seen, seeds)
        assumed = fmean(differences) if future_gain is None else future_gain
        if conditional_power(differences, assumed) < 0.10:
            return True
    return False


def condition_three(by_stratum):
    """The three forms of condition (iii), for each stratum and for all strata together."""
    result = {}
    for name, (low, mean, _) in zip(STRATA, by_stratum):
        result[f"{name}_interval"] = low > -0.10
        result[f"{name}_minus_5"] = mean >= -0.05
        result[f"{name}_minus_10"] = mean >= -0.10
    for form in ("interval", "minus_5", "minus_10"):
        result[f"iii_{form}"] = all(result[f"{name}_{form}"] for name in STRATA)
    return result


def judge(strata, regression, seeds):
    """Apply the pass rule to one proof run. The names of the results are in the report."""
    main = strata[0] + strata[1] + strata[2]
    low, mean, _ = normal_interval(task_differences(main, seeds))
    by_stratum = [normal_interval(task_differences(tasks, seeds)) for tasks in strata]
    rate_b_bare, rate_c_bare = false_completion_rates([arm_a for arm_a, _ in main])
    rate_b_atlas, rate_c_atlas = false_completion_rates([arm_b for _, arm_b in main])

    result = {
        "i": low > 0,
        "ii": mean >= 0.05,
        "iv": fmean(task_differences(regression, seeds)) >= -0.05,
        "v_present": rate_b_atlas <= rate_b_bare,
        "v_two_part": rate_c_atlas <= rate_c_bare and claim_difference_upper(main) < 0.10,
        "stop_plug_in": stops_early(strata, seeds),
        "stop_10": stops_early(strata, seeds, 0.10),
    }
    result |= condition_three(by_stratum)
    gain_found = result["i"] and result["ii"] and result["iv"]
    no_claim_rule = gain_found and result["iii_interval"]
    runs_on = not result["stop_10"]
    result["complete_present_plug_in"] = no_claim_rule and result["v_present"] and not result["stop_plug_in"]
    result["complete_present"] = no_claim_rule and result["v_present"] and runs_on
    result["complete_without_v"] = no_claim_rule and runs_on
    result["complete_two_part"] = no_claim_rule and result["v_two_part"] and runs_on
    result["complete_two_part_minus_5"] = gain_found and result["iii_minus_5"] and result["v_two_part"] and runs_on
    result["complete_two_part_minus_10"] = gain_found and result["iii_minus_10"] and result["v_two_part"] and runs_on
    would_win = no_claim_rule and result["v_two_part"]
    result["lost_win_plug_in"] = would_win and result["stop_plug_in"]
    result["lost_win_10"] = would_win and result["stop_10"]
    result["i_and_look_plug_in"] = result["i"] and not result["stop_plug_in"]
    result["i_and_look_10"] = result["i"] and runs_on
    result["long_gain"] = by_stratum[2][0] > 0
    result["i_or_long_gain"] = result["i"] or result["long_gain"]
    result["any_stratum_gain"] = any(stratum[0] > 0 for stratum in by_stratum)
    return result | measured_values(mean, regression, seeds, (rate_b_bare, rate_b_atlas, rate_c_bare, rate_c_atlas))


def measured_values(mean, regression, seeds, rates):
    return {
        "mean_gain": mean,
        "mean_regression_gain": fmean(task_differences(regression, seeds)),
        "mean_rate_b_bare": rates[0],
        "mean_rate_b_atlas": rates[1],
        "mean_rate_c_bare": rates[2],
        "mean_rate_c_atlas": rates[3],
    }


def average(rows):
    """Mean of each value over the simulated rounds. For true or false, this is the pass rate."""
    return {key: round(fmean(row[key] for row in rows), 4) for key in rows[0]}


def simulated_proof_runs(cell, rounds):
    rng = random.Random(f"GF-1703 {cell.name}")
    groups = [fit_group(cell, index) for index in range(4)]
    claims = claim_model(cell.claim_a, cell.claim_b)
    for _ in range(rounds):
        yield draw_proof_run(rng, cell, groups, claims)


def simulate(cell):
    return average([judge(*proof_run, cell.seeds) for proof_run in simulated_proof_runs(cell, ROUNDS)])


# ---------------------------------------------------------------- exact distributions


def convolve(first, second):
    """Distribution of the sum of two whole numbers. A distribution is (lowest number, chances)."""
    low = first[0] + second[0]
    reverse = second[1][::-1]
    edge = [0.0] * (len(reverse) - 1)
    padded = edge + first[1] + edge
    chances = [
        math.sumprod(padded[i : i + len(reverse)], reverse) for i in range(len(first[1]) + len(reverse) - 1)
    ]
    # Ends this small cannot change a result, and without them the sum of 160 tasks is fast.
    while chances[-1] < 1e-13:
        chances.pop()
    start = next(i for i, chance in enumerate(chances) if chance >= 1e-13)
    return low + start, chances[start:]


def sum_distribution(single, count):
    """Distribution of the sum of `count` separate draws from one distribution."""
    total = (0, [1.0])
    while count:
        if count % 2:
            total = convolve(total, single)
        count //= 2
        if count:
            single = convolve(single, single)
    return total


def share_of_differences(tasks, seeds):
    """Part of the tasks with each difference of delivered runs, from -seeds to +seeds."""
    counts = [0] * (2 * seeds + 1)
    for arm_a, arm_b in tasks:
        counts[arm_b.delivered - arm_a.delivered + seeds] += 1
    return -seeds, [count / len(tasks) for count in counts]


def percentile_interval(distribution, tasks, seeds):
    """The 2.5 % and 97.5 % points of the mean difference, from the distribution of the sum."""
    low, chances = distribution
    cumulative = list(itertools.accumulate(chances))
    return tuple((low + bisect.bisect_left(cumulative, part)) / (tasks * seeds) for part in (0.025, 0.975))


def bootstrap_intervals(strata, seeds):
    """Exact percentile bootstrap intervals over tasks: all tasks in two forms, and each stratum."""
    main = strata[0] + strata[1] + strata[2]
    by_stratum = [sum_distribution(share_of_differences(tasks, seeds), len(tasks)) for tasks in strata]
    stratified = convolve(convolve(by_stratum[0], by_stratum[1]), by_stratum[2])
    pooled = sum_distribution(share_of_differences(main, seeds), len(main))
    intervals = {
        "all_stratified": percentile_interval(stratified, len(main), seeds),
        "all_not_stratified": percentile_interval(pooled, len(main), seeds),
    }
    for stratum_name, distribution, tasks in zip(STRATA, by_stratum, strata):
        intervals[f"{stratum_name}_bootstrap"] = percentile_interval(distribution, len(tasks), seeds)
    return intervals


def stratum_gains(gains):
    """True gain of short, medium and long. Long has 50 tasks with one message and 20 session scripts."""
    return gains[0], gains[1], (50 * gains[2] + 20 * gains[3]) / 70


def overall_gain(gains):
    return sum(tasks * gain for tasks, gain in zip(MAIN_TASKS, gains)) / sum(MAIN_TASKS)


def coverage(cell):
    """How often each 95 % interval holds the true gain, and how often it is above zero."""
    truths = dict(zip(STRATA, stratum_gains(cell.gains))) | {"all": overall_gain(cell.gains)}
    rows = []
    for strata, _ in simulated_proof_runs(cell, COVERAGE_ROUNDS):
        intervals = bootstrap_intervals(strata, cell.seeds)
        for name, tasks in zip(("all", *STRATA), (strata[0] + strata[1] + strata[2], *strata)):
            low, _, high = normal_interval(task_differences(tasks, cell.seeds))
            intervals[f"{name}_normal"] = (low, high)
        row = {}
        for name, (low, high) in intervals.items():
            # 1e-9: a bootstrap end that equals the true gain holds it, also after rounding.
            row[f"{name} covers"] = low - 1e-9 <= truths[name.split("_")[0]] <= high + 1e-9
            row[f"{name} above 0"] = low > 0
            row[f"{name} above -10"] = low > -0.10
            row[f"{name} width"] = high - low
        rows.append(row)
    return average(rows)


def unit_checks(cell):
    """Condition (i) with the right unit, with runs as the unit, and without the pairs of the arms."""
    rows = []
    for strata, _ in simulated_proof_runs(cell, ROUNDS):
        tasks = strata[0] + strata[1] + strata[2]
        low, mean, high = normal_interval(task_differences(tasks, cell.seeds))
        rate_a = [arm_a.delivered / cell.seeds for arm_a, _ in tasks]
        rate_b = [arm_b.delivered / cell.seeds for _, arm_b in tasks]
        runs = len(tasks) * cell.seeds
        # Expected square of the difference of two runs of one task with the same seed.
        square = fmean(a + b - 2 * a * b for a, b in zip(rate_a, rate_b))
        run_error = math.sqrt((square - mean**2) / runs)
        no_pair_error = math.sqrt((stdev(rate_a) ** 2 + stdev(rate_b) ** 2) / len(tasks))
        rows.append(
            {
                "task_pairs_above_0": low > 0,
                "runs_above_0": mean - Z95 * run_error > 0,
                "no_pairs_above_0": mean - Z95 * no_pair_error > 0,
                "task_pairs_half_width": (high - low) / 2,
                "runs_half_width": Z95 * run_error,
                "no_pairs_half_width": Z95 * no_pair_error,
            }
        )
    return average(rows)


def binomial(seeds, rate):
    return [math.comb(seeds, k) * rate**k * (1 - rate) ** (seeds - k) for k in range(seeds + 1)]


def joint_counts(index, part, gain, gain_variance, seeds, bare_rates=BARE_RATES):
    """Chance of each pair (bare delivered runs, ATLAS delivered runs) of one task in a group."""
    table = [[0.0] * (seeds + 1) for _ in range(seeds + 1)]
    if GROUPS[index] == "session":
        table[0] = session_counts(gain, gain_variance, seeds)
        return table
    share = moved_share(index)
    spread = DIFFICULTY_SPREADS[index]
    centre = fit_centre(bare_rates[index], spread, "main", share)
    shift, shift_spread = fit_shift(
        tuple(difficulty_points(centre, spread, "main", share)), gain, gain_variance
    )
    for logit, weight in difficulty_points(centre, spread, part, share):
        bare = binomial(seeds, logistic(logit))
        for z, shift_weight in NORMAL_POINTS:
            atlas = binomial(seeds, logistic(logit + shift + shift_spread * z))
            for a in range(seeds + 1):
                for b in range(seeds + 1):
                    table[a][b] += weight * shift_weight * bare[a] * atlas[b]
    return table


def session_counts(gain, gain_variance, seeds):
    """Delivered ATLAS runs of a session script. The rate of the task has a beta distribution."""
    if gain == 0 or gain_variance == 0:
        return binomial(seeds, gain)
    alpha, beta = beta_shape(gain, gain_variance)

    def log_beta(x, y):
        return math.lgamma(x) + math.lgamma(y) - math.lgamma(x + y)

    return [
        math.comb(seeds, k) * math.exp(log_beta(alpha + k, beta + seeds - k) - log_beta(alpha, beta))
        for k in range(seeds + 1)
    ]


def exact_regression(gain, gain_variance, seeds, bare_rates=BARE_RATES, regression_tasks=REGRESSION_TASKS):
    """Exact chance that condition (iv) holds, and the expected gain of the regression group."""
    total = (0, [1.0])
    for index, tasks in enumerate(regression_tasks):
        if tasks == 0:
            continue
        table = joint_counts(index, "regression", gain, gain_variance, seeds, bare_rates)
        single = [0.0] * (2 * seeds + 1)
        for a in range(seeds + 1):
            for b in range(seeds + 1):
                single[b - a + seeds] += table[a][b]
        total = convolve(total, sum_distribution((-seeds, single), tasks))
    runs = sum(regression_tasks) * seeds
    outcomes = list(enumerate(total[1], start=total[0]))
    return {
        "runs": runs,
        "allowed_net_loss": max(loss for loss in range(runs) if -loss / runs >= -0.05),
        "pass": round(sum(chance for net, chance in outcomes if net / runs >= -0.05), 4),
        "mean_gain": round(sum(net * chance for net, chance in outcomes) / runs, 4),
    }


def symmetric_points(centre, spread, shift_spread):
    """Bare rate, gain and weight of the candidates when no arm is better.

    The logit of bare is d - u / 2 and the logit of ATLAS is d + u / 2. The logit of bare keeps its fitted spread.
    """
    centre_spread = math.sqrt(spread**2 - shift_spread**2 / 4)
    points = []
    for z, weight in NORMAL_POINTS:
        for y, shift_weight in NORMAL_POINTS:
            bare = logistic(centre + centre_spread * z - shift_spread * y / 2)
            atlas = logistic(centre + centre_spread * z + shift_spread * y / 2)
            points.append((bare, atlas - bare, weight * shift_weight))
    return points


def fit_symmetric_spread(centre, spread, gain_variance):
    def variance_at(shift_spread):
        # The mean gain is 0, so the mean square is the variance.
        return sum(weight * gain**2 for _, gain, weight in symmetric_points(centre, spread, shift_spread))

    return solve(variance_at, gain_variance, 0.0, 1.9 * spread)


def gain_after_selection(centre, spread, shift_spread, moved_share):
    """True gain of the candidates that bare delivered twice, and of the rest, in the symmetric model."""
    points = symmetric_points(centre, spread, shift_spread)
    result = {}
    for part in ("regression", "main"):
        chances = [weight * selection_weight(bare, part, moved_share) for bare, _, weight in points]
        gains = [gain for _, gain, _ in points]
        result[part] = math.sumprod(chances, gains) / sum(chances)
    return result


def selection_bias(gain_variance, symmetric):
    """True gain of each part when both arms have the same mean rate over all candidates."""
    result = {}
    for index in range(3):
        spread = DIFFICULTY_SPREADS[index]
        centre = fit_centre(CANDIDATE_RATES[index], spread, "candidates", 0)
        points = tuple(difficulty_points(centre, spread, "candidates", 0))
        if symmetric:
            shift_spread = fit_symmetric_spread(centre, spread, gain_variance)
            result[GROUPS[index]] = gain_after_selection(centre, spread, shift_spread, moved_share(index))
        else:
            shift, shift_spread = fit_shift(points, 0.0, gain_variance)
            result[GROUPS[index]] = {
                part: gain_moments(difficulty_points(centre, spread, part, moved_share(index)), shift, shift_spread)[0]
                for part in ("main", "regression")
            }
    result["all"] = {
        "main": sum(MAIN_TASKS[i] * result[GROUPS[i]]["main"] for i in range(3)) / 160,
        "regression": sum(REGRESSION_TASKS[i] * result[GROUPS[i]]["regression"] for i in range(3)) / 32,
    }
    return {name: {part: round(value, 4) for part, value in row.items()} for name, row in result.items()}


# ---------------------------------------------------------------- descriptive numbers


def descriptive_numbers(bare, atlas, seeds):
    """Count the numbers of the registration from the delivered runs of each task in both arms."""
    numbers = {
        "solved_bare": sum(a > 0 for a in bare),
        "solved_atlas": sum(b > 0 for b in atlas),
        "only_bare": sum(a > 0 and b == 0 for a, b in zip(bare, atlas)),
        "only_atlas": sum(b > 0 and a == 0 for a, b in zip(bare, atlas)),
        "each_time_bare": sum(a == seeds for a in bare),
        "each_time_atlas": sum(b == seeds for b in atlas),
    }
    for k in range(seeds + 1):
        numbers[f"delivered_{k}_bare"] = bare.count(k)
        numbers[f"delivered_{k}_atlas"] = atlas.count(k)
    return numbers


def expected_descriptive_numbers(gain, gain_variance, seeds):
    """Expected value of each descriptive number for the 160 main tasks, with the same gain in each group."""
    expected = {}
    for index, tasks in enumerate(MAIN_TASKS):
        table = joint_counts(index, "main", gain, gain_variance, seeds)
        for a in range(seeds + 1):
            for b in range(seeds + 1):
                for name, value in descriptive_numbers([a], [b], seeds).items():
                    expected[name] = expected.get(name, 0.0) + tasks * table[a][b] * value
    return {name: round(value, 1) for name, value in expected.items()}


# ---------------------------------------------------------------- cells


def uniform(gain):
    return (gain,) * 4


def gradient(gain):
    medium = gain * 160 / 190
    return 0.0, medium, 2 * medium, 2 * medium


def short_harm(loss):
    """The short tasks lose points, and the other groups gain so much that the mean gain is 10 points."""
    others = (0.10 * 160 + loss * 40) / 120
    return -loss, others, others, others


def rule_cells():
    cells = []
    for seeds in (3, 5):
        for gain in (0, 3, 5, 8, 10, 15):
            cells.append(Cell(f"uniform {gain}, {seeds} seeds", seeds, uniform(gain / 100)))
            if gain:
                cells.append(Cell(f"gradient {gain}, {seeds} seeds", seeds, gradient(gain / 100)))
        cells.append(session_stays_zero(seeds))
        for loss in (5, 10, 12):
            cells.append(Cell(f"short loses {loss}, {seeds} seeds", seeds, short_harm(loss / 100)))
        for gain in (0, 3, 10):
            name = f"ATLAS claims 10 more, uniform {gain}, {seeds} seeds"
            cells.append(Cell(name, seeds, uniform(gain / 100), claim_b=FAILED_CLAIM_RATE + 0.10))
        for variance in (0.0, 0.048):
            cells.append(Cell(f"variance {variance}, uniform 10, {seeds} seeds", seeds, uniform(0.10), variance))
            cells.append(Cell(f"variance {variance}, gradient 10, {seeds} seeds", seeds, gradient(0.10), variance))
    for claims, rise in ((0.65, 0.032), (FAILED_CLAIM_RATE, 0.0121)):
        name = f"mix shift from {round(100 * claims, 1)}, uniform 10, 5 seeds"
        cells.append(Cell(name, 5, uniform(0.10), claim_a=claims, claim_b=claims + rise))
    return cells


def revised_bare_rates(short_delivered):
    return (short_delivered / 80, *BARE_RATES[1:])


def session_stays_zero(seeds):
    """The other groups gain 10 points, and ATLAS delivers no session script."""
    return Cell(f"session stays 0, others 10, {seeds} seeds", seeds, (0.10, 0.10, 0.10, 0.0))


def decision_cells():
    """The cells behind the decision table of the final report."""
    used = (*CENTRAL_SETTINGS, "uniform 8", "short loses 10", "short loses 12")
    used += ("ATLAS claims 10 more, uniform 10", "variance 0.048, gradient 10", "mix shift", "session stays 0")
    return [cell for cell in rule_cells() if cell.name.startswith(used)]


def revised_split_cells():
    return [
        replace(
            cell,
            name=f"revised, short {delivered} of 80, {cell.name}",
            bare_rates=revised_bare_rates(delivered),
            regression_tasks=REVISED_REGRESSION_TASKS,
        )
        for delivered in REVISED_SHORT_DELIVERED
        for cell in decision_cells()
    ]


def shared_spread_cells():
    """The cells of the final report again, with its one spread for all groups and for the session scripts.

    Written after the first comparison, to test the cause of the mismatches.
    """
    gains_of_settings = (uniform(0.0), uniform(0.05), uniform(0.10), gradient(0.10))
    return [
        Cell(f"shared spread, {name}, {seeds} seeds", seeds, gains, shared_spread=True)
        for seeds in (3, 5)
        for name, gains in zip(CENTRAL_SETTINGS, gains_of_settings, strict=True)
    ]


def scaled(errors, factor):
    return tuple(factor * error for error in errors)


def with_lost_runs(errors, lost):
    """Errors, plus runs that an infrastructure fault took away for good."""
    return tuple(1 - (1 - error) * (1 - lost) for error in errors)


def error_scenarios():
    """Error rates of the bare arm and the ATLAS arm in each scenario."""
    return {
        "equal errors": (BARE_ERRORS, BARE_ERRORS),
        "ATLAS has half the errors": (BARE_ERRORS, scaled(BARE_ERRORS, 0.5)),
        "ATLAS has no errors": (BARE_ERRORS, NO_ERRORS),
        "ATLAS has twice the errors": (BARE_ERRORS, scaled(BARE_ERRORS, 2)),
        # A fault takes 10 % of the runs. A lost run has one repeat, so 1 % is lost for good.
        "faults, one repeat": (with_lost_runs(BARE_ERRORS, 0.01), with_lost_runs(BARE_ERRORS, 0.01)),
        "faults, no repeat": (with_lost_runs(BARE_ERRORS, 0.10), with_lost_runs(BARE_ERRORS, 0.10)),
    }


def error_cells():
    """The gain is the gain of the delivered work. Fewer or more errors come on top of it."""
    bare_without_errors = tuple(rate / (1 - error) for rate, error in zip(BARE_RATES, BARE_ERRORS))
    cells = []
    for seeds in (3, 5):
        for gain in (0, 10):
            gains = tuple(gain / 100 / (1 - error) for error in BARE_ERRORS)
            for scenario, (errors_a, errors_b) in error_scenarios().items():
                cells.append(
                    Cell(
                        f"{scenario}, uniform {gain}, {seeds} seeds",
                        seeds,
                        gains,
                        bare_rates=bare_without_errors,
                        # 52 of the 189 failed runs without an error claim completion.
                        claim_a=52 / 189,
                        claim_b=52 / 189,
                        errors_a=errors_a,
                        errors_b=errors_b,
                    )
                )
    return cells


def missing_run_cells():
    """Runs that are lost for good: by chance in both arms, or only in one arm."""
    lost = (0.05,) * 4
    cells = []
    for seeds in (3, 5):
        for gain in (0, 10):
            for name, errors_a, errors_b in (
                ("5 % lost in both arms", lost, lost),
                ("5 % lost in bare only", lost, NO_ERRORS),
                ("5 % lost in ATLAS only", NO_ERRORS, lost),
            ):
                label = f"{name}, uniform {gain}, {seeds} seeds"
                cells.append(Cell(label, seeds, uniform(gain / 100), errors_a=errors_a, errors_b=errors_b))
    return cells


def concentrated_setting(total_gain, loss):
    """Part of the not easy tasks that must get the full gain for this total gain, and the easy tasks."""
    possible = easy_main = easy_regression = 0.0
    for index in range(3):
        share = moved_share(index)
        spread = DIFFICULTY_SPREADS[index]
        centre = fit_centre(BARE_RATES[index], spread, "main", share)
        for logit, weight in difficulty_points(centre, spread, "regression", share, FINE_POINTS):
            easy_regression += REGRESSION_TASKS[index] * weight * (logistic(logit) >= EASY_RATE)
        for logit, weight in difficulty_points(centre, spread, "main", share, FINE_POINTS):
            rate = logistic(logit)
            if rate >= EASY_RATE:
                easy_main += MAIN_TASKS[index] * weight
            else:
                possible += MAIN_TASKS[index] * weight * (CONCENTRATED_RATE - rate)
    possible += MAIN_TASKS[3] * CONCENTRATED_RATE
    part = (160 * total_gain + easy_main * loss) / possible
    return part, easy_main, easy_regression


def concentrated_cells():
    cells = []
    for seeds in (3, 5):
        for gain in (5, 10):
            for loss in (10, 20):
                part, _, _ = concentrated_setting(gain / 100, loss / 100)
                name = f"concentrated {gain}, easy tasks lose {loss}, {seeds} seeds"
                cells.append(Cell(name, seeds, uniform(gain / 100), concentrated=(part, loss / 100)))
    return cells


def coverage_cells():
    return [cell for cell in rule_cells() if cell.name.startswith(CENTRAL_SETTINGS)]


# ---------------------------------------------------------------- comparison and output


def old_cell_names():
    """Name of each cell of this check, and the name of the same cell in the data of the final report."""
    names = {}
    for seeds in (3, 5):
        for gain in (0, 5, 8, 10):
            names[f"uniform {gain}, {seeds} seeds"] = f"design | 160 tasks, {seeds} seeds, reg 32 | uniform | {gain}"
            if gain:
                names[f"gradient {gain}, {seeds} seeds"] = f"design | 160 tasks, {seeds} seeds, reg 32 | gradient | {gain}"
        names[f"session stays 0, others 10, {seeds} seeds"] = f"lh | {seeds}s | session_zero_50gain | 10"
        for loss in (5, 10, 12):
            names[f"short loses {loss}, {seeds} seeds"] = f"short_harm | {seeds}s | short -{loss} | overall 10"
        for shape in ("uniform", "gradient"):
            names[f"variance 0.0, {shape} 10, {seeds} seeds"] = f"sens | {seeds}s | gv_0 | {shape} | 10"
            names[f"variance 0.048, {shape} 10, {seeds} seeds"] = f"sens | {seeds}s | gv_048 | {shape} | 10"
        for gain in (0, 10):
            new = f"ATLAS claims 10 more, uniform {gain}, {seeds} seeds"
            names[new] = f"cond_v | {seeds}s | gf1612_0245 | worse_10pt | {gain}"
    names["mix shift from 24.5, uniform 10, 5 seeds"] = "cond_v | 5s | gf1612_0245 | mix_shift | 10"
    names["mix shift from 65.0, uniform 10, 5 seeds"] = "cond_v | 5s | dev_065 | mix_shift | 10"
    return names


# Name of each rate here, and its name in the data of the final report.
OLD_RATE_NAMES = {
    "i": "i",
    "ii": "ii",
    "iii_interval": "iii_sec77",
    "iii_minus_5": "iii_pt5",
    "iii_minus_10": "iii_d5",
    "iv": "iv",
    "v_present": "v_b",
    "v_two_part": "v_two_part",
    "stop_plug_in": "stop_plugin",
    "stop_10": "stop_10pt",
    "lost_win_plug_in": "lost_plugin",
    "lost_win_10": "lost_10pt",
    "complete_present_plug_in": "complete_present",
    "complete_present": "complete_present_10pt",
    "complete_without_v": "complete_no_v_10pt",
    "complete_two_part": "complete_twopart_sec77",
    "complete_two_part_minus_5": "complete_twopart_pt5",
    "complete_two_part_minus_10": "complete_twopart_d5",
    "long_gain": "lh_ungated",
    "i_or_long_gain": "fwer_i_or_lh",
}


def mean_over_tasks_and_over_strata(values):
    """Two ways to combine the four groups: each task counts the same, or each stratum counts the same."""
    short, medium, long_one_message, session = values
    long_stratum = (50 * long_one_message + 20 * session) / 70
    over_tasks = (40 * short + 50 * medium + 70 * long_stratum) / 160
    return {"over_tasks": round(over_tasks, 4), "over_strata": round((short + medium + long_stratum) / 3, 4)}


def revised_cost(seeds):
    """One short regression task leaves. Each of its runs takes 5.52 minutes at home, plus 10 % reserve."""
    runs = 2 * seeds
    return {"fewer_runs": runs, "fewer_home_hours": round(runs * 5.52 / 60 * 1.1, 2)}


def second_draw_of_the_final_report():
    """Settings that the final report calculated two times with other random numbers: the second values."""
    old_cells = json.loads(OLD_RESULTS.read_text())["cells"]
    return {
        f"{shape} {gain}, {seeds} seeds": {
            rate: old_cells[f"sens | {seeds}s | gv_012 | {shape} | {gain}"]["rates"][old_rate]
            for rate, old_rate in OLD_RATE_NAMES.items()
        }
        for seeds in (3, 5)
        for shape, gain in (("uniform", 0), ("uniform", 5), ("uniform", 10), ("gradient", 5), ("gradient", 10))
    }


def compare(new_cells):
    """The old value, the new value and the difference of each rate that both calculations have."""
    old_cells = json.loads(OLD_RESULTS.read_text())["cells"]
    rows = []
    for new_name, old_name in old_cell_names().items():
        for rate, old_rate in OLD_RATE_NAMES.items():
            if old_rate not in old_cells[old_name]["rates"]:
                continue
            old = old_cells[old_name]["rates"][old_rate]
            new = new_cells[new_name][rate]
            rows.append({"cell": new_name, "rate": rate, "old": old, "new": new, "difference": round(new - old, 4)})
    return rows


def main():
    cells = rule_cells() + revised_split_cells() + shared_spread_cells() + error_cells() + missing_run_cells() + concentrated_cells()
    unit_cells = [cell for cell in rule_cells() if cell.name in ("uniform 0, 3 seeds", "uniform 0, 5 seeds")]
    with Pool(WORKERS) as pool:
        # The results keep the order of the cells, and each cell has its own random seed.
        simulated = dict(zip([cell.name for cell in cells], pool.map(simulate, cells, chunksize=1)))
        covered = dict(zip([cell.name for cell in coverage_cells()], pool.map(coverage, coverage_cells(), chunksize=1)))
        units = dict(zip([cell.name for cell in unit_cells], pool.map(unit_checks, unit_cells, chunksize=1)))

    comparison = compare(simulated)
    regression = {
        f"gain {gain}, variance {variance}, {seeds} seeds": exact_regression(gain / 100, variance, seeds)
        for seeds in (3, 5)
        for variance in (0.0, 0.012, 0.048)
        for gain in (0, 3, 5, 8, 10, 15)
    }
    revised_regression = {
        f"short {delivered} of 80, gain {gain}, variance {variance}, {seeds} seeds": exact_regression(
            gain / 100, variance, seeds, revised_bare_rates(delivered), REVISED_REGRESSION_TASKS
        )
        for delivered in REVISED_SHORT_DELIVERED
        for seeds in (3, 5)
        for variance in (0.012, 0.048)
        for gain in (0, 5, 10)
    }
    descriptive = {
        f"gain {gain}, variance {variance}, {seeds} seeds": expected_descriptive_numbers(gain / 100, variance, seeds)
        for seeds in (3, 5)
        for gain, variance in ((0, 0.0), (0, 0.012), (5, 0.012), (10, 0.012))
    }
    concentrated = {}
    for gain in (5, 10):
        for loss in (10, 20):
            part, easy_main, easy_regression = concentrated_setting(gain / 100, loss / 100)
            concentrated[f"gain {gain}, loss {loss}"] = {
                "part_with_full_gain": round(part, 4),
                "easy_main_tasks": round(easy_main, 1),
                "easy_regression_tasks": round(easy_regression, 1),
            }
    results = {
        "rounds": ROUNDS,
        "coverage_rounds": COVERAGE_ROUNDS,
        "largest_error": round(math.sqrt(0.25 / ROUNDS), 4),
        "cells": simulated,
        "coverage": covered,
        "units": units,
        "exact_regression": regression,
        "revised_exact_regression": revised_regression,
        "selection_bias": {
            f"{model}, variance {variance}": selection_bias(variance, symmetric=model == "symmetric")
            for model in ("symmetric", "only ATLAS varies")
            for variance in (0.012, 0.048)
        },
        "descriptive": descriptive,
        "concentrated": concentrated,
        "aggregation": {
            "bare rate": mean_over_tasks_and_over_strata(BARE_RATES),
            "uniform gain 10": mean_over_tasks_and_over_strata(uniform(0.10)),
            "gradient gain 10": mean_over_tasks_and_over_strata(gradient(0.10)),
        },
        "revised_cost": {f"{seeds} seeds": revised_cost(seeds) for seeds in (3, 5)},
        "comparison": comparison,
        "second_draw": second_draw_of_the_final_report(),
        "mismatches": [row for row in comparison if abs(row["difference"]) > 0.03],
    }
    Path(sys.argv[1]).write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
