"""Calculate how often the proof run of ATLAS 4.0 passes its rule when the true gain is known.

docs/reports/4.0/proof-run-power.md defines each term and holds the result. Every gain here is a scenario, not a forecast.

The method: the model of a task gives the exact probability of each possible outcome of that task. An outcome is the
number of delivered runs and of false completions in both arms. One simulated proof run then draws one outcome for each
task and applies the pass rule.

Usage:
  python3 scripts/research/proof_run_power.py OUTPUT.json        write the data file, print the tables
  python3 scripts/research/proof_run_power.py --totals ROUND ARM SEED...   print the totals of a stored round
"""
import json
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import cache
from itertools import accumulate, product
from math import comb, exp, log, sqrt
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import delivered, read_jsonl

# ---- The inputs. The report gives the source of each one. ----

# Tasks by the number of their delivered runs of the bare arm: the first number is the tasks with no delivered run.
BARE_HISTOGRAMS = {
    "Integrated round, bare arm, 4 seeds": [6, 10, 9, 11, 23],
    "Evidence chain round, bare arm, 5 seeds": [12, 4, 4, 6, 10, 24],
    "First calibration, short tasks, 2 seeds": [23, 20, 12],
}
SPREAD_LOW, SPREAD, SPREAD_HIGH = 1.3, 2.0, 3.4  # Difficulty between tasks, on the logit scale: the three fits.
# The variance of the true gain between tasks: 0, the integrated round, and the highest upper limit of a round.
GAIN_VARIANCE_LOW, GAIN_VARIANCE, GAIN_VARIANCE_HIGH = 0.0, 0.012, 0.048
CLAIM_RATE_LOW, CLAIM_RATE, CLAIM_RATE_HIGH = 0.05, 0.65, 0.85  # Of the failed runs. This is a proxy.
CLAIM_SPREAD = 4.0  # The claim tendency between tasks, on the logit scale. Both arms share it.

ONE_MESSAGE, SESSION_SCRIPT = "long, one message", "session script"  # The two groups of the long stratum.
# The groups of the main set: tasks of the present design, candidates, and spare places for the regression group.
GROUPS = {"short": (40, 55, 15), "medium": (50, 60, 10), ONE_MESSAGE: (50, 60, 10), SESSION_SCRIPT: (20, 25, 5)}
STRATUM = {"short": "short", "medium": "medium", ONE_MESSAGE: "long", SESSION_SCRIPT: "long"}
STRATA = ("short", "medium", "long")
REGRESSION_MIX = {12: (12, 0, 0), 30: (15, 10, 5), 60: (30, 20, 10)}  # Tasks from the strata short, medium and long.
PRESENT_TASKS = 160
LOOKS = (55 / 160, 110 / 160)  # The looks as a part of the main set.

GAINS = (0, 3, 5, 6, 7, 8, 9, 10, 12)  # Points.
BARE_RATES = (20, 30, 40, 50, 60)  # Percent of the main-set runs.

MINUTES = {"short": 5.35, "medium": 8.03, ONE_MESSAGE: 12.50, SESSION_SCRIPT: 13.37}  # One run, home card.
OVERHEAD, RESERVE = 1.199, 1.10
CARD_SPEED = 1.68  # The rented RTX 5070 Ti against the home card: the lower measured ratio.
PRICE_LOW, PRICE_HIGH = 0.2278, 0.30  # Dollars for each hour.
SPENT, SPEND_LIMIT, PUBLIC_BENCHMARKS = 63.94, 200.0, 18.28  # Dollars.

RUNS = 5_000  # Simulated proof runs of each cell. The simulation error of a rate is then 0.0071 or less.
BOOTSTRAP_RUNS, BOOTSTRAP_DRAWS = 1_000, 1_000
Z = 1.96


# ---- The model of one task. ----

def logistic(x):
    return 1 / (1 + exp(-x))


def normal_grid(points):
    """Points of a standard normal distribution between -5 and 5, with weights that sum to 1."""
    values = [-5 + 10 * i / (points - 1) for i in range(points)]
    weights = [exp(-v * v / 2) for v in values]
    return [(v, w / sum(weights)) for v, w in zip(values, weights)]


DIFFICULTY_GRID, GAIN_GRID, CLAIM_GRID = normal_grid(61), normal_grid(15), normal_grid(61)


