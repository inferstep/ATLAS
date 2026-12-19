"""Count the loops in the reasoning text of a Phase 0 record folder. CPU only, standard library only, no network.

The rules are frozen in the part "Rule" of docs/reports/4.0/reasoning-loop-count.md. Do not change them here alone.

A reply is a recorded request with a count of generated tokens. Each reply gets at most one label:
  silent   1,000 or more generated tokens that the stream did not deliver, or a periodic run of the thinking
           marker or of hyphens only. The loop starts at token 1, because the record gives no position.
  visible  a periodic run of other text in the reasoning. The loop starts at its first repeated copy.
  read     a loop that a person found by reading. The labels file gives its start character.
The waste of a loop is the generated tokens from the loop start to the end of the reply.
The script also runs the reference text check of docs/reports/4.0/loop-text-check-replay.md on the reasoning text,
and counts the 3.x rule: three replies in a row of one run whose reasoning starts with the same 80 characters.

Usage: python3 reasoning_loop_count.py --self-check
       python3 reasoning_loop_count.py RECORD_FOLDER [LABELS_FILE]

RECORD_FOLDER holds runs.jsonl and requests/RUN.jsonl, or it holds folders that hold them (one for each arm).
LABELS_FILE is a private JSON lines file of read labels: {"run": ..., "request": ..., "label": "loop" or "no loop",
"start": the character of the reasoning text where the loop starts}.
"""

from __future__ import annotations

import bisect
import itertools
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

from loop_text_check import PROBE_CHARS, first_fire, repeat_start, signals
from phase0_silent_replies import delivered_parts, frames

UNDELIVERED_TOKENS = 1000  # a silent loop has this many generated tokens or more above the delivered parts
RUN_CHARS = 300  # a periodic run counts when it has this many characters or more
RUN_PERIODS = 3  # and this many periods or more
THINKING_MARKERS = ("<|channel>", "<channel|>")
# The reference setting of docs/reports/4.0/loop-text-check-replay.md: tail characters, ratio limit, repeat limit.
TAIL_CHARS, RATIO_LIMIT, REPEAT_LIMIT = 250, 3.0, 6
# The 3.x rule (recordReasoning in loop_detectors.go of the 3.x agent loop, which release 4.0 deleted).
OPENING_BYTES = 80
OPENING_REPEATS = 3
TITLE_PROMPT_FILE = (
    Path(__file__).resolve().parents[2]
    / "services/proxy/internal/endpoint/profiles/title-2.2.7.txt"
)
RUNS_FILE = "runs.jsonl"
KINDS = ("visible", "read", "silent")
ALL_REPLIES = "all replies"
NO_TITLE_REQUESTS = "no title requests"
SCOPES = (ALL_REPLIES, NO_TITLE_REQUESTS)
# The count that add_reply writes and print_totals reads.
GENERATED_TOKENS = "generated tokens"


def periodic_run(reasoning):
    """Return (start, period text) of the last periodic run of the reasoning text, or None if it does not count.

    Each digit counts as 0, so a copy with other numbers is still a copy. The start is the first repeated copy.
    """
    if not reasoning:
        return None  # repeat_start needs text
    text = re.sub(r"\d", "0", reasoning)
    start = repeat_start(text)
    if start == len(text):
        return None
    period = len(text) - PROBE_CHARS - text.rfind(text[-PROBE_CHARS:], 0, len(text) - 1)
    # The run includes its first copy, the unit.
    run_chars = len(text) - (start - period)
    if run_chars < RUN_CHARS or run_chars < RUN_PERIODS * period:
        return None
    return start, text[-period:]


def is_silent_period(period):
    return (
        any(marker in period for marker in THINKING_MARKERS)
        or not period.replace("-", "").strip()
    )


def tokens_before(parts, start):
    """The number of delivered parts that end before the start character, as prepare() of loop_text_check.py."""
    return bisect.bisect_right(
        list(itertools.accumulate(len(part) for part in parts)), start
    )


