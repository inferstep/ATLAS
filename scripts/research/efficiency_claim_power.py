"""Simulate the proposed efficiency claim: the chance that it passes when it is true and when it is false.

docs/reports/4.0/efficiency-claim-proposal.md has the claim, the source of each input and the meaning of each table.
The simulation starts from the differences of whole tasks. It needs no run and no private record.

Usage: python3 scripts/research/efficiency_claim_power.py
"""
import math
from pathlib import Path
import random
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from level_1_against_bare import middle_95

SEED = 1673
ROUNDS = 20_000
TASKS, SEEDS = 160, 3
Z = 1.96   # half of a 95 % interval, in standard errors

MARGIN = 0.03           # the largest permitted loss of the delivery rate
MINIMUM_SAVING = 0.05   # the smallest useful saving of GPU seconds
CORRELATION = -0.11     # of the two differences of a task: a task that gains deliveries uses fewer GPU seconds

# The spread between tasks, with three seeds for each task: (delivery difference, GPU difference).
# A GPU difference is a share of the mean GPU seconds of a bare run.
NOISE = {"development": (0.267, 0.242), "larger": (0.349, 0.344)}
# The same delivery spread in two parts, as variances: (between the tasks, between the seeds of one task).
DELIVERY_VARIANCE = {"development": (0.0043, 0.2005), "larger": (0.0, 0.3648)}
BARE_SPREAD = 0.47   # the spread of the bare GPU seconds between tasks, as a share of their mean

CHANGES = (-0.03, 0.0, 0.03, 0.05, 0.10)
SAVINGS = (0.0, 0.05, 0.07, 0.10, 0.15)

HOURS_PER_RUN = 74.36 / 400   # all bookings of the calibration, divided by its runs
DOLLARS_PER_HOUR = 0.2185
Z_POWER_80 = 0.8416


def draw_tasks(rng, tasks, noise):
    """The delivery difference and the GPU difference of each task, around a true mean of zero."""
    delivery_spread, gpu_spread = noise
    own_part = math.sqrt(1 - CORRELATION ** 2)
    deliveries, seconds = [], []
    for _ in range(tasks):
        shared = rng.gauss(0, 1)
        deliveries.append(delivery_spread * shared)
        seconds.append(gpu_spread * (CORRELATION * shared + own_part * rng.gauss(0, 1)))
    return deliveries, seconds


def standard_deviation(values):
    """The same value as statistics.stdev, which is about ten times slower and would take most of the run time."""
    mean = statistics.fmean(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / (len(values) - 1))


def mean_and_error(values):
    """The mean and its standard error."""
    return statistics.fmean(values), standard_deviation(values) / math.sqrt(len(values))


def simulate(noise, rounds=ROUNDS, tasks=TASKS):
    """For each simulated proof run: (delivery mean, its error, GPU mean, its error), with no true effect."""
    rng = random.Random(SEED)
    results = []
    for _ in range(rounds):
        deliveries, seconds = draw_tasks(rng, tasks, noise)
        results.append(mean_and_error(deliveries) + mean_and_error(seconds))
    return results


def delivery_passes(change, error, margin=MARGIN):
    """The lower end of the interval of the delivery difference is above the permitted loss."""
    return change - Z * error > -margin


def compute_passes(saving, error):
    """The saving is large enough to be useful, and its whole interval is above zero."""
    return saving >= MINIMUM_SAVING and saving - Z * error > 0


def pass_shares(results, change, saving, margin=MARGIN):
    """The share of simulated runs that pass (the delivery part, the compute part, both parts)."""
    delivery = [delivery_passes(change + mean, error, margin) for mean, error, _, _ in results]
    compute = [compute_passes(saving - mean, error) for _, _, mean, error in results]
    both = [a and b for a, b in zip(delivery, compute)]
    return tuple(sum(passed) / len(results) for passed in (delivery, compute, both))