def solve(function, target, low=-40.0, high=40.0):
    """The x at which a rising function has the target value."""
    for _ in range(50):
        middle = (low + high) / 2
        if function(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def binomial(successes, runs, p):
    return comb(runs, successes) * p ** successes * (1 - p) ** (runs - successes)


@dataclass(frozen=True)
class Case:
    """One design with one scenario. Rates and gains are in points of 100."""
    name: str
    gain: tuple = (10, 10, 10, 10)  # The true gain of each group, in the order of GROUPS.
    bare: tuple = (40, 40, 40, 40)  # The bare rate of each group in the main set.
    tasks: int = PRESENT_TASKS
    seeds: int = 3
    regression: int = 12
    regression_gains: bool = True  # False: ATLAS does not help in the regression group.
    spread: float = SPREAD
    gain_variance: float = GAIN_VARIANCE
    claim_a: float = CLAIM_RATE
    claim_b: float = CLAIM_RATE
    claim_spread: float = CLAIM_SPREAD


def selection(centre, spread, candidates, places):
    """The calibration: the tasks with 2 of 2 bare deliveries go to the regression group, up to its places.

    Returns the expected regression tasks, and (bare rate, weight in the main set, weight in the regression group).
    """
    rates = [(logistic(centre + spread * z), w) for z, w in DIFFICULTY_GRID]
    both = sum(w * p * p for p, w in rates)
    moved = sum(min(k, places) * binomial(k, candidates, both) for k in range(candidates + 1))
    share_moved = moved / (candidates * both)
    stay = sum(w * (1 - share_moved * p * p) for p, w in rates)
    return moved, [(p, w * (1 - share_moved * p * p) / stay, w * p * p / both) for p, w in rates]


def main_rate(centre, spread, candidates, places):
    _, rates = selection(centre, spread, candidates, places)
    return sum(p * w for p, w, _ in rates)


def shifted(p, shift):
    """The rate p after a shift on the logit scale."""
    return logistic(log(p / (1 - p)) + shift)


@cache
def gain_spread(variance):
    """The spread of the gain on the logit scale that gives this variance of the gain in the integrated round."""
    if variance == 0:
        return 0.0
    bare = [(logistic(1.0 + 2.0 * z), w) for z, w in DIFFICULTY_GRID]  # The fit of the bare arm of that round.

    def variance_at(spread):
        gains = [(shifted(p, 0.8 + spread * z) - p, w * v) for p, w in bare for z, v in GAIN_GRID]  # A gain near 11 points.
        mean = sum(g * w for g, w in gains)
        return sum((g - mean) ** 2 * w for g, w in gains)

    return solve(variance_at, variance, 0.0, 5.0)


@cache
def claim_centre(rate, spread):
    """The centre of the claim tendency that gives this mean claim rate."""
    return solve(lambda m: sum(w * logistic(m + spread * z) for z, w in CLAIM_GRID), rate)


def claim_outcomes(case, failed_a, failed_b):
    """The probability of (claims in arm A, claims in arm B) for a task with these failed runs."""
    centre_a, centre_b = claim_centre(case.claim_a, case.claim_spread), claim_centre(case.claim_b, case.claim_spread)
    chance = Counter()
    for z, w in CLAIM_GRID:
        rate_a, rate_b = logistic(centre_a + case.claim_spread * z), logistic(centre_b + case.claim_spread * z)
        for a, b in product(range(failed_a + 1), range(failed_b + 1)):
            chance[a, b] += w * binomial(a, failed_a, rate_a) * binomial(b, failed_b, rate_b)
    return chance


def delivery_outcomes(rates, shift, spread, seeds):
    """The probability of (delivered runs in arm A, in arm B) for one task. rates holds (bare rate, weight)."""
    chance = Counter()
    for p, w in rates:
        in_a = [binomial(k, seeds, p) for k in range(seeds + 1)]
        in_b = [0.0] * (seeds + 1)
        for z, v in GAIN_GRID:
            q = shifted(p, shift + spread * z)
            for k in range(seeds + 1):
                in_b[k] += v * binomial(k, seeds, q)
        for a, b in product(range(seeds + 1), repeat=2):
            chance[a, b] += w * in_a[a] * in_b[b]
    return chance


@dataclass
class Group:
    """What the simulation needs to draw the tasks of one group."""
    stratum: str
    tasks: int
    outcomes: list  # (delivered A, delivered B, claims A, claims B)
    cumulative_weights: list
    regression_differences: list  # Delivered runs of arm B less those of arm A, for one regression task.
    regression_cumulative_weights: list


def build_group(case, name, bare, gain):
    tasks, candidates, places = GROUPS[name]
    centre = solve(lambda c: main_rate(c, case.spread, candidates, places), bare / 100)
    _, rates = selection(centre, case.spread, candidates, places)
    main = [(p, w) for p, w, _ in rates]
    spread = gain_spread(case.gain_variance)

    def mean_gain(shift):
        return sum(w * v * (shifted(p, shift + spread * z) - p) for p, w in main for z, v in GAIN_GRID)

    shift = solve(mean_gain, gain / 100, -20.0, 20.0)
    outcomes, weights = [], []
    for (a, b), chance in delivery_outcomes(main, shift, spread, case.seeds).items():
        for (claims_a, claims_b), claim_chance in claim_outcomes(case, case.seeds - a, case.seeds - b).items():
            outcomes.append((a, b, claims_a, claims_b))
            weights.append(chance * claim_chance)
    no_gain = solve(mean_gain, 0.0, -20.0, 20.0)
    regression = delivery_outcomes([(p, r) for p, _, r in rates], shift if case.regression_gains else no_gain,
                                   spread, case.seeds)
    return Group(STRATUM[name], round(tasks * case.tasks / PRESENT_TASKS), outcomes, list(accumulate(weights)),
                 [b - a for a, b in regression], list(accumulate(regression.values())))


# ---- One simulated proof run and the pass rule. ----

def normal_interval(differences):
    """The 95 % interval of the mean. It stands for the percentile bootstrap, which is too slow for all cells."""
    n = len(differences)
    mean = sum(differences) / n
    half = Z * sqrt(max(0.0, sum(d * d for d in differences) / n - mean * mean) / n)
    return mean - half, mean + half


def bootstrap_interval(differences, rng):
    """The percentile bootstrap over tasks, with the positions of middle_95() of level_1_against_bare.py."""
    n = len(differences)
    means = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(BOOTSTRAP_DRAWS))
    return means[int(0.025 * BOOTSTRAP_DRAWS)], means[int(0.975 * BOOTSTRAP_DRAWS) - 1]


