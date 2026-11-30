"""Step A of Part 3c: the report. It compares each ready verifier model with the entry rule.

The entry rule was written before the run (Part 3c, section 3c.6). A model stays a candidate only if:
  1. its AUROC on T2 is 0.65 or more
  2. its AUROC on T2 is above the free facts, and the 95 % interval of the difference is above 0
  3. one score takes 3 seconds or less on the CPU, at 2,000 tokens

The free facts are the reference: a logistic regression on the facts that the endpoint can count
with no model. It is fitted on other tasks than the task that it scores. It is a reference only.

Each interval is a bootstrap that draws whole tasks, because the runs of one task are not independent.

Usage: verifier_report.py <examples file> <score file> [<score file> ...]
"""
import json
import math
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# The direction of each free fact, fixed before the run: +1 means "a higher value is more probably successful".
FREE_FACTS = {"has_patch": +1, "plain_submit": +1, "error_results": -1, "change_with_no_run": -1, "steps": -1, "patch_chars": -1}


def auroc_with_interval(labels, score, groups, baseline=None, rounds=2000):
    """AUROC and its 95 % interval. With a baseline, the interval is that of (score - baseline)."""
    rng = np.random.default_rng(0)
    members = [np.flatnonzero(groups == group) for group in np.unique(groups)]
    samples = []
    while len(samples) < rounds:
        pick = np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))])
        if labels[pick].min() == labels[pick].max():
            continue
        sample = roc_auc_score(labels[pick], score[pick])
        if baseline is not None:
            sample -= roc_auc_score(labels[pick], baseline[pick])
        samples.append(sample)
    low, high = np.percentile(samples, [2.5, 97.5])
    return roc_auc_score(labels, score), low, high


def inside_task(labels, score, groups):
    """The share of pairs (successful run, failed run) of the same task where the successful run has the higher score."""
    shares = []
    for group in np.unique(groups):
        good = score[(groups == group) & (labels == 1)]
        bad = score[(groups == group) & (labels == 0)]
        shares.append(np.mean([(g > b) + 0.5 * (g == b) for g in good for b in bad]))
    return float(np.mean(shares))


def free_facts_score(examples, labels, groups):
    """Score each run with a regression that did not see a run of the same task."""
    features = np.array([[math.log1p(e["facts"][name]) for name in FREE_FACTS] for e in examples])
    scores = np.zeros(len(examples))
    for train, test in GroupKFold(n_splits=5).split(features, labels, groups):
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
        model.fit(features[train], labels[train])
        scores[test] = model.predict_proba(features[test])[:, 1]
    return scores


examples = json.load(open(sys.argv[1]))
sets = {}
for name in ("T1", "T2"):
    part = [e for e in examples if e["set"] == name]
    sets[name] = (part, np.array([e["label"] for e in part]), np.array([e["group"] for e in part]))

t1, t1_labels, t1_groups = sets["T1"]
t2, t2_labels, t2_groups = sets["T2"]
print(f"T1: {len(t1)} programs, {t1_labels.sum()} passed.  T2: {len(t2)} runs of {len(set(t2_groups))} tasks, {t2_labels.sum()} resolved.\n")

print("References")
length = np.array([-math.log1p(e["facts"]["code_chars"]) for e in t1])
print("  T1 program length (shorter is better)   AUROC %.3f  (%.3f to %.3f)" % auroc_with_interval(t1_labels, length, t1_groups))
for name, direction in FREE_FACTS.items():
    fact = np.array([direction * e["facts"][name] for e in t2], dtype=float)
    print(f"  T2 {name:<37} AUROC {roc_auc_score(t2_labels, fact):.3f}")
free = free_facts_score(t2, t2_labels, t2_groups)
free_auroc, free_low, free_high = auroc_with_interval(t2_labels, free, t2_groups)
print(f"  T2 free facts together                   AUROC {free_auroc:.3f}  ({free_low:.3f} to {free_high:.3f}), "
      f"inside the task {inside_task(t2_labels, free, t2_groups):.3f}\n")

print(f"{'model':<34}{'form':<6}{'run':<30}{'T1 AUROC':<22}{'T2 AUROC':<22}{'T2 inside task':<16}"
      f"{'T2 minus free facts':<26}{'s at 500':<10}{'s at 2,000':<12}{'MB':<7}rule 1 2 3")
for path in sys.argv[2:]:
    result = json.load(open(path))
    for run, scores in result["runs"].items():
        t1_text = "-"
        if t1[0]["id"] in scores:
            t1_text = "%.3f (%.3f to %.3f)" % auroc_with_interval(t1_labels, np.array([scores[e["id"]] for e in t1]), t1_groups)
        score = np.array([scores[e["id"]] for e in t2])
        value, low, high = auroc_with_interval(t2_labels, score, t2_groups)
        _, difference_low, difference_high = auroc_with_interval(t2_labels, score, t2_groups, baseline=free)
        rule = [value >= 0.65, difference_low > 0, result["seconds_2000"] <= 3.0]
        print(f"{result['model']:<34}{result['form']:<6}{run:<30}{t1_text:<22}"
              f"{f'{value:.3f} ({low:.3f} to {high:.3f})':<22}{inside_task(t2_labels, score, t2_groups):<16.3f}"
              f"{f'{value - free_auroc:+.3f} ({difference_low:+.3f} to {difference_high:+.3f})':<26}"
              f"{result['seconds_500']:<10.2f}{result['seconds_2000']:<12.2f}{result['peak_memory_mb']:<7.0f}"
              f"{' '.join('yes' if line else 'no' for line in rule)}  {'STAYS' if all(rule) else 'out'}")
