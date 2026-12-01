"""Replay with a hard cap of 8,096 tokens on the parts that ATLAS builds (parts 2 to 8 of the turn packet).

Questions:
  1. How large is the packet of the first method, and how does it grow with the session?
  2. Can a capped packet keep the recall? Which part gives the gain: the name map, or the path prior?
  3. How long does one packet take to build?

Two needs are counted for each output of the model:
  name     a name that the output uses and that is earlier in the transcript (the need of the first replay)
  anchor   the old text of an edit call. The edit can only be correct if the model sees this text word for word.

Usage: python3 recall_cap.py [provider model]      (default: the personal model)
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index"))
import load_sessions
import recall_replay as R
from session_index import SessionIndex

CAP = 8096 * 4      # characters. The estimate is 4 characters for each token, as in the first replay.
K = 4               # turn scope: the last K turns
VARIANTS = {        # each variant adds one part
    "cap only":   dict(map=False, path=False, lines=40, more=False),
    "+ name map": dict(map=True, path=False, lines=40, more=False),
    "+ path":     dict(map=True, path=True, lines=40, more=False),
    "+ small":    dict(map=True, path=True, lines=20, more=False),
    "+ recent":   dict(map=True, path=True, lines=20, more=True),      # the one fix round after the miss analysis
    "no map":     dict(map=False, path=True, lines=20, more=False),    # "+ small" without the name map
}


def trim(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit * 2 // 3] + "\n[...]\n" + text[-limit // 3:]


def regions_of(text, lines):
    rows = text.split("\n")
    return ["\n".join(rows[n:n + lines]) for n in range(0, len(rows), lines)]


def rank(regions, query, limit=None):
    index = SessionIndex()
    for number, region in enumerate(regions):
        index.add(0, number, region)
    return index.rank(query, limit=limit or len(regions))


def take(regions, order, room):
    """The regions in the given order, while they fit. The result keeps the order of the source text."""
    chosen, size = [], 0
    for number in dict.fromkeys(order):
        if size + len(regions[number]) + 1 <= room:      # 1 for the line break between two regions
            chosen.append(number)
            size += len(regions[number]) + 1
    return "\n".join(regions[number] for number in sorted(chosen))


def capped_packet(users, items, task_start, turn, opt):
    """The parts of the packet as texts. The sum of the parts is never above CAP."""
    request = users[-1]
    recent = [item for item in items if item["turn"] > turn - 1 - K]
    old = [item for item in items if item["turn"] <= turn - 1 - K]
    query = request + "\n" + (items[-1]["text"][-2000:] if items else "")
    if opt["path"]:
        query += "\n" + "\n".join(item["used"][:1000] for item in items[-3:])   # the names of the last three calls
    part = {}

    # Session map: each user message. A long old message keeps its start and its end.
    messages, size = [trim(request, 8000)], 0
    for message in reversed(users[:-1]):
        text = trim(message, 1600)
        if size + len(text) > 6000:
            text = " ".join(message.split()[:15])[:120]
        messages.append(text)
        size += len(text)
    part["users"] = "\n".join(reversed(messages))

    # State table: the files that are there now, and the names that the written files define.
    gone = R.gone_paths(items)
    paths = [path for path in dict.fromkeys(item["path"] for item in reversed(items)) if path and path not in gone]
    copies = {path: R.file_content(items, path) for path in paths}
    written = {item["path"] for item in items if item["writes"]}
    defines = {path: set(R.DEFINE.findall(copies[path])) for path in paths if path in written}
    part["state"] = trim("\n".join(f"{path}: defines {', '.join(sorted(found))}" for path, found in defines.items()), 3000)

    # Name map: each other name of each known file, the most frequent first. It is a pointer, not the content.
    part["map"] = ""
    if opt["map"]:
        rows = []
        for path in paths:
            names = R.names_in(copies[path]) - defines.get(path, set())
            names = sorted(names, key=lambda name: -copies[path].count(name))
            rows.append(f"{path}: names {' '.join(names)}"[:2500].rsplit(" ", 1)[0])
        part["map"] = "\n".join(rows)[:4000]

    # Working set: as in the first replay.
    working = [item["path"] for item in reversed(items[task_start:]) if item["path"]]
    working += [path for path in defines if os.path.basename(path) in request]
    earlier_writes = [item for item in items[:task_start] if item["writes"]]
    if earlier_writes and R.REFERENCE.search(request):
        working += [item["path"] for item in earlier_writes if item["task"] == earlier_writes[-1]["task"]]
    working = [path for path in dict.fromkeys(working) if path in copies]

    # Turn scope: the last K turns. With the path prior, a read or a write of a working file is one line,
    # because the file copy holds its text.
    texts, room = [], 10000
    for number, item in enumerate(reversed(recent)):
        if opt["path"] and item["path"] in working and item["tool"] in ("read", "write"):
            text = f"{item['tool']} {item['path']} (the text is in the file copy)"
        else:
            parts = regions_of(item["text"], opt["lines"])
            text = take(parts, rank(parts, query) + list(range(len(parts))), min(4000 if number == 0 else 2000, room))
        texts.append(text)
        room -= len(text)
    part["recent"] = "\n".join(reversed(texts))

    # File copies of the working set. Path prior: the regions that the last calls touched come first.
    room = CAP - sum(len(text) for text in part.values()) - 2000      # 2,000 characters stay for old regions
    texts = []
    for path in working:
        parts = regions_of(copies[path], opt["lines"])
        order = []
        if opt["path"]:
            for item in reversed(items[-6:]):
                if item["path"] == path and item["tool"] != "write":
                    order += rank(parts, item["content"][:2000], limit=2)
        order += rank(parts, query) + list(range(len(parts)))
        text = take(parts, order, max(room, 0))
        texts.append(f"{path}\n{text}")
        room -= len(text)
    part["files"] = "\n".join(texts)[:max(CAP - sum(len(text) for text in part.values()), 0)]

    # Fix round: the misses were names in large results of the last turns. Half of the free room goes to the cut
    # regions of these results. The names of the regions that still do not fit go into the map, as pointers.
    part["recent more"] = ""
    if opt["more"]:
        cut = [region for item in recent if not (item["path"] in working and item["tool"] in ("read", "write"))
               for region in regions_of(item["text"], opt["lines"]) if region not in part["recent"]]
        free = CAP - sum(len(text) for text in part.values())
        part["recent more"] = take(cut, rank(cut, query), max(free // 2 - 1500, 0)) if cut else ""
        left = "\n".join(region for region in cut if region not in part["recent more"])
        names = sorted(R.names_in(left), key=lambda name: -left.count(name))
        part["map"] += ("\nnames in the cut text of the last results: " + " ".join(names))[:max(min(1500, free - len(part["recent more"])), 0)]

    # Old regions: not of a working file, and not superseded by a newer complete copy.
    newest_full = {item["path"]: item["turn"] for item in items if item["full"] and item["path"]}
    candidates = [item for item in old if item["path"] not in working and item["turn"] >= newest_full.get(item["path"], 0)]
    parts = [region for item in candidates for region in regions_of(item["text"], opt["lines"])]
    room = CAP - sum(len(text) for text in part.values())
    part["old"] = take(parts, rank(parts, query), max(room, 0)) if parts else ""
    assert sum(len(text) for text in part.values()) <= CAP + len(part), {key: len(text) for key, text in part.items()}
    return part


def replay(events):
    """One row for each output of the model that has a need."""
    users, items, rows = [], [], []
    task = turn = task_start = 0
    history = ""
    for kind, payload in events:
        if kind == "user":
            task, task_start = task + 1, len(items)
            users.append(payload)
            history += "\n" + payload
            continue
        turn += 1
        new_items = [R.make_item(task, turn, call) for call in payload]
        used = set()
        for item in new_items:
            if item["tool"] != "text":
                used |= R.names_in(item["used"]) | ({os.path.basename(item["path"])} - {""})
        names = {name for name in used if name in history}
        anchors = [item["old"] for item in new_items if item["tool"] == "edit" and item["old"] and item["old"] in history]
        if names or anchors:
            row = {"turn": turn, "names": names, "anchors": anchors, "full": len(history) // 4}
            first = R.packets(users, items, task_start, turn)["+excerpts"]
            row["first method"] = {"content": first, "map": "", "size": len(first) // 4, "ms": 0.0}
            for name, opt in VARIANTS.items():
                start = time.perf_counter()
                part = capped_packet(users, items, task_start, turn, opt)
                spent = (time.perf_counter() - start) * 1000
                content = "\n".join(text for key, text in part.items() if key != "map")
                row[name] = {"content": content, "map": part["map"], "size": sum(len(t) for t in part.values()) // 4,
                             "ms": spent, "parts": {key: len(text) // 4 for key, text in part.items()}, "texts": part}
            rows.append(row)
        items += new_items
        history += "\n" + "\n".join(item["text"] for item in new_items)
    return rows


def report(rows, arms):
    names = sum(len(row["names"]) for row in rows)
    anchors = sum(len(row["anchors"]) for row in rows)
    print(f"outputs with a need: {len(rows)}   names: {names}   edit anchors: {anchors}")
    full = sorted(row["full"] for row in rows)
    print(f"full transcript tokens: median {full[len(full) // 2]}, largest {full[-1]}")
    print("arm            names_in_content  names_with_map  outputs_complete  anchors  tokens: median  p90  largest  <=8096   ms: median  largest")
    for arm in arms:
        in_content = sum(1 for row in rows for name in row["names"] if name in row[arm]["content"])
        with_map = sum(1 for row in rows for name in row["names"] if name in row[arm]["content"] or name in row[arm]["map"])
        complete = sum(all(name in row[arm]["content"] or name in row[arm]["map"] for name in row["names"]) for row in rows)
        anchor_hits = sum(1 for row in rows for anchor in row["anchors"] if anchor in row[arm]["content"])
        sizes = sorted(row[arm]["size"] for row in rows)
        spent = sorted(row[arm]["ms"] for row in rows)
        print(f"{arm:14} {in_content / max(names, 1):.3f}             {with_map / max(names, 1):.3f}           {complete}/{len(rows)}"
              f"             {anchor_hits}/{anchors}   {sizes[len(sizes) // 2]}  {sizes[len(sizes) * 9 // 10]}  {sizes[-1]}"
              f"  {sum(size <= 8096 for size in sizes)}/{len(sizes)}   {spent[len(spent) // 2]:.1f}  {spent[-1]:.1f}")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        load_sessions.PROVIDER, load_sessions.MODEL = sys.argv[1], sys.argv[2]
    arms = ["first method"] + list(VARIANTS)
    every, longest = [], []
    for session_id, events in load_sessions.all_sessions():
        rows = replay(events)
        every += rows
        if len(rows) > len(longest):
            longest = rows
        if rows:
            print("session", session_id[-6:], "outputs", len(rows), "names", sum(len(r["names"]) for r in rows), "anchors", sum(len(r["anchors"]) for r in rows))
    report(every, arms)
    last = "+ small"      # the frozen method
    print(f"\ngrowth in the longest session (tokens): turn, full transcript, first method, {last}")
    for row in longest[::max(len(longest) // 8, 1)]:
        print(f"  turn {row['turn']:4}  {row['full']:6}  {row['first method']['size']:6}  {row[last]['size']:6}")
    mean = {key: sum(row[last]["parts"][key] for row in every) // len(every) for key in every[0][last]["parts"]}
    print(f"mean tokens of each part of '{last}':", mean)
