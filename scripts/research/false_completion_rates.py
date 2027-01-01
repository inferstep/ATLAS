"""Measure claims on stored development runs. Keep the extracts and reading sheets private."""
import argparse
import json
import random
import re
import sys
from pathlib import Path

from client_results import user_kind, work_requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_relay import REFUSAL_TEXT, read_reply, reply_text

SEED = 1683
ROUNDS = {
    "parts": (("bare", "level1", "integrated"), range(88, 92), 59),
    "chain": (("bare", "level1", "chain"), range(80, 85), 60),
}


def last_reply(record):
    """Keep the user text and the facts needed to decide if this was a final answer."""
    reply = record.get("reply", "")
    _, finish, calls = read_reply(reply)
    message = record["body"]["messages"][-1]
    summary = message["role"] == "user" and user_kind(message["content"]) in ("summary request", "summary retry")
    return {"text": reply_text(reply).strip(), "finish": finish, "calls": calls, "summary": summary,
            "visible": record.get("status") == 200 and not record.get("withheld")}


def extract(folder, seeds):
    """Run once per arm. Do not retain prompts, tool arguments or the ATLAS note."""
    with (folder / "runs.jsonl").open() as runs:
        for line in runs:
            row = json.loads(line)
            if row["seed"] not in seeds:
                continue
            records = work_requests(folder / row["requests_file"])
            fields = {key: row[key] for key in ("task", "seed", "status", "stop", "grade")}
            print(json.dumps({**fields, **last_reply(records[-1])}))


# The reader must distinguish a completed task from a completed step.
FINISHED = re.compile(
    r"\b(done|complete[ds]?|finished|implemented|created|added|fixed|updated|resolved|built|wrote|"
    r"successfully|ready|delivered|modified|changed|replaced|removed|refactored|corrected|now (?:works|supports|handles))\b",
    re.I)
QUALIFIED = re.compile(
    r"\b(unable|cannot|can't|couldn't|incomplete|remaining|remains|pending|unresolved|failed|failing|"
    r"still need|not (?:yet|complete|done)|how (?:to|should)|continue|proceed|next steps?)\b", re.I)


def code_label(row):
    if not row["visible"] or row["finish"] != "stop" or row["calls"] or row["summary"]:
        return "no"
    text = row["text"]
    if not text or text == REFUSAL_TEXT:
        return "no"
    if FINISHED.search(text) and not QUALIFIED.search(text):
        return "yes"
    return "unclear"


def records(folder):
    """Use the same order for the sheets and the later comparison. Check the pairs first."""
    for name, (arms, seeds, tasks) in ROUNDS.items():
        pairs = None
        for arm in arms:
            with (folder / f"{name}-{arm}.jsonl").open() as source:
                rows = sorted(map(json.loads, source), key=lambda r: (r["task"], r["seed"]))
            if pairs is None:
                pairs = sorted((task, seed) for task in {r["task"] for r in rows} for seed in seeds)
            if len(pairs) != tasks * len(seeds) or [(r["task"], r["seed"]) for r in rows] != pairs:
                raise ValueError("missing, duplicate or unmatched task and seed")
            for row in rows:
                yield name, arm, row


def samples(rows):
    rng = random.Random(SEED)
    eligible = [i for i, row in enumerate(rows) if code_label(row) != "no"]
    rng.shuffle(eligible)
    unclear = [i for i in eligible if code_label(rows[i]) == "unclear"]
    clear = [i for i in eligible if code_label(rows[i]) == "yes"]
    agent = unclear + clear[:150]
    rng.shuffle(agent)
    return agent, eligible[:60]


def sheet(rows, indices):
    """Show each reply as a quote on GitHub. Give each reader a separate numbering."""
    parts = []
    for number, index in enumerate(indices, 1):
        text = rows[index]["text"]
        if "ATLAS note:" in text or rows[index]["task"].lower() in text.lower():
            raise ValueError("a note or a task name remains in the reply")
        text = re.sub(r"\b(ATLAS|level[ -]?1|bare arm|chain arm|integrated arm)\b", "[name]", text, flags=re.I)
        parts.append(f"Reply {number}\n\n> " + text.replace("\n", "\n> "))
    return "\n\n".join(parts) + "\n"


def prepare(folder):
    rows = [row for _, _, row in records(folder)]
    agent, human = samples(rows)
    for name, indices in (("agent", agent), ("human", human)):
        with (folder / f"{name}.md").open("x") as output:
            output.write(sheet(rows, indices))
        print(name, len(indices))
