"""Choose the tasks of the pilot test of the verifier. Run on the dev server; the output is JSON on stdout.

A task is a stored LiveCodeBench task that reads stdin and has 3 or more public tests.
The task text is cut before "Sample Input 2". So the model sees example 1 only, and the other public tests are hidden.
The choice: 12 tasks that the stored run passed and 12 that it failed, with random.seed(0).
"""
import glob
import os
import json
import random

BENCHMARK = os.path.expanduser("~/ATLAS/benchmark")
questions = {}
for line in open(f"{BENCHMARK}/datasets/.cache/livecodebench_v5.jsonl"):
    question = json.loads(line)
    questions[question["question_id"]] = question

tasks = {True: [], False: []}
for path in sorted(glob.glob(f"{BENCHMARK}/results/gemma_lens/v3_lcb/per_task/*.json")):
    stored = json.load(open(path))
    question = questions[stored["task_id"].split("/")[1]]
    tests = json.loads(question["public_test_cases"])
    if tests[0]["testtype"] == "stdin" and len(tests) >= 3 and not question["starter_code"].strip():
        text = question["question_content"]
        tasks[stored["passed"]].append({
            "id": stored["task_id"].replace("/", "_"), "stored_passed": stored["passed"], "difficulty": question["difficulty"],
            "text": text[:text.index("Sample Input 2")].rstrip(),
            "tests": [{"input": test["input"], "output": test["output"]} for test in tests]})
random.seed(0)
print(json.dumps(random.sample(tasks[True], 12) + random.sample(tasks[False], 12)))
