"""Replay of stored sessions for the context method of plan Part 3b.

The question: when the model used a name from earlier in the session, was a source of that name
in the turn packet that ATLAS would build before that output?

A "name" is an identifier with structure (camelCase or snake_case, 6 characters or more) or the
file name of a path, in the input of a tool call. A name is a demand if it occurs earlier in the
transcript. A demand is a hit if the name is in the text of the packet. Each arm adds one part.
"""
import os
import re
from collections import Counter

from load_sessions import all_sessions
from session_index import SessionIndex

K = 4            # turn scope: the last K turns, word for word
RESULT = 8000    # characters of one call and its result in the turn scope (about 2,000 tokens)
PART4 = 6000     # characters of selected excerpts (about 1,500 tokens)
PART7 = 32000    # characters of file content (about 8,000 tokens)
REGION = 40      # lines of one region of a file or of a tool result
ARMS = ["recency", "rank only", "+state", "+files", "+excerpts", "+typed"]

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DEFINE = re.compile(r"(?:function|def|class|func|const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)")
REFERENCE = re.compile(r"\b(it|that|this|again|same|before|still)\b", re.I)


def names_in(text):
    found = set()
    for word in IDENT.findall(text):
        if len(word) >= 6 and ("_" in word.strip("_") or re.search(r"[a-z][A-Z]", word)):
            found.add(word)
    return found


def make_item(task, turn, call):
    given = call["input"]
    path = given.get("path") or given.get("filePath") or ""
    new_text = given.get("content") or given.get("newString") or ""
    other = " ".join(str(given.get(key, "")) for key in ("command", "pattern", "oldString", "url", "query", "text"))
    return {
        "task": task, "turn": turn, "tool": call["tool"], "path": path,
        "used": f"{path}\n{new_text}\n{other}",                       # what the model wrote in this call
        "text": f"{call['tool']} {path}\n{other}\n{new_text}\n{call['output']}",
        "content": new_text if call["tool"] in ("write", "edit") else call["output"],
        "old": given.get("oldString") or "",
        "full": call["tool"] == "write" or (call["tool"] == "read" and "offset" not in given and "limit" not in given),
        "writes": call["tool"] in ("write", "edit"),
        "defines": set(DEFINE.findall(new_text)),
    }


def file_content(items, path):
    """The newest known text of a file: the newest complete copy, with each later edit applied."""
    text = ""
    for item in items:
        if item["path"] != path:
            continue
        if item["full"]:
            text = item["content"]
        elif item["tool"] == "edit" and item["old"] and item["old"] in text:
            text = text.replace(item["old"], item["content"], 1)
        elif item["tool"] == "edit":
            text += "\n" + item["content"]      # the edit does not match the copy: keep its new text
    return text


def gone_paths(items):
    """The files that a later command moved or deleted. ATLAS must not show their copies as the state of now."""
    gone, seen = set(), set()
    for item in items:
        if item["path"]:
            seen.add(item["path"])
            gone.discard(item["path"])           # a later call on the path shows that the file is there
        elif re.search(r"\b(mv|rm)\b", item["used"]):
            gone |= {path for path in seen if os.path.basename(path) in item["used"]}
    return gone


def regions_of(text):
    lines = text.split("\n")
    return ["\n".join(lines[n:n + REGION]) for n in range(0, len(lines), REGION)]


def best_regions(regions, query, budget, first=()):
    """The regions that match the query best, up to the budget. A region stays whole.
    The regions in "first" come before the rank order: they are the typed hits."""
    if sum(len(region) for region in regions) <= budget:
        return regions
    index = SessionIndex()
    for number, region in enumerate(regions):
        index.add(0, number, region)
    order = list(first) + [n for n in index.rank(query, limit=len(regions)) if n not in first]
    chosen, size = [], 0
    for number in order:
        if size + len(regions[number]) <= budget:
            chosen.append(regions[number])
            size += len(regions[number])
    return chosen


