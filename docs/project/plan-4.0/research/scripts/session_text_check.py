"""Find lines of the plan that repeat text of the stored personal-model sessions. Read only.

A match is a run of N words that is in a session text and also in a line of a plan file.
Run it on the machine that has the sessions, before a file of the plan goes into a public repository.
It prints each match. A quotation of the public ATLAS repository is a match that is not a problem.
"""
import glob
import json
import os
import re

from load_sessions import all_sessions

PLAN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def words(text):
    return re.findall(r"\w+", text.lower())


def runs(text, n):
    w = words(text)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


spoken, tool_text = "", ""
for _, events in all_sessions():
    for kind, value in events:
        if kind == "user":
            spoken += "\n" + value
            continue
        for call in value:
            if call["tool"] == "text":
                spoken += "\n" + call["input"]["text"]
            else:
                tool_text += "\n" + json.dumps(call["input"]) + "\n" + call["output"]

# Tool results hold much code and many paths, so a match there needs a longer run.
checks = [("spoken", runs(spoken, 6)), ("tool", runs(tool_text, 10))]
lengths = {"spoken": 6, "tool": 10}
for path in sorted(glob.glob(PLAN + "/*.md") + glob.glob(PLAN + "/research/**/*", recursive=True)):
    if not path.endswith((".md", ".py", ".sh")):
        continue
    for number, line in enumerate(open(path, errors="replace"), 1):
        for name, known in checks:
            hit = runs(line, lengths[name]) & known
            if hit:
                print(f"{name} {os.path.relpath(path, PLAN)}:{number} | {sorted(hit)[0]}")
