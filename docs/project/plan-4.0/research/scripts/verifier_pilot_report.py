"""The pilot test of the verifier (Part 3c, section 3c.7): the report.

The examples are states of our own model in a real client (verifier_pilot_inputs.py).
The self-check score of each example is wording 3 of verifier_selfcheck.py.

The rules were written on 2026-11-14, before the first session ran. Each rule uses the ends of the turns.
  a  The self-check keeps its result if its AUROC is 0.65 or more and its 95 % interval is above 0.5.
  b  The checked fact helps if the gate (the fact first, then the self-check) has an AUROC above that of the
     self-check, and the 95 % interval of the difference is above 0.
  c  The session facts help if, on the ends of turn 2, a score with the checked fact of turn 1 has an AUROC
     above that of the same score without it, and the 95 % interval of the difference is above 0.
     Two pairs: the self-check with the fact in its input against the self-check;
     the gate with the fact of turn 1 as its second level against the gate.
One run. No new wording, level or mix after the result.

Stage 1b (turns with no ready check) has two rules, written on 2026-11-15 before its first session:
  a  as above.
  v  The verdict has two thresholds, fixed from the client results of stage 1: "failed" below -8.59, "successful"
     above -2.91, "not known" between them. A verdict is useful if the share of correct states among the states
     with that verdict is above the share among all states, and the 95 % interval of the difference is above 0.
Part 3c, section 3c.7 has the smallest numbers of states for a decision.

Each interval is a bootstrap that draws whole tasks, because the states of one task are not independent.

Usage: verifier_pilot_report.py <examples file> <self-check score file> [<self-check score file> ...]
"""
import collections
import json
import sys

import numpy as np
from sklearn.metrics import roc_auc_score

examples = json.load(open(sys.argv[1]))
score_of = {}
for score_file in sys.argv[2:]:
    score_of.update(json.load(open(score_file))["runs"]["wording 3"])


def column(part, field):
    return np.array([e[field] for e in part], dtype=float)


def with_interval(part, value, rounds=10000):
    """The value on all states, with its 95 % interval. value(pick) gives None if the picked states have no value."""
    groups = np.array([e["group"] for e in part])
    members = [np.flatnonzero(groups == group) for group in np.unique(groups)]
    rng, samples = np.random.default_rng(0), []
    for _ in range(rounds):
        sample = value(np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))]))
        if sample is not None:
            samples.append(sample)
    return value(np.arange(len(part))), *np.percentile(samples, [2.5, 97.5])


def auroc(part, score, baseline=None):
    """The AUROC of the score, or the AUROC minus that of the baseline, with the 95 % interval. None: one label only."""
    labels = column(part, "label")
    if labels.min() == labels.max():
        return None

    def difference(pick):
        if labels[pick].min() == labels[pick].max():
            return None
        value = lambda s: roc_auc_score(labels[pick], s[pick])
        return value(score) - (value(baseline) if baseline is not None else 0)
    return with_interval(part, difference)


def line(name, result, form="{:.3f} ({:.3f} to {:.3f})"):
    return f"  {name:<58}" + (form.format(*result) if result else "one label only")


ends = [e for e in examples if e["set"] == "T3 end"]
results = [e for e in examples if e["set"] == "T3 result"]
self_check = np.array([score_of[e["id"]] for e in ends])
gate = column(ends, "level") * 1000 + self_check   # a self-check score is between -14 and 14

print("a. The self-check on states of our own model")
for name, part in [("the ends of the turns", ends),
                   ("the ends of turn 1", [e for e in ends if e["turn"] == 1]),
                   ("the ends of turn 2", [e for e in ends if e["turn"] == 2]),
                   ("the client results", results)]:
    if not part:
        continue   # stage 1b has one turn in each session
    result = auroc(part, np.array([score_of[e["id"]] for e in part]))
    print(line(f"{name}: {len(part)} states, {int(column(part, 'label').sum())} successful", result))
result = auroc(ends, self_check)
print(f"  Rule a: {'KEEPS its result' if result and result[0] >= 0.65 and result[1] > 0.5 else 'does not keep its result'}")

