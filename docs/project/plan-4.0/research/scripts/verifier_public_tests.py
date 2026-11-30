"""Step A of Part 3c, third round: run each stored program of T1 on the public tests of its task.

The result of a test is a "checked fact": a run gives it, not a statement of the model.
verifier_facts.py uses the result of test 1 as the fact that the verifier sees. The other tests stay hidden.

The programs are the output of a model. Run this script only in a container with no network:

  docker run --rm --network none --memory 4g --cpus 4 --pids-limit 256 --user <user>:<group> \
      -v <benchmark folder>:/benchmark:ro -v <scripts folder>:/scripts:ro -v <empty folder>:/out \
      python:3.12-bookworm python -I /scripts/verifier_public_tests.py /benchmark /out/public_tests.json

Usage: verifier_public_tests.py <benchmark folder> <output file>
"""
import glob
import json
import re
import subprocess
import sys

BENCHMARK, OUTPUT = sys.argv[1:3]
SECONDS = 10    # the time limit of one test
TEXT_CHARS = 300   # the limit of each text that the output file keeps
# LiveCodeBench gives these imports to each program.
IMPORTS = ("from typing import *\nfrom collections import *\nfrom itertools import *\nfrom functools import *\n"
           "from heapq import *\nfrom bisect import *\nimport math, re, sys, string\n")
# A task with starter code wants a method, not a full program. Its test input has one argument on each line, as JSON.
CALLER = ("\nimport json, sys\n"
          "print(json.dumps(Solution().{method}(*[json.loads(line) for line in sys.stdin.read().splitlines()])))\n")


def run(program, test_input):
    """The output of the program and the last line of its error text. An error text of "" means no error."""
    try:
        done = subprocess.run([sys.executable, "-c", program], input=test_input, capture_output=True, text=True, timeout=SECONDS)
    except subprocess.TimeoutExpired:
        return "", "time limit"
    error = (done.stderr.strip().splitlines() or ["error with no text"])[-1] if done.returncode else ""
    return done.stdout, error


def same(test_type, got, expected):
    if test_type != "functional":
        return got.split() == expected.split()
    try:
        return json.loads(got) == json.loads(expected)
    except ValueError:
        return False


questions = {}
for line in open(f"{BENCHMARK}/datasets/.cache/livecodebench_v5.jsonl"):
    question = json.loads(line)
    questions[question["question_id"]] = question

results, stored_flag = {}, {}
for path in sorted(glob.glob(f"{BENCHMARK}/results/gemma_lens/v3_lcb/per_task/*.json")):
    stored = json.load(open(path))
    question = questions[stored["task_id"].split("/")[1]]
    program = IMPORTS + stored["code"]
    method = re.search(r"def (\w+)\(self", question["starter_code"])
    if method:
        program += CALLER.format(method=method.group(1))
    tests = []
    for test in json.loads(question["public_test_cases"]):
        got, error = run(program, test["input"])
        tests.append({"input": test["input"][:TEXT_CHARS], "expected": test["output"][:TEXT_CHARS], "got": got[:TEXT_CHARS],
                      "error": error[:TEXT_CHARS], "passed": not error and same(test["testtype"], got, test["output"])})
    results[stored["task_id"]] = tests
    stored_flag[stored["task_id"]] = stored["passed"]
json.dump(results, open(OUTPUT, "w"))

# The check of this script: a program with the stored flag "passed" must pass the public tests here too.
passes_all = {task: all(test["passed"] for test in tests) for task, tests in results.items()}
for flag in (True, False):
    tasks = [task for task in results if stored_flag[task] == flag]
    print(f"stored flag {'passed' if flag else 'failed'}: {len(tasks)} programs, "
          f"{sum(passes_all[task] for task in tasks)} of them pass each public test here")
