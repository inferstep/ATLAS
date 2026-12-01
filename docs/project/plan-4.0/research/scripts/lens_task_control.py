"""Control for the first look at the lens: can free text features do the work of the probe on hidden states?

The stored run has one program for each task. So a probe can learn "this task is hard" and not "this program is wrong".
The control gives a plain classifier only the text of the task, or only the text of the program.
If the probe adds nothing to these free features, the stored data shows no value of the hidden states.

Run on a CPU from the benchmark folder, with lens_first_look.py in the Python path: python3 lens_task_control.py
"""
import math

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

import lens_first_look as first


def text_features(texts):
    """50 numbers for each text. The fit uses no pass or fail label, so it cannot leak the answer."""
    counts = TfidfVectorizer(sublinear_tf=True, min_df=2, token_pattern=r"[A-Za-z_]\w+").fit_transform(texts)
    return TruncatedSVD(n_components=50, random_state=0).fit_transform(counts)


rows = [row for row in first.load_rows() if row["vector"] is not None]
labels = np.array([row["passed"] for row in rows])
level = {"easy": 2.0, "medium": 1.0, "hard": 0.0}
free = np.column_stack([[-math.log(len(row["code"]) + 1) for row in rows], [level[row["difficulty"]] for row in rows]])
task_text = text_features([row["question"] for row in rows])
code_text = text_features([row["code"] for row in rows])
vectors = np.array([row["vector"] for row in rows])
all_free = np.column_stack([free, task_text, code_text])

scores = {
    "length and difficulty": first.out_of_fold(free, labels),
    "task text": first.out_of_fold(task_text, labels),
    "program text": first.out_of_fold(code_text, labels),
    "all free features": first.out_of_fold(all_free, labels),
    "probe on hidden states": first.out_of_fold(vectors, labels),
    "all free features + probe": first.out_of_fold(np.column_stack([all_free, vectors]), labels),
}
print(f"tasks: {len(rows)}, passed: {labels.sum()}")
for name, score in scores.items():
    value, low, high = first.auroc_with_interval(labels, score)
    print(f"{name:28} AUROC {value:.3f}  [{low:.3f}, {high:.3f}]")
for name, baseline in (("probe on hidden states", "all free features"), ("all free features + probe", "all free features")):
    value, low, high = first.auroc_with_interval(labels, scores[name], scores[baseline])
    print(f"{name} minus {baseline}: 95 % interval of the difference [{low:+.3f}, {high:+.3f}]")
