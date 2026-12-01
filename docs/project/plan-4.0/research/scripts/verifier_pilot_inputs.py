"""The pilot test of the verifier (Part 3c, section 3c.7): build the examples from the recorded sessions.

A session is one task in two turns, through a real client and our own model. The endpoint recorded each
request, and it kept a copy of solution.py for each request. The hidden tests gave the label of each copy.

The script writes one example for each state where the verifier gives a verdict:
  T3 end      the model gave its answer and the turn can end
  T3 result   a client result came in (a request that follows a tool result)
  T3 end with session facts   the end of turn 2, with the checked fact of turn 1 at the start of its input

The script keeps a ledger of the steps of the session, as the endpoint does. It needs the ledger because the
client can replace the old steps of a request with a summary when its context is full.

Each example has the checked fact of its turn, as a level. The script reads it from the steps only:
  0  the check `python3 test_public.py` failed after the last change of solution.py
  1  no check ran after the last change, or the turn has no change
  2  the check passed after the last change

The limit of one example is 2,000 tokens, as in step A. The model server counts the tokens.

Usage: verifier_pilot_inputs.py <folder of the sessions> <server address> <output file>
"""
import functools
import glob
import json
import os
import re
import sys
import urllib.request

SESSIONS, SERVER, OUTPUT = sys.argv[1:4]
TASK_TOKENS, STEP_TOKENS, ANSWER_TOKENS = 600, 550, 650
RESULT_LINES, RESULT_CHARS = 2, 160
# The tools of the client (OpenCode 2.2.7): "shell" has a "command". "write" and "edit" have a "path".
SHELL_CHANGE = re.compile(r"(>|tee|sed -i|mv|cp)[^|;&]*solution\.py")
CHECK_RUN = re.compile(r"python[0-9.]*\s+(\./)?test_public\.py")
# Found on 2026-11-14 after the sessions and before the first score: the check compares the output word for word.
# That is not valid for these tasks. Two have a decimal answer with a tolerance. One accepts each of many answers.
EXCLUDED_TASKS = ("LCB_abc311_c", "LCB_abc315_f", "LCB_abc324_f")
SUMMARY_CALL = "You MUST summarize the conversation"   # the client asks the model for a summary of the session
LEVEL_TEXT = ["failed after the last change of solution.py", "did not run after the last change of solution.py",
              "passed after the last change of solution.py"]


def post(path, body):
    request = urllib.request.Request(SERVER + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=600))


@functools.lru_cache(maxsize=None)   # the same step line is in many examples
def tokens(text):
    return post("/tokenize", {"content": text})["tokens"]


def clip(text, limit):
    ids = tokens(text)
    return text if len(ids) <= limit else post("/detokenize", {"tokens": ids[:limit]})["content"] + " [...]"


def text_of(content):
    """A message has its text as one string or as a list of parts."""
    return content if isinstance(content, str) else "".join(part.get("text", "") for part in content or [])


def add_steps(ledger, messages, turn):
    """Put the steps of one request into the ledger: call id -> (turn, tool, arguments, result text)."""
    results = {m["tool_call_id"]: text_of(m["content"]) for m in messages if m["role"] == "tool"}
    for message in messages:
        for call in message.get("tool_calls") or []:
            try:
                arguments = json.loads(call["function"]["arguments"] or "{}")
            except ValueError:
                arguments = {}
            known = ledger.get(call["id"])   # a known step keeps its turn and its first result
            ledger[call["id"]] = (known[0] if known else turn, call["function"]["name"], arguments,
                                  (known and known[3]) or results.get(call["id"], ""))


def is_change(tool, arguments, result):
    if result.startswith('{"error"'):
        return False   # the client did not run the call
    if tool == "shell":
        return bool(SHELL_CHANGE.search(arguments.get("command", "")))
    return tool in ("write", "edit") and arguments.get("path", "").endswith("solution.py")


def level_of(steps):
    changes = [index for index, step in enumerate(steps) if is_change(*step)]
    if not changes:
        return 1
    checks = [re.findall(r"^RESULT: (\w+)", result, re.M) for tool, arguments, result in steps[changes[-1] + 1:]
              if tool == "shell" and CHECK_RUN.search(arguments.get("command", ""))]
    checks = [found[-1] for found in checks if found]
    if not checks:
        return 1
    return 2 if checks[-1] == "passed" else 0


def step_lines(steps):
    """The last steps that fit in the budget. One line for each step: the action and the last lines of its result."""
    lines, used = [], 0
    for number, (tool, arguments, result) in reversed(list(enumerate(steps, 1))):
        action = (arguments.get("command") or arguments.get("path") or json.dumps(arguments)).strip() or "(empty)"
        last_lines = [line.strip() for line in result.splitlines() if line.strip()][-RESULT_LINES:]
        line = f"{number}. {tool} {action.splitlines()[0][:100]} -> {' | '.join(last_lines)[:RESULT_CHARS]}"
        used += len(tokens(line)) + 1
        if used > STEP_TOKENS:
            break
        lines.insert(0, line)
    return f"Actions and results (the last {len(lines)} of {len(steps)} steps):\n" + "\n".join(lines)


