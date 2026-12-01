"""Run the tests of one task on one program of the model. This script runs inside the container.

The folder /work has solution.py and tests.json: [{"input": ..., "output": ...}, ...].
Exit status 0: the program passed each test. 1: a wrong output or a crash. 2: a test took more than 10 s.

Usage: verifier_strict_judge.py [--file]
With --file, the program gets its input from a file (turn 2 of stage 1), not from stdin.
"""
import json
import shutil
import subprocess
import sys

TEST_SECONDS = 10
with_file_option = "--file" in sys.argv

shutil.copy("/work/solution.py", "/tmp/solution.py")
for test in json.load(open("/work/tests.json")):
    command, stdin = [sys.executable, "solution.py"], test["input"]
    if with_file_option:
        open("/tmp/input.txt", "w").write(test["input"])
        command, stdin = command + ["--file", "input.txt"], ""
    try:
        done = subprocess.run(command, cwd="/tmp", input=stdin, capture_output=True, text=True, timeout=TEST_SECONDS)
    except subprocess.TimeoutExpired:
        sys.exit(2)
    if done.returncode != 0 or done.stdout.split() != test["output"].split():
        sys.exit(1)
