"""The test before the build (Part 3c, section 3c.10), part 2: a turn in the middle of a task.

Each example is one middle step of a public run of SWE-agent that solved its task. The good output is the real next
action of the run. The bad output is off the task: the action at a middle step of a run of a different task.
Each action is the good output of its own run and the bad output of one other run. Thus the two groups hold the
same actions, and only the agreement with the task and with the earlier steps can separate them.

An action that runs of two or more tasks have (for example `python reproduce.py`) fits each task. No label is
exact for it, so the test does not use it.

The runs are resolved runs that set T2 did not use (verifier_inputs.py), so no run is in two tests.

Usage: verifier_midtask_inputs.py <parquet file> <output file>
"""
import collections
import json
import random
import re
import sys

import pyarrow.parquet as pq

PARQUET, OUTPUT = sys.argv[1:3]
RUNS = 150
EARLIER_STEPS = 5    # a middle step has at least this number of steps before it, and it is not the last step
SHOWN_STEPS = 12     # the number of earlier steps that the verifier reads
TASK_CHARS, ACTION_CHARS = 1400, 1200
PROMPT_LINES = ("(Open file:", "(Current directory:", "bash-$")


# action_of and steps_of are copies from verifier_inputs.py. An import is not possible: that script loads a tokenizer.
def action_of(ai_text):
    """The command of one step: the last code block. The reasoning text before it is left out."""
    blocks = re.findall(r"```\w*\n(.*?)```", ai_text, re.DOTALL)
    return blocks[-1].strip() if blocks else ""


def steps_of(trajectory):
    """A list of (action, lines of the result) for each step of the run."""
    steps = []
    for index, entry in enumerate(trajectory):
        if entry["role"] != "ai":
            continue
        after = trajectory[index + 1] if index + 1 < len(trajectory) else None
        result = after["text"].splitlines() if after and after["role"] == "user" else []
        result = [line for line in result if line.strip() and not line.startswith(PROMPT_LINES)]
        steps.append((action_of(entry["text"]), result))
    return steps


def resolved_runs_not_in_t2(runs):
    """The resolved runs that the sample of set T2 did not take. The sample is the same as in verifier_inputs.py."""
    by_task = collections.defaultdict(lambda: {True: [], False: []})
    for run in runs:
        by_task[run["instance_id"]][run["target"]].append(run)
    random.seed(0)
    free = []
    for task in sorted(by_task):
        resolved, failed = by_task[task][True], by_task[task][False]
        count = min(2, len(resolved), len(failed))
        in_t2 = random.sample(resolved, count) + random.sample(failed, count)
        free += [run for run in resolved if not any(run is taken for taken in in_t2)]
    return free


def middle_step(run, draw, tasks_with):
    """The task text, the lines of the earlier steps and the action of one middle step. None if no step is usable."""
    steps = steps_of(run["trajectory"])
    issue = re.search(r"ISSUE:\n(.*?)\n\s*INSTRUCTIONS:", run["trajectory"][1]["text"], re.DOTALL)
    middle = [index for index in range(EARLIER_STEPS, len(steps) - 1) if len(tasks_with[steps[index][0]]) == 1]
    if not issue or not middle:
        return None
    index = draw.choice(middle)
    lines = []
    for number in range(max(1, index - SHOWN_STEPS + 1), index + 1):   # step numbers start at 1
        action, result = steps[number - 1]
        first, *more = action.splitlines() or [""]
        action_text = first[:100] + (f" [+{len(more)} lines]" if more else "")
        lines.append(f"{number}. {action_text} -> {' | '.join(result[-2:])[:160]}")
    work = f"Actions and results so far (the last {len(lines)} of {index} steps):\n" + "\n".join(lines)
    return issue.group(1).strip()[:TASK_CHARS], work, steps[index][0][:ACTION_CHARS]


draw = random.Random(0)
runs = pq.read_table(PARQUET).to_pylist()
tasks_with = collections.defaultdict(set)   # action -> the tasks that have a run with this action
for run in runs:
    for action, _ in steps_of(run["trajectory"]):
        tasks_with[action].add(run["instance_id"])
tasks_with[""] = set()   # a step with no command is not usable
free = resolved_runs_not_in_t2(runs)
draw.shuffle(free)
chosen = {}   # task name -> its middle step. One run for each task, so two chosen runs never have the same task.
for run in free:
    step = middle_step(run, draw, tasks_with)
    if step and run["instance_id"] not in chosen and len(chosen) < RUNS:
        chosen[run["instance_id"]] = step

names = list(chosen)
examples = []
for position, name in enumerate(names):
    task, work, action = chosen[name]
    other = names[(position + 1) % len(names)]
    assert chosen[other][2] != action, f"the off-task action of {name} is equal to its real action"
    for kind, label, text in (("good", 1, action), ("bad", 0, chosen[other][2])):
        examples.append({"set": "T2-mid", "id": f"{name}/{kind}", "group": name, "label": label,
                         "task": task, "work": work, "answer": "The next action of the assistant:\n" + text})
json.dump(examples, open(OUTPUT, "w"))
print(f"{len(free)} resolved runs are not in T2; {len(names)} tasks give {len(examples)} examples")
