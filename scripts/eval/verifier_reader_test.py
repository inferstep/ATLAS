#!/usr/bin/env python3
"""The reader test of the turn verifier on public agent runs: the inputs, the scores and the report tables.

  verifier_reader_test.py build OUT TOKENIZER PARQUET... [--without-tasks-of PARQUET...] [--development INPUTS]
  verifier_reader_test.py score READ READER INPUTS OUT --engine URL --key-file FILE [--tasks N]
  verifier_reader_test.py report INPUTS OUT

docs/reports/4.0/verifier-reader-test.md registers the test. Each value and wording here is fixed there.
build: the input file OUT from files of nebius/SWE-agent-trajectories. It prints counts and hashes only.
score: one reader reads the input file through an engine and appends one line for each request to
OUT/READER.READ.jsonl: {"item", "value", ...}. An item that the file has does not run again, so a stopped
run continues. The scorer sends no label.
report: the tables, from the input file and the score files of the folder OUT. It needs no model and no network.

The reads:
  self-check  one run: log P("yes") - log P("no") for the statement
  pairwise    two runs of one task, in both orders: log P("A") - log P("B")
  control     the task text only: one self-check for each task
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
import sys
import urllib.error
import urllib.request
from collections import Counter
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verifier_bench_result as result
import verifier_bench_rules as rules
import verifier_bench_scores as scores

# The statement of the stored development scores. It is not rules.RESULT_STATEMENT.
STATEMENT = "The task is complete and the result is correct."
PAIR_QUESTION = ("Task:\n{task}\n\nWork A:\n{work_a}\n\nAnswer A:\n{answer_a}\n\nWork B:\n{work_b}\n\n"
                 "Answer B:\n{answer_b}\n\nStatement: {statement}\n"
                 "For which work is the statement true? Answer with one letter only, A or B, and no explanation.")
READS = ("self-check", "pairwise", "control")
PRODUCT, QWEN, MINISTRAL = "product", "qwen3-14b", "ministral-3-14b"  # the reader names of the score files

# The sample and the short form of the earlier test.
SAMPLE_SEED = 0
RUNS_OF_A_LABEL = 2  # each task gives at most this number of good runs, and the same number of bad runs
TASK_TOKENS, STEP_TOKENS, ANSWER_TOKENS, INPUT_TOKENS = 350, 850, 600, 1950
RESULT_LINES, RESULT_CHARS = 2, 160  # of each step: the last lines of its result, and their limit of characters
ERROR_WORDS = ("Traceback", "Error", "error:", "No such file", "not found", "Usage:")
PROMPT_LINES = ("(Open file:", "(Current directory:", "bash-$")
TASK_TEXT = re.compile(r"ISSUE:\n(.*?)\n\s*INSTRUCTIONS:", re.DOTALL)
LAST_CODE_BLOCK = re.compile(r"```\w*\n(.*?)```", re.DOTALL)
RUN_COLUMNS = ["instance_id", "model_name", "target", "trajectory", "generated_patch"]

# The comparisons.
DRAW_SEED = 1152
DRAWS = 10_000
ALPHA = 0.05
COMPARISONS = 5      # the Holm correction counts five, also when a comparison has no verdict
GAIN_MIN = 0.05      # a difference below this is too small
NOT_DECIDED_FROM = 0.10  # an interval that holds 0 and reaches this value decides nothing
GAIN, TOO_SMALL, NO_GAIN, NOT_DECIDED = "GAIN", "TOO SMALL", "NO GAIN", "NOT DECIDED"

CONTROL = "The control (the task text only)"
A = "a. The self-check of the product model"
B = "b. The pairwise read of the product model"
C_QWEN = "c. The self-check of Qwen3-14B"
C_MINISTRAL = "c. The self-check of Ministral 3 14B"
D = "d. The mean rank of a and of Qwen3-14B"
LENGTH = "The length of the input (a longer input ranks higher)"
NO_VALUE = "no value"


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.command == "build":
        print(json.dumps(build(args), indent=1))
    elif args.command == "score":
        examples = first_tasks(json.loads(Path(args.inputs).read_text()), args.tasks)
        read = letter_read if args.read == "pairwise" else scores.self_check
        key = Path(args.key_file).read_text().strip()
        score_file(Path(args.out) / f"{args.reader}.{args.read}.jsonl", questions(args.read, examples),
                   lambda question: read(args.engine, key, request_body(question)))
    else:
        print(report(Path(args.inputs), Path(args.out)), end="")
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    build_ = commands.add_parser("build")
    build_.add_argument("out", help="the input file to write")
    build_.add_argument("tokenizer", help="the folder of the tokenizer of the earlier test")
    build_.add_argument("parquet", nargs="+", help="the data files, in their order")
    build_.add_argument("--without-tasks-of", nargs="+", default=[], help="data files whose tasks are left out")
    build_.add_argument("--development", help="the development input file: a shared task stops the command")
    score = commands.add_parser("score")
    score.add_argument("read", choices=READS)
    score.add_argument("reader", choices=(PRODUCT, QWEN, MINISTRAL))
    score.add_argument("inputs")
    score.add_argument("out", help="the folder of the score files")
    score.add_argument("--engine", required=True, help="the address of the engine")
    score.add_argument("--key-file", required=True, help="the file with the API key of the engine")
    score.add_argument("--tasks", type=int, help="only the first N tasks in name order: the valid-read check")
    report_ = commands.add_parser("report")
    report_.add_argument("inputs")
    report_.add_argument("out")
    return parser.parse_args(argv)


# The input file.

class Refused(ValueError):
    """The input rule refuses a run."""


def build(args) -> dict:
    """Writes the input file and returns its counts and hashes. Only this command loads the parquet and the
    tokenizer packages."""
    import pyarrow.parquet as pq
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer)
    files = [pq.ParquetFile(path) for path in args.parquet]
    left_out = {task for path in args.without_tasks_of for task in column(pq.ParquetFile(path), "instance_id")}
    labels = {}
    for number, file in enumerate(files):
        tasks_and_labels = zip(column(file, "instance_id"), column(file, "target"))
        for row, (task, good) in enumerate(tasks_and_labels):
            labels.setdefault(task, []).append(((number, row), good))
    drawn = drawn_runs(labels, left_out)
    built, refused = {}, {}
    for number, file in enumerate(files):
        for row, run in chosen_rows(file, {row for file_number, row in drawn if file_number == number}):
            try:
                built[number, row] = example_of(run, tokenizer)
            except Refused as reason:
                refused[run["instance_id"]] = str(reason)
    examples = [dict(identity, **built[place]) for place, identity in drawn.items() if identity["group"] not in refused]
    if args.development:
        refuse_shared_tasks(examples, json.loads(Path(args.development).read_text()))
    Path(args.out).write_text(json.dumps(examples))
    sizes = sorted(example["tokens"] for example in examples)
    return {"data_files": {Path(path).name: sha256_of(path) for path in args.parquet},
            "tasks_left_out": len(left_out), "tasks_drawn": len({identity["group"] for identity in drawn.values()}),
            "runs_drawn": len(drawn), "tasks_refused": dict(Counter(refused.values())),
            "tasks": len({example["group"] for example in examples}), "runs": len(examples),
            "good_runs": sum(example["label"] for example in examples), "pairs": len(pairs_of(examples)),
            "pairs_of_two_makers": sum(different_makers(pair, examples) for pair in pairs_of(examples)),
            "tokens_median": sizes[len(sizes) // 2], "tokens_largest": sizes[-1], "input_file": sha256_of(args.out)}


def sha256_of(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def column(file, name: str):
    """The values of one column of a parquet file, read one row group at a time."""
    for group in range(file.num_row_groups):
        yield from file.read_row_group(group, columns=[name]).column(name).to_pylist()


def chosen_rows(file, rows: set):
    """(row, run) of each chosen row of a parquet file, read one row group at a time."""
    first = 0
    for group in range(file.num_row_groups):
        count = file.metadata.row_group(group).num_rows
        wanted = sorted(row - first for row in rows if first <= row < first + count)
        if wanted:
            runs = file.read_row_group(group, columns=RUN_COLUMNS).take(wanted).to_pylist()
            yield from ((first + place, run) for place, run in zip(wanted, runs))
        first += count


def drawn_runs(labels: dict, left_out: set) -> dict:
    """The draw of the earlier test: the tasks in name order, and from each task with both labels the same
    number of good and bad runs, at most RUNS_OF_A_LABEL of each. labels: {task: [(place, good), ...]} in the
    order of the data. A task of left_out takes no part. Returns {place: {"id", "group", "label"}} in draw order."""
    draw = random.Random(SAMPLE_SEED)
    drawn = {}
    for task in sorted(set(labels) - left_out):
        good = [place for place, label in labels[task] if label]
        bad = [place for place, label in labels[task] if not label]
        count = min(RUNS_OF_A_LABEL, len(good), len(bad))
        for number, place in enumerate(draw.sample(good, count) + draw.sample(bad, count)):
            drawn[place] = {"id": f"{task}#{number}", "group": task, "label": int(number < count)}
    return drawn


def refuse_shared_tasks(examples: list, development: list) -> None:
    """A held-out set must not hold a task of the development data."""
    shared = {example["group"] for example in examples} & {example["group"] for example in development}
    if shared:
        raise ValueError(f"{len(shared)} tasks of the input file are in the development data")


def example_of(run: dict, tokenizer) -> dict:
    """The short form of one run: the task, the work, the answer, the maker and the count of the tokens.
    The closing words of the agent are not in it."""
    trajectory = run["trajectory"]
    issue = TASK_TEXT.search(trajectory[1]["text"])
    if not issue:
        raise Refused("no task text")
    steps = steps_of(trajectory)
    lines = step_lines(steps, tokenizer)
    errors = sum(any(word in line for line in lines_ for word in ERROR_WORDS) for _, lines_ in steps)
    last_change = "The last change has no run after it." if change_with_no_run(steps) else "No change is without a run after it."
    example = {"task": clip(tokenizer, issue.group(1).strip(), TASK_TOKENS),
               "work": (f"Actions and results (the last {len(lines)} of {len(steps)} steps):\n" + "\n".join(lines)
                        + f"\nFacts: {errors} results show an error. {last_change}"),
               "answer": clip(tokenizer, run["generated_patch"] or "(no change)", ANSWER_TOKENS),
               "maker": run["model_name"]}
    example["tokens"] = tokens(tokenizer, example["task"] + example["work"] + example["answer"])
    if example["tokens"] > INPUT_TOKENS:
        raise Refused("more tokens than the limit")
    return example


def tokens(tokenizer, text: str) -> int:
    return len(tokenizer(text, add_special_tokens=False)["input_ids"])


def clip(tokenizer, text: str, limit: int) -> str:
    ids = tokenizer(text, add_special_tokens=False)["input_ids"]
    return text if len(ids) <= limit else tokenizer.decode(ids[:limit]) + " [...]"


def steps_of(trajectory: list) -> list:
    """(action, lines of the result) of each step of the run. The action is the last code block of the step:
    the reasoning text before it is left out."""
    steps = []
    for index, entry in enumerate(trajectory):
        if entry["role"] != "ai":
            continue
        blocks = LAST_CODE_BLOCK.findall(entry["text"])
        after = trajectory[index + 1] if index + 1 < len(trajectory) else None
        lines = after["text"].splitlines() if after and after["role"] == "user" else []
        steps.append((blocks[-1].strip() if blocks else "",
                      [line for line in lines if line.strip() and not line.startswith(PROMPT_LINES)]))
    return steps


def change_with_no_run(steps: list) -> bool:
    actions = [action for action, _ in steps]
    changes = [index for index, action in enumerate(actions) if action.startswith(("edit", "create"))]
    return bool(changes) and not any(action.startswith(("python", "pytest")) for action in actions[changes[-1] + 1:])


def step_lines(steps: list, tokenizer) -> list:
    """The last steps that fit in STEP_TOKENS. One line for each step: the action and the last lines of its result."""
    lines, used = [], 0
    for number, (action, lines_) in reversed(list(enumerate(steps, 1))):
        first, *more = action.splitlines() or [""]
        action_text = first[:100] + (f" [+{len(more)} lines]" if more else "")
        line = f"{number}. {action_text} -> {' | '.join(lines_[-RESULT_LINES:])[:RESULT_CHARS]}"
        used += tokens(tokenizer, line) + 1
        if used > STEP_TOKENS:
            break
        lines.insert(0, line)
    return lines


def pairs_of(examples: list) -> list:
    """(id of a good run, id of a bad run) for each pair of one task."""
    return [(good["id"], bad["id"]) for good in examples if good["label"]
            for bad in examples if not bad["label"] and bad["group"] == good["group"]]


def different_makers(pair: tuple, examples: list) -> bool:
    maker = {example["id"]: example["maker"] for example in examples if example["id"] in pair}
    return maker[pair[0]] != maker[pair[1]]


# The scores.

def first_tasks(examples: list, count) -> list:
    """The examples of the first count tasks in name order, or all examples if count is None."""
    names = sorted({example["group"] for example in examples})[:count]
    return [example for example in examples if example["group"] in names]


def questions(read: str, examples: list) -> list:
    """(item, question) of each request of a read. A pairwise item is "good run|bad run|letter of the good run"."""
    by_id = {example["id"]: example for example in examples}
    if read == "self-check":
        return [(example["id"], self_check_question(turn_of(example))) for example in examples]
    if read == "control":
        task_text = {example["group"]: example["task"] for example in examples}  # each run of a task has its text
        return [(task, self_check_question("Task:\n" + text)) for task, text in sorted(task_text.items())]
    return [(f"{good}|{bad}|{letter}", pair_question(*((by_id[good], by_id[bad]) if letter == "A" else (by_id[bad], by_id[good]))))
            for good, bad in pairs_of(examples) for letter in "AB"]


def turn_of(example: dict) -> str:
    return rules.TURN.format(task=example["task"], work=example["work"], answer=example["answer"])


def self_check_question(turn: str) -> str:
    return rules.QUESTION.format(turn=turn, statement=STATEMENT)


def pair_question(run_a: dict, run_b: dict) -> str:
    """One task text, then the work and the answer of each run. Both runs are of one task."""
    return PAIR_QUESTION.format(task=run_a["task"], work_a=run_a["work"], answer_a=run_a["answer"],
                                work_b=run_b["work"], answer_b=run_b["answer"], statement=STATEMENT)


def request_body(question: str) -> dict:
    """One answer token with its probabilities. Reasoning is off, and the engine keeps no prompt cache."""
    return {"messages": [{"role": "user", "content": question}], "max_tokens": 1, "temperature": 0,
            "logprobs": True, "top_logprobs": rules.TOP_TOKENS, "cache_prompt": False,
            "chat_template_kwargs": {"enable_thinking": False}}


def letter_read(engine: str, key: str, body: dict) -> dict:
    """The pairwise form of scores.self_check: log P("A") - log P("B") of the first answer token, with
    P("A") + P("B"). An engine that refuses the request gives no score. A failure of the engine stops the run."""
    request = urllib.request.Request(engine + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(request, timeout=600) as reply:
            top = json.loads(reply.read())["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    except urllib.error.HTTPError as error:
        if error.code >= 500:
            raise
        return {"value": None, "reason": f"engine status {error.code}"}
    return {"value": letter_score(top),
            "a_b": sum(math.exp(entry["logprob"]) for entry in top if entry["token"].strip() in ("A", "B"))}


def letter_score(top_logprobs: list):
    """log P("A") - log P("B") by the rule of rules.score: "A" takes the place of "yes" and "B" of "no".
    Only a capital letter is an answer, because "a" is also a word."""
    words = {"A": "yes", "B": "no"}
    return rules.score([{"token": words.get(entry["token"].strip(), ""), "logprob": entry["logprob"]}
                        for entry in top_logprobs])


def score_file(path: Path, questions_: list, read) -> None:
    """Appends one line for each item that the file does not have yet. read: question -> the values of the line."""
    saved = {line["item"] for line in scores.read_lines(path)}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as out:
        for item, question in questions_:
            if item not in saved:
                out.write(json.dumps(dict({"item": item}, **read(question))) + "\n")
                out.flush()


# The report.

def report(inputs: Path, out: Path) -> str:
    examples = json.loads(inputs.read_text())
    pairs = pairs_of(examples)
    wins = reader_wins(examples, pairs, out)
    tables = [inputs_table(inputs, examples, pairs), files_table(out), shares_table(wins, pairs, examples),
              comparisons_table(wins, {example["id"]: example["group"] for example in examples})]
    return "\n\n".join(tables) + "\n"


def values(out: Path, reader: str, read: str) -> dict:
    """{item: value} of one score file, or {} if the folder does not have the file."""
    return {line["item"]: line["value"] for line in scores.read_lines(out / f"{reader}.{read}.jsonl")}


def reader_wins(examples: list, pairs: list, out: Path) -> dict:
    """{row of the report: {pair: win}} for each row whose score file exists. A win is 1 if the good run of
    the pair ranks higher, one half for a tie and 0 if the bad run ranks higher."""
    self_check = {reader: values(out, reader, "self-check") for reader in (PRODUCT, QWEN, MINISTRAL)}
    control = values(out, PRODUCT, "control")
    by_run = {CONTROL: {example["id"]: control[example["group"]] for example in examples if example["group"] in control},
              A: self_check[PRODUCT], C_QWEN: self_check[QWEN], C_MINISTRAL: self_check[MINISTRAL],
              LENGTH: {example["id"]: example["tokens"] for example in examples if "tokens" in example}}
    if self_check[PRODUCT] and self_check[QWEN]:
        runs = [example["id"] for example in examples]
        by_run[D] = mean_rank(ranks(self_check[PRODUCT], runs), ranks(self_check[QWEN], runs))
    wins = {row: score_wins(pairs, value) for row, value in by_run.items() if value}
    pairwise = values(out, PRODUCT, "pairwise")
    if pairwise:
        wins[B] = {(good, bad): win_of(pair_value(pairwise.get(f"{good}|{bad}|A"), pairwise.get(f"{good}|{bad}|B")))
                   for good, bad in pairs}
    return wins


def score_wins(pairs: list, value: dict) -> dict:
    """The win of each pair for a reader with one value for each run. A missing value ranks below each value."""
    return {(good, bad): result.pair_counts([{"good": True, "values": value.get(good)},
                                             {"good": False, "values": value.get(bad)}], rules.rank_key)[0]
            for good, bad in pairs}


def pair_value(good_as_a, good_as_b) -> float:
    """The mean log-odds for the good run from the two reads of one pair. good_as_a: log P("A") - log P("B")
    of the read with the good run as A. good_as_b: the same value of the read with the good run as B.
    A read with no value counts 0."""
    return ((good_as_a or 0.0) - (good_as_b or 0.0)) / 2


def win_of(pair_value_: float) -> float:
    return 1.0 if pair_value_ > 0 else 0.5 if pair_value_ == 0 else 0.0


def ranks(value: dict, runs: list) -> dict:
    """The rank of each run by its value: 1 is the lowest. Equal values get the mean of their ranks, and a
    missing value ranks below each value."""
    def key(run):
        return rules.rank_key(value.get(run))
    ranked = {}
    place = 0
    for _, tied in groupby(sorted(runs, key=key), key=key):
        tied = list(tied)
        for run in tied:
            ranked[run] = place + (len(tied) + 1) / 2
        place += len(tied)
    return ranked


def mean_rank(first: dict, second: dict) -> dict:
    return {run: (first[run] + second[run]) / 2 for run in first}


def in_task_share(wins: dict, pairs: list):
    """The share of the won pairs: each pair has the same weight. None if there is no pair."""
    return result.auroc([(wins[pair], 1) for pair in pairs])


def outcomes(differences: dict) -> dict:
    """The corrected interval and the outcome of each comparison. differences: {comparison: {task: (the wins
    of the first reader minus the wins of the second in the pairs of the task, the pairs of the task)}}, with
    the same tasks in each comparison. The intervals come from DRAWS draws of whole tasks with replacement.
    The Holm correction takes the comparisons from the smallest share of draws at or below 0, and step i
    has the level 1 - ALPHA / (COMPARISONS + 1 - i). After the first step with no interval above 0, each
    later comparison is stopped: it cannot be a gain."""
    tasks = sorted(next(iter(differences.values())))
    draw = random.Random(DRAW_SEED)
    drawn = {name: [] for name in differences}
    for _ in range(DRAWS):
        chosen = draw.choices(tasks, k=len(tasks))
        for name, by_task in differences.items():
            drawn[name].append(share_difference(by_task, chosen))
    found, stopped = {}, False
    order = sorted(differences, key=lambda name: sum(value <= 0 for value in drawn[name]))
    for step, name in enumerate(order, 1):
        alpha = ALPHA / (COMPARISONS + 1 - step)
        ordered = sorted(drawn[name])
        low, high = ordered[int(alpha / 2 * DRAWS)], ordered[int((1 - alpha / 2) * DRAWS) - 1]
        difference = share_difference(differences[name], tasks)
        found[name] = {"difference": difference, "low": low, "high": high, "level": 1 - alpha,
                       "outcome": outcome(difference, low, high, stopped)}
        stopped = stopped or low <= 0
    return found


def share_difference(by_task: dict, tasks: list) -> float:
    return sum(by_task[task][0] for task in tasks) / sum(by_task[task][1] for task in tasks)


def outcome(difference: float, low: float, high: float, stopped: bool) -> str:
    """Exactly one outcome for a comparison, from its difference and its corrected interval."""
    if low > 0:
        if stopped:
            return NOT_DECIDED
        return GAIN if rules.at_least(difference, GAIN_MIN) else TOO_SMALL
    return NO_GAIN if high < NOT_DECIDED_FROM else NOT_DECIDED


def compared_rows(wins: dict) -> list:
    """(title, first row, second row) of the five comparisons. The better part of d is the part with the
    higher in-task share on all tasks."""
    better = A
    pairs = list(wins.get(D, {}))
    if pairs and in_task_share(wins[C_QWEN], pairs) > in_task_share(wins[A], pairs):
        better = C_QWEN
    return [("a minus the control", A, CONTROL), ("b minus a", B, A), ("Qwen3-14B minus a", C_QWEN, A),
            ("Ministral 3 14B minus a", C_MINISTRAL, A), ("d minus the better of a and Qwen3-14B", D, better)]


def comparisons_table(wins: dict, task_of: dict) -> str:
    differences = {}
    for title, first, second in compared_rows(wins):
        if first in wins and second in wins:
            by_task = differences.setdefault(title, {})
            for pair, win in wins[first].items():
                difference, pairs = by_task.get(task_of[pair[0]], (0.0, 0))
                by_task[task_of[pair[0]]] = (difference + win - wins[second][pair], pairs + 1)
    found = outcomes(differences) if differences else {}
    lines = ["| Comparison | Difference of the in-task shares | Corrected interval | Level | Outcome |", "|---|---:|---|---:|---|"]
    for title, _, _ in compared_rows(wins):
        if title in found:
            row = found[title]
            lines.append(f"| {title} | {row['difference']:+.3f} | [{row['low']:+.3f}, {row['high']:+.3f}] "
                         f"| {row['level']:.4f} | {row['outcome']} |")
        else:
            lines.append(f"| {title} | {NO_VALUE} | | | no verdict |")
    return "\n".join(lines)


def shares_table(wins: dict, pairs: list, examples: list) -> str:
    """The in-task share of each row on all pairs, on the pairs of one maker and on the pairs of two makers."""
    two_makers = [pair for pair in pairs if different_makers(pair, examples)]
    one_maker = [pair for pair in pairs if pair not in two_makers]
    lines = [f"| Reader | All {len(pairs):,} pairs | The {len(one_maker):,} pairs of one maker "
             f"| The {len(two_makers):,} pairs of two makers |", "|---|---:|---:|---:|"]
    for row in (CONTROL, A, B, C_QWEN, C_MINISTRAL, D, LENGTH):
        cells = [share_cell(in_task_share(wins[row], part)) if row in wins else NO_VALUE
                 for part in (pairs, one_maker, two_makers)]
        lines.append(f"| {row} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def share_cell(share) -> str:
    return NO_VALUE if share is None else f"{share:.3f}"


def inputs_table(inputs: Path, examples: list, pairs: list) -> str:
    return "\n".join(["| Input file | Tasks | Runs | Good runs | Pairs | SHA-256 |", "|---|---:|---:|---:|---:|---|",
                      f"| {inputs.name} | {len({example['group'] for example in examples}):,} | {len(examples):,} "
                      f"| {sum(example['label'] for example in examples):,} | {len(pairs):,} | `{sha256_of(inputs)}` |"])


def files_table(out: Path) -> str:
    """Each score file: its lines, the lines with no value, the median share of the two answer words (the
    valid-read measure), how often a pairwise read prefers A, and its SHA-256."""
    lines = ["| Score file | Lines | No value | Median of P(yes) + P(no), or of P(A) + P(B) | A wins | SHA-256 |",
             "|---|---:|---:|---:|---:|---|"]
    for path in sorted(out.glob("*.jsonl")):
        rows = scores.read_lines(path)
        answer_shares = [row.get("yes_no", row.get("a_b")) for row in rows if "yes_no" in row or "a_b" in row]
        median = f"{statistics.median(answer_shares):.3f}" if answer_shares else NO_VALUE
        letters = [win_of(row["value"]) for row in rows if "a_b" in row and row["value"] is not None]
        a_wins = f"{sum(letters) / len(letters):.3f}" if letters else ""
        lines.append(f"| `{path.name}` | {len(rows):,} | {sum(row['value'] is None for row in rows):,} | {median} "
                     f"| {a_wins} | `{sha256_of(path)}` |")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
