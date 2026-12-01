"""The strict label of the pilot test of the verifier (Part 3c, section 3c.7).

The first label used the public tests after test 1: 2 tests for most tasks. A wrong program can pass 2 tests.
This script gives each example the label from the tests of a tests file, and writes a new examples file.
The report (verifier_pilot_report.py) reads the new examples file with no change.

A program is good if it passes each test, with 10 s for each test. An example with no program is bad.
An end of turn 2 (stage 1) is good if the program passes with stdin and with the option --file.
Each program of the model runs in a container with no network (verifier_strict_judge.py runs the tests there).

Usage: verifier_strict_label.py <examples file> <runs folder> <tests file> <new examples file>
The tests file is JSON: {task id: [{"input": ..., "output": ...}, ...]}.
"""
import collections
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import tempfile

JUDGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verifier_strict_judge.py")
RESULT_OF_STATUS = {0: "passed", 1: "wrong output or crash", 2: "too slow"}
PARALLEL_PROGRAMS = 4   # of 8 CPUs, so that a program does not get slower through the other programs

examples_file, runs_folder, tests_file, new_examples_file = sys.argv[1:5]
examples = json.load(open(examples_file))
tests_of = json.load(open(tests_file))


def judge(program, tests, with_file_option):
    """Run the tests on the program in a container with no network. Gives a value of RESULT_OF_STATUS."""
    with tempfile.TemporaryDirectory() as folder:
        os.chmod(folder, 0o755)   # the container has no capabilities, so it reads the folder as "other"
        open(os.path.join(folder, "solution.py"), "wb").write(program)
        json.dump(tests, open(os.path.join(folder, "tests.json"), "w"))
        status = subprocess.run(
            ["docker", "run", "--rm", "--network", "none", "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
             "--memory", "2g", "--cpus", "1", "-v", f"{folder}:/work:ro", "-v", f"{JUDGE}:/judge.py:ro",
             "python:3.12-bookworm", "python", "/judge.py"] + (["--file"] if with_file_option else []),
            capture_output=True).returncode
    return RESULT_OF_STATUS.get(status, "wrong output or crash")   # an other status: the container stopped the program


def strict_result(example):
    """The result of the example with the tests of the tests file."""
    session, turn, key = example["id"].replace(" with session facts", "").split("/")
    snapshot = os.path.join(runs_folder, session, "captures", f"{key}-snapshot")
    if not os.path.exists(snapshot):
        return "no program"
    program, tests = open(snapshot, "rb").read(), tests_of[example["group"]]
    ways = [False] if turn == "turn 1" else [False, True]
    for with_file_option in ways:
        cache_key = (example["group"], hashlib.sha256(program).hexdigest(), with_file_option)
        if cache_key not in result_of_program:
            result_of_program[cache_key] = judge(program, tests, with_file_option)
        if result_of_program[cache_key] != "passed":
            return result_of_program[cache_key]
    return "passed"


result_of_program = {}
# One thread for each task: the states of one task have the same programs many times, and the cache is per task.
by_task = collections.defaultdict(list)
for example in examples:
    by_task[example["group"]].append(example)
with concurrent.futures.ThreadPoolExecutor(PARALLEL_PROGRAMS) as pool:
    results = pool.map(lambda part: [strict_result(example) for example in part], by_task.values())
    for part, part_results in zip(by_task.values(), results):
        for example, result in zip(part, part_results):
            example["first_label"], example["strict_result"] = example["label"], result
            example["label"] = int(result == "passed")

json.dump(examples, open(new_examples_file, "w"))
for kind in sorted({e["set"] for e in examples}):
    part = [e for e in examples if e["set"] == kind]
    changes = collections.Counter((e["first_label"], e["strict_result"]) for e in part if e["first_label"] != e["label"])
    print(f"{kind}: {len(part)} examples, {sum(e['label'] for e in part)} good with the strict label, "
          f"{sum(e['first_label'] for e in part)} good with the first label, {sum(changes.values())} labels changed")
    for (first_label, result), count in sorted(changes.items()):
        print(f"  first label {'good' if first_label else 'bad'}, strict result '{result}': {count}")
