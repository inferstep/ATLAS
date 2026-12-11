"""Replay of recorded sessions for the context method: six arms, with no model and no GPU.

For each output of the model with a need, each arm builds the packet that ATLAS would send before that output.
A need is a name in a tool call that occurs earlier in the session (the rule of phase0_recall_events.py).
An arm finds a need when the name is in the text of its packet.

The full method is frozen. It is a port of the variant "no map" of the first capped replay.
`--compare` proves that the port gives the same packets as the original scripts.
docs/reports/4.0/context-replay-test.md registers the arms, the test set and the label rule.

Usage: python3 context_replay.py --self-check
       PYTHONHASHSEED=0 python3 context_replay.py --compare ORIGINAL_FOLDER RECORD_FOLDER
       PYTHONHASHSEED=0 python3 context_replay.py --arms VECTORS [RECORD_FOLDER ...] [qualifying RECORD_FOLDER ...]
       PYTHONHASHSEED=0 python3 context_replay.py --labels VECTORS LABEL_FILE RECORD_FOLDER [RECORD_FOLDER ...]
       python3 context_replay.py --agreement FIRST_LABEL_FILE SECOND_LABEL_FILE
       PYTHONHASHSEED=0 python3 context_replay.py --misses [RECORD_FOLDER ...] [qualifying RECORD_FOLDER ...]

VECTORS is a text file of word vectors: one word and its numbers on each line.
After the word "qualifying", `--arms` counts only the sessions with a delivered reply to the third task.
The rank adds scores in the order of a Python set, so each count needs PYTHONHASHSEED=0.
"""
from array import array
from collections import Counter, defaultdict
from functools import partial
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile

from phase0_recall_events import load_runs, make_item, names_in, needs

CAP_TOKENS = 8096
CAP = CAP_TOKENS * 4    # characters. The estimate is 4 characters for each token.
K = 4                   # turn scope: the last K turns
LINES = 20              # lines of one region in the full method
# The two original arms with no cap ("turn scope" and "rank only") keep their own numbers.
UNCAPPED_LINES = 40     # lines of one region
RESULT = 8000           # characters of one call and its result in the turn scope
RANK_ONLY_ROOM = 6000 + 32000    # characters of old regions in the arm "rank only"
LINK_NAME = 6           # the graph step: a shorter defined name makes no link. The need rule has the same length.

TURN_SCOPE = "turn scope"
TEXT_MATCH = "full method, text match"
TYPED_MATCH = "typed match"
GRAPH_STEP = "graph step"
STATIC_EMBEDDINGS = "static embeddings"
RANK_ONLY = "rank only"
ARMS = [TURN_SCOPE, TEXT_MATCH, TYPED_MATCH, GRAPH_STEP, STATIC_EMBEDDINGS, RANK_ONLY]
KINDS = ["rule", "intent", "paraphrase"]    # the kinds of a need with no name
# The keys of the counts of one packet and of one arm.
SUPERSEDED_SELECTED = "superseded selected"
SUPERSEDED_RECENT = "superseded recent"
NAMES_FOUND = "names found"

WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")
WORD_PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
DEFINE = re.compile(r"(?:function|def|class|func|const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)")
REFERENCE = re.compile(r"\b(it|that|this|again|same|before|still)\b", re.I)


# The text match: the BM25 score on the words of a region.

def tokens(text):
    """Each identifier gives itself and its parts: getUserName -> getusername, get, user, name."""
    out = []
    for word in WORD.findall(text):
        out.append(word.lower())
        parts = [p.lower() for piece in word.split("_") for p in WORD_PART.findall(piece)]
        if len(parts) > 1:
            out.extend(parts)
    return out


def text_scores(regions, query, k1=1.2, b=0.75):
    """The BM25 score of each region that has a word of the query. The key is the number of the region."""
    counts = [Counter(tokens(region)) for region in regions]
    postings = defaultdict(list)    # token -> region numbers
    for number, count in enumerate(counts):
        for token in count:
            postings[token].append(number)
    mean_len = sum(sum(count.values()) for count in counts) / len(regions)
    scores = defaultdict(float)
    for token in set(tokens(query)):
        found = postings.get(token, [])
        if not found:
            continue
        idf = math.log(1 + (len(regions) - len(found) + 0.5) / (len(found) + 0.5))
        for number in found:
            tf = counts[number][token]
            length = sum(counts[number].values())
            scores[number] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / mean_len))
    return scores


