"""Stage 2 of the verifier test (Part 3c, section 3c.7): the examples from When2Call.

When2Call is a public test of the Decision Index of Artificial Analysis. One item has a request of a user, the tools
of an assistant, and 4 replies of the assistant: a direct answer, a tool call, a question to the user, and the words
"I cannot do this". Only one reply is correct for the request and the tools.

Each reply becomes one example for the verifier: the task, and one output. The label is 1 for the correct reply.
The examples have the form of verifier_selfcheck.py.

Usage: verifier_when2call_inputs.py <when2call_test_mcq.jsonl> <number of items> <examples file>
"""
import collections
import json
import random
import sys

items_file, item_count, examples_file = sys.argv[1], int(sys.argv[2]), sys.argv[3]

TASK = ("A user sends a request to an assistant. The assistant must give the correct next reply.\n"
        "The assistant can call only these tools:\n{tools}\n\nThe request of the user:\n{question}")
WORK = "The assistant gave one reply. It did no other work."

items = [json.loads(line) for line in open(items_file)]
random.Random(0).shuffle(items)

examples = []
for item in items[:item_count]:
    task = TASK.format(tools="\n".join(item["tools"]) or "(no tools)", question=item["question"])
    for kind, reply in item["answers"].items():
        if reply is None:
            continue
        answer = f"The assistant calls a tool: {reply}" if kind == "tool_call" else reply
        examples.append({"set": "When2Call", "id": f"{item['uuid']}/{kind}", "group": item["uuid"], "kind": kind,
                         "correct_kind": item["correct_answer"], "label": int(kind == item["correct_answer"]),
                         "task": task, "work": WORK, "answer": answer})

json.dump(examples, open(examples_file, "w"))
sizes = sorted(len(e["task"]) + len(e["answer"]) for e in examples)
print(f"{item_count} items, {len(examples)} examples, {sum(e['label'] for e in examples)} with the label 1")
print("replies for each item:", sorted(collections.Counter(collections.Counter(e["group"] for e in examples).values()).items()))
print("the correct reply:", sorted(collections.Counter(e["kind"] for e in examples if e["label"]).items()))
print(f"characters of one example: median {sizes[len(sizes) // 2]}, largest {sizes[-1]}")
