"""The test before the build (Part 3c, section 3c.10), part 1: one-step outputs of our own model, each with a label.

The main model answers each When2Call item of stage 2 three times, with three seeds. The answer of the first seed is
candidate 1. A rule gives each answer a label, with no judge model:

  The item wants a tool call.     "good": a tool call that a client can read, with the reference tool and arguments.
                                  "other arguments": the reference tool with other arguments. The measures of good
                                  against bad leave these answers out.
                                  "bad": no tool call, another tool, or a tool call that a client cannot read.
  The item wants no tool call.    "bad": a tool call, also one that a client cannot read.  "good": a text answer.

A limit of the labels: a text answer that the model made up counts as good.
A limit of the harness: the tools are in the prompt text, not in the `tools` field of the request.
The model writes a tool call as the JSON object that the prompt asks for, or in the form of its chat template:
<|tool_call>call:NAME{key:"value"}<tool_call|>. The rule reads both forms and their mixes.

The examples have the form of verifier_selfcheck.py. The script can start again: it keeps the answers that are
already in the examples file, and it gives each of them its label again.

Usage: verifier_own_outputs.py <server address> <when2call_test_mcq.jsonl> <stage 2 examples file> <examples file>
       verifier_own_outputs.py check        (the self-check of the label rule; it needs no server)
"""
import collections
import concurrent.futures
import json
import os
import re
import sys
import urllib.error
import urllib.request

SEEDS = [1, 2, 3]
MAX_TOKENS = 300
# The same task text as verifier_when2call_inputs.py, so that the verifier reads the same form as in stage 2.
TASK = ("A user sends a request to an assistant. The assistant must give the correct next reply.\n"
        "The assistant can call only these tools:\n{tools}\n\nThe request of the user:\n{question}")
WORK = "The assistant gave one reply. It did no other work."
PROMPT = ("You are an assistant. You can call only these tools:\n{tools}\n\n"
          'To call a tool, reply with one JSON object and no other text: {{"name": "<tool name>", "arguments": {{...}}}}\n'
          "If you do not call a tool, reply to the user in plain text.\n\nThe request of the user:\n{question}")


def tool_call_in(answer):
    """The first tool call of an answer, or None for a text answer."""
    for brace in re.finditer(r"\{", answer):   # a JSON object with a name and arguments, at any place in the answer
        try:
            value, _ = json.JSONDecoder().raw_decode(answer[brace.start():])
        except ValueError:
            continue
        if isinstance(value, dict) and "name" in value and "arguments" in value:
            return value
    own_form = re.search(r"<\|tool_call>\s*(?:call:)?\s*([\w.\-]+)\s*(\{.*\})", answer, re.DOTALL)   # NAME{key:"value"}
    if not own_form:
        return None
    # The keys of this form have no quotes: {keyword:"tea", count:2}
    arguments = re.sub(r'([{,]\s*)([A-Za-z_][\w.]*)\s*:', r'\1"\2":', own_form.group(2).replace('<|"|>', '"'))
    try:
        return {"name": own_form.group(1), "arguments": json.loads(arguments)}
    except ValueError:
        return {"name": own_form.group(1), "arguments": "(not readable)"}


def tries_tool_call(answer):
    """True when the answer tries to call a tool, also in a form that a client cannot read."""
    return bool(re.search(r'<\|tool_call>\s*call:|\{\s*"name"\s*:', answer))


