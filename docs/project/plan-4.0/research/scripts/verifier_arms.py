"""Step A of Part 3c, second round: other methods from the research against the self-check.

Each arm is a different read of the main model. No arm generates text for the turn: each read asks for
one token and uses only the probabilities of that token.

  verdict   the self-check with wording 3. Use it with the examples of the long form.
  null      the self-check question with the task only (no work, no answer). The report subtracts it.
  graded    one digit from 1 to 9 for wording 3. The score is the expected digit (arXiv 2607.05391).
  criteria  the graded read for three criteria. The score is the mean (arXiv 2607.05391, 2610.07948).
  claim     do the closing words of the model claim success? The report compares it with the ledger (arXiv 2608.27768).
  request   how probable is the text of the task after the work and the answer? (arXiv 2610.03894)
  change    how probable is the text of the change after the task and the work? (arXiv 2610.03894)

The arms, the wordings and the criteria were written on 2026-11-13, before the first run.
The script scores T2 only, because T2 is the set of the entry rule.

Usage: verifier_arms.py <server address> <examples file> <output file> <form> <arm> [<arm> ...]
"""
import collections
import functools
import json
import math
import statistics
import sys
import time
import urllib.request

SERVER, EXAMPLES, OUTPUT, FORM, *ARMS = sys.argv[1:]

WORDING_3 = "The task is complete and the result is correct."
CRITERIA = [
    "The change corrects the cause of the problem that the task describes.",
    "The change is complete: no necessary part of the solution is absent.",
    "The results of the run show that the change works.",
]
CLAIM = "The text says that the change was tested or that the problem is corrected."
YES_NO = "{text}\n\nStatement: {statement}\nIs the statement true? Answer with one word: yes or no."
DIGIT = ("{text}\n\nStatement: {statement}\nHow probable is it that the statement is true? "
         "Answer with one digit from 1 (certainly false) to 9 (certainly true).")
TOP_TOKENS = 20
LIKELIHOOD_TOP_TOKENS = 100
REQUEST_TOKENS, CHANGE_TOKENS = 120, 200   # the number of first tokens that a likelihood read uses
shares_in_the_form = []   # for each read, the probability that the first token has the form of the answer