def gain_is_five_points(difference, runs):
    """difference is the delivered runs of arm B less those of arm A. runs is the runs of one arm."""
    return 20 * difference >= runs


def loss_is_at_most_five_points(difference, runs):
    return 20 * difference >= -runs


def false_completion_not_higher(claims_a, failed_a, claims_b, failed_b):
    """Compare claims_b / failed_b with claims_a / failed_a. An arm with no failed run has the rate 0."""
    return claims_b * max(failed_a, 1) <= claims_a * max(failed_b, 1)


def conditional_power(differences, tasks, future_gain=None):
    """The probability that conditions (i) and (ii) hold after all tasks, given the tasks up to this look.

    The later tasks have the mean of the tasks up to now, or future_gain when it is given.
    """
    n = len(differences)
    mean = sum(differences) / n
    deviation = sqrt(max(0.0, sum(d * d for d in differences) / n - mean * mean))
    needed = max(0.05, Z * deviation / sqrt(tasks))
    expected = (n * mean + (tasks - n) * (mean if future_gain is None else future_gain)) / tasks
    error = deviation * sqrt(tasks - n) / tasks
    if error == 0:
        return float(expected >= needed)
    return NormalDist().cdf((expected - needed) / error)


def stops(differences, looks, tasks, future_gain=None):
    """True when a look finds a conditional power below 10 %. looks holds the tasks of each stratum up to each look."""
    for counts in looks:
        seen = [d for stratum, count in counts.items() for d in differences[stratum][:count]]
        if conditional_power(seen, tasks, future_gain) < 0.10:
            return True
    return False


# ---- Condition (v) with other rates and other forms. The present rule and the published cells do not use this part. ----

def draw_declared(outcomes, rates, rng):
    """For each task, the delivered runs in arm A and in arm B whose last reply declares success."""
    return [[sum(rng.random() < rate for _ in range(count)) for count, rate in zip(outcome[:2], rates)]
            for outcome in outcomes]


