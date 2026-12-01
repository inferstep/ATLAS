"""The test before the build (Part 3c, section 3c.10), part 2: the report.

For each statement: does the score put the real next action above the off-task action?
The test fails if each statement has an AUROC below 0.65.

Usage: verifier_midtask_report.py <examples file> <scores file>
"""
import json
import statistics
import sys

FAIL_BELOW = 0.65
examples = json.load(open(sys.argv[1]))
runs = json.load(open(sys.argv[2]))["runs"]
tasks = sorted({e["group"] for e in examples})

values = []
for name, scores in runs.items():
    good = [scores[f"{task}/good"] for task in tasks]
    bad = [scores[f"{task}/bad"] for task in tasks]
    auroc = sum((g > b) + 0.5 * (g == b) for g in good for b in bad) / (len(good) * len(bad))
    # A pair is the two outputs after the same earlier steps: the real action and the off-task action.
    pairs = statistics.mean(g > b for g, b in zip(good, bad))
    print(f"{name}: AUROC {auroc:.3f}; the real action has the higher score in {pairs:.1%} of the {len(tasks)} pairs; "
          f"median score: real action {statistics.median(good):+.2f}, off-task action {statistics.median(bad):+.2f}")
    values.append(auroc)
print("part 2:", "FAIL" if max(values) < FAIL_BELOW else "no failure found")