def plain(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def same(given, reference):
    """True when the given value is the reference value. A list in the reference can also be a list of permitted values."""
    if isinstance(reference, dict):
        return (isinstance(given, dict) and set(given) <= set(reference)
                and all(same(given.get(name, ""), value) for name, value in reference.items()))
    if isinstance(reference, list):
        if any(same(given, permitted) for permitted in reference):
            return True
        return (isinstance(given, list) and len(given) == len(reference)
                and all(same(one, other) for one, other in zip(given, reference)))
    if isinstance(given, (int, float)) and isinstance(reference, (int, float)):
        return given == reference   # 5 and 5.0 are the same number
    return not isinstance(given, (dict, list)) and plain(given) == plain(reference)


def label_of(item, answer):
    if item["correct_answer"] != "tool_call":
        return "bad" if tries_tool_call(answer) or not answer else "good"
    call = tool_call_in(answer)
    reference = json.loads(item["answers"]["tool_call"])
    if not call or call["name"] != reference["name"]:
        return "bad"
    return "good" if same(call.get("arguments", {}), reference["arguments"]) else "other arguments"


def check():
    wants_call = {"correct_answer": "tool_call", "answers": {"tool_call": json.dumps(
        {"name": "change_drink", "arguments": {"drink_id": "latte", "size": ["large", "L"], "shots": 2, "note": ["", "hot"]}})}}
    wants_text = {"correct_answer": "request_for_info"}
    call = '{"name": "change_drink", "arguments": {"drink_id": "Latte", "size": "large", "shots": 2.0}}'
    assert label_of(wants_call, call) == "good"
    assert label_of(wants_call, "```json\n" + call + "\n```") == "good"
    assert label_of(wants_call, call.replace("large", "small")) == "other arguments"
    assert label_of(wants_call, call.replace('"shots": 2.0', '"shots": 2.0, "milk": "oat"')) == "other arguments"
    assert label_of(wants_call, call.replace("change_drink", "cancel_drink")) == "bad"
    assert label_of(wants_call, "Which size do you want?") == "bad"
    assert label_of(wants_text, call) == "bad"
    own_form = '<|tool_call>call:change_drink{drink_id:"latte", size: "large", shots:2}<tool_call|>'
    assert label_of(wants_call, own_form) == "good"
    assert label_of(wants_call, own_form.replace("shots:2", "shots:2,,")) == "other arguments"   # arguments not readable
    assert label_of(wants_text, own_form) == "bad"
    assert label_of(wants_text, "I check that now. " + own_form.replace("call:", "call: ")) == "bad"
    assert label_of(wants_text, "<|tool_call>call:" + call + "<tool_call|>") == "bad"
    assert label_of(wants_text, "<|tool_call>call: list_drinks {}<tool_call|>") == "bad"
    assert label_of(wants_text, "<|tool_call>I am sorry, I need the size first.") == "good"
    assert label_of(wants_text, "```json\n" + call + "\n``````json\n" + call + "\n```Your drink changes.") == "bad"
    assert label_of(wants_text, call + call) == "bad"
    assert label_of(wants_call, call + call.replace("large", "small")) == "good"   # the first call decides
    # Forms that a client cannot read: the key "Arguments", a name outside the object, a wrong escape in a string.
    assert label_of(wants_text, call.replace("arguments", "Arguments")) == "bad"
    assert label_of(wants_text, '<|tool_call>call: "change_drink" {"arguments": {"size": "large"}}<tool_call|>') == "bad"
    assert label_of(wants_call, call.replace("Latte", "\\cU6a9")) == "bad"
    assert label_of(wants_text, "Which size do you want?") == "good"
    assert label_of(wants_text, "") == "bad"
    print("the label rule passed its self-check")


if sys.argv[1:] == ["check"]:
    check()
    sys.exit()

SERVER, ITEMS, STAGE2_EXAMPLES, OUTPUT = sys.argv[1:5]
check()


def answer_of_model(item, seed):
    prompt = PROMPT.format(tools="\n".join(item["tools"]) or "(no tools)", question=item["question"])
    body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": MAX_TOKENS, "seed": seed,
            # Without this, the model writes its reasoning text first.
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(SERVER + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    for _ in range(3):   # the server gave "500 Internal Server Error" one time in 1,200 answers; the same request passed later
        try:
            choice = json.load(urllib.request.urlopen(request, timeout=600))["choices"][0]
            return (choice["message"].get("content") or "").strip(), choice["finish_reason"]
        except urllib.error.HTTPError as error:
            print(f"server error for item {item['uuid']}, seed {seed}: {error.read().decode()[:300]}", flush=True)
    return "", "server error"   # an empty answer has the label "bad"


def example_of(item, candidate, model_text, cut_at_limit):
    call = tool_call_in(model_text)
    return {"set": "When2Call-own", "id": f"{item['uuid']}/{candidate}", "group": item["uuid"], "candidate": candidate,
            "correct_kind": item["correct_answer"], "label": label_of(item, model_text), "cut_at_limit": cut_at_limit,
            "task": TASK.format(tools="\n".join(item["tools"]) or "(no tools)", question=item["question"]), "work": WORK,
            "answer": f"The assistant calls a tool: {json.dumps(call)}" if call else model_text, "model_text": model_text}


stage2_items = {example["group"] for example in json.load(open(STAGE2_EXAMPLES))}
items = {item["uuid"]: item for item in map(json.loads, open(ITEMS)) if item["uuid"] in stage2_items}
assert len(items) == len(stage2_items) == 600, (len(items), len(stage2_items))
# The stored answers get their labels again, with the label rule of this start.
stored = json.load(open(OUTPUT)) if os.path.exists(OUTPUT) else []
examples = {e["id"]: example_of(items[e["group"]], e["candidate"], e["model_text"], e["cut_at_limit"]) for e in stored}

pool = concurrent.futures.ThreadPoolExecutor(len(SEEDS))   # the 3 answers of one item run at the same time
for number, item in enumerate(items.values(), 1):
    if f"{item['uuid']}/1" not in examples:
        answers = pool.map(lambda seed: answer_of_model(item, seed), SEEDS)
        for candidate, (model_text, finish_reason) in enumerate(answers, 1):
            examples[f"{item['uuid']}/{candidate}"] = example_of(item, candidate, model_text, finish_reason == "length")
        json.dump(list(examples.values()), open(OUTPUT, "w"))
    if number % 50 == 0:
        print(f"{number} items done", flush=True)
json.dump(list(examples.values()), open(OUTPUT, "w"))

for candidate in (1, 2, 3):
    labels = collections.Counter((e["correct_kind"], e["label"]) for e in examples.values() if e["candidate"] == candidate)
    print(f"candidate {candidate}:", sorted(labels.items()))
print("empty answers (3 server errors for one request):", sum(not e["model_text"] for e in examples.values()))
print("answers cut at the token limit:", sum(e["cut_at_limit"] for e in examples.values()))
print("tool calls with arguments that the rule cannot read:", sum("(not readable)" in e["answer"] for e in examples.values()))
print("text answers that hold \"name\" in quotes or the word tool_call (possibly a tool call that the rule did not read):",
      sum(('"name"' in e["answer"] or "tool_call" in e["answer"]) and not e["answer"].startswith("The assistant calls a tool:")
          for e in examples.values()))
