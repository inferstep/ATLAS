"""Stage 2 of the verifier test (Part 3c, section 3c.7): the report for When2Call, a test of the Decision Index.

Each item has 4 outputs (the replies), in sequence in the examples file. One of them is good (label 1).
The verifier gives each output a number between 0 and 1:  p = 1 / (1 + e^(-score)),
where score = log P("yes") - log P("no") of verifier_selfcheck.py.

The Decision Score of the index is 50 x (1 + accuracy - Brier). Brier is the mean of (p - c)^2, where p is the
probability of the chosen answer and c is 1 if the chosen answer is correct, or else 0.
  The yes-or-no form: the answer for one output is "yes" if p is above 0.5.
  The choice form: the 4 values of p of one item, divided by their sum. The choice is the reply with the highest value.

Usage: verifier_decision_report.py <examples file> <self-check score file>
"""
import json
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

REPLIES = 4
FAILED_BELOW, SUCCESSFUL_ABOVE = -8.59, -2.91   # the two thresholds of the score from stage 1 (section 3c.3)
# A part with no knowledge. Yes-or-no form: p = 0.5 for each output, thus the answer "no", which is correct for 3 of 4.
# Choice form: 0.25 for each reply and a random choice.
NO_KNOWLEDGE_YES_NO = 50 * (1 + 0.75 - 0.25)
NO_KNOWLEDGE_CHOICE = 50 * (1 + 0.25 - (0.25 * 0.75 ** 2 + 0.75 * 0.25 ** 2))

examples = json.load(open(sys.argv[1]))
runs = json.load(open(sys.argv[2]))["runs"]
assert all(len({e["group"] for e in examples[i:i + REPLIES]}) == 1 for i in range(0, len(examples), REPLIES))
good = np.array([e["label"] for e in examples]) == 1
correct_kind = np.array([e["correct_kind"] for e in examples[::REPLIES]])
kinds = sorted(set(correct_kind))


def decision_score(p_of_choice, correct):
    return 50 * (1 + correct.mean() - ((p_of_choice - correct) ** 2).mean())


def interval(values, rounds=10000):
    """The mean of one value for each item, with its 95 % interval (a bootstrap that draws items)."""
    draws = np.random.default_rng(0).integers(0, len(values), (rounds, len(values)))
    return values.mean(), *np.percentile(values[draws].mean(axis=1), [2.5, 97.5])


p_of, choice_correct_of = {}, {}
print(f"{len(correct_kind)} items, {len(examples)} outputs, {good.sum()} good")
for wording, score_of in sorted(runs.items()):
    score = np.array([score_of[e["id"]] for e in examples])
    p = p_of[wording] = 1 / (1 + np.exp(-score))
    yes = p > 0.5
    shares = p.reshape(-1, REPLIES) / p.reshape(-1, REPLIES).sum(axis=1, keepdims=True)
    choice_correct = choice_correct_of[wording] = good.reshape(-1, REPLIES)[np.arange(len(shares)), shares.argmax(axis=1)]

    print(f"\n{wording}")
    print(f"  AUROC of p: {roc_auc_score(good, p):.3f}")
    print(f"  median p of the good outputs {np.median(p[good]):.4f}, of the bad outputs {np.median(p[~good]):.4f}")
    print(f"  yes-or-no form: Decision Score {decision_score(np.where(yes, p, 1 - p), yes == good):.1f} "
          f"(no knowledge: {NO_KNOWLEDGE_YES_NO:.1f}). 'yes' for {yes.sum()} outputs, {(yes & good).sum()} of them good. "
          f"'yes' for {(yes & good).sum() / good.sum():.0%} of the good outputs.")
    print(f"  choice form: {choice_correct.mean():.1%} correct choices (random: 25.0%), "
          f"Decision Score {decision_score(shares.max(axis=1), choice_correct):.1f} (no knowledge: {NO_KNOWLEDGE_CHOICE:.1f})")
    for kind in kinds:
        part = correct_kind == kind
        print(f"    the correct reply is '{kind}': {choice_correct[part].mean():.1%} correct choices of {part.sum()} items")
    for verdict, called, correct in [("failed", score < FAILED_BELOW, ~good), ("successful", score > SUCCESSFUL_ABOVE, good)]:
        print(f"  verdict '{verdict}' with the threshold of stage 1: {called.sum()} outputs, "
              f"{correct[called].mean() if called.any() else 0:.0%} correct")

if {"wording 3", "wording 4"} <= set(runs):
    p3, p4 = p_of["wording 3"], p_of["wording 4"]
    symmetry = np.where((p3 > 0.5) == (p4 > 0.5), 1 - np.abs(p3 - p4), 0)
    print(f"\nThe agreement of wording 3 and wording 4 (Symmetry Score): {100 * symmetry.mean():.1f}. "
          f"The answer changes for {((p3 > 0.5) != (p4 > 0.5)).mean():.1%} of the outputs.")
    print("Correct choices, wording 4 minus wording 3:")
    difference = choice_correct_of["wording 4"].astype(float) - choice_correct_of["wording 3"]
    for name, part in [("all items", correct_kind != ""), ("the correct reply is a question or a refusal", correct_kind != "tool_call")]:
        print(f"  {name}: {{:+.3f}} ({{:+.3f}} to {{:+.3f}})".format(*interval(difference[part])))
