"""Step A of Part 3c, third round: does one checked fact help the verdict of the self-check?

The set is T1: the stored LiveCodeBench programs. The checked fact is the result of public test 1
(verifier_public_tests.py). The verifier sees this fact. It does not see the other tests.

Two labels, because each has a limit:
  hidden tests   the program passes each public test after test 1. Clean: the fact is not a part of the label.
                 Weak: one or two tests.
  stored flag    the pass flag of the benchmark run. Strong: it uses more tests. But test 1 is one of its tests.

The scores:
  the self-check                         wording 3, stored (verifier_selfcheck.py)
  the fact alone                         1 if test 1 passed, 0 if not
  the fact as a gate, then the self-check   a failed test 1 puts the program below each program that passed it
  the self-check with the fact in its input   the model reads the result of test 1 with the task and the answer

The rule was written on 2026-11-14, before the run. The checked fact helps the verdict if a score that uses it
has an AUROC on the hidden tests above that of the self-check, and the 95 % interval of the difference is above 0.

The script also writes the examples with the fact in the field "work". verifier_selfcheck.py reads that file.

Usage: verifier_facts.py <examples file> <public tests file> <self-check score file> <examples-with-fact file> [<self-check-with-fact score file>]
"""
import json
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

tests = json.load(open(sys.argv[2]))
# A task with one public test has no hidden test.
examples = [e for e in json.load(open(sys.argv[1])) if e["set"] == "T1" and len(tests[e["id"]]) >= 2]


def fact_text(test):
    if test["passed"]:
        return "Result of a run of the answer:\nTest 1 passed."
    got = f"Error: {test['error']}" if test["error"] else f"Got: {test['got']}"
    return f"Result of a run of the answer:\nTest 1 failed.\nInput: {test['input']}\nExpected: {test['expected']}\n{got}"


def scores_of(path):
    return np.array([json.load(open(path))["runs"]["wording 3"][e["id"]] for e in examples])


def interval(labels, score, baseline, rounds=10000):
    """The 95 % interval of the AUROC of the score minus that of the baseline. Each program is one task."""
    rng, samples = np.random.default_rng(0), []
    while len(samples) < rounds:
        pick = rng.integers(0, len(labels), len(labels))
        if 0 < labels[pick].sum() < len(pick):
            samples.append(roc_auc_score(labels[pick], score[pick]) - roc_auc_score(labels[pick], baseline[pick]))
    return tuple(np.percentile(samples, [2.5, 97.5]))


json.dump([{**e, "work": fact_text(tests[e["id"]][0])} for e in examples], open(sys.argv[4], "w"))

fact = np.array([float(tests[e["id"]][0]["passed"]) for e in examples])
self_check = scores_of(sys.argv[3])
scores = {
    "the self-check": self_check,
    "the fact alone": fact,
    "the fact as a gate, then the self-check": fact * 1000 + self_check,   # a self-check score is between -14 and 14
}
if len(sys.argv) > 5:
    scores["the self-check with the fact in its input"] = scores_of(sys.argv[5])
labels_of = {
    "hidden tests": np.array([int(all(test["passed"] for test in tests[e["id"]][1:])) for e in examples]),
    "stored flag": np.array([e["label"] for e in examples]),
}

print(f"T1: {len(examples)} programs with 2 or more public tests. Test 1 passed for {int(fact.sum())} of them.")
for label_name, labels in labels_of.items():
    print(f"\nLabel: {label_name}. {labels.sum()} of {len(labels)} programs are successful. "
          f"Test 1 failed: {int(labels[fact == 0].sum())} of {int((fact == 0).sum())} are successful.")
    for name, score in scores.items():
        line = f"  {name:<44}AUROC {roc_auc_score(labels, score):.3f}"
        if score is not self_check:
            low, high = interval(labels, score, self_check)
            line += (f"   minus the self-check {roc_auc_score(labels, score) - roc_auc_score(labels, self_check):+.3f} "
                     f"({low:+.3f} to {high:+.3f})   {'HELPS' if low > 0 else 'no'}")
        print(line)
    passed_1 = fact == 1
    if 0 < labels[passed_1].sum() < passed_1.sum():
        print("  Only the programs that passed test 1: " + ", ".join(
            f"{name} {roc_auc_score(labels[passed_1], score[passed_1]):.3f}" for name, score in scores.items() if name != "the fact alone"))