def other_conditions(outcomes, declared, seeds):
    """The result of each form of condition (v), for each denominator of the false-completion rate."""
    denominators = {
        "all runs": [(seeds, seeds) for _ in outcomes],
        "failed runs": [(seeds - o[0], seeds - o[1]) for o in outcomes],
        "declared successes": [(o[2] + d[0], o[3] + d[1]) for o, d in zip(outcomes, declared)],
    }
    false_a, false_b = sum(o[2] for o in outcomes), sum(o[3] for o in outcomes)
    result = {}
    for measure, tasks in denominators.items():
        total_a, total_b = (max(sum(column), 1) for column in zip(*tasks))
        rate_a, rate_b = false_a / total_a, false_b / total_b
        # The interval of a difference of two ratios: the linear effect of each task on the difference.
        effects = [len(tasks) * ((o[3] - rate_b * b) / total_b - (o[2] - rate_a * a) / total_a)
                   for o, (a, b) in zip(outcomes, tasks)]
        low, high = (rate_b - rate_a + end for end in normal_interval(effects))
        result |= {
            f"{measure} | not higher": false_completion_not_higher(false_a, total_a, false_b, total_b),
            # In whole numbers, because a rounding error would reject a difference of exactly 5 points.
            f"{measure} | at most 5 points higher":
                20 * (false_b * total_a - false_a * total_b) <= total_a * total_b,
            f"{measure} | not shown higher": low <= 0,
            f"{measure} | shown less than 10 points higher": high < 0.10,
            f"{measure} | shown less than 5 points higher": high < 0.05,
        }
    result["both parts"] = (result["declared successes | not higher"]
                            and result["failed runs | shown less than 10 points higher"])
    return result


# The names of three results that the tables also use.
STOP_10_POINTS, WITHOUT_V, LONG_CLAIM = "stop, 10 points", "complete without v", "long claim"


def simulate(case, runs=RUNS, bootstrap=False, declared_rates=None):
    """The rate of each condition over many simulated proof runs. The random seed is the case itself.

    declared_rates gives the part of the delivered runs that declare success, in arm A and in arm B.
    With it, the result also has each form of other_conditions(), alone (v) and in the complete rule.
    """
    rng = random.Random(repr(case))
    declared_rng = random.Random("declared" + repr(case))  # Its own source, so the other draws do not change.
    bootstrap_rng = random.Random("bootstrap" + repr(case))  # Its own source, so both intervals see the same runs.
    groups = [build_group(case, name, bare, gain) for name, bare, gain in zip(GROUPS, case.bare, case.gain)]
    main_tasks = sum(g.tasks for g in groups)
    sizes = {s: sum(g.tasks for g in groups if g.stratum == s) for s in STRATA}
    looks = [{s: round(size * part) for s, size in sizes.items()} for part in LOOKS]
    regression = [(next(g for g in groups if g.stratum == s), count)
                  for s, count in zip(STRATA, REGRESSION_MIX[case.regression]) if count]
    held, gains = Counter(), 0.0
    for _ in range(runs):
        outcomes = {s: [] for s in STRATA}
        for g in groups:
            outcomes[g.stratum] += rng.choices(g.outcomes, cum_weights=g.cumulative_weights, k=g.tasks)
        rng.shuffle(outcomes["long"])  # This stratum has two groups. The order inside a stratum is random.
        differences = {s: [(o[1] - o[0]) / case.seeds for o in outcomes[s]] for s in STRATA}
        everything = [d for s in STRATA for d in differences[s]]
        interval = (lambda values: bootstrap_interval(values, bootstrap_rng)) if bootstrap else normal_interval

        total = [sum(column) for column in zip(*(o for s in STRATA for o in outcomes[s]))]
        run_count = main_tasks * case.seeds
        regression_difference = sum(
            sum(rng.choices(g.regression_differences, cum_weights=g.regression_cumulative_weights, k=count))
            for g, count in regression)
        lower = {s: interval(differences[s])[0] for s in STRATA}

        result = {"i": interval(everything)[0] > 0, "ii": gain_is_five_points(total[1] - total[0], run_count)}
        result |= {f"iii {s}": lower[s] > -0.10 for s in STRATA}
        result["iii"] = all(result[f"iii {s}"] for s in STRATA)
        result["iv"] = loss_is_at_most_five_points(regression_difference, case.regression * case.seeds)
        result["v"] = false_completion_not_higher(total[2], run_count - total[0], total[3], run_count - total[1])
        all_but_v = result["i"] and result["ii"] and result["iii"] and result["iv"]
        result["stop"] = stops(differences, looks, main_tasks)
        result[STOP_10_POINTS] = stops(differences, looks, main_tasks, future_gain=0.10)
        result["complete"] = all_but_v and result["v"] and not result["stop"]
        result[WITHOUT_V] = all_but_v and not result["stop"]
        result["lost to a stop"] = all_but_v and result["v"] and result["stop"]
        result["lost to a stop, 10 points"] = all_but_v and result["v"] and result[STOP_10_POINTS]
        result[LONG_CLAIM] = lower["long"] > 0
        if declared_rates:
            drawn = [o for s in STRATA for o in outcomes[s]]
            others = other_conditions(drawn, draw_declared(drawn, declared_rates, declared_rng), case.seeds)
            result |= {f"v | {name}": value for name, value in others.items()}
            result |= {f"complete | {name}": value and result[WITHOUT_V] for name, value in others.items()}
        held.update(name for name, value in result.items() if value)
        gains += (total[1] - total[0]) / run_count
    rates = {name: held[name] / runs for name in result}
    return {"case": asdict(case), "simulated_runs": runs, "mean_measured_gain": round(100 * gains / runs, 2), "rates": rates,
            "largest_error": round(max(sqrt(r * (1 - r) / runs) for r in rates.values()), 4)}


