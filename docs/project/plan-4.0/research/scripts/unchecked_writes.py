"""Baseline for the work state: how many tasks of the stored sessions ended with a change that no command ran after?

A task is one user message with its turns. "Checked" here means only: a shell command ran after the last write.
The count does not show that the command tested the change. Read only.
"""
import load_sessions
import recall_replay as R

with_write = unchecked = 0
for session_id, events in load_sessions.all_sessions():
    tasks = []
    for kind, payload in events:
        if kind == "user":
            tasks.append([])
        elif tasks:
            tasks[-1] += [R.make_item(len(tasks), 0, call) for call in payload]
    for items in tasks:
        writes = [number for number, item in enumerate(items) if item["writes"]]
        if not writes:
            continue
        with_write += 1
        later_shell = any(item["tool"] == "shell" for item in items[writes[-1] + 1:])
        unchecked += not later_shell
        print(session_id[-6:], "writes", len(writes), "turn items", len(items), "command after the last write:", later_shell)
print(f"tasks with a write: {with_write}, with no command after the last write: {unchecked}")