def opening(reasoning):
    """The first 80 bytes of the reasoning text in lower case with white space joined, as normalizeReasoningSnippet."""
    return " ".join(reasoning.lower().split()).encode("utf-8")[:OPENING_BYTES]


def loop_label(generated, parts, reasoning_parts, read_start):
    """Return (kind, start token) of a reply, or (None, None) for a reply with no loop label."""
    undelivered = generated - len(parts)
    run = periodic_run("".join(reasoning_parts))
    if undelivered >= UNDELIVERED_TOKENS or (run and is_silent_period(run[1])):
        return "silent", 0
    if run:
        return "visible", tokens_before(reasoning_parts, run[0])
    if read_start is not None:
        return "read", tokens_before(reasoning_parts, read_start)
    return None, None


def check_outcome(kind, start, fire):
    """The outcome of the reference check, as outcome() of loop_text_check.py.

    A silent loop has no start position in the record, so it gets only fire or quiet, as a reply with no label.
    """
    if kind in (None, "silent"):
        return "quiet" if fire is None else "fire"
    if fire is None:
        return "missed"
    return "found" if fire > start else "early"


def label_reply(row, title_prompt, read_starts):
    """Return the facts of one reply that the counts need."""
    parts = list(delivered_parts(frames(row["reply"])))
    reasoning_parts = [text for kind, text in parts if kind == "reasoning"]
    generated = row["completion_tokens"]
    kind, start = loop_label(
        generated, parts, reasoning_parts, read_starts.get((row["run"], row["request"]))
    )
    fire = (
        first_fire(signals(reasoning_parts, TAIL_CHARS), RATIO_LIMIT, REPEAT_LIMIT)
        if reasoning_parts
        else None
    )
    messages = row["body"].get("messages") or [{}]
    return {
        "generated": generated,
        "undelivered": generated - len(parts),
        "reasoning": bool(reasoning_parts),
        "reasoning only": len(reasoning_parts) == len(parts) > 0,
        "at limit": row.get("finish_reason") == "length",
        "title": messages[0].get("role") == "system"
        and messages[0].get("content") == title_prompt,
        "opening": opening("".join(reasoning_parts)),
        "kind": kind,
        "waste": 0 if kind is None else generated - start,
        "check": check_outcome(kind, start, fire),
        "after fire": 0 if fire is None else generated - fire,
    }


def opening_repeats(openings):
    """Count the fires of the 3.x rule in the openings of the replies of one run, in order.

    An empty opening breaks the streak. After a fire, the next reply starts a new streak.
    """
    fires = 0
    streak = 0
    last = b""
    for current in openings:
        streak = streak + 1 if current and current == last else (1 if current else 0)
        last = current
        if streak == OPENING_REPEATS:
            fires += 1
            streak = 0
            last = b""
    return fires


def add_reply(totals, reply):
    at_limit = reply["at limit"]
    totals["replies"] += 1
    totals["replies with reasoning"] += reply["reasoning"]
    totals[GENERATED_TOKENS] += reply["generated"]
    totals["replies at the output limit"] += at_limit
    kind = reply["kind"]
    if kind is None:
        unread = at_limit and reply["reasoning only"]
        totals["at the output limit, reasoning only, no label"] += unread
        totals["no label, with reasoning"] += reply["reasoning"]
        totals["no label, with reasoning, check fires"] += reply["check"] == "fire"
        return
    totals[f"{kind} loops"] += 1
    totals[f"{kind} waste"] += reply["waste"]
    totals[f"{kind} check {reply['check']}"] += 1
    if reply["check"] == "found":
        totals[f"{kind} tokens after the fire"] += reply["after fire"]
    if kind == "silent":
        totals["silent undelivered"] += reply["undelivered"]


def record_folders(folder):
    if (folder / RUNS_FILE).exists():
        return [folder]
    return sorted(path.parent for path in folder.glob(f"*/{RUNS_FILE}"))