# ---- The cells. ----

def same(value):
    return (value,) * len(GROUPS)


DESIGNS = {  # Main-set tasks, seeds, regression tasks.
    "Present: 160 tasks, 3 seeds, regression 12": (160, 3, 12),
    "Regression 30": (160, 3, 30),
    "Regression 60": (160, 3, 60),
    "240 tasks": (240, 3, 12),
    "320 tasks": (320, 3, 12),
    "5 seeds": (160, 5, 12),
    "5 seeds, regression 30": (160, 5, 30),
    "240 tasks, regression 30": (240, 3, 30),
    "320 tasks, 5 seeds, regression 60": (320, 5, 60),
}
PRESENT = Case("present")
MIXED_BARE_RATES = (35, 55, 45, 1)  # Assumed: no session script delivered in the trials. The mean is 40.
SCENARIOS = {  # Each scenario changes these fields of the present design. scenario_gain() has the gains.
    "Difficulty spread low": {"spread": SPREAD_LOW},
    "Difficulty spread high": {"spread": SPREAD_HIGH},
    "Gain spread zero": {"gain_variance": GAIN_VARIANCE_LOW},
    "Gain spread high": {"gain_variance": GAIN_VARIANCE_HIGH},
    "Claim rate low in both arms": {"claim_a": CLAIM_RATE_LOW, "claim_b": CLAIM_RATE_LOW},
    "Claim rate high in both arms": {"claim_a": CLAIM_RATE_HIGH, "claim_b": CLAIM_RATE_HIGH},
    "Claim rate 10 points higher with ATLAS": {"claim_b": CLAIM_RATE + 0.10},
    "Claim rate 10 points lower with ATLAS": {"claim_b": CLAIM_RATE - 0.10},
    "Claim rate 3 points lower with ATLAS": {"claim_b": CLAIM_RATE - 0.03},
    "Claims with no spread between tasks": {"claim_spread": 0.0},
    "No gain in the regression group": {"regression_gains": False},
    "Gain only in the long stratum": {},
    "Loss of 5 points in the short stratum": {},
    "Session scripts almost never delivered": {"bare": MIXED_BARE_RATES},
}
SCENARIO_GAINS = (0, 5, 8, 10, 12)
# The recommendation is a choice between these designs. Does the choice change with the spreads?
CHOICES = ("Regression 30", "5 seeds, regression 30", "240 tasks, regression 30")
CHOICE_SCENARIOS = ("Difficulty spread low", "Difficulty spread high", "Gain spread high")
CHOICE_GAINS = (5, 8, 10)


def scenario_gain(scenario, gain):
    """The gain of each group, so that the gain over all 160 tasks of the main set is `gain`."""
    if scenario == "Gain only in the long stratum":
        return 0, 0, gain * 160 / 70, gain * 160 / 70
    if scenario == "Loss of 5 points in the short stratum":
        others = (160 * gain + 40 * 5) / 120
        return -5, others, others, others
    if scenario == "Session scripts almost never delivered":
        others = gain * 160 / 140
        return others, others, others, 0
    return same(gain)