def false_claims(results):
    """With no true gain and no true saving: the share of runs with (a false capability claim, any false claim)."""
    capability = [mean - Z * error > 0 for mean, error, _, _ in results]
    efficiency = [delivery_passes(mean, error) and compute_passes(-gpu_mean, gpu_error)
                  for mean, error, gpu_mean, gpu_error in results]
    return sum(capability) / len(results), sum(a or b for a, b in zip(capability, efficiency)) / len(results)


def stops(deliveries, done, expected, limit):
    """True if a look after `done` tasks stops the run: the capability gain is no longer probable.

    `expected` is the true gain that the formula assumes for the other tasks. None: the mean gain up to the look.
    """
    seen = deliveries[:done]
    spread = standard_deviation(seen)
    left = len(deliveries) - done
    gain = statistics.fmean(seen) if expected is None else expected
    needed_sum = Z * spread * math.sqrt(len(deliveries))
    chance = statistics.NormalDist(sum(seen) + left * gain, spread * math.sqrt(left)).cdf(needed_sum)
    return 1 - chance < limit


def looks(noise, change, saving, rounds=4_000):
    """Rows of (assumed gain, limit, share of stopped runs, share of runs that end and pass both parts)."""
    rules = [(expected, limit) for expected in (None, 0.10) for limit in (0.05, 0.10, 0.20)]
    stopped, passed = dict.fromkeys(rules, 0), dict.fromkeys(rules, 0)
    rng = random.Random(SEED)
    for _ in range(rounds):
        noise_values, seconds = draw_tasks(rng, TASKS, noise)
        deliveries = [change + value for value in noise_values]
        gpu_mean, gpu_error = mean_and_error(seconds)
        both = delivery_passes(*mean_and_error(deliveries)) and compute_passes(saving - gpu_mean, gpu_error)
        for rule in rules:
            if any(stops(deliveries, done, *rule) for done in (TASKS // 3, 2 * TASKS // 3)):
                stopped[rule] += 1
            elif both:
                passed[rule] += 1
    return [(*rule, stopped[rule] / rounds, passed[rule] / rounds) for rule in rules]


def bootstrap_ends(noise, rounds=500, draws=1_000):
    """The percentile bootstrap over whole tasks, with no true effect.

    For each simulated proof run: (lower end of the delivery difference, GPU estimate, its upper end).
    """
    rng = random.Random(SEED)
    log_spread = math.sqrt(math.log(1 + BARE_SPREAD ** 2))
    ends = []
    for _ in range(rounds):
        deliveries, seconds = draw_tasks(rng, TASKS, noise)
        bare = [rng.lognormvariate(-log_spread ** 2 / 2, log_spread) for _ in range(TASKS)]
        tasks = list(zip(deliveries, seconds, bare))
        delivery_draws, gpu_draws = [], []
        for _ in range(draws):
            drawn_deliveries, drawn_seconds, drawn_bare = zip(*rng.choices(tasks, k=TASKS))
            delivery_draws.append(sum(drawn_deliveries) / TASKS)
            gpu_draws.append(sum(drawn_seconds) / sum(drawn_bare))
        ends.append((middle_95(delivery_draws)[0], sum(seconds) / sum(bare), middle_95(gpu_draws)[1]))
    return ends


def bootstrap_shares(ends, change, saving):
    """The same shares as pass_shares. A true change or saving moves each end by its own size."""
    delivery = [change + lower > -MARGIN for lower, _, _ in ends]
    compute = [saving - estimate >= MINIMUM_SAVING and saving - upper > 0 for _, estimate, upper in ends]
    both = [a and b for a, b in zip(delivery, compute)]
    return tuple(sum(passed) / len(ends) for passed in (delivery, compute, both))


def rate_change(bare_rate, margin, saving):
    """The change of the delivered runs for each GPU hour at the largest permitted loss."""
    return (bare_rate - margin) / bare_rate / (1 - saving) - 1


def size_for_equal_delivery(between, within):
    """(tasks with three seeds, seeds with 160 tasks) for 80 % power of the delivery part at equal delivery.

    The number of seeds is None when no number of seeds is sufficient.
    """
    needed_error = MARGIN / (Z + Z_POWER_80)
    tasks = math.ceil((between + within / SEEDS) / needed_error ** 2)
    left_for_seeds = needed_error ** 2 * TASKS - between
    return tasks, math.ceil(within / left_for_seeds) if left_for_seeds > 0 else None


def percent(share):
    return f"{100 * share:.1f} %"


def print_table(title, header, rows):
    print(f"\n{title}\n")
    print("| " + " | ".join(header) + " |")
    print("| --- |" + " ---: |" * (len(header) - 1))
    for row in rows:
        print("| " + " | ".join(row) + " |")


def print_power(name, results):
    print_table(f"Delivery part, {name} noise", ["True delivery change", "Margin 3 points", "Margin 5 points"],
                [[f"{100 * change:+.0f} points"]
                 + [percent(pass_shares(results, change, 0, margin)[0]) for margin in (0.03, 0.05)]
                 for change in CHANGES])
    print_table(f"Compute part, {name} noise", ["True saving", "Passes"],
                [[f"{100 * saving:.0f} %", percent(pass_shares(results, 0, saving)[1])] for saving in SAVINGS])
    print_table(f"Both parts, margin 3 points, {name} noise",
                ["True delivery change"] + [f"Saving {100 * saving:.0f} %" for saving in SAVINGS],
                [[f"{100 * change:+.0f} points"]
                 + [percent(pass_shares(results, change, saving)[2]) for saving in SAVINGS] for change in CHANGES])
    capability, any_claim = false_claims(results)
    print(f"\nNo gain and no saving, {name} noise: false capability claim {percent(capability)}, "
          f"at least one false claim {percent(any_claim)}")


def print_sizes(name):
    between, within = DELIVERY_VARIANCE[name]
    tasks, seeds = size_for_equal_delivery(between, within)
    rows = []
    for label, size in (("Planned", (TASKS, SEEDS)), ("More tasks", (tasks, SEEDS)), ("More seeds", (TASKS, seeds))):
        if size[1] is None:
            rows.append([label, str(size[0]), "not possible", "", "", ""])
            continue
        runs = 2 * size[0] * size[1]
        hours = runs * HOURS_PER_RUN
        rows.append([label, f"{size[0]:,}", str(size[1]), f"{runs:,}", f"{hours:,.0f}",
                     f"{hours * DOLLARS_PER_HOUR:,.0f}"])
    print_table(f"Size for 80 % power of the delivery part at equal delivery, {name} noise",
                ["Design", "Tasks", "Seeds", "Runs", "GPU hours", "Dollars"], rows)


def main():
    print_table("Delivered runs for each GPU hour at the largest permitted loss",
                ["Bare delivery rate", "Margin 3, saving 5 %", "Margin 5, saving 5 %", "Break-even saving, margin 3",
                 "Break-even saving, margin 5"],
                [[f"{100 * rate:.0f} %", f"{100 * rate_change(rate, 0.03, 0.05):+.1f} %",
                  f"{100 * rate_change(rate, 0.05, 0.05):+.1f} %", percent(0.03 / rate), percent(0.05 / rate)]
                 for rate in (0.2, 0.4, 0.6)])
    for name, noise in NOISE.items():
        print_power(name, simulate(noise))
        print_table(f"Looks at equal delivery and a saving of 10 %, {name} noise",
                    ["Assumed gain of the other tasks", "Limit", "Stopped", "Ends and passes both parts"],
                    [["the gain so far" if gain is None else f"{100 * gain:+.0f} points", f"{100 * limit:.0f} %",
                      percent(stopped), percent(passed)] for gain, limit, stopped, passed in looks(noise, 0.0, 0.10)])
        print_sizes(name)
        ends = bootstrap_ends(noise)
        print_table(f"Check with the bootstrap, {name} noise",
                    ["True delivery change and saving", "Delivery part", "Compute part", "Both parts"],
                    [[f"{100 * change:+.0f} points, {100 * saving:.0f} %"]
                     + [percent(share) for share in bootstrap_shares(ends, change, saving)]
                     for change, saving in ((-0.03, 0.0), (0.0, 0.07), (0.05, 0.10))])


if __name__ == "__main__":
    main()