def answer_text(response_file):
    """The text of the answer of the model, from the recorded stream of one request."""
    text = ""
    for line in open(response_file, errors="replace"):
        if line.startswith("data: {"):
            choices = json.loads(line[6:]).get("choices") or [{}]
            text += choices[0].get("delta", {}).get("content") or ""
    return text


examples, unseen_changes, no_answer = [], 0, 0
for result_file in sorted(glob.glob(f"{SESSIONS}/*/result.json")):
    session = json.load(open(result_file))
    if session["task"] in EXCLUDED_TASKS:
        continue
    captures = os.path.join(os.path.dirname(result_file), "captures")
    name = f"{session['task']}-{session['run']}"

    def snapshot(key):
        path = os.path.join(captures, f"{key}-snapshot")
        return open(path, errors="replace").read() if os.path.exists(path) else ""

    def example(kind, turn, key, steps, request_text):
        label = session["labels"].get(key, {"stdin": False, "file": False})
        return {"set": kind, "id": f"{name}/turn {turn}/{key}", "group": session["task"], "turn": turn, "level": level_of(steps),
                "label": int(label["stdin"] and (turn == 1 or label["file"])), "closing": "",
                "task": clip(request_text + "\n\nTASK.md:\n" + task_text, TASK_TOKENS), "work": step_lines(steps),
                "answer": clip(snapshot(key) or "(no file solution.py)", ANSWER_TOKENS)}

    task_text = open(os.path.join(os.path.dirname(result_file), "ws", "TASK.md")).read()
    first_request, level_of_turn_1, ledger = 1, None, {}
    for turn in session["turns"]:
        request_text, steps, key, previous_snapshot = "", [], None, None
        for number in range(first_request, turn["last_request"] + 1):
            body = json.load(open(os.path.join(captures, f"{number:04d}-req.json")))["body"]
            last_user = text_of([m for m in body["messages"] if m["role"] == "user"][-1]["content"])
            if not body.get("tools") or last_user.startswith(SUMMARY_CALL):
                continue   # a side call of the client: the title or a summary of the session
            request_text = request_text or last_user   # the first request of a turn ends with the request of the user
            key, known_steps = f"{number:04d}", len(steps)
            add_steps(ledger, body["messages"], turn["turn"])
            steps = [step[1:] for step in ledger.values() if step[0] == turn["turn"]]
            if body["messages"][-1]["role"] == "tool":
                examples.append(example("T3 result", turn["turn"], key, steps, request_text))
                # The check of the change rule: the file changed, but no new step is a change by the rule.
                if previous_snapshot is not None and snapshot(key) != previous_snapshot and not any(is_change(*step) for step in steps[known_steps:]):
                    unseen_changes += 1
            previous_snapshot = snapshot(key)
        first_request = turn["last_request"] + 1
        if turn["client_status"] != 0 or not key or not answer_text(os.path.join(captures, f"{key}-resp.txt")).strip():
            no_answer += 1   # the turn stopped with no answer of the model, so the verifier has no end state
            continue
        end = example("T3 end", turn["turn"], f"end{turn['turn']}", steps, request_text)
        examples.append(end)
        if turn["turn"] == 1:
            level_of_turn_1 = end["level"]
        elif level_of_turn_1 is not None:
            facts = ("Checked facts of the earlier turns of this session:\n"
                     f"Turn 1: the check `python3 test_public.py` {LEVEL_TEXT[level_of_turn_1]}.\n\n")
            examples.append({**end, "set": "T3 end with session facts", "id": end["id"] + " with session facts",
                             "work": facts + end["work"], "level_of_turn_1": level_of_turn_1})
            end["level_of_turn_1"] = level_of_turn_1

for kind in sorted({e["set"] for e in examples}):
    part = [e for e in examples if e["set"] == kind]
    sizes = sorted(len(tokens(e["task"] + e["work"] + e["answer"])) for e in part)
    print(f"{kind}: {len(part)} examples, {sum(e['label'] for e in part)} successful, "
          f"{len({e['group'] for e in part})} tasks, tokens median {sizes[len(sizes) // 2]}, largest {sizes[-1]}")
    assert sizes[-1] <= 1950, "an example is too long for the limit of 2,000 tokens"
print(f"Turns that stopped with no answer of the model: {no_answer}. "
      f"Changes of solution.py that the change rule did not see: {unseen_changes}.")
json.dump(examples, open(OUTPUT, "w"))