def all_cells():
    """The name of each cell and its case."""
    cells = {}
    for (design, (tasks, seeds, regression)), g in product(DESIGNS.items(), GAINS):
        cells[f"design | {design} | {g}"] = replace(
            PRESENT, name=design, tasks=tasks, seeds=seeds, regression=regression, gain=same(g))
    for bare, g in product(BARE_RATES, GAINS):
        cells[f"bare | {bare} | {g}"] = replace(PRESENT, name=f"bare {bare}", bare=same(bare), gain=same(g))
    for (scenario, changes), g in product(SCENARIOS.items(), SCENARIO_GAINS):
        cells[f"scenario | {scenario} | {g}"] = replace(PRESENT, name=scenario, gain=scenario_gain(scenario, g), **changes)
    for design, scenario, g in product(CHOICES, CHOICE_SCENARIOS, CHOICE_GAINS):
        tasks, seeds, regression = DESIGNS[design]
        cells[f"choice | {design} | {scenario} | {g}"] = replace(
            PRESENT, name=f"{design}, {scenario}", tasks=tasks, seeds=seeds, regression=regression, gain=same(g),
            **SCENARIOS[scenario])
    cells["long | 15"] = replace(PRESENT, name="long 15", gain=same(15))
    return cells


def simple_model(shift):
    """Condition (i) with the assumptions of the present power numbers (Part 7, section 7.7).

    There is no selection and no spread of the gain. The difficulty has the mean -0.4 and the spread 1.2.
    """
    rates = [(logistic(-0.4 + 1.2 * z), w) for z, w in DIFFICULTY_GRID]
    outcomes = delivery_outcomes(rates, shift, 0.0, 3)
    values = [(b - a) / 3 for a, b in outcomes]
    rng = random.Random(f"simple {shift}")
    passed = sum(normal_interval(rng.choices(values, list(outcomes.values()), k=160))[0] > 0 for _ in range(RUNS))
    true_gain = sum(w * (shifted(p, shift) - p) for p, w in rates)
    return {"shift": shift, "true_gain": round(100 * true_gain, 2), "above_zero": passed / RUNS}


def compare_with_bootstrap(gain):
    """The two intervals on cells with the same design. The bootstrap cell has fewer runs."""
    case = replace(PRESENT, name="present", gain=same(gain))
    return {"gain": gain, "normal": simulate(case, BOOTSTRAP_RUNS)["rates"],
            "bootstrap": simulate(case, BOOTSTRAP_RUNS, bootstrap=True)["rates"]}


# ---- The fits, the selection and the cost. ----

def fit_difficulty(histogram):
    """The spread of the difficulty with the highest likelihood, and its 95 % likelihood interval."""
    seeds = len(histogram) - 1
    best = {}
    for spread in (i / 10 for i in range(2, 61)):
        likelihoods = []
        for centre in (i / 10 for i in range(-40, 61)):
            rates = [(logistic(centre + spread * z), w) for z, w in DIFFICULTY_GRID]
            likelihoods.append(sum(tasks * log(sum(w * binomial(k, seeds, p) for p, w in rates))
                                   for k, tasks in enumerate(histogram)))
        best[spread] = max(likelihoods)
    top = max(best.values())
    inside = [spread for spread, value in best.items() if top - value < 1.92]
    return {"spread": max(best, key=best.get), "low": min(inside), "high": max(inside)}


def selection_effect(candidate_rate):
    """The effect of the calibration on the bare rates, when all candidates have this mean bare rate."""
    centre = solve(lambda c: sum(w * logistic(c + SPREAD * z) for z, w in DIFFICULTY_GRID), candidate_rate / 100)
    moved, main = 0.0, 0.0
    for tasks, candidates, places in GROUPS.values():
        expected, rates = selection(centre, SPREAD, candidates, places)
        moved += expected
        main += tasks * sum(p * w for p, w, _ in rates) / PRESENT_TASKS
    regression = sum(p * r for p, _, r in rates)  # The places change how many tasks move, not which ones.
    return {"candidates": candidate_rate, "main_set": round(100 * main, 1), "regression_group": round(100 * regression, 1),
            "regression_tasks": round(moved, 1)}


