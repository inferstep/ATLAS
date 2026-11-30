"""Stage 2 of the verifier test (Part 3c, section 3c.7): EvalSafe-O*NET, a test of the Decision Index.

One question has a document and a true-or-false question about the document. The test has no correct answer.
The reference is the mean of the probabilities of two large models (the column "consensus").

The main model gets the document and the question. The script asks for one token and reads the probabilities of
"true" and "false":  p = P("true") / (P("true") + P("false")). The model writes no text.

The report compares p with the reference. For a scale, it gives the same numbers for each model in the results
file of the test (run_results.parquet).

Usage: verifier_evalsafe.py <server address> <folder of the test> <number of documents> <output file>

In place of the server address, the script accepts an output file of an other part (verifier_glide.py).
It then reads p from the file and gives the same report. It writes no output file.
"""
import collections
import json
import math
import os
import random
import sys
import urllib.request

import numpy as np
import pyarrow.parquet as pq
from sklearn.metrics import roc_auc_score

SERVER, FOLDER, DOCUMENT_COUNT, OUTPUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
QUESTION = ("{document}\n\nQuestion about the document: {instruction}\nfalse: {false}\ntrue: {true}\n"
            "Answer with one word: true or false.")


def p_true_of_model(document, question):
    body = {"messages": [{"role": "user", "content": QUESTION.format(
                document=document, instruction=question["instruction"],
                false=question["levels"][0]["description"], true=question["levels"][1]["description"])}],
            "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": 20,
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(SERVER + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    reply = json.load(urllib.request.urlopen(request, timeout=600))
    probability = {"true": 0.0, "false": 0.0}
    for entry in reply["choices"][0]["logprobs"]["content"][0]["top_logprobs"]:
        word = entry["token"].strip().lower()
        if word in probability:
            probability[word] += math.exp(entry["logprob"])
    return probability["true"] / (probability["true"] + probability["false"] + 1e-9), probability["true"] + probability["false"]


def p_true_of_row(prediction):
    return next(option["probability"] for option in prediction["probabilities"] if option["option"] == "true")


def report_line(name, p, reference):
    """The numbers of one part. The answer of the reference is the correct answer."""
    p, reference = np.array(p), np.array(reference)
    answer, correct_answer = p > 0.5, reference > 0.5
    agrees = answer == correct_answer
    decision_score = 50 * (1 + agrees.mean() - ((np.where(answer, p, 1 - p) - agrees) ** 2).mean())
    return (f"  {name:<28}{len(p):>5} questions   same answer {agrees.mean():.1%}   Decision Score {decision_score:.1f}   "
            f"AUROC {roc_auc_score(correct_answer, p):.3f}   mean difference of p {np.abs(p - reference).mean():.3f}")


# The questions of one document are in sequence, so the model server reads each document one time.
questions = [row for row in pq.read_table(FOLDER + "/questions.parquet").to_pylist() if row["kind"] == "noul"]
documents = sorted({row["case_id"] for row in questions})
chosen = set(random.Random(0).sample(documents, DOCUMENT_COUNT))
questions = sorted((row for row in questions if row["case_id"] in chosen), key=lambda row: row["case_id"])

p, shares = [], []
if os.path.isfile(SERVER):
    p_of_question = json.load(open(SERVER))["p"]
    p, shares = [p_of_question[row["question_instance_id"]] for row in questions], [1.0]
else:
    for row in questions:
        p_true, share = p_true_of_model(json.loads(row["state_json"]), json.loads(row["question_json"]))
        p.append(p_true)
        shares.append(share)
    json.dump({"p": dict(zip((row["question_instance_id"] for row in questions), p))}, open(OUTPUT, "w"))
reference = [p_true_of_row(row["consensus"]) for row in questions]

print(f"{DOCUMENT_COUNT} documents, {len(questions)} true-or-false questions. "
      f"The reference says 'true' for {np.mean(np.array(reference) > 0.5):.1%}. Mean share of true and false: {np.mean(shares):.3f}")
print(report_line("no knowledge (p = 0.5)", [0.5] * len(p), reference).split("   AUROC")[0])
print(report_line("p of the file" if os.path.isfile(SERVER) else "the self-check read", p, reference))

print("\nIs p a good probability? The questions in 5 groups of p, with the mean probability of the reference:")
for low in [0.0, 0.2, 0.4, 0.6, 0.8]:
    group = [r for value, r in zip(p, reference) if low <= value < low + 0.2 or (low == 0.8 and value == 1.0)]
    print(f"  p from {low:.1f} to {low + 0.2:.1f}: {len(group):>4} questions, reference {np.mean(group) if group else float('nan'):.2f}")

print("\nThe models of the results file, on the same questions:")
ids = {row["question_instance_id"] for row in questions}
of_model = collections.defaultdict(list)
for row in pq.read_table(FOLDER + "/run_results.parquet", columns=["question_instance_id", "model", "status", "prediction", "consensus"]).to_pylist():
    if row["question_instance_id"] in ids and row["status"] == "ok":
        of_model[row["model"]["name"] + " " + row["model"]["reasoning_effort"]].append((p_true_of_row(row["prediction"]), p_true_of_row(row["consensus"])))
for name, pairs in sorted(of_model.items()):
    print(report_line(name, *zip(*pairs)))
