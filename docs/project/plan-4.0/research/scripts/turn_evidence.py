"""What evidence does the client give at the end of a task? A count for the end-of-turn verifier. Read only.

A task is one user message with the outputs of the model that follow it.
The count shows how many tasks end with no result of the client that can show a pass or a failure.
"""
from collections import Counter

import load_sessions

kinds = Counter()
for session_id, events in load_sessions.all_sessions():
    tasks = []
    for kind, payload in events:
        if kind == "user":
            tasks.append([])
        elif tasks:
            tasks[-1] += payload
    for items in tasks:
        tools = [item for item in items if item["tool"] != "text"]
        writes = [number for number, item in enumerate(items) if item["tool"] in ("write", "edit")]
        if not tools:
            kinds["1. text only, no tool call"] += 1
        elif not writes:
            kinds["2. tool calls, no change of a file"] += 1
        else:
            commands = [item for item in items[writes[-1] + 1:] if item["tool"] == "shell"]
            if not commands:
                kinds["3. change of a file, no command after it"] += 1
            elif commands[-1]["failed"]:
                kinds["4. change of a file, the last command failed"] += 1
            else:
                kinds["5. change of a file, the last command did not fail"] += 1
total = sum(kinds.values())
for name, count in sorted(kinds.items()):
    print(f"{name}: {count} of {total} ({100 * count / total:.0f} %)")