def packets(users, items, task_start, turn):
    """The text of the packet for each arm, before the output of this turn."""
    request = users[-1]
    recent = [item for item in items if item["turn"] > turn - 1 - K]
    old = [item for item in items if item["turn"] <= turn - 1 - K]
    query = request + "\n" + (items[-1]["text"][-2000:] if items else "")
    out = {}
    # A long result enters the turn scope as its best regions. The full text stays in the index.
    capped = ["\n".join(best_regions(regions_of(item["text"]), query, RESULT)) for item in recent]
    out["recency"] = "\n".join(users) + "\n" + "\n".join(capped)

    # Control arm: the rank alone, with the budget of parts 4 and 7, and with no state table and no file copies.
    newest_full = {item["path"]: item["turn"] for item in items if item["full"] and item["path"]}
    old_regions = [(region, item["turn"] < newest_full.get(item["path"], 0)) for item in old for region in regions_of(item["text"])]
    chosen = best_regions([region for region, _ in old_regions], query, PART4 + PART7)
    out["rank only"] = out["recency"] + "\n" + "\n".join(chosen)
    out["stale"] = sum(1 for region, stale in old_regions if stale and region in chosen)   # regions of a superseded item

    # State table: one row for each file that the session wrote, with the names that the writes define.
    gone = gone_paths(items)
    written = dict.fromkeys(item["path"] for item in items if item["writes"] and item["path"] not in gone)
    defined = {path: set(DEFINE.findall(file_content(items, path))) for path in written}
    rows = [f"{path}: defines {', '.join(sorted(found))}" for path, found in defined.items()]
    out["+state"] = out["recency"] + "\n" + "\n".join(rows)

    # File content: the files of the working set. The working set is the task ledger, the files that
    # the request names, and, for a request with a reference word, the files that the newest writing task wrote.
    working = [item["path"] for item in reversed(items[task_start:]) if item["path"]]      # the ledger, newest first
    working += [path for path in defined if os.path.basename(path) in request]
    earlier_writes = [item for item in items[:task_start] if item["writes"]]
    if earlier_writes and REFERENCE.search(request):
        working += [item["path"] for item in earlier_writes if item["task"] == earlier_writes[-1]["task"]]
    working = [path for path in dict.fromkeys(working) if path not in gone]                # one of each
    content, room = [], PART7
    for path in working:
        for region in best_regions(regions_of(file_content(items, path)), query, room):
            content.append(region)
            room -= len(region)
    out["+files"] = out["+state"] + "\n" + "\n".join(content)

    # Excerpts of old items. An item of a working-set file is not a candidate: part 7 has its newest state.
    candidates = [item for item in old if item["path"] not in working]
    candidates = [item for item in candidates if item["turn"] >= newest_full.get(item["path"], 0)]   # not superseded
    regions = [region for item in candidates for region in regions_of(item["text"])]
    wanted = names_in(query)
    typed = [n for n, region in enumerate(regions) if wanted & set(DEFINE.findall(region))]
    out["+excerpts"] = out["+files"] + "\n" + "\n".join(best_regions(regions, query, PART4 + room))
    out["+typed"] = out["+files"] + "\n" + "\n".join(best_regions(regions, query, PART4 + room, first=typed[::-1]))
    return out


def replay(events):
    """One row for each turn with a demand: (demand names, {arm: names found}, {arm: size of the packet})."""
    users, items, rows = [], [], []
    task = turn = task_start = 0
    history = ""
    for kind, payload in events:
        if kind == "user":
            task += 1
            task_start = len(items)
            users.append(payload)
            history += "\n" + payload
            continue
        turn += 1
        new_items = [make_item(task, turn, call) for call in payload]
        used = set()
        for item in new_items:
            if item["tool"] != "text":
                used |= names_in(item["used"])
                used |= {os.path.basename(item["path"])} - {""}
        demand = {name for name in used if name in history}
        if demand:
            built = packets(users, items, task_start, turn)
            sizes = {arm: len(built[arm]) for arm in ARMS} | {"full": len(history), "stale": built["stale"]}
            rows.append((demand, {arm: {name for name in demand if name in built[arm]} for arm in ARMS}, sizes))
        items += new_items
        history += "\n" + "\n".join(item["text"] for item in new_items)
    return rows


if __name__ == "__main__":
    assert names_in("call getUserName(x) in text_utils and ok") == {"getUserName", "text_utils"}
    names, hits, turns, complete, every = 0, Counter(), 0, Counter(), []
    print("session  turns_with_demand  names  " + "  ".join(ARMS))
    for session_id, events in all_sessions():
        rows = replay(events)
        if not rows:
            continue
        total = sum(len(demand) for demand, _, _ in rows)
        line = [f"{sum(len(found[arm]) for _, found, _ in rows) / total:.3f}" for arm in ARMS]
        print(session_id[-6:], len(rows), total, "  ".join(line))
        names += total
        turns += len(rows)
        every += rows
        for demand, found, _ in rows:
            for arm in ARMS:
                hits[arm] += len(found[arm])
                complete[arm] += found[arm] == demand
    print(f"all: turns={turns} names={names}")
    for arm in ARMS:
        sizes = sorted(size[arm] // 4 for _, _, size in every)
        print(f"{arm:10} name recall {hits[arm] / names:.3f}   turns with each name in the packet {complete[arm]}/{turns} = {complete[arm] / turns:.3f}"
              f"   packet tokens: median {sizes[len(sizes) // 2]}, largest {sizes[-1]}")
    full = sorted(size["full"] // 4 for _, _, size in every)
    print(f"full transcript tokens: median {full[len(full) // 2]}, largest {full[-1]}")
    print("turns where the rank-only packet holds a region of a superseded item:", sum(1 for _, _, size in every if size["stale"]), "of", turns)
