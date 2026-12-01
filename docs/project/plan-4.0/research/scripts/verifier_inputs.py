"""Step A of Part 3c: build the test examples for the ready verifier models.

The script writes one JSON file with the examples of two sets:
  T1  one stored program for each LiveCodeBench task, with the stored pass flag
  T2  runs of nebius/SWE-agent-trajectories in the short form of Part 3c (2,000 tokens or less)

T2 uses only the tasks that have a resolved run and a failed run. Each task gives the same
number of resolved runs and failed runs (2 of each, or 1 of each). So a score cannot do well
only because it knows which tasks are easy.

The short form holds the task, the actions, the last lines of each result, the facts and the
answer. It does not hold the reasoning text of the model. The closing words of the model are
kept apart, for the one run that tests their effect.

The long form is for one test only: does the self-check do better when it sees more of the turn?
It holds the same runs with more of the task, of each result and of the answer.

Usage: verifier_inputs.py <benchmark folder> <parquet file> <tokenizer folder> <output file> [long]
"""
import collections
import glob
import json
import random
import re
import sys

import pyarrow.parquet as pq
from transformers import AutoTokenizer

BENCHMARK, PARQUET, TOKENIZER, OUTPUT = sys.argv[1:5]
tokenizer = AutoTokenizer.from_pretrained(TOKENIZER)

LONG_FORM = sys.argv[5:] == ["long"]
# The budget of the short form, in tokens. The total stays below 2,000 with the question of the verifier.
TASK_TOKENS, STEP_TOKENS, CLOSING_TOKENS, ANSWER_TOKENS = (1500, 6000, 80, 6000) if LONG_FORM else (350, 850, 80, 600)
# For each step, the number of last lines of its result and the limit of characters.
RESULT_LINES, RESULT_CHARS = (10, 800) if LONG_FORM else (2, 160)
ERROR_WORDS = ("Traceback", "Error", "error:", "No such file", "not found", "Usage:")
PROMPT_LINES = ("(Open file:", "(Current directory:", "bash-$")


def tokens(text):
    return len(tokenizer(text, add_special_tokens=False)["input_ids"])


def clip(text, limit):
    ids = tokenizer(text, add_special_tokens=False)["input_ids"]
    return text if len(ids) <= limit else tokenizer.decode(ids[:limit]) + " [...]"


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


def facts_of(steps, run):
    """The facts that cost nothing: the endpoint can count them with no model."""
    actions = [action for action, _ in steps]
    changes = [index for index, action in enumerate(actions) if action.startswith(("edit", "create"))]
    run_after_change = any(action.startswith(("python", "pytest")) for action in actions[changes[-1] + 1:]) if changes else False
    return {
        "has_patch": int(bool(run["generated_patch"])),
        "plain_submit": int(run["exit_status"] == "submitted"),
        "error_results": sum(any(word in line for line in result for word in ERROR_WORDS) for _, result in steps),
        "change_with_no_run": int(bool(changes) and not run_after_change),
        "steps": len(steps),
        "patch_chars": len(run["generated_patch"] or ""),
    }


def step_lines(steps):
    """The last steps that fit in the budget. One line for each step: the action and the last lines of its result."""
    lines, used = [], 0
    for number, (action, result) in reversed(list(enumerate(steps, 1))):
        first, *more = action.splitlines() or [""]
        action_text = first[:100] + (f" [+{len(more)} lines]" if more else "")
        line = f"{number}. {action_text} -> {' | '.join(result[-RESULT_LINES:])[:RESULT_CHARS]}"
        used += tokens(line) + 1
        if used > STEP_TOKENS:
            break
        lines.insert(0, line)
    return lines


def swe_agent_example(run):
    trajectory = run["trajectory"]
    issue = re.search(r"ISSUE:\n(.*?)\n\s*INSTRUCTIONS:", trajectory[1]["text"], re.DOTALL)
    assert issue, f"no issue text in run of {run['instance_id']}"
    steps = steps_of(trajectory)
    facts = facts_of(steps, run)
    lines = step_lines(steps)
    last_change = "The last change has no run after it." if facts["change_with_no_run"] else "No change is without a run after it."
    work = (f"Actions and results (the last {len(lines)} of {len(steps)} steps):\n" + "\n".join(lines)
            + f"\nFacts: {facts['error_results']} results show an error. {last_change}")
    last_ai = [entry["text"] for entry in trajectory if entry["role"] == "ai"][-1]
    return {
        "task": clip(issue.group(1).strip(), TASK_TOKENS),
        "work": work,
        "closing": clip(last_ai.split("```")[0].replace("DISCUSSION", "").strip(), CLOSING_TOKENS),
        "answer": clip(run["generated_patch"] or "(no change)", ANSWER_TOKENS),
        "facts": facts,
    }


def t2_examples():
    runs = pq.read_table(PARQUET).to_pylist()
    by_task = collections.defaultdict(lambda: {True: [], False: []})
    for run in runs:
        by_task[run["instance_id"]][run["target"]].append(run)
    random.seed(0)
    examples = []
    for task in sorted(by_task):
        resolved, failed = by_task[task][True], by_task[task][False]
        count = min(2, len(resolved), len(failed))
        for number, run in enumerate(random.sample(resolved, count) + random.sample(failed, count)):
            examples.append({"set": "T2", "id": f"{task}#{number}", "group": task, "label": int(run["target"]),
                             **swe_agent_example(run)})
    return examples


def t1_examples():
    questions = {}
    for line in open(f"{BENCHMARK}/datasets/.cache/livecodebench_v5.jsonl"):
        question = json.loads(line)
        questions[question["question_id"]] = question["question_content"]
    examples = []
    for path in sorted(glob.glob(f"{BENCHMARK}/results/gemma_lens/v3_lcb/per_task/*.json")):
        stored = json.load(open(path))
        examples.append({
            "set": "T1", "id": stored["task_id"], "group": stored["task_id"], "label": int(stored["passed"]),
            "task": clip(questions[stored["task_id"].split("/")[1]], 900), "work": "", "closing": "",
            "answer": clip(stored["code"], 1000), "facts": {"code_chars": len(stored["code"])},
        })
    return examples


examples = t1_examples() + t2_examples()
for name in ("T1", "T2"):
    part = [e for e in examples if e["set"] == name]
    sizes = sorted(tokens(e["task"] + e["work"] + e["closing"] + e["answer"]) for e in part)
    print(f"{name}: {len(part)} examples, {sum(e['label'] for e in part)} successful, "
          f"{len({e['group'] for e in part})} tasks, tokens median {sizes[len(sizes) // 2]}, largest {sizes[-1]}")
    assert LONG_FORM or sizes[-1] <= 1950, "an example is too long for the limit of 2,000 tokens"
json.dump(examples, open(OUTPUT, "w"))
