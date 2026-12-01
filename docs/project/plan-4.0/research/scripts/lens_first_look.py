"""First look: which score tells a passing candidate from a failing candidate?

Data: run `gemma_lens` on the ATLAS development server (2026-06-05).
314 LiveCodeBench tasks, one candidate of gemma-4-12b for each task, with the
pass flag of the sandbox and the stored hidden-state vector (3,840 numbers).

Scores, with the direction fixed before the run:
  length      shorter code passes more often
  difficulty  an easier task passes more often (the label of the task set)
  free        logistic regression on length and difficulty (the "free baseline")
  probe       logistic regression on the hidden-state vector (the lens idea,
              with the scaler and the fit inside each fold)
  small       P(yes) of a 0.8B model that reads the task and the code

Reading rule, written before the run:
  A score "has a signal of its own" only if its AUROC is above the AUROC of
  `free`, and the 95 % bootstrap interval of the difference does not hold zero.

Limit: one candidate for each task. The test shows whether a score finds the
tasks that fail. It cannot show whether a score picks the best of k candidates.
"""
import glob
import hashlib
import json
import math
import sys
import urllib.request

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SMALL_MODEL_URL = "http://127.0.0.1:18181/completion"
QUESTION = (
    "Does this program solve the problem correctly for all valid inputs? "
    "Answer with one word: yes or no."
)


def load_rows():
    questions = {}
    for line in open("datasets/.cache/livecodebench_v5.jsonl"):
        q = json.loads(line)
        questions[q["question_id"]] = q
    vectors = {}
    for line in open("results/gemma_lens/v3_lcb/embeddings_cache.jsonl"):
        e = json.loads(line)
        vectors[e["h"]] = e["v"]
    rows = []
    for path in sorted(glob.glob("results/gemma_lens/v3_lcb/per_task/*.json")):
        task = json.load(open(path))
        question = questions[task["task_id"].split("/")[1]]
        rows.append({
            "task_id": task["task_id"],
            "code": task["code"],
            "passed": int(task["passed"]),
            "difficulty": question["difficulty"],
            "question": question["question_content"],
            "vector": vectors.get(hashlib.sha256(task["code"].encode()).hexdigest()),
        })
    return rows


def out_of_fold(features, labels):
    """Score each sample with a model that did not see it. 5 folds, 5 repeats."""
    scores = np.zeros(len(labels))
    repeats = 5
    for seed in range(repeats):
        folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        for train, test in folds.split(features, labels):
            model = make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=2000))
            model.fit(features[train], labels[train])
            scores[test] += model.predict_proba(features[test])[:, 1] / repeats
    return scores


def small_model_scores(rows):
    """P(yes) from the first answer token. Results are kept in a file."""
    try:
        cache = json.load(open("small_scores.json"))
    except FileNotFoundError:
        cache = {}
    for i, row in enumerate(rows):
        if row["task_id"] in cache:
            continue
        # The server has a window of 8,192 tokens, so a very long text is cut.
        prompt = (f"Problem:\n{row['question'][:6000]}\n\nProgram:\n```python\n"
                  f"{row['code'][:12000]}\n```\n\n{QUESTION}")
        # A raw prompt in the chat form of the model, with thinking off and the answer started,
        # so that the first token is the verdict.
        body = json.dumps({
            "prompt": f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
                      "<think>\n\n</think>\n\nOne-word answer:",
            "n_predict": 1, "temperature": 0, "n_probs": 20,
        }).encode()
        request = urllib.request.Request(SMALL_MODEL_URL, body, {"Content-Type": "application/json"})
        reply = json.load(urllib.request.urlopen(request, timeout=300))
        top = reply["completion_probabilities"][0]["top_logprobs"]
        p_yes = sum(math.exp(t["logprob"]) for t in top if t["token"].strip().lower() == "yes")
        p_no = sum(math.exp(t["logprob"]) for t in top if t["token"].strip().lower() == "no")
        # The model sometimes starts with bold marks. The share of yes among yes and no is still usable.
        if p_yes + p_no < 0.01:
            sys.exit(f"The model did not answer yes or no for {row['task_id']}: {top[:3]}")
        cache[row["task_id"]] = p_yes / (p_yes + p_no)
        if i % 25 == 0:
            json.dump(cache, open("small_scores.json", "w"))
            print(f"small model: {i} of {len(rows)}", flush=True)
    json.dump(cache, open("small_scores.json", "w"))
    return np.array([cache[row["task_id"]] for row in rows])


def auroc_with_interval(labels, score, baseline=None, rounds=2000):
    """AUROC, and the 95 % bootstrap interval of (score - baseline) when given."""
    rng = np.random.default_rng(0)
    value = roc_auc_score(labels, score)
    samples = []
    while len(samples) < rounds:
        pick = rng.integers(0, len(labels), len(labels))
        if labels[pick].min() == labels[pick].max():
            continue
        sample = roc_auc_score(labels[pick], score[pick])
        if baseline is not None:
            sample -= roc_auc_score(labels[pick], baseline[pick])
        samples.append(sample)
    low, high = np.percentile(samples, [2.5, 97.5])
    return value, low, high


def main():
    rows = load_rows()
    with_vector = [r for r in rows if r["vector"] is not None]
    print(f"tasks: {len(rows)}, with a stored vector: {len(with_vector)}")
    rows = with_vector
    labels = np.array([r["passed"] for r in rows])
    print(f"passed: {labels.sum()}, failed: {len(labels) - labels.sum()}")

    level = {"easy": 2.0, "medium": 1.0, "hard": 0.0}
    length = np.array([-math.log(len(r["code"]) + 1) for r in rows])
    difficulty = np.array([level[r["difficulty"]] for r in rows])
    scores = {
        "length": length,
        "difficulty": difficulty,
        "free": out_of_fold(np.column_stack([length, difficulty]), labels),
        "probe": out_of_fold(np.array([r["vector"] for r in rows]), labels),
    }
    if "--small" in sys.argv:
        scores["small"] = small_model_scores(rows)

    print(f"\n{'score':<11}{'AUROC':>7}   95 % interval of (score - free)")
    for name, score in scores.items():
        value, low, high = auroc_with_interval(labels, score, scores["free"])
        print(f"{name:<11}{value:>7.3f}   {low:+.3f} to {high:+.3f}")

    print("\nAUROC inside each difficulty level (the level of the task cannot help here)")
    for name in ("easy", "medium", "hard"):
        inside = np.array([r["difficulty"] == name for r in rows])
        counts = f"{labels[inside].sum()} pass, {inside.sum() - labels[inside].sum()} fail"
        if labels[inside].min() == labels[inside].max():
            print(f"{name:<8}{counts:<22}one class only")
            continue
        parts = "  ".join(
            f"{key} {roc_auc_score(labels[inside], score[inside]):.2f}"
            for key, score in scores.items() if key not in ("difficulty", "free")
        )
        print(f"{name:<8}{counts:<22}{parts}")


main()