def count(folder, read_starts):
    """Return the totals for each (arm, scope). The arm "all" adds the arms together."""
    title_prompt = TITLE_PROMPT_FILE.read_text(encoding="utf-8")
    totals = {}
    for record_folder in record_folders(folder):
        with (record_folder / RUNS_FILE).open(encoding="utf-8") as runs:
            run_rows = [json.loads(line) for line in runs]
        for run in run_rows:
            with (record_folder / "requests" / f"{run['run']}.jsonl").open(
                encoding="utf-8"
            ) as request_rows:
                rows = [json.loads(line) for line in request_rows]
            replies = [
                label_reply(row, title_prompt, read_starts)
                for row in rows
                if row.get("completion_tokens") is not None
            ]
            work = [reply for reply in replies if not reply["title"]]
            for scope, kept in zip(SCOPES, (replies, work)):
                for arm in (run["arm"], "all"):
                    arm_totals = totals.setdefault((arm, scope), Counter())
                    for reply in kept:
                        add_reply(arm_totals, reply)
                    arm_totals["3.x rule fires"] += opening_repeats(
                        reply["opening"] for reply in kept
                    )
    return totals


def read_labels(lines):
    """Return {(run, request): start character} of the read loops of a labels file."""
    starts = {}
    for line in lines:
        label = json.loads(line)
        if label["label"] == "loop":
            starts[(label["run"], label["request"])] = label["start"]
    return starts


def share(part, whole):
    return f"{100 * part / whole:.2f} %" if whole else "none"


def print_totals(totals):
    for (arm, scope), numbers in sorted(totals.items()):
        print(f"\narm {arm}, {scope}:")
        print(
            "  "
            + ", ".join(f"{name} {number}" for name, number in sorted(numbers.items()))
        )
        generated = numbers[GENERATED_TOKENS]
        print(
            "  waste share of the generated tokens: "
            + ", ".join(
                f"{kind} {share(numbers[kind + ' waste'], generated)}" for kind in KINDS
            )
            + f", visible and read {share(numbers['visible waste'] + numbers['read waste'], generated)}"
        )
        fires = numbers["no label, with reasoning, check fires"]
        print(
            f"  reference check fires on {share(fires, numbers['no label, with reasoning'])} of the replies with reasoning and no label"
        )


def invented_stream(parts, finish="stop"):
    """An invented stream with one delivered part in each frame."""
    events = [
        {"created": 0, "choices": [{"delta": {kind: text}}]} for kind, text in parts
    ]
    events.append({"created": 0, "choices": [{"delta": {}, "finish_reason": finish}]})
    return (
        "\n".join("data: " + json.dumps(event) for event in events) + "\ndata: [DONE]"
    )


def invented_row(
    run, request, parts, tokens, finish="stop", system="You help with code."
):
    return {
        "run": run,
        "request": request,
        "completion_tokens": tokens,
        "finish_reason": finish,
        "body": {"messages": [{"role": "system", "content": system}]},
        "reply": invented_stream(parts, finish),
    }


def reasoning_words(text):
    return [("reasoning_content", word) for word in re.findall(r"\S+\s*", text)]


