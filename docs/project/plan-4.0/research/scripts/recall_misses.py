"""Print each missed name of the last arm, with its newest source and the size of the file copies."""
import os
import recall_replay as R
from load_sessions import all_sessions

for sid, events in all_sessions():
    users, items, task, turn, task_start, history = [], [], 0, 0, 0, ""
    for kind, payload in events:
        if kind == "user":
            task += 1; task_start = len(items); users.append(payload); history += "\n" + payload; continue
        turn += 1
        new = [R.make_item(task, turn, c) for c in payload]
        used = set()
        for it in new:
            if it["tool"] != "text":
                used |= R.names_in(it["used"]) | ({os.path.basename(it["path"])} - {""})
        demand = {n for n in used if n in history}
        if demand:
            built = R.packets(users, items, task_start, turn)
            miss = sorted(n for n in demand if n not in built[R.ARMS[-1]])
            if miss:
                src = []
                for n in miss[:5]:
                    s = [f"{i['tool']}@t{i['turn']}:{os.path.basename(i['path'])}" for i in items if n in i["text"]]
                    src.append(f"{n} <- {s[-1] if s else 'user'} ({len(s)})")
                sizes = {os.path.basename(p): len(R.file_content(items, p)) for p in {i['path'] for i in items if i['path']}}
                incopy = sum(1 for n in miss if any(n in R.file_content(items, p) for p in {i['path'] for i in items if i['path']}))
                print(sid[-6:], f"task{task} turn{turn}", [f"{i['tool']}:{os.path.basename(i['path'])}" for i in new], f"{len(miss)} missed, {incopy} are in a file copy |", "; ".join(src), "|", sizes)
        items += new; history += "\n" + "\n".join(i["text"] for i in new)
    edits = [i for i in items if i["tool"] == "edit"]
    if edits:
        applied = 0
        for n, e in enumerate(edits):
            before = R.file_content([i for i in items if i["turn"] < e["turn"]], e["path"])
            applied += bool(e["old"]) and e["old"] in before
        print(sid[-6:], f"edits that match the copy: {applied}/{len(edits)}")