print("\nb. The checked fact of the turn, on the ends of the turns")
print(line("the fact alone", auroc(ends, column(ends, "level"))))
print(line("the fact as a gate, then the self-check", auroc(ends, gate)))
for name, score in [("the fact alone minus the self-check", column(ends, "level")), ("the gate minus the self-check", gate)]:
    result = auroc(ends, score, self_check)
    print(line(name, result, "{:+.3f} ({:+.3f} to {:+.3f})") + ("   HELPS" if result and result[1] > 0 else "   no"))
counts = collections.Counter((e["level"], e["label"]) for e in ends)
for level, name in enumerate(["the check failed after the last change", "no check after the last change", "the check passed after the last change"]):
    print(f"  {name:<42}{counts[level, 1]} successful, {counts[level, 0]} failed")

print("\nc. The checked fact of turn 1, on the ends of turn 2")
with_facts = {e["id"].replace(" with session facts", ""): score_of[e["id"]] for e in examples if e["set"] == "T3 end with session facts"}
second = [e for e in ends if e["id"] in with_facts]
if second:
    plain = np.array([score_of[e["id"]] for e in second])
    gate_2 = column(second, "level") * 1000 + plain
    pairs = [("the self-check with the fact of turn 1 in its input, minus the self-check",
              np.array([with_facts[e["id"]] for e in second]), plain),
             ("the gate with the fact of turn 1 as its second level, minus the gate",
              column(second, "level") * 1000 + column(second, "level_of_turn_1") * 100 + plain, gate_2)]
    print(f"  {len(second)} states, {int(column(second, 'label').sum())} successful")
    for name, score, baseline in pairs:
        result = auroc(second, score, baseline)
        print(line(name, result, "{:+.3f} ({:+.3f} to {:+.3f})") + ("   HELPS" if result and result[1] > 0 else "   no"))
    counts = collections.Counter((e["level_of_turn_1"], e["label"]) for e in second)
    for level in range(3):
        print(f"  the fact of turn 1 at level {level}: {counts[level, 1]} successful, {counts[level, 0]} failed at the end of turn 2")

print("\nd. The verdict with two thresholds")
FAILED_BELOW, SUCCESSFUL_ABOVE = -8.59, -2.91
for name, part in [("the ends of the turns", ends), ("the client results", results)]:
    score, good = np.array([score_of[e["id"]] for e in part]), column(part, "label") == 1
    print(f"  {name}: {len(part)} states, {good.sum()} successful, {(~good).sum()} failed")
    for verdict, called, correct in [("failed", score < FAILED_BELOW, ~good), ("successful", score > SUCCESSFUL_ABOVE, good)]:
        if not called.any():
            print(f"    verdict '{verdict}': no state")
            continue
        # The gain: the share of correct states among the states with the verdict, minus the share among all states.
        gain = with_interval(part, lambda pick: correct[pick][called[pick]].mean() - correct[pick].mean() if called[pick].any() else None)
        print(f"    verdict '{verdict}': {called.sum()} states, {correct[called].sum()} correct ({correct[called].mean():.0%}). "
              f"It finds {correct[called].sum() / correct.sum():.0%} of the {verdict} states. "
              f"Gain {gain[0]:+.3f} ({gain[1]:+.3f} to {gain[2]:+.3f})" + ("   interval above 0" if gain[1] > 0 else "   no"))
    not_known = (score >= FAILED_BELOW) & (score <= SUCCESSFUL_ABOVE)
    print(f"    verdict 'not known': {not_known.sum()} states ({not_known.mean():.0%})")

owner_wording = {}
for score_file in sys.argv[2:]:
    owner_wording.update(json.load(open(score_file))["runs"].get("wording 4", {}))
if owner_wording:
    print("\ne. The statement in the words of the owner (wording 4). It is not under a rule.")
    for name, part in [("the ends of the turns", ends), ("the client results", results)]:
        print(line(name, auroc(part, np.array([owner_wording[e["id"]] for e in part]))))