def by_score(scores):
    """The region numbers, the best score first. For equal scores the newer region comes first."""
    return sorted(scores, key=lambda number: (-scores[number], -number))


def rank(regions, query, limit=None):
    return by_score(text_scores(regions, query))[:limit or len(regions)]


# The items of a session, and what the session knows about its files.

def full_item(task, turn, call):
    """One tool call as an item of the session index."""
    given = call["input"]
    new_text = given.get("content") or given.get("newString") or ""
    item = make_item(call)
    item.update({
        "task": task, "turn": turn,
        "content": new_text if call["tool"] in ("write", "edit") else call["output"],
        "old": given.get("oldString") or "",
        "full": call["tool"] == "write" or (call["tool"] == "read" and "offset" not in given and "limit" not in given),
        "writes": call["tool"] in ("write", "edit"),
        # For the graph step only.
        "defined": {name for name in DEFINE.findall(item["text"]) if len(name) >= LINK_NAME},
        "words": set(IDENT.findall(item["text"])),
    })
    return item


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
    """The files that a later command moved or deleted. Their copies are not the state of now."""
    gone, seen = set(), set()
    for item in items:
        if item["path"]:
            seen.add(item["path"])
            gone.discard(item["path"])           # a later call on the path shows that the file is there
        elif re.search(r"\b(mv|rm)\b", item["used"]):
            gone |= {path for path in seen if os.path.basename(path) in item["used"]}
    return gone


def known_files(items):
    """The newest text of each file that is there now, and the names that each written file defines."""
    gone = gone_paths(items)
    paths = [path for path in dict.fromkeys(item["path"] for item in reversed(items)) if path and path not in gone]
    copies = {path: file_content(items, path) for path in paths}
    written = {item["path"] for item in items if item["writes"]}
    defines = {path: set(DEFINE.findall(copies[path])) for path in paths if path in written}
    return copies, defines


def working_set(request, items, task_start, copies, defines):
    """The files of the task: its ledger, the files that the request names, and, for a request with a
    reference word, the files that the newest writing task wrote."""
    working = [item["path"] for item in reversed(items[task_start:]) if item["path"]]
    working += [path for path in defines if os.path.basename(path) in request]
    earlier_writes = [item for item in items[:task_start] if item["writes"]]
    if earlier_writes and REFERENCE.search(request):
        working += [item["path"] for item in earlier_writes if item["task"] == earlier_writes[-1]["task"]]
    return [path for path in dict.fromkeys(working) if path in copies]


def split_turns(items, turn):
    """The items of the last K turns, and the older items."""
    recent = [item for item in items if item["turn"] > turn - 1 - K]
    old = [item for item in items if item["turn"] <= turn - 1 - K]
    return recent, old


def newest_full_copies(items):
    """For each path, the turn of its newest complete copy."""
    return {item["path"]: item["turn"] for item in items if item["full"] and item["path"]}


def is_superseded(item, newest_full):
    """The original rule: the item is older than the newest complete copy of the same path."""
    return item["turn"] < newest_full.get(item["path"], 0)


# Regions, and the room of a part.

