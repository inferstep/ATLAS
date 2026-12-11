"""Fit a setting of the plain text check on reasoning text, and test it once on a held-out split.

CPU only, standard library only, no network. It runs on Python 3.9.
The rule is frozen in the part "Rule" of docs/reports/4.0/reasoning-loop-check-fit.md. Do not change it here alone.

The labels, the reasoning text and the waste are those of reasoning_loop_count.py. One delivered part is one token.
Fit split: the main set of docs/reports/4.0/reasoning-loop-count.md (FIT_FOLDERS), each reply as that report counts it.
Test split: TEST_FOLDERS. Each distinct reasoning text counts once, and a text equal to a fit text is dropped.
Both splits leave out title requests, replies with no reasoning and silent loops. Fires on silent loops are a side count.
A reply with reasoning and no loop label is healthy.

Usage: python3 reasoning_loop_fit.py --self-check
       python3 reasoning_loop_fit.py fit RECORD_ROOT FIT_LABELS
       python3 reasoning_loop_fit.py read-set RECORD_ROOT
       python3 reasoning_loop_fit.py test RECORD_ROOT TEST_LABELS TAIL RATIO REPEATS

RECORD_ROOT holds the record folders of FIT_FOLDERS and TEST_FOLDERS. A labels file is a private JSON lines file of
read labels in the form of reasoning_loop_count.py. The output gives counts, identifiers and hashes only.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
import tempfile
from collections import Counter
from pathlib import Path

from loop_text_check import TAIL_SIZES, first_fire, outcome, set_limits, signals
from phase0_silent_replies import delivered_parts, frames
from reasoning_loop_count import (
    RATIO_LIMIT,
    REPEAT_LIMIT,
    TAIL_CHARS,
    TITLE_PROMPT_FILE,
    invented_row,
    label_reply,
    read_labels,
    reasoning_words,
)

FIT_FOLDERS = (
    "phase0-gf551-restart/A",
    "phase0-gf551-restart/B",
    "phase0-gf551-restart/C",
)
TEST_FOLDERS = (
    "phase0-gf551/A",
    "phase0-gf551/B",
    "phase0-gf551/C",
    "phase0-gf258/calibration",
)
# The labels file of the fit split: the part "Reading" of docs/reports/4.0/reasoning-loop-count.md.
FIT_LABELS_ROWS = 108
FIT_LABELS_SHA256 = "e330f30d4ac241807a41cb463ee45a578d1e36fe379d0960dc91122266126ced"
REFERENCE_SETTING = (TAIL_CHARS, RATIO_LIMIT, REPEAT_LIMIT)
# The counts of the reference setting on the fit split in docs/reports/4.0/reasoning-loop-count.md.
REFERENCE_FIT_COUNTS = {
    "visible loops": 32,
    "read loops": 18,
    "read early": 13,
    "read found": 1,
    "read missed": 4,
    "healthy replies": 2610,
    "healthy fires": 275,
}
LOOP_KINDS = ("visible", "read")
# The decision rule. Both lines must be true on the test split. A value on the limit passes.
MAX_FIRES_PERCENT = (
    1  # line 1: the setting fires on 1.0 % or less of the healthy replies
)
MIN_SAVED_PERCENT = 50  # line 2: the found loops save 50 % or more of the waste
MIN_TEST_LOOPS = 20  # stop rule (iii): with fewer visible and read loops, the result is "cannot decide"
# The reading of the fires on healthy test replies: all of them, or a sample when there are more than READ_ALL.
READ_ALL = 100
READ_SAMPLE = 50
READ_SEED = 841


def folder_replies(root, folder, title_prompt, read_starts):
    """Yield each reply of one record folder that has reasoning and is not a title request, in the record order."""
    with (root / folder / "runs.jsonl").open(encoding="utf-8") as runs:
        run_names = [json.loads(line)["run"] for line in runs]
    for run in run_names:
        with (root / folder / "requests" / f"{run}.jsonl").open(
            encoding="utf-8"
        ) as rows:
            for line in rows:
                row = json.loads(line)
                if row.get("completion_tokens") is None:
                    continue
                facts = label_reply(row, title_prompt, read_starts)
                if facts["title"] or not facts["reasoning"]:
                    continue
                parts = [
                    text
                    for kind, text in delivered_parts(frames(row["reply"]))
                    if kind == "reasoning"
                ]
                yield {
                    "id": (folder, run, row["request"]),
                    "kind": facts["kind"],  # None (healthy), visible, read or silent
                    "generated": facts["generated"],
                    "waste": facts["waste"],
                    "at limit, reasoning only": facts["at limit"]
                    and facts["reasoning only"],
                    "parts": parts,
                    "text": "".join(parts),
                }


def fit_split(root, read_starts):
    """Return the healthy replies and the loops of the fit split, and its silent loops apart."""
    title_prompt = TITLE_PROMPT_FILE.read_text(encoding="utf-8")
    replies = [
        reply
        for folder in FIT_FOLDERS
        for reply in folder_replies(root, folder, title_prompt, read_starts)
    ]
    silent = [reply for reply in replies if reply["kind"] == "silent"]
    return [reply for reply in replies if reply["kind"] != "silent"], silent


def test_split(root, read_starts, fit_texts):
    """Return the distinct replies of the test split, and the counts of the dropped replies.

    The first reply of a reasoning text counts, in the order of TEST_FOLDERS and of the records.
    Silent loops stay in the list for the side count.
    """
    title_prompt = TITLE_PROMPT_FILE.read_text(encoding="utf-8")
    seen = set()
    kept = []
    dropped = Counter()
    for folder in TEST_FOLDERS:
        for reply in folder_replies(root, folder, title_prompt, read_starts):
            if reply["text"] in fit_texts:
                dropped["equal to a fit text"] += 1
            elif reply["text"] in seen:
                dropped["repeat of an earlier test text"] += 1
            else:
                seen.add(reply["text"])
                kept.append(reply)
    return kept, dropped


def fit_texts(root):
    """The reasoning texts of the fit split. The labels file does not change them."""
    return {reply["text"] for reply in fit_split(root, {})[0]}


def add_stream(reply, tails):
    """Give a reply the stream form of loop_text_check.py: the signals for each tail size and the loop label."""
    reply["stream"] = {
        "signals": {tail: signals(reply["parts"], tail) for tail in tails},
        "loop": reply["kind"] in LOOP_KINDS,
        # label_reply gives the waste from the loop start to the end of the reply, so the start is the rest.
        "tokens_before_loop": reply["generated"] - reply["waste"],
    }


def summarize(replies, setting):
    """Count the outcomes of one setting on replies that have a stream."""
    totals = Counter()
    for reply in replies:
        result, fire = outcome(reply["stream"], setting)
        kind = reply["kind"]
        if kind in LOOP_KINDS:
            totals[f"{kind} loops"] += 1
            totals[f"{kind} {result}"] += 1
            totals["waste"] += reply["waste"]
            if result == "found":
                totals["saved"] += reply["generated"] - fire
        elif kind == "silent":
            totals["silent loops"] += 1
            totals["silent fires"] += fire is not None
        else:
            totals["healthy replies"] += 1
            totals["healthy fires"] += fire is not None
    return totals


def reproduction_differences(totals):
    """Return {count: (this count, the count of the report)} for each count of the reference setting that differs."""
    return {
        name: (totals[name], number)
        for name, number in REFERENCE_FIT_COUNTS.items()
        if totals[name] != number
    }


def decide(totals):
    """Return the result of the decision rule on the totals of the test split, and the value of each line."""
    lines = {
        "line 1, fires on 1.0 % or less of the healthy replies": 100
        * totals["healthy fires"]
        <= MAX_FIRES_PERCENT * totals["healthy replies"],
        "line 2, the found loops save 50 % or more of the waste": 100 * totals["saved"]
        >= MIN_SAVED_PERCENT * totals["waste"],
    }
    if totals["visible loops"] + totals["read loops"] < MIN_TEST_LOOPS:
        return "cannot decide", lines
    return ("pass" if all(lines.values()) else "fail"), lines


def read_set_ids(replies):
    """The replies that a person reads: at the output limit, reasoning only, and no automatic label."""
    return [
        reply["id"]
        for reply in replies
        if reply["kind"] is None and reply["at limit, reasoning only"]
    ]


def wilson(part, whole, z=1.96):
    """The 95 % Wilson interval of a share."""
    share = part / whole
    centre = (share + z * z / (2 * whole)) / (1 + z * z / whole)
    half = (
        z
        * math.sqrt(share * (1 - share) / whole + z * z / (4 * whole * whole))
        / (1 + z * z / whole)
    )
    return centre - half, centre + half


def rate(part, whole):
    if not whole:
        return "none"
    low, high = wilson(part, whole)
    return f"{part} of {whole}, {100 * part / whole:.2f} % (95 % Wilson interval {100 * low:.2f} % to {100 * high:.2f} %)"


def print_totals(title, totals):
    print(f"\n{title}:")
    print(
        "  " + ", ".join(f"{name} {number}" for name, number in sorted(totals.items()))
    )
    print(
        f"  fires on healthy replies: {rate(totals['healthy fires'], totals['healthy replies'])}"
    )
    saved_share = (
        f"{100 * totals['saved'] / totals['waste']:.2f} %"
        if totals["waste"]
        else "none"
    )
    print(
        f"  waste {totals['waste']}, saved {totals['saved']}, saved share {saved_share}"
    )


def labels_file(path):
    """Return the read starts of a labels file, its row count and its SHA-256."""
    data = Path(path).read_bytes()
    lines = data.decode("utf-8").splitlines()
    return read_labels(lines), len(lines), hashlib.sha256(data).hexdigest()


def fit(root, labels_path):
    read_starts, rows, digest = labels_file(labels_path)
    print(f"fit labels file: {rows} rows, SHA-256 {digest}")
    if (rows, digest) != (FIT_LABELS_ROWS, FIT_LABELS_SHA256):
        sys.exit("stop: this is not the labels file of the fit split")
    replies, silent = fit_split(root, read_starts)
    for reply in replies + silent:
        add_stream(reply, TAIL_SIZES)
    reference = summarize(replies + silent, REFERENCE_SETTING)
    print_totals(
        "reproduction check, the reference setting on the fit split", reference
    )
    differences = reproduction_differences(reference)
    if differences:
        sys.exit(
            f"stop rule (i): the counts differ from the report (this count, the report): {differences}"
        )
    print("reproduction check: equal to the report")
    # set_limits stops the script when no setting finds a loop: stop rule (ii), the result is fail.
    setting = set_limits([reply["stream"] for reply in replies])
    print(
        f"\nchosen setting: tail {setting[0]}, ratio {setting[1]:g}, repeats {setting[2]}"
    )
    print_totals("fit split, the chosen setting", summarize(replies + silent, setting))


def read_set(root):
    replies, dropped = test_split(root, {}, fit_texts(root))
    ids = read_set_ids(replies)
    print(f"test split: {len(replies)} distinct replies, dropped {dict(dropped)}")
    print(f"read set: {len(ids)} replies")
    for identifier in ids:
        print(json.dumps(identifier))


def test(root, labels_path, setting):
    read_starts, rows, digest = labels_file(labels_path)
    print(f"test labels file: {rows} rows, SHA-256 {digest}")
    replies, dropped = test_split(root, read_starts, fit_texts(root))
    print(f"test split: {len(replies)} distinct replies, dropped {dict(dropped)}")
    print(f"setting: tail {setting[0]}, ratio {setting[1]:g}, repeats {setting[2]}")
    for reply in replies:
        add_stream(reply, (setting[0],))
    for folder in TEST_FOLDERS:
        totals = summarize(
            [reply for reply in replies if reply["id"][0] == folder], setting
        )
        print_totals(f"test folder {folder}", totals)
        print(f"  decision lines: {decide(totals)[1]}")
    totals = summarize(replies, setting)
    print_totals("test split, all folders", totals)
    result, lines = decide(totals)
    print(f"  decision lines: {lines}")
    print(f"  result: {result}")
    fires = sorted(
        reply["id"]
        for reply in replies
        if reply["kind"] is None and outcome(reply["stream"], setting)[1] is not None
    )
    chosen = (
        fires
        if len(fires) <= READ_ALL
        else random.Random(READ_SEED).sample(fires, READ_SAMPLE)
    )
    print(f"\nfires on healthy replies to read: {len(chosen)} of {len(fires)}")
    for identifier in chosen:
        print(json.dumps(identifier))


def random_text(seed, words):
    """Invented text: random words of small letters. Two seeds give no common sequence of words."""
    generator = random.Random(seed)
    letters = "abcdefghijklmnopqrstuvwxyz"
    return "".join(
        "".join(generator.choice(letters) for _ in range(generator.randint(3, 9))) + " "
        for _ in range(words)
    )


def looping_text(seed):
    """An invented visible loop: 8 words, then one sentence of 6 words 15 times."""
    return random_text(seed, 8) + random_text(seed + 1, 6) * 15


def write_folder(root, folder, rows):
    path = root / folder
    (path / "requests").mkdir(parents=True)
    runs = sorted({row["run"] for row in rows})
    (path / "runs.jsonl").write_text(
        "".join(json.dumps({"run": run}) + "\n" for run in runs), encoding="utf-8"
    )
    for run in runs:
        (path / "requests" / f"{run}.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows if row["run"] == run),
            encoding="utf-8",
        )


def invented_reply(
    run, request, text, finish="stop", extra_tokens=0, system="You help with code."
):
    parts = reasoning_words(text)
    return invented_row(run, request, parts, len(parts) + extra_tokens, finish, system)


def self_check():
    title = TITLE_PROMPT_FILE.read_text(encoding="utf-8")
    phrase = random_text(2, 8)
    # Healthy reasoning that repeats one phrase of 8 words: 5 repeated word sequences, and a low ratio.
    healthy = (
        random_text(1, 40) + phrase + random_text(3, 4) + phrase + random_text(4, 20)
    )
    healthy_parts = [text for _, text in reasoning_words(healthy)]
    for tail in TAIL_SIZES:
        assert first_fire(signals(healthy_parts, tail), 2.0, 4) is not None
        assert first_fire(signals(healthy_parts, tail), 2.0, 6) is None
    loop = looping_text(10)
    early_loop = random_text(30, 30) + phrase + phrase + phrase + random_text(31, 30)
    missed_loop = random_text(40, 60)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        fit_rows = [
            invented_reply("f1", 1, healthy),
            invented_reply("f1", 2, loop, "length"),
            # A silent loop: 1,500 generated tokens that the stream did not deliver.
            invented_reply("f1", 3, looping_text(50), "length", extra_tokens=1500),
            invented_reply("f1", 4, looping_text(60), "length", system=title),
        ]
        test_rows = [
            # (b) The reasoning text of a fit reply.
            invented_reply("t1", 1, healthy),
            # (c) The first reply of a text. The second reply is in the last test folder.
            invented_reply("t1", 2, random_text(20, 50)),
            # (d) A title request.
            invented_reply("t1", 3, looping_text(70), "length", system=title),
            # (e) A silent loop.
            invented_reply("t1", 4, looping_text(80), "length", extra_tokens=1500),
            # (f) A found, an early and a missed loop.
            invented_reply("t1", 5, looping_text(90), "length"),
            invented_reply("t1", 6, early_loop, "length"),
            invented_reply("t1", 7, missed_loop, "length"),
        ]
        write_folder(root, FIT_FOLDERS[0], fit_rows)
        write_folder(root, TEST_FOLDERS[0], test_rows)
        write_folder(
            root, TEST_FOLDERS[3], [invented_reply("t2", 1, random_text(20, 50))]
        )
        for empty in FIT_FOLDERS[1:] + TEST_FOLDERS[1:3]:
            write_folder(root, empty, [])
        check_fit(root)
        check_test(root, early_loop, missed_loop)
    check_decision()


def check_fit(root):
    """(a) The fit split picks a known setting. (d) and (e): the title request and the silent loop are left out."""
    replies, silent = fit_split(root, {})
    assert [reply["id"][2] for reply in replies] == [1, 2]
    assert [reply["id"][2] for reply in silent] == [3]
    for reply in replies + silent:
        add_stream(reply, TAIL_SIZES)
    # The healthy reply fires with 4 repeats, so a repeat limit of 4 is a false alarm. The loop fires at the first
    # checked token with each setting that is left, so the lowest of these settings wins.
    assert set_limits([reply["stream"] for reply in replies]) == (250, 2.0, 6)
    assert summarize(silent, (250, 2.0, 6)) == {"silent loops": 1, "silent fires": 1}


def check_test(root, early_loop, missed_loop):
    """(b) to (f): the test split, and the saved tokens of a found, an early and a missed loop."""
    replies, dropped = test_split(root, {}, fit_texts(root))
    assert dropped == {"equal to a fit text": 1, "repeat of an earlier test text": 1}
    assert [reply["id"][1:] for reply in replies] == [
        ("t1", 2),
        ("t1", 4),
        ("t1", 5),
        ("t1", 6),
        ("t1", 7),
    ]
    assert read_set_ids(replies) == [
        (TEST_FOLDERS[0], "t1", 6),
        (TEST_FOLDERS[0], "t1", 7),
    ]
    labels = [
        json.dumps(
            {"run": "t1", "request": 6, "label": "loop", "start": len(early_loop) - 20}
        ),
        json.dumps(
            {"run": "t1", "request": 7, "label": "loop", "start": len(missed_loop) // 2}
        ),
    ]
    replies, _ = test_split(root, read_labels(labels), fit_texts(root))
    setting = (250, 2.0, 6)
    for reply in replies:
        add_stream(reply, (250,))
    totals = summarize(replies, setting)
    found = replies[2]
    fire = outcome(found["stream"], setting)[1]
    assert totals == {
        "healthy replies": 1,
        "healthy fires": 0,
        "silent loops": 1,
        "silent fires": 1,
        "visible loops": 1,
        "visible found": 1,
        "read loops": 2,
        "read early": 1,
        "read missed": 1,
        "waste": sum(reply["waste"] for reply in replies[2:]),
        "saved": found["generated"] - fire,
    }


def check_decision():
    """(g) The decision rule: a pass on the limits, each fail reason and each stop rule."""
    on_limits = Counter(
        {
            "healthy replies": 1000,
            "healthy fires": 10,
            "visible loops": 15,
            "read loops": 5,
            "waste": 1000,
            "saved": 500,
        }
    )
    assert decide(on_limits)[0] == "pass"
    assert decide(on_limits + Counter({"healthy fires": 1}))[0] == "fail"
    assert decide(on_limits - Counter({"saved": 1}))[0] == "fail"
    assert decide(on_limits - Counter({"read loops": 1}))[0] == "cannot decide"
    # Stop rule (i): a count that differs from the report.
    assert reproduction_differences(Counter(REFERENCE_FIT_COUNTS)) == {}
    assert reproduction_differences(
        Counter(REFERENCE_FIT_COUNTS) + Counter({"healthy fires": 1})
    ) == {"healthy fires": (276, 275)}
    # Stop rule (ii): no setting finds the loop, so set_limits stops the script.
    missed = {
        "generated": 70,
        "waste": 30,
        "kind": "read",
        "parts": [text for _, text in reasoning_words(random_text(40, 60))],
    }
    add_stream(missed, TAIL_SIZES)
    try:
        set_limits([missed["stream"]])
    except SystemExit:
        pass
    else:
        raise AssertionError("set_limits must stop when no setting finds a loop")


def main(arguments):
    if arguments == ["--self-check"]:
        self_check()
        print("reasoning loop fit self-check passed")
    elif len(arguments) == 3 and arguments[0] == "fit":
        fit(Path(arguments[1]), arguments[2])
    elif len(arguments) == 2 and arguments[0] == "read-set":
        read_set(Path(arguments[1]))
    elif len(arguments) == 6 and arguments[0] == "test":
        setting = (int(arguments[3]), float(arguments[4]), int(arguments[5]))
        test(Path(arguments[1]), arguments[2], setting)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