def self_check():
    healthy = (
        "The user wants a small change in the parser. First I read the file and find the function. "
        "The function splits each line at the comma. I will check the file. The test reads two rows, "
        "so the fix must keep the header. I will check the file. Then I write the edit and run the tests."
    )
    answer = ("content", "Done.")  # the delivered answer part of the invented replies.

    # (a) A visible loop whose numbers change in each copy. It starts at the first repeated copy.
    looping = (
        healthy
        + " "
        + "".join(
            f"Check row {n}: the value is {n * 3 + 100} and it is fine.\n"
            for n in range(10, 40)
        )
    )
    parts = reasoning_words(looping) + [answer]
    reply = label_reply(invented_row("r1", 1, parts, len(parts) + 20, "length"), "", {})
    assert reply["kind"] == "visible"
    # The first copy (row 10) is the unit. The waste starts at the first word of row 11.
    assert reply["waste"] == len(parts) + 20 - [text for _, text in parts].index(
        "Check ", len(reasoning_words(healthy)) + 1
    )
    assert reply["check"] == "found"

    # (b) A silent loop: 1,000 or more generated tokens above the delivered parts. The waste is the whole reply.
    reply = label_reply(
        invented_row("r1", 2, reasoning_words("Plan the edit."), 1503, "length"), "", {}
    )
    assert (reply["kind"], reply["waste"], reply["undelivered"]) == (
        "silent",
        1503,
        1500,
    )

    # (c) A periodic run of the thinking marker and a hyphen line counts as silent, also with few tokens.
    marker_parts = (
        reasoning_words(healthy)
        + [("reasoning_content", "<|channel>thought\n-----------\n")] * 20
    )
    reply = label_reply(
        invented_row("r1", 3, marker_parts, len(marker_parts) + 5), "", {}
    )
    assert reply["kind"] == "silent"
    assert periodic_run("Begin. " + "-----------\n" * 30) is not None
    assert is_silent_period("-----------\n")

    # (d) Healthy reasoning with a short repeat gets no label, and the reference check does not fire.
    reply = label_reply(
        invented_row("r1", 4, reasoning_words(healthy) + [answer], 70),
        "",
        {},
    )
    assert (reply["kind"], reply["check"]) == (None, "quiet")
    # A reply with no reasoning gets no label.
    reply = label_reply(invented_row("r1", 6, [answer], 2), "", {})
    assert (reply["kind"], reply["reasoning"]) == (None, False)

    # (e) The 3.x rule: three replies in a row with the same first 80 characters, after lower case and joined space.
    same = [
        opening("Now I  read the FILE and check the parser " * 3),
        opening("now i read the file\nand check the parser " * 3),
    ]
    assert opening_repeats([same[0], same[1], same[0], b"other", same[0]]) == 1
    assert opening_repeats([same[0], same[1], b"", same[0]]) == 0

    # (f) A read label from a labels file: the waste starts at the part that holds the start character.
    labels = read_labels(
        [
            json.dumps(
                {
                    "run": "r1",
                    "request": 4,
                    "label": "loop",
                    "start": healthy.index("I will check"),
                }
            ),
            json.dumps({"run": "r1", "request": 5, "label": "no loop", "start": 0}),
        ]
    )
    reply = label_reply(
        invented_row("r1", 4, reasoning_words(healthy) + [answer], 70),
        "",
        labels,
    )
    assert reply["kind"] == "read"
    assert reply["waste"] == 70 - healthy[: healthy.index("I will check")].count(" ")

    check_counts(looping)


def check_counts(looping):
    """The counts of one invented folder: a work reply with a visible loop, and a title request with a silent loop."""
    with tempfile.TemporaryDirectory() as folder:
        records = Path(folder)
        (records / "requests").mkdir()
        (records / RUNS_FILE).write_text(
            json.dumps({"run": "r1", "arm": "A"}) + "\n", encoding="utf-8"
        )
        title = TITLE_PROMPT_FILE.read_text(encoding="utf-8")
        rows = [
            invented_row("r1", 1, reasoning_words(looping), 900, "length"),
            invented_row("r1", 2, reasoning_words("Name it."), 1200, "length", title),
        ]
        (records / "requests" / "r1.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
        )
        totals = count(records, {})
    assert totals[("A", ALL_REPLIES)]["silent loops"] == 1
    assert totals[("A", NO_TITLE_REQUESTS)]["silent loops"] == 0
    assert totals[("all", ALL_REPLIES)]["visible loops"] == 1
    assert totals[("A", ALL_REPLIES)][GENERATED_TOKENS] == 2100


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        self_check()
        print("reasoning loop count self-check passed")
    elif len(sys.argv) in (2, 3):
        starts = {}
        if len(sys.argv) == 3:
            with open(sys.argv[2], encoding="utf-8") as labels_file:
                starts = read_labels(labels_file)
        print_totals(count(Path(sys.argv[1]), starts))
    else:
        sys.exit(__doc__)
