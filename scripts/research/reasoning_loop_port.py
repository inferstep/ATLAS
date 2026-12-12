"""Write the rows for the port check of the reasoning loop check: one row for each reply of the fit and test splits.

CPU only, standard library only, no network. It runs on Python 3.9.
The splits, the labels and the counts are those of reasoning_loop_fit.py. The setting is that of
docs/reports/4.0/reasoning-loop-check-fit.md. docs/reports/4.0/reasoning-loop-check-port.md gives the result.

The command stops when a labels file is not the file of the fit report, or when the Python check does not give
the counts of the fit report. Then it writes the rows file. A Go test of services/proxy/internal/gates reads it.

Usage: python3 reasoning_loop_port.py --self-check
       python3 reasoning_loop_port.py rows RECORD_ROOT FIT_LABELS TEST_LABELS OUTPUT

The rows file is private: it holds the reasoning text of the records. The output gives counts and hashes only.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from loop_text_check import outcome
from reasoning_loop_fit import (
    FIT_FOLDERS,
    FIT_LABELS_ROWS,
    FIT_LABELS_SHA256,
    TEST_FOLDERS,
    add_stream,
    fit_split,
    fit_texts,
    invented_reply,
    labels_file,
    looping_text,
    random_text,
    summarize,
    test_split,
    write_folder,
)

SETTING = (1000, 4.75, 56)  # tail characters, ratio limit, repeat limit
# The labels file of the test split: the part "Test run" of docs/reports/4.0/reasoning-loop-check-fit.md.
TEST_LABELS_ROWS = 64
TEST_LABELS_SHA256 = "e1428717c26cd92d8a1f3b202f050da9493fba4c89e2a60d1d174cbd86e87a6e"
# The counts of the setting in docs/reports/4.0/reasoning-loop-check-fit.md.
REPORT_COUNTS = {
    "fit": {
        "healthy fires": 23,
        "healthy replies": 2610,
        "saved": 76347,
        "waste": 109812,
    },
    "test": {
        "healthy fires": 24,
        "healthy replies": 2748,
        "saved": 67913,
        "waste": 112779,
    },
}


def read_starts(name, path, rows, digest):
    """Return the read starts of a labels file. Stop when it is not the file of the fit report."""
    starts, found_rows, found_digest = labels_file(path)
    print(f"{name} labels file: {found_rows} rows, SHA-256 {found_digest}")
    if (found_rows, found_digest) != (rows, digest):
        sys.exit(f"stop: this is not the labels file of the {name} split")
    return starts


def load_splits(root, fit_starts, test_starts):
    """Return {split: replies}. Each reply has its stream for the setting. Silent loops stay for the side count."""
    replies, silent = fit_split(root, fit_starts)
    splits = {
        "fit": replies + silent,
        "test": test_split(root, test_starts, fit_texts(root))[0],
    }
    for replies in splits.values():
        for reply in replies:
            add_stream(reply, (SETTING[0],))
    return splits


def count_differences(splits):
    """Return {(split, count): (this count, the count of the report)} for each count that differs."""
    differences = {}
    for split, replies in splits.items():
        totals = summarize(replies, SETTING)
        for name, number in REPORT_COUNTS[split].items():
            if totals[name] != number:
                differences[(split, name)] = (totals[name], number)
    return differences


def write_rows(splits, output):
    """Write one JSON line for each reply. Return the number of rows of each split."""
    written = Counter()
    with open(output, "w", encoding="utf-8") as rows:
        for split, replies in splits.items():
            for reply in replies:
                row = {
                    "split": split,
                    "folder": reply["id"][0],
                    "kind": reply["kind"] or "healthy",
                    "generated": reply["generated"],
                    "waste": reply["waste"],
                    "parts": reply["parts"],
                    # The number of the part where the Python check fires (1 is the first part), or null.
                    "python_fire": outcome(reply["stream"], SETTING)[1],
                }
                rows.write(json.dumps(row) + "\n")
                written[split] += 1
    return written


def rows_command(root, fit_labels, test_labels, output):
    fit_starts = read_starts("fit", fit_labels, FIT_LABELS_ROWS, FIT_LABELS_SHA256)
    test_starts = read_starts("test", test_labels, TEST_LABELS_ROWS, TEST_LABELS_SHA256)
    splits = load_splits(root, fit_starts, test_starts)
    differences = count_differences(splits)
    if differences:
        sys.exit(
            f"stop: the Python check does not give the counts of the fit report: {differences}"
        )
    print("the Python check gives the counts of the fit report")
    written = write_rows(splits, output)
    digest = hashlib.sha256(Path(output).read_bytes()).hexdigest()
    print(
        f"rows file: {written['fit']} fit rows, {written['test']} test rows, SHA-256 {digest}"
    )


def self_check():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        write_folder(
            root,
            FIT_FOLDERS[0],
            [
                invented_reply("f1", 1, random_text(1, 60)),
                invented_reply("f1", 2, looping_text(10), "length"),
            ],
        )
        write_folder(
            root,
            TEST_FOLDERS[0],
            [
                invented_reply("t1", 1, random_text(20, 50)),
                # A silent loop: 1,500 generated tokens that the stream did not deliver.
                invented_reply("t1", 2, looping_text(80), "length", extra_tokens=1500),
            ],
        )
        for empty in FIT_FOLDERS[1:] + TEST_FOLDERS[1:]:
            write_folder(root, empty, [])
        splits = load_splits(root, {}, {})
        output = root / "rows.jsonl"
        assert write_rows(splits, output) == {"fit": 2, "test": 2}
        rows = [
            json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()
        ]
    assert [(row["split"], row["kind"]) for row in rows] == [
        ("fit", "healthy"),
        ("fit", "visible"),
        ("test", "healthy"),
        ("test", "silent"),
    ]
    assert rows[0]["python_fire"] is None
    assert rows[0]["waste"] == 0
    loop = rows[1]
    assert loop["folder"] == FIT_FOLDERS[0]
    assert "".join(loop["parts"]) == looping_text(10)
    # The check fires after the loop start, so the loop is found.
    assert loop["generated"] - loop["waste"] < loop["python_fire"] <= len(loop["parts"])
    # A count that differs from the report stops the command.
    assert count_differences(splits)[("fit", "healthy replies")] == (1, 2610)


def main(arguments):
    if arguments == ["--self-check"]:
        self_check()
        print("reasoning loop port self-check passed")
    elif len(arguments) == 5 and arguments[0] == "rows":
        rows_command(Path(arguments[1]), *arguments[2:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