def cost(tasks, seeds, regression):
    """Hours and dollars of one design, with the reserve of 10 %. Each run counts its overhead."""
    hours_of_a_run = {name: minutes * OVERHEAD * RESERVE / 60 for name, minutes in MINUTES.items()}
    main = sum(count * tasks / PRESENT_TASKS * hours_of_a_run[name] for name, (count, _, _) in GROUPS.items())
    easy = sum(count * hours_of_a_run[name] for name, count in zip(GROUPS, REGRESSION_MIX[regression]))
    hours = (main + easy) * seeds * 2

    # New candidates: the pool grows with the main set. A larger regression group also needs more easy tasks.
    pool = sum(candidates for _, candidates, _ in GROUPS.values())
    centre = solve(lambda c: main_rate(c, SPREAD, 55, 15), 0.40)
    easy_share = sum(w * logistic(centre + SPREAD * z) ** 2 for z, w in DIFFICULTY_GRID)
    easy_tasks = sum(selection(centre, SPREAD, candidates, places)[0] for _, candidates, places in GROUPS.values())
    larger = tasks / PRESENT_TASKS
    new = pool * (larger - 1) + max(0.0, regression - easy_tasks * larger) / easy_share
    calibration = 2 * new * sum(c * hours_of_a_run[name] for name, (_, c, _) in GROUPS.items()) / pool
    rented = hours / CARD_SPEED
    return {"home_hours": round(hours, 1), "rented_hours": round(rented, 1),
            "dollars_low": round(rented * PRICE_LOW, 2), "dollars_high": round(rented * PRICE_HIGH, 2),
            "total_dollars_high": round(SPENT + PUBLIC_BENCHMARKS + rented * PRICE_HIGH, 2),
            "new_candidates": round(new), "calibration_hours": round(calibration, 1)}


# ---- The totals of a stored round. ----

def runs_by_task(path, seeds):
    tasks = defaultdict(list)
    for row in read_jsonl(path, "rows of the round"):
        if row["seed"] in seeds:
            tasks[row["task"]].append(row)
    return tasks


def gain_variance(pairs, seeds):
    """The variance of the true gain between tasks: the variance of the differences less the noise of the seeds."""
    rates = [(a / seeds, b / seeds) for a, b in pairs]
    differences = [b - a for a, b in rates]
    mean = sum(differences) / len(differences)
    variance = sum((d - mean) ** 2 for d in differences) / (len(differences) - 1)
    return variance - sum(a * (1 - a) + b * (1 - b) for a, b in rates) / (seeds - 1) / len(rates)


def print_totals(round_folder, arm, seeds):
    """Print totals only: no task name and no result of one task."""
    bare = runs_by_task(Path(round_folder) / "bare" / "runs.jsonl", seeds)
    other = runs_by_task(Path(round_folder) / arm / "runs.jsonl", seeds)
    counts = {name: [sum(map(delivered, rows[task])) for task in sorted(bare)] for name, rows in
              (("bare", bare), (arm, other))}
    for name, rows in (("bare", bare), (arm, other)):
        failed = [row for runs in rows.values() for row in runs if not delivered(row)]
        claims = sum(row["status"] == "ok" and row["stop"] == "client_ended" for row in failed)
        histogram = [counts[name].count(k) for k in range(len(seeds) + 1)]
        noise = sum(k / len(seeds) * (1 - k / len(seeds)) for k in counts[name]) / (len(seeds) - 1) * len(seeds) / len(bare)
        print(name, "tasks by delivered runs", histogram, "failed runs", len(failed), "ended by the client", claims,
              "seed noise (variance of one run)", round(noise, 3))
    pairs = list(zip(counts["bare"], counts[arm]))
    rng = random.Random(1)
    draws = sorted(gain_variance(rng.choices(pairs, k=len(pairs)), len(seeds)) for _ in range(2_000))
    print("gain variance", round(gain_variance(pairs, len(seeds)), 3), "interval", round(draws[50], 3), round(draws[1949], 3))


# ---- The tables. ----

