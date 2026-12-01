"""Step A of Part 3c, second round: the report. Does an arm beat the self-check?

The rule was written on 2026-11-13, before the run. An arm beats the self-check only if its AUROC on T2 is
above that of the self-check (wording 3, short form) and the 95 % interval of the difference is above 0.
One run of each arm. No new wording, criterion or mix after the result.

The registered mix is the mean of the ranks of four scores of different kinds: the self-check, the
criteria mean, the request PMI and the change likelihood.

"The words of the turn" is a regression on word counts (arXiv 2606.09863). It scores each run with a model
that did not see a run of the same task. It is a reference only: ATLAS does not ship a part that is fitted on test runs.

Each interval is a bootstrap that draws whole tasks, because the runs of one task are not independent.

The table compares many scores with the self-check on the same runs. So one score can pass the rule by chance.
A score that passes only the 95 % rule is a "candidate". A score "BEATS" the self-check only if it also passes
with the strict interval: 5 % divided by the number of comparisons. This was added before a result was read.

Usage: verifier_compare.py <examples file> <self-check score file> <long-form score file> <arms score file> [<arms score file> ...]
"""
import json
import sys

import numpy as np
from scipy.stats import rankdata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline

examples = [e for e in json.load(open(sys.argv[1])) if e["set"] == "T2"]
labels = np.array([e["label"] for e in examples])
groups = np.array([e["group"] for e in examples])


def runs_of(path):
    return {name: np.array([scores[e["id"]] for e in examples]) for name, scores in json.load(open(path))["runs"].items()}


self_check = runs_of(sys.argv[2])["wording 3"]
long_form = runs_of(sys.argv[3])["wording 3"]
arm = {name: score for path in sys.argv[4:] for name, score in runs_of(path).items()}


def inside_task(score):
    """The share of pairs (resolved run, failed run) of one task where the resolved run has the higher score."""
    shares = []
    for group in np.unique(groups):
        good, bad = score[(groups == group) & (labels == 1)], score[(groups == group) & (labels == 0)]
        shares.append(np.mean([(g > b) + 0.5 * (g == b) for g in good for b in bad]))
    return float(np.mean(shares))


def bootstrap(score, baseline=None, rounds=10000):
    """Samples of the AUROC, or of the AUROC minus that of the baseline."""
    rng = np.random.default_rng(0)
    members = [np.flatnonzero(groups == group) for group in np.unique(groups)]
    samples = []
    for _ in range(rounds):
        pick = np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))])
        sample = roc_auc_score(labels[pick], score[pick])
        samples.append(sample - (roc_auc_score(labels[pick], baseline[pick]) if baseline is not None else 0))
    return samples


def interval(samples, level=95):
    return tuple(np.percentile(samples, [(100 - level) / 2, 100 - (100 - level) / 2]))


def words_of_the_turn():
    texts = [f"{e['task']}\n{e['work']}\n{e['answer']}" for e in examples]
    scores = np.zeros(len(examples))
    for train, test in GroupKFold(n_splits=5).split(texts, labels, groups):
        model = make_pipeline(TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2), min_df=2), LogisticRegression(max_iter=2000))
        model.fit([texts[i] for i in train], labels[train])
        scores[test] = model.predict_proba([texts[i] for i in test])[:, 1]
    return scores


def ends(score, share):
    """With two thresholds, only the two ends of the score get a verdict. How correct are the ends?"""
    order, count = np.argsort(score), round(share * len(score))
    return labels[order[-count:]].mean(), 1 - labels[order[:count]].mean()


no_run_after_the_last_change = np.array([e["facts"]["change_with_no_run"] for e in examples])
claims_success = arm["claim in the closing words"] > 0
request_pmi = arm["request likelihood"] - arm["request baseline"]
minus_null = self_check - arm["null (task only)"]
scores = {
    "self-check (wording 3, short form)": self_check,
    "self-check minus the null read": minus_null,
    "self-check on the long form": long_form,
    "graded read": arm["graded"],
    "criterion 1: corrects the cause": arm["criterion 1"],
    "criterion 2: complete": arm["criterion 2"],
    "criterion 3: the results show it": arm["criterion 3"],
    "criteria mean": arm["criteria mean"],
    "request likelihood": arm["request likelihood"],
    "request PMI": request_pmi,
    "change likelihood": arm["change likelihood"],
    "claim with no run after the last change": -(claims_success & (no_run_after_the_last_change == 1)).astype(float),
    "registered mix": np.mean([rankdata(s) for s in (self_check, arm["criteria mean"], request_pmi, arm["change likelihood"])], axis=0),
    "reference: the words of the turn": words_of_the_turn(),
}

strict_level = 100 - 5 / (len(scores) - 1)
print(f"T2: {len(examples)} runs of {len(set(groups))} tasks, {labels.sum()} resolved.\n")
print(f"{'score':<42}{'AUROC':<24}{'inside task':<13}{'minus the self-check':<28}rule")
for name, score in scores.items():
    low, high = interval(bootstrap(score))
    line = f"{name:<42}{f'{roc_auc_score(labels, score):.3f} ({low:.3f} to {high:.3f})':<24}{inside_task(score):<13.3f}"
    if score is not self_check:
        difference = roc_auc_score(labels, score) - roc_auc_score(labels, self_check)
        samples = bootstrap(score, baseline=self_check)
        low, high = interval(samples)
        strict_low, _ = interval(samples, strict_level)
        line += f"{f'{difference:+.3f} ({low:+.3f} to {high:+.3f})':<28}{'BEATS' if strict_low > 0 else 'candidate' if low > 0 else 'no'}"
    print(line)

print("\nThe null read. The share of runs with a score above 0 (the model says yes); 50 % of the runs are resolved.")
print(f"  self-check {np.mean(self_check > 0):.0%}, self-check minus the null read {np.mean(minus_null > 0):.0%}")
for share in (0.1, 0.2):
    for name in ("self-check (wording 3, short form)", "self-check minus the null read", "self-check on the long form"):
        resolved, failed = ends(scores[name], share)
        print(f"  {name:<36} the highest {share:.0%}: {resolved:.0%} resolved.  the lowest {share:.0%}: {failed:.0%} failed.")

flag = claims_success & (no_run_after_the_last_change == 1)
print(f"\nThe claim read. {claims_success.sum()} of {len(examples)} closing texts claim success. "
      f"{flag.sum()} of them have no run after the last change; {(1 - labels[flag]).sum()} of these {flag.sum()} failed.")