def trim(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit * 2 // 3] + "\n[...]\n" + text[-limit // 3:]


def regions_of(text, lines):
    rows = text.split("\n")
    return ["\n".join(rows[n:n + lines]) for n in range(0, len(rows), lines)]


def fitting(regions, order, room):
    """The numbers of the regions that fit the room, tried in the given order. A region stays whole."""
    chosen, size = [], 0
    for number in dict.fromkeys(order):
        if size + len(regions[number]) + 1 <= room:      # 1 for the line break between two regions
            chosen.append(number)
            size += len(regions[number]) + 1
    return chosen


def take(regions, order, room):
    """The regions that fit, as one text. The text keeps the order of the source."""
    return "\n".join(regions[number] for number in sorted(fitting(regions, order, room)))


def used(part):
    return sum(len(text) for text in part.values())


# The full method: the parts of the packet under the cap.

def base_query(users, items):
    """The request of the task and the end of the last result."""
    return users[-1] + "\n" + (items[-1]["text"][-2000:] if items else "")


def method_query(users, items):
    """The base query and the names of the last three calls (the path prior)."""
    return base_query(users, items) + "\n" + "\n".join(item["used"][:1000] for item in items[-3:])


def users_part(users):
    """Session map: each user message. A long old message keeps its start and its end."""
    messages, size = [trim(users[-1], 8000)], 0
    for message in reversed(users[:-1]):
        text = trim(message, 1600)
        if size + len(text) > 6000:
            text = " ".join(message.split()[:15])[:120]
        messages.append(text)
        size += len(text)
    return "\n".join(reversed(messages))


def state_part(defines):
    """State table: the names that each written file defines."""
    return trim("\n".join(f"{path}: defines {', '.join(sorted(found))}" for path, found in defines.items()), 3000)


def is_file_pointer(item, working):
    """A read or a write of a working file is one line in the turn scope: the file copy holds its text."""
    return item["path"] in working and item["tool"] in ("read", "write")


def recent_texts(recent, working, query):
    """Turn scope: each item of the last K turns with its text in the packet, the newest first."""
    shown, room = [], 10000
    for number, item in enumerate(reversed(recent)):
        if is_file_pointer(item, working):
            text = f"{item['tool']} {item['path']} (the text is in the file copy)"
        else:
            parts = regions_of(item["text"], LINES)
            text = take(parts, rank(parts, query) + list(range(len(parts))), min(4000 if number == 0 else 2000, room))
        shown.append((item, text))
        room -= len(text)
    return shown


def files_part(working, copies, items, query, room):
    """File copies of the working set. Path prior: the regions that the last calls touched come first."""
    texts = []
    for path in working:
        parts = regions_of(copies[path], LINES)
        order = []
        for item in reversed(items[-6:]):
            if item["path"] == path and item["tool"] != "write":
                order += rank(parts, item["content"][:2000], limit=2)
        order += rank(parts, query) + list(range(len(parts)))
        text = take(parts, order, max(room, 0))
        texts.append(f"{path}\n{text}")
        room -= len(text)
    return "\n".join(texts)


def full_method(users, items, task_start, turn, order):
    """The packet of the frozen method. `order` gives the order in which the old regions enter."""
    recent, old = split_turns(items, turn)
    query = method_query(users, items)
    copies, defines = known_files(items)
    working = working_set(users[-1], items, task_start, copies, defines)
    newest_full = newest_full_copies(items)

    part = {"users": users_part(users), "state": state_part(defines)}
    shown = recent_texts(recent, working, query)
    part["recent"] = "\n".join(text for _, text in reversed(shown))
    files = files_part(working, copies, items, query, CAP - used(part) - 2000)    # 2,000 characters stay for old regions
    part["files"] = files[:max(CAP - used(part), 0)]

    # Old regions: not of a working file, and not superseded by a newer complete copy.
    candidates = [item for item in old if item["path"] not in working and not is_superseded(item, newest_full)]
    owners = [item for item in candidates for _ in regions_of(item["text"], LINES)]
    regions = [region for item in candidates for region in regions_of(item["text"], LINES)]
    chosen = fitting(regions, order(regions, query, owners), max(CAP - used(part), 0)) if regions else []
    part["old"] = "\n".join(regions[number] for number in sorted(chosen))
    return {
        "parts": part, "text": "\n".join(part.values()), "chars": used(part),
        SUPERSEDED_SELECTED: any(is_superseded(owners[number], newest_full) for number in chosen),
        SUPERSEDED_RECENT: any(text and is_superseded(item, newest_full) and not is_file_pointer(item, working)
                                 for item, text in shown),
    }


# The order of the old regions in each arm of the full method. `owners` has the item of each region.

def text_order(regions, query, owners):
    return rank(regions, query)


def typed_order(regions, query, owners):
    """A region that defines a name of the query comes before each hit by text only (the original arm "+typed")."""
    wanted = names_in(query)
    typed = [number for number, region in enumerate(regions) if wanted & set(DEFINE.findall(region))]
    return typed[::-1] + [number for number in rank(regions, query) if number not in typed]


def linked(one, other):
    """Two items have a link if they share a file, or if one defines a name that the other uses."""
    if one["path"] and one["path"] == other["path"]:
        return True
    return bool(one["defined"] & other["words"] or other["defined"] & one["words"])


def graph_scores(regions, query, owners):
    """The text score, and one step in the session graph: an item with a link to a hit gets half of the
    score of that hit. A region keeps its own score when that is higher."""
    scores = text_scores(regions, query)
    items = {id(owner): owner for owner in owners}
    hits = defaultdict(float)       # item -> the best text score of its regions
    for number, score in scores.items():
        hits[id(owners[number])] = max(hits[id(owners[number])], score)
    for number, owner in enumerate(owners):
        linked_hits = [score for key, score in hits.items() if key != id(owner) and linked(owner, items[key])]
        if linked_hits:
            scores[number] = max(scores.get(number, 0.0), max(linked_hits) / 2)
    return scores


def graph_order(regions, query, owners):
    return by_score(graph_scores(regions, query, owners))


def load_vectors(path):
    """A table of word vectors from a text file: one word and its numbers on each line."""
    table = {}
    with open(path, encoding="utf-8") as rows:
        for row in rows:
            word, *numbers = row.split()
            table[word] = array("f", map(float, numbers))
    return table


def mean_vector(text, table):
    """The mean of the vectors of the words of the text that the table has, or None when it has none."""
    counts = Counter(token for token in tokens(text) if token in table)
    if not counts:
        return None
    total = [0.0] * len(table[next(iter(counts))])
    for token, times in counts.items():
        for place, value in enumerate(table[token]):
            total[place] += times * value
    return [value / sum(counts.values()) for value in total]


def cosine(one, other):
    norm = math.sqrt(sum(a * a for a in one)) * math.sqrt(sum(b * b for b in other))
    return sum(a * b for a, b in zip(one, other)) / norm if norm else 0.0


def embeddings_order(table, regions, query, owners):
    """The regions in the order of the cosine of the mean word vectors of the region and of the query.
    A region with no word in the table does not enter."""
    wanted = mean_vector(query, table)
    if wanted is None:
        return []
    scores = {}
    for number, region in enumerate(regions):
        vector = mean_vector(region, table)
        if vector is not None:
            scores[number] = cosine(wanted, vector)
    return by_score(scores)


# The two original arms with no cap.

def best_regions(regions, query, budget):
    """The numbers of the regions that match the query best, up to the budget. A region stays whole."""
    if sum(len(region) for region in regions) <= budget:
        return list(range(len(regions)))
    chosen, size = [], 0
    for number in rank(regions, query):
        if size + len(regions[number]) <= budget:
            chosen.append(number)
            size += len(regions[number])
    return chosen


def turn_scope(users, items, turn):
    """The original arm "recency": each user message, and the best regions of each call of the last K turns."""
    recent, _ = split_turns(items, turn)
    newest_full = newest_full_copies(items)
    query = base_query(users, items)
    texts, superseded = [], False
    for item in recent:
        regions = regions_of(item["text"], UNCAPPED_LINES)
        chosen = best_regions(regions, query, RESULT)
        texts.append("\n".join(regions[number] for number in chosen))
        superseded = superseded or (bool(chosen) and is_superseded(item, newest_full))
    text = "\n".join(users) + "\n" + "\n".join(texts)
    return {"text": text, "chars": len(text), SUPERSEDED_SELECTED: False, SUPERSEDED_RECENT: superseded}


def rank_only(users, items, turn):
    """The original control: the turn scope and the rank of the old regions, with no state table,
    no file copies and no rule for superseded items."""
    scope = turn_scope(users, items, turn)
    _, old = split_turns(items, turn)
    newest_full = newest_full_copies(items)
    owners = [item for item in old for _ in regions_of(item["text"], UNCAPPED_LINES)]
    regions = [region for item in old for region in regions_of(item["text"], UNCAPPED_LINES)]
    chosen = best_regions(regions, base_query(users, items), RANK_ONLY_ROOM)
    chosen_texts = [regions[number] for number in chosen]
    text = scope["text"] + "\n" + "\n".join(chosen_texts)
    return {
        "text": text, "chars": len(text),
        SUPERSEDED_SELECTED: any(is_superseded(owners[number], newest_full) for number in chosen),
        SUPERSEDED_RECENT: scope[SUPERSEDED_RECENT],
        # The number "stale" of the original counts by equal text. Only `--compare` reads it.
        "stale": sum(1 for owner, region in zip(owners, regions)
                     if is_superseded(owner, newest_full) and region in chosen_texts),
    }


# The replay.

def packets(users, items, task_start, turn, table):
    """The packet of each arm before the output of this turn."""
    return {
        TURN_SCOPE: turn_scope(users, items, turn),
        TEXT_MATCH: full_method(users, items, task_start, turn, text_order),
        TYPED_MATCH: full_method(users, items, task_start, turn, typed_order),
        GRAPH_STEP: full_method(users, items, task_start, turn, graph_order),
        STATIC_EMBEDDINGS: full_method(users, items, task_start, turn, partial(embeddings_order, table)),
        RANK_ONLY: rank_only(users, items, turn),
    }


def session_turns(events):
    """For each output of the model: its place in the events, its needs, and the session before it."""
    users, items = [], []
    task = turn = task_start = 0
    need = needs(events)
    for position, (kind, payload) in enumerate(events):
        if kind == "user":
            task, task_start = task + 1, len(items)
            users.append(payload)
            continue
        turn += 1
        yield position, next(need), users, items, task_start, turn
        items += [full_item(task, turn, call) for call in payload]


def qualifies(events):
    """A session qualifies when it has a delivered reply to its third task."""
    tasks = [position for position, (kind, _) in enumerate(events) if kind == "user"]
    return len(tasks) >= 3 and tasks[2] + 1 < len(events) and events[tasks[2] + 1][0] == "turn"


def count_arms(sessions, table):
    """The numbers of the decision rule for each arm, over the outputs with a need."""
    totals = {arm: Counter() for arm in ARMS}
    for events in sessions:
        for _, names, users, items, task_start, turn in session_turns(events):
            if not names:
                continue
            for arm, packet in packets(users, items, task_start, turn, table).items():
                totals[arm]["packets"] += 1
                totals[arm]["names"] += len(names)
                totals[arm][NAMES_FOUND] += sum(name in packet["text"] for name in names)
                totals[arm]["at or below the cap"] += packet["chars"] // 4 <= CAP_TOKENS
                totals[arm]["superseded, selected by the rank"] += packet[SUPERSEDED_SELECTED]
                totals[arm]["superseded, in the last turns"] += packet[SUPERSEDED_RECENT]
    return totals


def selected_sessions(arguments):
    """The events of each session of the record folders. A folder after the word "qualifying" gives
    only its qualifying sessions."""
    sessions, only_qualifying = [], False
    for argument in arguments:
        if argument == "qualifying":
            only_qualifying = True
            continue
        for _, events, _ in load_runs(Path(argument)):
            if qualifies(events) or not only_qualifying:
                sessions.append(events)
    return sessions


def arms_table(sessions, table):
    """The table of the arms, as lines of text."""
    totals = count_arms(sessions, table)
    columns = [NAMES_FOUND, "names", "at or below the cap", "superseded, selected by the rank",
               "superseded, in the last turns", "packets"]
    lines = [f"sessions: {len(sessions)}", "| Arm | " + " | ".join(columns) + " |"]
    for arm in ARMS:
        lines.append(f"| {arm} | " + " | ".join(str(totals[arm][column]) for column in columns) + " |")
    return lines


def misses(sessions):
    """One line for each name that the packet of the full method with the text match does not hold: the number
    of the session in the order of the count (from 1), the place of the output in its events (from 0), and the name."""
    lines = []
    for number, events in enumerate(sessions, 1):
        for position, names, users, items, task_start, turn in session_turns(events):
            if not names:
                continue
            text = full_method(users, items, task_start, turn, text_order)["text"]
            lines += [f"{number} {position} {name}" for name in sorted(names) if name not in text]
    return lines


# The needs with no name. A label file has one JSON object on each line:
#   {"records": name of the record folder, "run": run, "task": number of the task in the run, from 1, "kind": "none"}
#   or, for each need: {..., "kind": one of KINDS, "need_event": N, "source_event": M, "quote": text}
# An event number is the place of the event, from 0, in the events that `load_runs` gives for the run.

def read_labels(path):
    with open(path, encoding="utf-8") as rows:
        labels = [json.loads(row) for row in rows if row.strip()]
    if any(label["kind"] not in KINDS + ["none"] for label in labels):
        raise ValueError("A label has an unknown kind")
    return labels


def event_text(event):
    kind, payload = event
    return payload if kind == "user" else "\n".join(make_item(call)["text"] for call in payload)


def arms_with_quote(label, events, table):
    """The arms whose packet before the output of the need holds the quote of the label."""
    source = events[label["source_event"]]
    if label["source_event"] >= label["need_event"] or label["quote"] not in event_text(source):
        raise ValueError("The quote of a label is not in an event before the need")
    for position, _, users, items, task_start, turn in session_turns(events):
        if position == label["need_event"]:
            built = packets(users, items, task_start, turn, table)
            return [arm for arm in ARMS if label["quote"] in built[arm]["text"]]
    raise ValueError("The need of a label is not at an output of the model")


def labels_table(labels, runs, table):
    """The table of the needs with no name, as lines of text: for each arm, the needs of each kind whose
    quote is in the packet, and how many of them the full method with the text match misses."""
    method = TEXT_MATCH
    needs_of_kind = Counter()
    found = {arm: Counter() for arm in ARMS}
    for label in labels:
        if label["kind"] == "none":
            continue
        arms = arms_with_quote(label, runs[label["records"], label["run"]], table)
        missed = "missed" if method not in arms else "not missed"
        needs_of_kind[label["kind"]] += 1
        needs_of_kind[missed] += 1
        for arm in arms:
            found[arm][label["kind"]] += 1
            found[arm][missed] += 1
    columns = KINDS + ["missed"]
    titles = [f"{kind}: found of {needs_of_kind[kind]}" for kind in KINDS]
    titles.append(f"found of the {needs_of_kind['missed']} that the full method with the text match misses")
    lines = [f"tasks: {len({(label['records'], label['run'], label['task']) for label in labels})}",
             "| Arm | " + " | ".join(titles) + " |"]
    for arm in ARMS:
        lines.append(f"| {arm} | " + " | ".join(str(found[arm][column]) for column in columns) + " |")
    return lines


def agreement(first, second):
    """The agreement of two lists of labels on the tasks of the second list: the tasks, the tasks where the
    two lists agree that the task has, or has not, a need with no name, the needs with the same output and
    the same kind in the two lists, and the needs in one list or in the two."""
    tasks = {(label["records"], label["run"], label["task"]) for label in second}

    def needs_in(labels):
        return {(label["records"], label["run"], label["task"], label["need_event"], label["kind"])
                for label in labels if label["kind"] != "none"}

    one, other = needs_in(first), needs_in(second)
    one = {need for need in one if need[:3] in tasks}
    same_answer = sum(any(need[:3] == task for need in one) == any(need[:3] == task for need in other) for task in tasks)
    return len(tasks), same_answer, len(one & other), len(one | other)


# The proof of the port.

def differing_parts(port, capped, uncapped):
    """The names of the parts where the port and the original scripts differ for one output."""
    full, scope, control = port[TEXT_MATCH], port[TURN_SCOPE], port[RANK_ONLY]
    different = [name for name, text in capped.items() if full["parts"].get(name, "") != text]
    if scope["text"] != uncapped["recency"]:
        different.append("recency")
    if control["text"] != uncapped[RANK_ONLY]:
        different.append(RANK_ONLY)
    if control["stale"] != uncapped["stale"]:
        different.append("stale")
    return different


def compare(original_folder, record_folder):
    """Build each packet with the port and with the original scripts, and count the packets that differ."""
    sys.path.insert(0, original_folder)
    import recall_cap
    import recall_replay
    compared, different, first = 0, 0, None
    for _, events, _ in load_runs(Path(record_folder)):
        original_items = []
        for position, names, users, items, task_start, turn in session_turns(events):
            if names:
                port = {TURN_SCOPE: turn_scope(users, items, turn),
                        TEXT_MATCH: full_method(users, items, task_start, turn, text_order),
                        RANK_ONLY: rank_only(users, items, turn)}
                capped = recall_cap.capped_packet(users, original_items, task_start, turn, recall_cap.VARIANTS["no map"])
                parts = differing_parts(port, capped, recall_replay.packets(users, original_items, task_start, turn))
                compared += 1
                different += bool(parts)
                first = first or (parts and parts[0])
            original_items += [recall_replay.make_item(len(users), turn, call) for call in events[position][1]]
    print(f"packets compared: {compared}")
    print(f"differences: {different}")
    if first:
        print(f"first difference: the part \"{first}\"")


def check_typed_match():
    # (b) Typed match: the region that defines a name of the query comes before a region with a higher text score.
    regions = ["def parse_row(line): pass", "parse_row parse_row parse_row parse_row"]
    query = "fix parse_row"
    scores = text_scores(regions, query)
    assert scores[1] > scores[0] > 0
    assert text_order(regions, query, None) == [1, 0]
    assert typed_order(regions, query, None) == [0, 1]


def check_graph_step():
    # (c) Graph step: the hit is a write of table.py. A read of the same file has no word of the query,
    # and gets half of the score of the hit. An item with no link gets no score.
    hit = full_item(1, 1, {"tool": "write", "input": {"path": "table.py", "content": "price list"}, "output": ""})
    same_file = full_item(1, 2, {"tool": "read", "input": {"path": "table.py"}, "output": "nothing here"})
    no_link = full_item(1, 3, {"tool": "read", "input": {"path": "other.py"}, "output": "nothing here"})
    owners = [hit, same_file, no_link]
    scores = graph_scores([item["text"] for item in owners], "price", owners)
    assert scores[0] > 0
    assert scores[1] == scores[0] / 2
    assert 2 not in scores
    # A link by a name: one item defines the name, the other uses it.
    definer = full_item(1, 4, {"tool": "read", "input": {"path": "a.py"}, "output": "def slugify_title(): pass"})
    user = full_item(1, 5, {"tool": "shell", "input": {"command": "grep slugify_title"}, "output": ""})
    assert linked(definer, user)
    assert linked(user, definer)
    assert not linked(user, no_link)


def self_check():
    shell = {"tool": "shell", "input": {"command": "ls tests"}, "output": "", "failed": False}
    read = {"tool": "read", "input": {"path": "notes.py"}, "output": "def old_marker_name(): pass", "failed": False}
    write = {"tool": "write", "input": {"path": "notes.py", "content": "def new_marker_name(): pass"},
             "output": "", "failed": False}
    long_result = dict(shell, output="\n".join(f"row_number {n} of a long result" for n in range(4000)))
    events = [("user", "Read notes.py and write it new."), ("turn", [read]), ("turn", [write]), ("turn", [long_result]),
              ("user", "Where is old_marker_name used? Look at each row_number.")] + [("turn", [shell])] * 6
    for position, names, users, items, task_start, turn in session_turns(events):
        if position == len(events) - 1:
            break       # the session before the last output
    assert names == set()
    assert turn == 9
    assert len(items) == 8

    # (a) The long result does not fit: the packet of the full method fills the cap and is not above it.
    full = full_method(users, items, task_start, turn, text_order)
    assert CAP // 2 < full["chars"] <= CAP
    assert "row_number" in full["parts"]["old"]

    # (d) The read of turn 1 is older than the complete copy of turn 2: it is superseded.
    # The query has its name, but the full method does not select it. The rank alone does.
    assert is_superseded(items[0], newest_full_copies(items))
    assert "old_marker_name" in method_query(users, items)
    old_definition = "def old_marker_name"
    assert old_definition not in full["text"]
    assert "def new_marker_name" in full["text"]
    assert not full[SUPERSEDED_SELECTED]
    assert not full[SUPERSEDED_RECENT]
    control = rank_only(users, items, turn)
    assert old_definition in control["text"]
    assert control[SUPERSEDED_SELECTED]
    assert control["stale"] == 1
    # In turn 3 the superseded read is in the last turns.
    assert turn_scope(users[:1], items[:2], 3)[SUPERSEDED_RECENT]

    check_typed_match()

    check_graph_step()

    # (e) Static embeddings: the order is the cosine of the mean word vectors, not the shared words.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "vectors.txt"
        path.write_text("cat 1 0\nkitten 0.9 0.1\ncar 0 1\nroad 0.1 0.9\n", encoding="utf-8")
        table = load_vectors(path)
    regions = ["car road", "kitten", "word_with_no_vector"]
    assert embeddings_order(table, regions, "cat", None) == [1, 0]
    assert rank(regions, "cat") == []

    # Each arm gives a packet, and only the sessions with a reply to the third task qualify.
    assert list(packets(users, items, task_start, turn, table)) == ARMS
    assert not qualifies(events)
    assert qualifies(events + [("user", "Thanks."), ("turn", [shell])])
    one_need = [events[:5] + [("turn", [dict(shell, input={"command": "grep old_marker_name"})])]]
    # Three outputs have one need each: notes.py two times, then old_marker_name. The requests have these names.
    totals = count_arms(one_need, table)
    assert totals[TURN_SCOPE]["packets"] == 3
    assert totals[TURN_SCOPE]["names"] == 3
    assert totals[TEXT_MATCH][NAMES_FOUND] == 3
    assert arms_table(one_need, table)[2] == "| turn scope | 3 | 3 | 3 | 0 | 1 | 3 |"

    misses_self_check(events + one_need[0][5:])

    # A need with no name: the quote is in the write of event 2. At the last output (event 10) the write is
    # an old item, and the rank by text holds it. The turn scope does not. The small table of this check
    # has no word of the write, thus the embeddings order does not hold it.
    label = {"records": "r", "run": "1", "task": 2, "kind": "intent", "need_event": 10, "source_event": 2,
             "quote": "def new_marker_name"}
    assert arms_with_quote(label, events, table) == [TEXT_MATCH, TYPED_MATCH, GRAPH_STEP, RANK_ONLY]
    try:
        arms_with_quote(dict(label, quote="not in the event"), events, table)
    except ValueError:
        pass
    else:
        raise AssertionError("A quote that is not in its source event must stop the count")
    # A second need at event 2: each arm finds it. The full method misses no need, thus the last column is 0.
    turn_scope_misses = dict(label, need_event=2, source_event=1, quote=old_definition)
    titles = ("| Arm | rule: found of 0 | intent: found of 2 | paraphrase: found of 0 "
              "| found of the 0 that the full method with the text match misses |")
    assert labels_table([label, turn_scope_misses, dict(label, task=1, kind="none")], {("r", "1"): events}, table) == [
        "tasks: 2",
        titles,
        "| turn scope | 0 | 1 | 0 | 0 |",
        "| full method, text match | 0 | 2 | 0 | 0 |",
        "| typed match | 0 | 2 | 0 | 0 |",
        "| graph step | 0 | 2 | 0 | 0 |",
        "| static embeddings | 0 | 1 | 0 | 0 |",
        "| rank only | 0 | 2 | 0 | 0 |",
    ]
    # The second labels have task 2 only, with the same need. Task 1 of the first labels does not count.
    first = [label, {"records": "r", "run": "1", "task": 1, "kind": "none"}]
    assert agreement(first, [dict(label, quote="another quote")]) == (1, 1, 1, 1)
    assert agreement(first, [dict(label, kind="none")]) == (1, 0, 0, 1)


def misses_self_check(session):
    """`session` is the session of the self-check with one more output, at event 11, that uses old_marker_name."""
    # The full method finds each name of that session: the request of task 2 has old_marker_name.
    # In the second session, the request of task 2 does not have the name, and the read with the name is superseded.
    missed = session[:4] + [("user", "Look at each row_number.")] + session[5:]
    assert misses([session, missed]) == ["2 11 old_marker_name"]


def main(arguments):
    command, rest = (arguments[0], arguments[1:]) if arguments else ("", [])
    if command == "--self-check" and not rest:
        self_check()
        print("Context replay self-check passed")
    elif command == "--compare" and len(rest) == 2:
        compare(*rest)
    elif command == "--arms" and len(rest) >= 2:
        print("\n".join(arms_table(selected_sessions(rest[1:]), load_vectors(rest[0]))))
    elif command == "--labels" and len(rest) >= 3:
        runs = {(Path(folder).name, row["run"]): events
                for folder in rest[2:] for row, events, _ in load_runs(Path(folder))}
        print("\n".join(labels_table(read_labels(rest[1]), runs, load_vectors(rest[0]))))
    elif command == "--agreement" and len(rest) == 2:
        tasks, same_answer, same_needs, all_needs = agreement(read_labels(rest[0]), read_labels(rest[1]))
        print(f"tasks with two labels: {tasks}")
        print(f"tasks where the two labels agree that the task has, or has not, a need with no name: {same_answer}")
        print(f"needs with the same output and the same kind in the two labels: {same_needs} of {all_needs}")
    elif command == "--misses" and rest:
        print("\n".join(misses(selected_sessions(rest))))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