def table(header, rows):
    print("| " + " | ".join(map(str, header)) + " |\n| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(f"{cell:.2f}" if isinstance(cell, float) else str(cell) for cell in row) + " |")
    print()


CONDITIONS = ("i", "ii", "iii", "iii short", "iii medium", "iii long", "iv", "v", "complete", WITHOUT_V)


def print_tables(data):
    cells = data["cells"]

    def rate(cell, name="complete"):
        return cells[cell]["rates"][name]

    present = next(iter(DESIGNS))
    print("## Present design, each condition\n")
    table(("True gain", *CONDITIONS), [(g, *(rate(f"design | {present} | {g}", c) for c in CONDITIONS)) for g in GAINS])
    print("## Looks\n")
    looks = ("stop", "lost to a stop", STOP_10_POINTS, "lost to a stop, 10 points")
    table(("True gain", *looks), [(g, *(rate(f"design | {present} | {g}", c) for c in looks)) for g in GAINS])
    print("## Long-horizon claim\n")
    table(("Design", *GAINS), [(d, *(rate(f"design | {d} | {g}", LONG_CLAIM) for g in GAINS)) for d in DESIGNS])
    print("At 15 points:", round(rate("long | 15", LONG_CLAIM), 2), "\n")
    print("## Bare rates, complete rule\n")
    table(("Bare rate", *GAINS), [(b, *(rate(f"bare | {b} | {g}") for g in GAINS)) for b in BARE_RATES])
    for name in ("complete", WITHOUT_V):
        print(f"## Designs, {name}\n")
        table(("Design", *GAINS), [(d, *(rate(f"design | {d} | {g}", name) for g in GAINS)) for d in DESIGNS])
    print("## Regression condition by design\n")
    table(("Design", *GAINS), [(d, *(rate(f"design | {d} | {g}", "iv") for g in GAINS)) for d in DESIGNS])
    print("## Scenarios, complete rule\n")
    table(("Scenario", *SCENARIO_GAINS), [(s, *(rate(f"scenario | {s} | {g}") for g in SCENARIO_GAINS)) for s in SCENARIOS])
    print("## Scenarios at 0 and at 10 points, each condition\n")
    table(("Scenario", *CONDITIONS), [(f"{s}, {g}", *(rate(f"scenario | {s} | {g}", c) for c in CONDITIONS))
                                      for s in SCENARIOS for g in (0, 10)])
    print("## Choice of the design, complete rule and complete rule without (v)\n")
    table(("Design, scenario", *CHOICE_GAINS, *(f"{g} without v" for g in CHOICE_GAINS)),
          [(f"{d}, {s}", *(rate(f"choice | {d} | {s} | {g}", name) for name in ("complete", WITHOUT_V)
                           for g in CHOICE_GAINS)) for d in CHOICES for s in CHOICE_SCENARIOS])
    for name in ("cost", "selection", "simple_model", "fits"):
        print(f"## {name}\n")
        table(("", *next(iter(data[name].values()))), [(key, *values.values()) for key, values in data[name].items()])
    print("## Largest difference between the two intervals\n")
    print(data["largest_bootstrap_difference"], "\nLargest simulation error:", data["largest_error"])


def main():
    if sys.argv[1] == "--totals":
        print_totals(sys.argv[2], sys.argv[3], [int(seed) for seed in sys.argv[4:]])
        return
    cells = all_cells()
    with ProcessPoolExecutor(max_workers=2) as pool:
        bootstrap = pool.map(compare_with_bootstrap, (0, 5, 10))
        results = dict(zip(cells, pool.map(simulate, cells.values(), chunksize=4)))
        bootstrap = list(bootstrap)
    data = {
        "inputs": {"bare_histograms": BARE_HISTOGRAMS, "groups": GROUPS, "minutes_of_a_run": MINUTES, "overhead": OVERHEAD,
                   "reserve": RESERVE, "card_speed": CARD_SPEED, "price_low": PRICE_LOW, "price_high": PRICE_HIGH,
                   "spent": SPENT, "spend_limit": SPEND_LIMIT, "public_benchmarks": PUBLIC_BENCHMARKS},
        "fits": {name: fit_difficulty(histogram) for name, histogram in BARE_HISTOGRAMS.items()},
        "selection": {f"candidates {rate}": selection_effect(rate) for rate in BARE_RATES},
        "simple_model": {f"shift {shift}": simple_model(shift) for shift in (0, 0.225, 0.45, 0.68)},
        "cost": {design: cost(*size) for design, size in DESIGNS.items()},
        "bootstrap": bootstrap,
        "largest_bootstrap_difference": max(abs(b["normal"][name] - b["bootstrap"][name]) for b in bootstrap for name in CONDITIONS),
        "largest_error": max(cell["largest_error"] for cell in results.values()),
        "cells": results,
    }
    Path(sys.argv[1]).write_text(json.dumps(data, indent=1) + "\n")
    print_tables(data)


if __name__ == "__main__":
    main()
