"""Stage 2b of the verifier test (Part 3c, section 3c.7): is GLiDE better or worse than the self-check?

Each difference is GLiDE minus the self-check on the same items, with a 95 % interval from a bootstrap.
An interval that includes 0 means: this test cannot tell the two parts apart.

  When2Call, choice form  Correct choices of GLiDE in its choice form, against the self-check. The bootstrap draws items.
  When2Call, one output   AUROC and correct choices: each question of GLiDE against each statement of the self-check,
                          on the items that GLiDE got. The bootstrap draws items.
  EvalSafe-O*NET          The same answer as the reference. The bootstrap draws documents.

Usage: verifier_glide_compare.py <When2Call examples file> <self-check score file> <GLiDE choice score file>
                                 <GLiDE one-output score file> <folder of EvalSafe> <self-check p file> <GLiDE p file>
"""
import json
import sys

import numpy as np
import pyarrow.parquet as pq
from sklearn.metrics import roc_auc_score

EXAMPLES, SELFCHECK_SCORES, GLIDE_CHOICE, GLIDE_ONE_OUTPUT, EVALSAFE, SELFCHECK_P, GLIDE_P = sys.argv[1:8]
REPLIES = 4
ROUNDS = 2000
random = np.random.default_rng(0)


def with_interval(value_of, group_count):
    """value_of(indexes of groups) gives one number. Result: the number for all groups, and its 95 % interval."""
    draws = [value_of(random.integers(0, group_count, group_count)) for _ in range(ROUNDS)]
    return "{:+.3f} ({:+.3f} to {:+.3f})".format(value_of(np.arange(group_count)), *np.percentile(draws, [2.5, 97.5]))


examples = json.load(open(EXAMPLES))
selfcheck_runs = json.load(open(SELFCHECK_SCORES))["runs"]


def scores_and_good(run):
    """One row for each item that the run has: the scores of the 4 replies, and which reply is good."""
    part = [e for e in examples if e["id"] in run]
    return (np.array([run[e["id"]] for e in part]).reshape(-1, REPLIES),
            np.array([e["label"] == 1 for e in part]).reshape(-1, REPLIES))


def correct_choices(scores, good):
    return good[np.arange(len(scores)), scores.argmax(axis=1)].astype(float)


print("When2Call, choice form: GLiDE chooses 1 of 4 replies. The self-check chooses the reply with the highest p.")
glide, good = scores_and_good(json.load(open(GLIDE_CHOICE))["runs"]["GLiDE, choice form"])
glide_correct = correct_choices(glide, good)
for wording in sorted(selfcheck_runs):
    selfcheck_correct = correct_choices(*scores_and_good(selfcheck_runs[wording]))
    print(f"  {len(good)} items. GLiDE {glide_correct.mean():.1%}, the self-check with {wording} {selfcheck_correct.mean():.1%}, "
          f"difference {with_interval(lambda items: (glide_correct - selfcheck_correct)[items].mean(), len(good))}")

print("\nWhen2Call, one output: one p for each reply.")
for question, glide_run in sorted(json.load(open(GLIDE_ONE_OUTPUT))["runs"].items()):
    glide, good = scores_and_good(glide_run)
    for wording in sorted(selfcheck_runs):
        selfcheck, _ = scores_and_good({e: selfcheck_runs[wording][e] for e in glide_run})

        def auroc_difference(items):
            return roc_auc_score(good[items].ravel(), glide[items].ravel()) - roc_auc_score(good[items].ravel(), selfcheck[items].ravel())

        def choice_difference(items):
            return (correct_choices(glide, good) - correct_choices(selfcheck, good))[items].mean()

        print(f"  GLiDE with {question}, the self-check with {wording}, {len(good)} items:")
        print(f"    AUROC: GLiDE {roc_auc_score(good.ravel(), glide.ravel()):.3f}, the self-check {roc_auc_score(good.ravel(), selfcheck.ravel()):.3f}, "
              f"difference {with_interval(auroc_difference, len(good))}")
        print(f"    correct choices: GLiDE {correct_choices(glide, good).mean():.1%}, the self-check {correct_choices(selfcheck, good).mean():.1%}, "
              f"difference {with_interval(choice_difference, len(good))}")

print("\nEvalSafe-O*NET: the same answer as the reference.")
glide_p, selfcheck_p = json.load(open(GLIDE_P))["p"], json.load(open(SELFCHECK_P))["p"]
rows = [row for row in pq.read_table(EVALSAFE + "/questions.parquet", columns=["question_instance_id", "case_id", "consensus"]).to_pylist()
        if row["question_instance_id"] in glide_p]
reference_true = np.array([next(o["probability"] for o in row["consensus"]["probabilities"] if o["option"] == "true") > 0.5 for row in rows])
glide_agrees = (np.array([glide_p[row["question_instance_id"]] for row in rows]) > 0.5) == reference_true
selfcheck_agrees = (np.array([selfcheck_p[row["question_instance_id"]] for row in rows]) > 0.5) == reference_true
documents = sorted({row["case_id"] for row in rows})
of_document = np.array([documents.index(row["case_id"]) for row in rows])
# For each document: the sum of the differences of its questions, and the number of its questions.
difference_sum = np.bincount(of_document, glide_agrees.astype(float) - selfcheck_agrees)
question_count = np.bincount(of_document)
print(f"  {len(rows)} questions of {len(documents)} documents. GLiDE {glide_agrees.mean():.1%}, the self-check {selfcheck_agrees.mean():.1%}, "
      f"difference {with_interval(lambda chosen: difference_sum[chosen].sum() / question_count[chosen].sum(), len(documents))}")
