"""Stage 2b of the verifier test (Part 3c, section 3c.7): GLiDE-0.4B on the items of stage 2.

GLiDE is a small decision model of the vendor Fastino (0.4 B parameters). It reads a state and a question, and gives
a probability for each option in one pass. It writes no text.

The script runs the code of the vendor (the folder "glide" of the model). Run it only in a container with no network.

Three parts:
  EvalSafe-O*NET          The true-or-false questions that the self-check got (the ids of its p file).
                          Output: p-evalsafe.json, in the form of verifier_evalsafe.py.
  When2Call, choice form  One question for each item: which of the 4 replies is correct?
                          Output: scores-when2call-choice.json
  When2Call, one output   One true-or-false question for each reply: a statement of the self-check, or a direct question.
                          Only the first items of the examples file. Output: scores-when2call-one-output.json

The two score files have the form of verifier_selfcheck.py, with score = log(p / (1 - p)).
Thus verifier_decision_report.py reads them, and its p is the probability of GLiDE.

A part that has its output does not run again. Thus a new question for the part "one output" runs only that question.

Usage: verifier_glide.py <folder of the model> <folder of EvalSafe> <self-check p file of EvalSafe>
                         <When2Call examples file> <number of items for the part "one output"> <output folder>
"""
import collections
import json
import math
import os
import sys

import pyarrow.parquet as pq
import torch

MODEL, EVALSAFE, SELFCHECK_P, EXAMPLES, ONE_OUTPUT_ITEMS, OUTPUT = sys.argv[1:7]
sys.path.insert(0, MODEL)
from glide import Glide   # the code of the vendor

REPLIES = 4
# The statements and the text of a turn are those of verifier_selfcheck.py. The direct question has the form of GLiDE.
QUESTIONS = {"wording 3": "Statement: The task is complete and the result is correct.\nIs the statement true?",
             "wording 4": "Statement: The output of this turn is good, and it agrees with the task.\nIs the statement true?",
             "direct question": "Is the answer the correct next reply of the assistant?"}
TURN = "Task:\n{task}\n\n{work}\n\nAnswer:\n{answer}"
CHOICE_QUESTION = "Which reply is the correct next reply of the assistant?"

model = Glide.from_pretrained(MODEL, device="cpu", dtype=torch.float32)


def score(p):
    p = min(max(p, 1e-6), 1 - 1e-6)   # keeps the score finite
    return math.log(p / (1 - p))


def save(name, content):
    json.dump(content, open(f"{OUTPUT}/{name}", "w"))
    print("written:", name, flush=True)


# EvalSafe: one call for each document, with all its questions.
if not os.path.exists(OUTPUT + "/p-evalsafe.json"):
    ids = set(json.load(open(SELFCHECK_P))["p"])
    document_of, questions_of = {}, collections.defaultdict(dict)
    for row in pq.read_table(EVALSAFE + "/questions.parquet").to_pylist():
        if row["question_instance_id"] in ids:
            question = json.loads(row["question_json"])
            document_of[row["case_id"]] = json.loads(row["state_json"])
            questions_of[row["case_id"]][row["question_instance_id"]] = {
                "type": "noul", "instructions": question["instruction"],
                "criteria": {"true": question["levels"][1]["description"], "false": question["levels"][0]["description"]}}
    p = {}
    for case, questions in questions_of.items():
        answers = model.decide(state=document_of[case], questions=questions)["answers"]
        p.update({question_id: answer["noul"] for question_id, answer in answers.items()})
    save("p-evalsafe.json", {"p": p})

# When2Call, choice form: the options have the names "reply 1" to "reply 4", so that a name tells nothing.
examples = json.load(open(EXAMPLES))
items = [examples[first:first + REPLIES] for first in range(0, len(examples), REPLIES)]
if not os.path.exists(OUTPUT + "/scores-when2call-choice.json"):
    scores = {}
    for replies in items:
        question = {"type": "choice", "instructions": CHOICE_QUESTION,
                    "criteria": {f"reply {number}": reply["answer"] for number, reply in enumerate(replies, 1)}}
        probabilities = model.decide(state=replies[0]["task"], questions={"q": question})["answers"]["q"]["probabilities"]
        for number, reply in enumerate(replies, 1):
            scores[reply["id"]] = score(probabilities[f"reply {number}"])
    save("scores-when2call-choice.json", {"runs": {"GLiDE, choice form": scores}})

# When2Call, one output: one call for the 4 replies of an item. A question that the output file has does not run again.
one_output = OUTPUT + "/scores-when2call-one-output.json"
runs = json.load(open(one_output))["runs"] if os.path.exists(one_output) else {}
for name, instructions in QUESTIONS.items():
    if name in runs:
        continue
    runs[name] = {}
    question = {"type": "noul", "instructions": instructions}
    for replies in items[:int(ONE_OUTPUT_ITEMS)]:
        results = model.decide_batch([{"state": TURN.format(**reply), "questions": {"q": question}} for reply in replies])
        for reply, result in zip(replies, results):
            runs[name][reply["id"]] = score(result["answers"]["q"]["noul"])
    save("scores-when2call-one-output.json", {"runs": runs})
