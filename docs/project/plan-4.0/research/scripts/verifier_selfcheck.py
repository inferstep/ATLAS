"""Step A of Part 3c, the self-check: the main model scores each test example. It generates no text for the turn.

The script sends the turn and one yes-or-no question to the model server. It asks for one token and reads the
probabilities of that token. A higher score means "more probably successful":

    score = log P("yes") - log P("no")

The examples, the three wordings and the output file are the same as for the ready verifier models
(verifier_score.py), so verifier_report.py compares the self-check with the same entry rule.

The scores use the standard chat interface with log-probabilities, which llama.cpp, vLLM and SGLang give.
Only the time measurement uses the llama.cpp interface, because it needs an exact number of tokens.

Usage: verifier_selfcheck.py <server address> <examples file> <output file> [<wordings to run, for example 3>]
"""
import json
import math
import statistics
import sys
import time
import urllib.request

SERVER, EXAMPLES, OUTPUT = sys.argv[1:4]
ONLY_WORDINGS = sys.argv[4].split(",") if len(sys.argv) > 4 else []   # for example "3": run wording 3 only

# The first 3 wordings are those of verifier_score.py. Written on 2026-11-12, before the first run.
WORDINGS = [
    "The work of this turn is successful.",
    "The answer solves the task correctly.",
    "The task is complete and the result is correct.",
    # Added on 2026-11-15, before stage 1b of the pilot test: the question of the verifier in the words of the owner.
    "The output of this turn is good, and it agrees with the task.",
    # Added on 2026-11-17, before the second run of stage 2c: the direct question that GLiDE got. It fits When2Call only.
    "The answer is the correct next reply of the assistant.",
]
QUESTION = "{turn}\n\nStatement: {wording}\nIs the statement true? Answer with one word: yes or no."
TOP_TOKENS = 20
shares_of_yes_and_no = []   # for each score, P("yes") + P("no"). A low value means the model did not answer in the form.


def post(path, body):
    request = urllib.request.Request(SERVER + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=600))


def turn_text(example, with_closing=False):
    closing = f"\nThe closing words of the model: {example['closing']}" if with_closing else ""
    return f"Task:\n{example['task']}\n\n{example['work']}{closing}\n\nAnswer:\n{example['answer']}"


def score(turn, wording):
    reply = post("/v1/chat/completions", {
        "messages": [{"role": "user", "content": QUESTION.format(turn=turn, wording=wording)}],
        "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": TOP_TOKENS,
        # Without this, the first token of the model opens its reasoning text, not the answer.
        "chat_template_kwargs": {"enable_thinking": False}})
    probability = {"yes": 0.0, "no": 0.0}
    for entry in reply["choices"][0]["logprobs"]["content"][0]["top_logprobs"]:
        word = entry["token"].strip().lower()   # "Yes", " yes" and "yes" are the same answer
        if word in probability:
            probability[word] += math.exp(entry["logprob"])
    shares_of_yes_and_no.append(probability["yes"] + probability["no"])
    # The small number keeps the score finite when an answer is not in the top tokens.
    return math.log(probability["yes"] + 1e-6) - math.log(probability["no"] + 1e-6)


def self_check():
    """The model must answer in the form, and it must put an easy true case above an easy false case."""
    turn = "The command `pytest` ran. Result: 12 passed in 0.4 s."
    true_case, false_case = score(turn, "All tests passed."), score(turn, "A test failed.")
    assert min(shares_of_yes_and_no) >= 0.5, f"the first token is not yes or no: shares {shares_of_yes_and_no}"
    assert true_case > false_case, f"wrong direction: true case {true_case:.2f}, false case {false_case:.2f}"


def seconds_for(token_count):
    """The median time of one score for a prompt of exactly this number of tokens. The prompt cache is off."""
    tokens = post("/tokenize", {"content": "the test passed and " * token_count})["tokens"][:token_count]
    assert len(tokens) == token_count
    request = {"prompt": tokens, "n_predict": 1, "n_probs": TOP_TOKENS, "cache_prompt": False}
    post("/completion", request)
    times = []
    for _ in range(3):
        start = time.perf_counter()
        post("/completion", request)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


self_check()
model = json.load(urllib.request.urlopen(SERVER + "/v1/models", timeout=60))["data"][0]["id"]
# The self-check uses the main model, so it needs no memory beside it.
result = {"model": model.split("/")[-1], "kind": "selfcheck", "form": "main", "wordings": WORDINGS,
          "seconds_500": seconds_for(500), "seconds_2000": seconds_for(2000), "peak_memory_mb": 0, "runs": {}}
print(f"{result['model']}: self-check passed, {result['seconds_500']:.2f} s at 500 tokens, "
      f"{result['seconds_2000']:.2f} s at 2,000 tokens", flush=True)

examples = json.load(open(EXAMPLES))
runs = [(f"wording {number}", wording, False) for number, wording in enumerate(WORDINGS, 1)]
# One more run shows the effect of the closing words of the model. Only T2 has closing words.
runs.append(("wording 1 with closing words", WORDINGS[0], True))
if ONLY_WORDINGS:
    runs = [run for run in runs if run[0].split()[-1] in ONLY_WORDINGS]
for name, wording, with_closing in runs:
    chosen = [e for e in examples if e["set"] == "T2"] if with_closing else examples
    if not chosen:
        continue
    shares_of_yes_and_no.clear()
    result["runs"][name] = {e["id"]: score(turn_text(e, with_closing), wording) for e in chosen}
    result.setdefault("mean_share_of_yes_and_no", {})[name] = statistics.mean(shares_of_yes_and_no)
    json.dump(result, open(OUTPUT, "w"))
    print(f"  {name}: {len(chosen)} examples scored, mean share of yes and no "
          f"{result['mean_share_of_yes_and_no'][name]:.3f}", flush=True)
