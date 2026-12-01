"""The test before the build (Part 3c, section 3c.10), part 1: the report with the pass rule.

The items are split in two halves with a fixed seed. The first half selects the statement and sets the deliver
threshold. The second half evaluates. A score below the threshold sends the output to more stages.

The route: deliver candidate 1 when its score is at or above the threshold. If not, deliver the candidate with the
highest score. An answer with the label "other arguments" is not a good output for the route, and the measures of
good against bad leave it out.

Usage: verifier_own_report.py <examples file> <scores file>
       verifier_own_report.py check        (the self-check on made-up scores)
"""
import json
import math
import random
import statistics
import sys

SHARE_BELOW_ON_FIRST_HALF = 0.03   # the threshold sends this share of the good candidate-1 outputs of the first half to more stages
ROUNDS = 2000


def auroc(good, bad):
    return sum((g > b) + 0.5 * (g == b) for g in good for b in bad) / (len(good) * len(bad))


def interval(values):
    """The 95 % interval of the mean, from a bootstrap over the items."""
    draw = random.Random(0)
    means = sorted(statistics.mean(draw.choices(values, k=len(values))) for _ in range(ROUNDS))
    return means[int(0.025 * ROUNDS)], means[int(0.975 * ROUNDS)]


def first_scores(items, half, scores, label):
    return [scores[items[item][0]["id"]] for item in half if items[item][0]["label"] == label]


def report(examples, runs):
    items = {}   # item -> its 3 candidates, candidate 1 first
    for example in sorted(examples, key=lambda e: e["id"]):
        items.setdefault(example["group"], []).append(example)
    names = sorted(items)
    random.Random(0).shuffle(names)
    first_half, second_half = names[:len(names) // 2], names[len(names) // 2:]

    by_statement = {name: auroc(first_scores(items, first_half, scores, "good"), first_scores(items, first_half, scores, "bad"))
                    for name, scores in runs.items()}
    statement = max(by_statement, key=by_statement.get)
    scores = runs[statement]
    good_first = sorted(first_scores(items, first_half, scores, "good"))
    threshold = good_first[int(SHARE_BELOW_ON_FIRST_HALF * len(good_first))]
    print("first half, AUROC of candidate 1 for each statement:", {name: round(value, 3) for name, value in by_statement.items()})
    print(f"selected: {statement}; deliver threshold: score {threshold:.2f}, p = {1 / (1 + math.exp(-threshold)):.4f}")

    good, bad = first_scores(items, second_half, scores, "good"), first_scores(items, second_half, scores, "bad")
    print(f"\nsecond half: {len(second_half)} items; candidate 1 is good for {len(good)} and bad for {len(bad)}")
    for name in runs:
        print(f"  AUROC of candidate 1, {name}: "
              f"{auroc(first_scores(items, second_half, runs[name], 'good'), first_scores(items, second_half, runs[name], 'bad')):.3f}")
    if min(len(good), len(bad)) < 60:
        print("NO VERDICT: fewer than 60 good or fewer than 60 bad candidate-1 outputs")
        return None
    good_below, bad_below = statistics.mean(s < threshold for s in good), statistics.mean(s < threshold for s in bad)
    line_1 = good_below <= 0.05 and bad_below >= 0.30
    print(f"line 1: {good_below:.1%} of the good and {bad_below:.1%} of the bad candidate-1 outputs go to more stages "
          f"-> {'PASS' if line_1 else 'FAIL'}")
    print(f"  early exit: {statistics.mean(scores[items[item][0]['id']] >= threshold for item in second_half):.1%} of the requests")

    is_good = lambda example: float(example["label"] == "good")
    routed = [item for item in second_half if scores[items[item][0]["id"]] < threshold]
    delivered = {item: max(items[item], key=lambda e: scores[e["id"]]) if item in routed else items[item][0] for item in second_half}
    share = lambda value_of: statistics.mean(value_of(item) for item in second_half)
    candidate_1, best = share(lambda item: is_good(items[item][0])), share(lambda item: max(map(is_good, items[item])))
    print(f"good outputs: candidate 1 alone {candidate_1:.1%}, the route {share(lambda item: is_good(delivered[item])):.1%}, "
          f"a random choice {share(lambda item: statistics.mean(map(is_good, items[item]))):.1%}, the best possible choice {best:.1%}")
    if best - candidate_1 < 0.05:
        print("lines 2 and 3: NO VERDICT: the best possible choice is less than 5 points above candidate 1")
        return line_1, None, None
    low, high = interval([is_good(delivered[item]) - is_good(items[item][0]) for item in second_half])
    line_2 = low > 0
    print(f"line 2: the route minus candidate 1, 95 % interval {low:+.1%} to {high:+.1%} -> {'PASS' if line_2 else 'FAIL'}")
    low, high = interval([is_good(delivered[item]) - statistics.mean(map(is_good, items[item])) for item in routed])
    line_3 = low > 0
    print(f"line 3: on the {len(routed)} routed items, the highest score minus a random choice, "
          f"95 % interval {low:+.1%} to {high:+.1%} -> {'PASS' if line_3 else 'FAIL'}")
    return line_1, line_2, line_3


def check():
    """With a score that knows the label, each line passes. With a score of pure chance, line 1 fails."""
    draw = random.Random(1)
    examples = [{"id": f"{item:03}/{candidate}", "group": f"{item:03}", "label": draw.choice(["good", "bad"])}
                for item in range(600) for candidate in (1, 2, 3)]
    knows = {e["id"]: (3 if e["label"] == "good" else -3) + draw.gauss(0, 1) for e in examples}
    chance = {e["id"]: draw.gauss(0, 1) for e in examples}
    assert report(examples, {"wording 3": knows}) == (True, True, True)
    assert report(examples, {"wording 3": chance})[0] is False
    print("\nthe report passed its self-check")


if sys.argv[1:] == ["check"]:
    check()
else:
    report(json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))["runs"])