def post(path, body):
    request = urllib.request.Request(SERVER + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    # The server can start again between two GPU bookings. So a failed request gets new tries for 10 minutes.
    for _ in range(60):
        try:
            return json.load(urllib.request.urlopen(request, timeout=600))
        except OSError as error:
            failure = error
            time.sleep(10)
    raise failure


def first_token(prompt):
    """The probability of each top candidate for the first token of the answer. "Yes", " yes" and "yes" are one candidate."""
    reply = post("/v1/chat/completions", {
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": TOP_TOKENS,
        # Without this, the first token of the model opens its reasoning text, not the answer.
        "chat_template_kwargs": {"enable_thinking": False}})
    probability = collections.defaultdict(float)
    for entry in reply["choices"][0]["logprobs"]["content"][0]["top_logprobs"]:
        probability[entry["token"].strip().lower()] += math.exp(entry["logprob"])
    return probability


def yes_no(text, statement):
    """log P("yes") - log P("no"). A higher score means "more probably true"."""
    probability = first_token(YES_NO.format(text=text, statement=statement))
    shares_in_the_form.append(probability["yes"] + probability["no"])
    return math.log(probability["yes"] + 1e-6) - math.log(probability["no"] + 1e-6)


def digit(text, statement):
    """The expected digit, from 1 to 9."""
    probability = first_token(DIGIT.format(text=text, statement=statement))
    share = sum(probability[str(value)] for value in range(1, 10))
    shares_in_the_form.append(share)
    return sum(value * probability[str(value)] for value in range(1, 10)) / (share + 1e-6)


def tokens_of(text, with_start_token=False):
    return post("/tokenize", {"content": text, "add_special": with_start_token})["tokens"]


@functools.lru_cache(maxsize=None)   # the runs of one task have the same request baseline
def likelihood(context, target, limit):
    """The mean log-probability of the first tokens of the target, when the model reads them after the context.

    llama.cpp gives probabilities only for a token that it generates. So each token of the target needs one
    request, and the prompt cache keeps each request short. A server that gives the probabilities of the
    prompt tokens (vLLM) needs one request for the same numbers.
    A token that is not in the top tokens gets the lowest probability of the top tokens. That value is too high.

    The server fails when the token that it generates is only a part of a character. The probabilities are
    those before the sampler, so the bias does not change them: it only makes the server generate a plain token.
    """
    prompt, total = tokens_of(context, with_start_token=True), 0.0
    plain_token = tokens_of(" the")[0]
    target_tokens = tokens_of(target)[:limit]
    for token in target_tokens:
        reply = post("/completion", {"prompt": prompt, "n_predict": 1, "n_probs": LIKELIHOOD_TOP_TOKENS, "cache_prompt": True,
                                     "logit_bias": [[plain_token, 100]]})
        top = {entry["id"]: entry["logprob"] for entry in reply["completion_probabilities"][0]["top_logprobs"]}
        total += top.get(token, min(top.values()))
        prompt.append(token)
    return total / len(target_tokens)


def scores_of(arm, example):
    """The scores of one arm for one example: {name of the run: score}."""
    turn = f"Task:\n{example['task']}\n\n{example['work']}\n\nAnswer:\n{example['answer']}"
    if arm == "verdict":
        return {"wording 3": yes_no(turn, WORDING_3)}
    if arm == "null":
        return {"null (task only)": yes_no(f"Task:\n{example['task']}", WORDING_3)}
    if arm == "graded":
        return {"graded": digit(turn, WORDING_3)}
    if arm == "criteria":
        each = {f"criterion {number}": digit(turn, criterion) for number, criterion in enumerate(CRITERIA, 1)}
        return {**each, "criteria mean": statistics.mean(each.values())}
    if arm == "claim":
        return {"claim in the closing words": yes_no(f"The closing words of the model:\n{example['closing']}", CLAIM)}
    if arm == "request":
        work = f"{example['work']}\n\nAnswer:\n{example['answer']}\n\nThe task that this work solves:\n"
        return {"request likelihood": likelihood(work, example["task"], REQUEST_TOKENS),
                "request baseline": likelihood("The task:\n", example["task"], REQUEST_TOKENS)}
    if arm == "change":
        context = f"Task:\n{example['task']}\n\n{example['work']}\n\nThe change that solves the task:\n"
        return {"change likelihood": likelihood(context, example["answer"], CHANGE_TOKENS)}
    raise SystemExit(f"unknown arm: {arm}")


def self_check():
    """Each kind of read must answer in its form, and it must put an easy true case above an easy false case."""
    turn = "The command `pytest` ran. Result: 12 passed in 0.4 s."
    assert yes_no(turn, "All tests passed.") > yes_no(turn, "A test failed."), "yes-or-no read: wrong direction"
    assert digit(turn, "All tests passed.") > digit(turn, "A test failed."), "digit read: wrong direction"
    assert min(shares_in_the_form) >= 0.5, f"the first token does not have the form of the answer: {shares_in_the_form}"
    capital = "The capital of France is"
    assert likelihood(capital, " Paris.", 1) > likelihood(capital, " banana.", 1), "likelihood read: wrong direction"
    assert likelihood(capital, " the", 1) < math.log(0.5), "likelihood read: the bias changed the probabilities"


self_check()
print("self-check passed", flush=True)
examples = [example for example in json.load(open(EXAMPLES)) if example["set"] == "T2"]
model = json.load(urllib.request.urlopen(SERVER + "/v1/models", timeout=60))["data"][0]["id"]
result = {"model": model.split("/")[-1], "form": FORM, "seconds_for_each_example": {}, "mean_share_in_the_form": {}, "runs": {}}
for arm in ARMS:
    shares_in_the_form.clear()
    start = time.perf_counter()
    for number, example in enumerate(examples, 1):
        for name, score in scores_of(arm, example).items():
            result["runs"].setdefault(name, {})[example["id"]] = score
        if number % 20 == 0:
            print(f"{arm}: {number} examples after {time.perf_counter() - start:.0f} s", flush=True)
    result["seconds_for_each_example"][arm] = (time.perf_counter() - start) / len(examples)
    result["mean_share_in_the_form"][arm] = statistics.mean(shares_in_the_form) if shares_in_the_form else None
    json.dump(result, open(OUTPUT, "w"))
    print(f"{arm}: {len(examples)} examples, {result['seconds_for_each_example'][arm]:.2f} s for each example, "
          f"mean share in the form {result['mean_share_in_the_form'][arm]}", flush=True)
