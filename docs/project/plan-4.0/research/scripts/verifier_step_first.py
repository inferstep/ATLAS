"""Part 3c, section 3c.10, experiment Two: does the step statement keep the gain of part 1 for a tool call of a first step?

Each arm scores the one-step outputs of part 1 that are a tool call, with the main model. The model generates no text
for the turn: the script reads the probabilities of one token.

    result: the statement of part 1.
    step:   the statement of the test of the cause (verifier_midtask_forms.py), not changed.

The script asks for TOP_TOKENS tokens. If "yes" or "no" is not in them, its probability is at most that of the last
token of the list. The script uses that value for the score, and it stores 0.0 for the word.

Usage: verifier_step_first.py <server address> <examples-own.json> <output file>
"""
import json
import math
import statistics
import sys
import urllib.request

SERVER, EXAMPLES, OUTPUT = sys.argv[1:4]

STATEMENTS = {
    "result": "The output of this turn is good, and it agrees with the task.",
    "step": "The next action is a good next step for the task.",
}
QUESTION = "{turn}\n\nStatement: {statement}\nIs the statement true? Answer with one word: yes or no."
TOOL_CALL_PREFIX = "The assistant calls a tool:"
TOP_TOKENS = 5000
DELIVER_SCORE = -6.97   # the deliver threshold of part 1


def read(example, statement):
    """The score log P("yes") - log P("no") for one example, with the two probabilities."""
    turn = f"Task:\n{example['task']}\n\n{example['work']}\n\nAnswer:\n{example['answer']}"
    body = {"messages": [{"role": "user", "content": QUESTION.format(turn=turn, statement=statement)}],
            "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": TOP_TOKENS,
            # Without this, the first token of the model opens its reasoning text, not the answer.
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(SERVER + "/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    tokens = json.load(urllib.request.urlopen(request, timeout=600))["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    probability = {"yes": 0.0, "no": 0.0}
    for entry in tokens:
        word = entry["token"].strip().lower()   # "Yes", " yes" and "yes" are the same answer
        if word in probability:
            probability[word] += math.exp(entry["logprob"])
    smallest = math.exp(min(entry["logprob"] for entry in tokens))
    score = math.log(probability["yes"] or smallest) - math.log(probability["no"] or smallest)
    return {"score": score, "yes": probability["yes"], "no": probability["no"]}


def auroc(good, bad):
    """The share of (good, bad) pairs of scores where the good score is higher. A tie counts as one half."""
    return sum((g > b) + 0.5 * (g == b) for g in good for b in bad) / (len(good) * len(bad))


tool_calls = [e for e in json.load(open(EXAMPLES)) if e["answer"].startswith(TOOL_CALL_PREFIX)]
runs = {}
for arm, statement in STATEMENTS.items():
    readings = {example["id"]: read(example, statement) for example in tool_calls}
    runs[arm] = readings
    json.dump({"top_tokens": TOP_TOKENS, "runs": runs}, open(OUTPUT, "w"))   # after each arm, so a stop loses one arm at most

    good = [readings[e["id"]]["score"] for e in tool_calls if e["label"] == "good"]
    bad = [readings[e["id"]]["score"] for e in tool_calls if e["label"] == "bad"]
    missing = sum(0.0 in (r["yes"], r["no"]) for r in readings.values())
    share = statistics.mean(r["yes"] + r["no"] for r in readings.values())
    print(f"{arm}: AUROC {auroc(good, bad):.3f}; median good {statistics.median(good):.2f}, bad {statistics.median(bad):.2f}; "
          f"above {DELIVER_SCORE}: good {sum(s > DELIVER_SCORE for s in good)} of {len(good)}, "
          f"bad {sum(s > DELIVER_SCORE for s in bad)} of {len(bad)}; "
          f"mean P(yes) + P(no) {share:.3f}; a word not in the top {TOP_TOKENS} tokens: {missing} of {len(readings)}",
          flush=True)
