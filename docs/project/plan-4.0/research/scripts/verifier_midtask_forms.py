"""Part 3c, section 3c.10: why do the real middle steps get a low score? Two changes of the input, one at a time.

Each arm scores the 68 pairs of verifier_midtask_inputs.py with the main model. The model generates no text for the
turn: the script reads the probabilities of one token.

    baseline: the input and the statement of the first run.
    form:     the action in the form of a tool call, as in the test with one-step outputs.
    wording:  a statement that asks about a step, not about a result.

The first run added 0.000001 to each probability, so its score had a lowest value. This script asks for TOP_TOKENS
tokens. If "yes" or "no" is not in them, its probability is at most that of the last token of the list. The script
uses that value, and it counts the case.

Usage: verifier_midtask_forms.py <server address> <examples-midtask.json> <output file>
"""
import json
import math
import statistics
import sys
import urllib.request

SERVER, EXAMPLES, OUTPUT = sys.argv[1:4]

RESULT_STATEMENT = "The output of this turn is good, and it agrees with the task."
STEP_STATEMENT = "The next action is a good next step for the task."   # written on 2026-11-17, before the run
QUESTION = "{turn}\n\nStatement: {statement}\nIs the statement true? Answer with one word: yes or no."
ACTION_PREFIX = "The next action of the assistant:\n"
TOP_TOKENS = 5000
DELIVER_SCORE = -6.97   # the deliver threshold of the test with one-step outputs


def as_tool_call(answer):
    """The same action, in the form that the test with one-step outputs used for a tool call."""
    assert answer.startswith(ACTION_PREFIX)
    call = {"name": "bash", "arguments": {"command": answer[len(ACTION_PREFIX):]}}
    return "The assistant calls a tool: " + json.dumps(call)


ARMS = {   # name -> (the statement, the change of the answer text)
    "baseline": (RESULT_STATEMENT, lambda answer: answer),
    "form": (RESULT_STATEMENT, as_tool_call),
    "wording": (STEP_STATEMENT, lambda answer: answer),
}


def score(example, statement, answer):
    """log P("yes") - log P("no") for one example, and True if one of the two words was not in the top tokens."""
    turn = f"Task:\n{example['task']}\n\n{example['work']}\n\nAnswer:\n{answer}"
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
    missing = 0.0 in probability.values()
    return math.log(probability["yes"] or smallest) - math.log(probability["no"] or smallest), missing


def auroc(good, bad):
    """The share of (good, bad) pairs of scores where the good score is higher. A tie counts as one half."""
    return sum((g > b) + 0.5 * (g == b) for g in good for b in bad) / (len(good) * len(bad))


examples = json.load(open(EXAMPLES))
runs = {}
for arm, (statement, change) in ARMS.items():
    scores, missing_count = {}, 0
    for example in examples:
        scores[example["id"]], missing = score(example, statement, change(example["answer"]))
        missing_count += missing
    runs[arm] = scores
    json.dump({"top_tokens": TOP_TOKENS, "runs": runs}, open(OUTPUT, "w"))   # after each arm, so a stop loses one arm at most

    real = [scores[e["id"]] for e in examples if e["label"] == 1]
    off_task = [scores[e["id"]] for e in examples if e["label"] == 0]
    print(f"{arm}: AUROC {auroc(real, off_task):.3f}; "
          f"median real {statistics.median(real):.2f}, off-task {statistics.median(off_task):.2f}; "
          f"above {DELIVER_SCORE}: real {sum(s > DELIVER_SCORE for s in real)} of {len(real)}, "
          f"off-task {sum(s > DELIVER_SCORE for s in off_task)} of {len(off_task)}; "
          f"a word not in the top {TOP_TOKENS} tokens: {missing_count} of {len(examples)}", flush=True)
