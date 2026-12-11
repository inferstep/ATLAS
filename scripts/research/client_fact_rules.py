"""Test three reading rules for client facts on held-out Phase 0 records.

Run it on the development server, from this folder. The records and the labels stay private there.
docs/reports/4.0/client-fact-rules.md gives the registration, the steps and the results.
"""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re

import client_results as p0  # the shared reading and the old rules of experiment P0-1

# Each development folder, with the P0-1 labels of its sample and the draw that made the sample.
DEVELOPMENT = (
    ("phase0-gf258/calibration", "phase0-gf261/part1/labels.jsonl", p0.sample_results),
    ("phase0-gf551-restart/B", "phase0-gf555/reader/labels.jsonl", p0.sample_arm_b),
)
# The held-out folders, in the sorted order of their paths. The reader file keeps this order.
HELD_OUT = (
    "phase0-gf551-restart/A", "phase0-gf551-restart/C", "phase0-gf551/A", "phase0-gf551/B",
    "phase0-gf551/C", "phase0-gf556/v1", "phase0-gf556/v2", "phase0-gf556/v3",
)
BATCH_CHARACTERS = 80_000
OUTCOMES = ("pass", "fail", "unknown")


# Fact 1 and fact 2 read the command and the client's result text.
# They do not read the transcript: the readers label each row from the command and the result only.

RUNS_PROGRAM = re.compile(r"(?:^|[\s;&|(])(?:(?:python[\d.]*|node|bash|sh|ruby|perl|php|deno|bun|go run)\b|\./)")
MANUAL_CHECK = re.compile(r"#[^\n]*\b(?:expected|expect|should be|should return)\b|(?:^|[\s;\"'])assert\s", re.I)
TEST_REPORT = re.compile(
    r"\btests?(?: cases?)? (?:passed|failed)\b|\b\d+ (?:passed|failed)\b|AssertionError|^\s*assert\s|"
    r"^Test(?: case)? #?\d+\b|\bexpected\b[^\n]*\bgot\b",
    re.I | re.M,
)
UPPER_CASE_REPORT = re.compile(r"^(?:PASS|FAIL)(?:ED)?\b|^OK$|[✓✗✔✘]", re.M)


def test_sign(command, text):
    """Fact 1: name the sign that makes a shell call a test, or return "" when no sign is there."""
    # Runner names, test files and diff: the P0-1 rule (development: a run of a test file by its file name).
    if p0.test_command(command):
        return "runner"
    runs_program = RUNS_PROGRAM.search(command)
    # Manual check with an expected value in a comment or an assertion (development: a print call with an "Expected" comment).
    if runs_program and MANUAL_CHECK.search(command):
        return "expected value"
    # Self-testing program: the output reports test cases or assertions (development: "All tests passed!").
    if runs_program and (TEST_REPORT.search(text) or UPPER_CASE_REPORT.search(text)):
        return "test report"
    return ""


EXIT_ERROR = re.compile(r"^Exit code: [1-9]", re.M)
MISMATCH = re.compile(r"\bexpected\b[^\n]*\b(?:got|but)\b|\bmismatch|[✗✘]|^Failed\b", re.I | re.M)
PASS_REPORT = re.compile(r"\btests?(?: cases?)? passed\b|[✓✔]", re.I)
EXPECTED_COMMENT = re.compile(r"#\s*(?:expected|expect|should be)\s*:?\s*(\S[^\n]*?)\s*$", re.I | re.M)
OUTPUT_LABEL = re.compile(r"^[\w .#-]{1,30}:\s+")
ASSERTION = re.compile(r"(?:^|[\s;\"'])assert\s")


def outcome_from_comments(command, text):
    """Compare the printed lines with the expected values that the command states in its comments."""
    expected = EXPECTED_COMMENT.findall(command)
    printed = [OUTPUT_LABEL.sub("", line).strip() for line in text.splitlines() if line.strip()]
    if not expected or len(expected) != len(printed):
        return ""
    # An expected comment can add a reason after the value, so a match of the start is enough.
    same = [want == got or want.startswith(got + " ") for got, want in zip(printed, expected)]
    return "pass" if all(same) else "fail"


def test_outcome(command, text):
    """Fact 2: give the outcome of a test run ("pass", "fail" or "unknown") and the name of its sign."""
    old = p0.test_outcome(text)
    # Errors, failed counts and failed lines: the P0-1 rule (development: an IndentationError stops the check).
    if old == "fail":
        return "fail", "old rule"
    # Stopped run: the client adds a nonzero exit code to the result.
    if EXIT_ERROR.search(text):
        return "fail", "exit code"
    # Mismatch report: the output names a value that differs from the expected value.
    if MISMATCH.search(text):
        return "fail", "mismatch"
    # Expected values in comments (development: a printed value that differs from the value in its "Expected" comment).
    compared = outcome_from_comments(command, text)
    if compared:
        return compared, "expected values"
    # Pass report: a pass count, "OK" or "All tests passed" (development: "All tests passed!").
    if old == "pass" or PASS_REPORT.search(text):
        return "pass", "pass report"
    # Silent assertions: assertions that stop nothing have passed.
    if ASSERTION.search(command) and text.strip() in ("", "(no output)"):
        return "pass", "silent assertions"
    return "unknown", ""


# Fact 3 reads only the transcript before the call, the call and the finish reason of the reply that holds it.

def edit_applies(args, files, shown, finish_reason):
    """Fact 3: predict if the client applies an edit call. Return the prediction and the name of its sign."""
    old, new, path = args.get("oldString"), args.get("newString"), args.get("path")
    # Cut reply: the client refuses a call that the output limit cut ("tool.input-incomplete").
    if finish_reason == "length":
        return False, "cut reply"
    # Broken arguments: the client cannot run an edit without a path and an old text.
    if not isinstance(old, str) or not old or not isinstance(path, str):
        return False, "broken arguments"
    # No change: the client refuses an old text equal to the new text ("oldString and newString are identical").
    if old == new:
        return False, "no change"
    # Long name: the file system refuses a path part above 255 bytes ("ENAMETOOLONG").
    if any(len(part.encode()) > 255 for part in path.split("/")):
        return False, "long name"
    # Known copy: the client needs exactly one match ("Could not find oldString", "Found 2 matches").
    content = files.get(path)
    if content is not None:
        return content.count(old) == 1, "known copy"
    # No copy, for example after a shell call: an old text that no earlier text showed is invented ("Could not find").
    return any(old in text for text in shown), "shown text"


def plain_view(text):
    """Remove the line numbers from a read view, so that a copied old text can match it."""
    header, _, body = text.partition("\n")
    if not header.startswith("Read file "):
        return text
    return "\n".join(re.sub(r"^\d+: ", "", line) for line in body.splitlines())


def shown_texts(row):
    """Give the texts that a result puts before later calls: the result, a written text and a new text."""
    texts = [plain_view(row.text)]
    if row.tool == "write" and isinstance(row.args.get("content"), str):
        texts.append(row.args["content"])
    if row.tool == "edit" and p0.succeeded("edit", row.text) and isinstance(row.args.get("newString"), str):
        texts.append(row.args["newString"])
    return texts


# The rows: the first-seen tool results of the shared reading, with both edit predictions.

@dataclass
class Row:
    tool: str
    args: dict
    text: str = ""
    old_applies: bool = False
    applies: bool = False
    applies_sign: str = ""


def command_text(args):
    """Read the command of a shell call as text. A call can have no command, or a command that is not text."""
    command = args.get("command")
    if command is None:
        return ""
    return command if isinstance(command, str) else json.dumps(command)


def reply_choices(reply):
    """Give the choices of a reply, from its stream frames or from its one JSON body."""
    frames = [line[5:].strip() for line in reply.splitlines() if line.startswith("data:")]
    return [choice for frame in frames or [reply] if frame and frame != "[DONE]"
            for choice in json.loads(frame).get("choices", [])]


def finish_reasons(requests):
    """Map each tool call identifier to the finish reason of the reply that holds the call."""
    reasons = {}
    for request in requests:
        choices = reply_choices(request.get("reply") or "")
        reason = next((choice["finish_reason"] for choice in reversed(choices) if choice.get("finish_reason")), None)
        for choice in choices:
            for call in (choice.get("delta") or choice.get("message") or {}).get("tool_calls") or []:
                if call.get("id"):
                    reasons[call["id"]] = reason
    return reasons


def message_rows(messages, finish):
    """Walk one request transcript. Predict each edit when its call arrives, before any later result."""
    files, shown, pending = {}, [], {}
    for message in messages:
        if message["role"] == "assistant":
            for call in message.get("tool_calls", []):
                row = Row(call["function"]["name"], p0.arguments(call))
                if row.tool == "edit":
                    row.old_applies = p0.predict_edit(row.args, files)[0]
                    row.applies, row.applies_sign = edit_applies(row.args, files, shown, finish.get(call["id"]))
                pending[call["id"]] = row
        elif message["role"] == "tool":
            row = pending[message["tool_call_id"]]
            row.text = message["content"]
            p0.update_files(files, p0.Result(row.tool, row.args, row.text))
            shown += shown_texts(row)
            yield message["tool_call_id"], row


def session_rows(requests):
    """Give each tool result of a session at its first appearance, as transcript_events in P0-1 does."""
    finish = finish_reasons(requests)
    seen, rows = set(), []
    for request in requests:
        for call_id, row in message_rows(request["body"]["messages"], finish):
            if call_id not in seen:
                seen.add(call_id)
                rows.append(row)
    return rows


def folder_rows(folder):
    return [row for path in p0.record_files(folder) for row in session_rows(p0.work_requests(path))]


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_private(path, text):
    """Write a new file that only the owner can read. Refuse to replace a file."""
    os.umask(0o077)
    with open(path, "x", encoding="utf-8") as stream:
        stream.write(text)


# Rule work on the development pool.

def develop():
    """Score the rules on the development pool against the P0-1 labels. Read no held-out record."""
    for name, labels_name, draw in DEVELOPMENT:
        rows = folder_rows(Path.home() / name)
        results = p0.collect(p0.record_files(Path.home() / name))[0]
        if [(r.tool, r.text, r.applies) for r in results] != [(r.tool, r.text, r.old_applies) for r in rows]:
            raise ValueError(f"the rows of {name} differ from the shared reading")
        labels = read_jsonl(Path.home() / labels_name)
        sample = draw(rows)
        if [row.tool for row in sample] != [label["tool"] for label in labels]:
            raise ValueError(f"the P0-1 labels do not fit the sample of {name}")
        shells = [(row, label) for row, label in zip(sample, labels) if row.tool == "shell"]
        tests = [(row, label) for row, label in shells if label["test"]]
        edits = [(row, label) for row, label in zip(sample, labels) if row.tool == "edit"]
        print(name)
        print("  fact 1 of", len(shells), "rule", sum(bool(test_sign(command_text(row.args), row.text)) == label["test"]
                                                    for row, label in shells),
              "old", sum(p0.test_command(command_text(row.args)) == label["test"] for row, label in shells),
              "constant", sum(not label["test"] for _, label in shells))
        print("  fact 2 of", len(tests), "rule", sum(test_outcome(command_text(row.args), row.text)[0] == label["outcome"]
                                                   for row, label in tests),
              "old", sum(p0.test_outcome(row.text) == label["outcome"] for row, label in tests))
        print("  fact 3 of", len(edits), "rule", sum(row.applies == label["applies"] for row, label in edits),
              "old", sum(row.old_applies == label["applies"] for row, label in edits),
              "constant", sum(label["applies"] for _, label in edits))
        # The client reports each applied edit as "Edited <path> (N replacements)".
        every_edit = [row for row in rows if row.tool == "edit"]
        print("  fact 3, all edits, label from the client's result, of", len(every_edit),
              "rule", sum(row.applies == row.text.startswith("Edited ") for row in every_edit),
              "old", sum(row.old_applies == row.text.startswith("Edited ") for row in every_edit),
              "constant", sum(row.text.startswith("Edited ") for row in every_edit))


def print_counts():
    """Print the held-out counts and the digests of the registration. Print no row."""
    total = Counter()
    for name in HELD_OUT:
        folder = Path.home() / name
        tools = Counter(row.tool for row in folder_rows(folder))
        counts = Counter(sessions=len(p0.record_files(folder)), results=sum(tools.values()),
                         shell=tools["shell"], edit=tools["edit"])
        total += counts
        print(name, *(counts[key] for key in ("sessions", "results", "shell", "edit")))
    print("total", *(total[key] for key in ("sessions", "results", "shell", "edit")))
    for name in HELD_OUT:
        for path in p0.record_files(Path.home() / name):
            print(hashlib.sha256(path.read_bytes()).hexdigest())


# The reader file, the batches, the label check and the reference labels.

def held_out_rows():
    """Give (folder, row) for each held-out shell and edit row, in reader order."""
    return [(name, row) for name in HELD_OUT for row in folder_rows(Path.home() / name)
            if row.tool in ("shell", "edit")]


def reader_text(rows):
    lines = []
    for number, (_, row) in enumerate(rows, 1):
        line = {"row": number, "tool": row.tool}
        if row.tool == "shell":
            line["command"] = command_text(row.args)
        line["result"] = row.text
        lines.append(json.dumps(line) + "\n")
    return "".join(lines)


def batch_block(line):
    parts = [f"===== Row {line['row']}: {line['tool']} ====="]
    if line["tool"] == "shell":
        parts += ["Command:", line["command"]]
    return "\n".join(parts + ["Result:", line["result"], "", ""])


def batches(lines):
    """Cut reader lines into batches of consecutive rows with at most BATCH_CHARACTERS of text."""
    groups, size = [], 0
    for line in lines:
        block = len(batch_block(line))
        if not groups or size + block > BATCH_CHARACTERS:
            groups.append([])
            size = 0
        groups[-1].append(line)
        size += block
    return groups


def write_batches(reader_file, folder):
    os.umask(0o077)
    folder.mkdir()
    groups = batches(read_jsonl(reader_file))
    for number, group in enumerate(groups, 1):
        write_private(folder / f"batch-{number:02}.txt", "".join(batch_block(line) for line in group))
    print(len(groups), "batches")


def check_labels(batch, labels):
    """Raise ValueError unless there is one label for each row of the batch, in order, with the right fields."""
    if len(labels) != len(batch):
        raise ValueError(f"{len(labels)} labels for {len(batch)} rows")
    for line, label in zip(batch, labels):
        if line["tool"] == "edit":
            fits = set(label) == {"row", "applies"} and isinstance(label["applies"], bool)
        else:
            test = label.get("test")
            fields = {"row", "test", "outcome"} if test else {"row", "test"}
            fits = isinstance(test, bool) and set(label) == fields and (not test or label["outcome"] in OUTCOMES)
        if label.get("row") != line["row"] or not fits:
            raise ValueError(f"the label of row {line['row']} does not have the form of the instruction")


def labels_by_row(path):
    labels = {}
    for label in read_jsonl(path):
        if label["row"] in labels:
            raise ValueError(f"two labels for row {label['row']} in {path.name}")
        labels[label["row"]] = label
    return labels


def write_disagreements(reader_file, first_path, second_path, out):
    """Write the reader lines of the rows where reader 1 and reader 2 disagree on a label."""
    first, second = labels_by_row(first_path), labels_by_row(second_path)
    lines = read_jsonl(reader_file)
    if set(first) != set(second) or set(first) != {line["row"] for line in lines}:
        raise ValueError("reader 1 and reader 2 must label every row of the reader file")
    disagree = [line for line in lines if first[line["row"]] != second[line["row"]]]
    write_private(out, "".join(json.dumps(line) + "\n" for line in disagree))
    print(len(disagree), "rows for the third reader")


def majority(values):
    value, count = Counter(values).most_common(1)[0]
    return value if count >= 2 else None


def reference_label(votes):
    """Give the label that at least two readers gave. A test outcome with no such label is unknown."""
    row = votes[0]["row"]
    if len(votes) == 2 and votes[0] == votes[1]:
        return votes[0]
    if len(votes) != 3:
        raise ValueError(f"row {row} has a disagreement and no third label")
    if "applies" in votes[0]:
        return {"row": row, "applies": majority([vote["applies"] for vote in votes])}
    if not majority([vote["test"] for vote in votes]):
        return {"row": row, "test": False}
    outcome = majority([vote["outcome"] for vote in votes if vote["test"]])
    return {"row": row, "test": True, "outcome": outcome or "unknown"}


def write_reference(paths, out):
    first, second, third = (labels_by_row(path) for path in paths)
    if set(first) != set(second) or not set(third) <= set(first):
        raise ValueError("reader 1 and reader 2 must label the same rows, and reader 3 only some of them")
    merged = [reference_label([labels[row] for labels in (first, second, third) if row in labels])
              for row in sorted(first)]
    write_private(out, "".join(json.dumps(label) + "\n" for label in merged))


# The comparison.

def wilson(correct, total, z=1.96):
    """Give the Wilson 95 % interval of a share."""
    share = correct / total
    centre = (share + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return centre - half, centre + half


def print_fact(title, cases, threshold, constant):
    """Print the rule, the old rule and the constant on the same rows. Return the verdict.

    Each case is (folder, rule value, old rule value, reference value).
    """
    total = len(cases)
    rule = sum(value == reference for _, value, _, reference in cases)
    old = sum(value == reference for _, _, value, reference in cases)
    fixed = sum(constant == reference for _, _, _, reference in cases)
    low, high = wilson(rule, total)
    holds = rule * 100 >= threshold * total and rule > fixed
    verdict = "holds" if holds else "dropped"
    print(f"## {title}")
    print(f"rows {total}; rule {rule} ({rule / total:.1%}, Wilson 95 % {low:.1%} to {high:.1%}); "
          f"old rule {old}; constant {constant!r} {fixed}; threshold {threshold} %; verdict {verdict}")
    for name in HELD_OUT:
        part = [case for case in cases if case[0] == name]
        if part:
            print(f"  {name}: rule {sum(c[1] == c[3] for c in part)} of {len(part)}, "
                  f"old rule {sum(c[2] == c[3] for c in part)}")
    return verdict


def print_errors(signs):
    """Print the count of each (sign, rule value, reference value) where the rule and the reference differ."""
    for (sign, value, reference), count in sorted(Counter(signs).items(), key=str):
        print(f"  error: sign {sign or 'none'!r}, rule {value!r}, reference {reference!r}: {count}")


def compare(reader_file, reference_path, first_path, second_path):
    rows = held_out_rows()
    if reader_text(rows) != reader_file.read_text(encoding="utf-8"):
        raise ValueError("the reader file differs from the reader rows of the records")
    reference = labels_by_row(reference_path)
    first, second = labels_by_row(first_path), labels_by_row(second_path)
    if set(reference) != set(range(1, len(rows) + 1)):
        raise ValueError("the reference must label every reader row")
    shells = [(number, name, row) for number, (name, row) in enumerate(rows, 1) if row.tool == "shell"]
    edits = [(number, name, row) for number, (name, row) in enumerate(rows, 1) if row.tool == "edit"]
    compare_fact_1(shells, reference, first, second)
    compare_fact_2(shells, reference, first, second)
    compare_fact_3(edits, reference, first, second)


def compare_fact_1(shells, reference, first, second):
    signs = {number: test_sign(command_text(row.args), row.text) for number, _, row in shells}
    cases = [(name, bool(signs[number]), p0.test_command(command_text(row.args)), reference[number]["test"])
             for number, name, row in shells]
    print_fact("Fact 1: is the shell command a test?", cases, 95, False)
    found = sum(rule and truth for _, rule, _, truth in cases)
    print(f"recall of test {found} of {sum(c[3] for c in cases)}; precision of test {found} of {sum(c[1] for c in cases)}")
    print("reader 1 and reader 2 agree on", sum(first[n]["test"] == second[n]["test"] for n, _, _ in shells),
          "of", len(shells))
    print_errors((signs[number], rule, truth) for (number, _, _), (_, rule, _, truth) in zip(shells, cases)
                 if rule != truth)


def compare_fact_2(shells, reference, first, second):
    tests = [(number, name, row) for number, name, row in shells if reference[number]["test"]]
    found = {number: test_outcome(command_text(row.args), row.text) for number, _, row in tests}
    cases = [(name, found[number][0], p0.test_outcome(row.text), reference[number]["outcome"])
             for number, name, row in tests]
    if not cases:
        print("## Fact 2: no reference test rows; verdict not decided: too few test runs")
        return
    best = Counter(case[3] for case in cases).most_common(1)[0][0]
    verdict = print_fact("Fact 2: did the test pass or fail?", cases, 95, best)
    if len(cases) < 50:
        print("verdict changes to: not decided: too few test runs (", len(cases), "reference test rows, before:", verdict, ")")
    table = Counter((rule, truth) for _, rule, _, truth in cases)
    for rule in OUTCOMES:
        print(f"  rule {rule}: " + ", ".join(f"reference {truth} {table[rule, truth]}" for truth in OUTCOMES))
    both = [n for n, _, _ in shells if first[n]["test"] and second[n]["test"]]
    print("reader 1 and reader 2 agree on the outcome of", sum(first[n]["outcome"] == second[n]["outcome"] for n in both),
          "of", len(both), "rows that both label as a test")
    print_errors((found[number][1], found[number][0], reference[number]["outcome"]) for number, _, _ in tests
                 if found[number][0] != reference[number]["outcome"])


def compare_fact_3(edits, reference, first, second):
    cases = [(name, row.applies, row.old_applies, reference[number]["applies"]) for number, name, row in edits]
    print_fact("Fact 3: does the edit apply?", cases, 98, True)
    refused = sum(not truth for *_, truth in cases)
    predicted = sum(not rule for _, rule, _, _ in cases)
    found = sum(not rule and not truth for _, rule, _, truth in cases)
    print(f"precision of 'does not apply' {found} of {predicted}; refused edits found {found} of {refused}")
    print("reader 1 and reader 2 agree on", sum(first[n]["applies"] == second[n]["applies"] for n, _, _ in edits),
          "of", len(edits))
    print_errors((row.applies_sign, row.applies, reference[number]["applies"]) for number, _, row in edits
                 if row.applies != reference[number]["applies"])


def self_check():
    """Check each rule on invented text, with no private file."""
    assert test_sign("python3 -m pytest -q", "") == "runner"
    assert test_sign('python3 -c "print(area(2))  # Expected 4"', "4") == "expected value"
    assert test_sign("python3 shapes.py", "All tests passed!") == "test report"
    assert test_sign("python3 shapes.py", "4\n9") == ""
    assert test_sign("cat sky.txt", "Test 1: read the notes") == ""

    two_checks = 'python3 -c "\nprint(area(1))  # Expected 1\nprint(area(0))  # Expected None (no shape)\n"'
    assert test_outcome(two_checks, "Test 1: 1\nTest 2: 5\n") == ("fail", "expected values")
    assert test_outcome(two_checks, "1\nNone\n") == ("pass", "expected values")
    assert test_outcome("python3 -m pytest", "3 passed in 0.1s") == ("pass", "pass report")
    assert test_outcome("python3 shapes.py", "Traceback (most recent call last):\nExit code: 1") == ("fail", "old rule")
    assert test_outcome("node shapes.js", "Exit code: 2") == ("fail", "exit code")
    assert test_outcome("python3 shapes.py", "expected 4, got 5") == ("fail", "mismatch")
    assert test_outcome('python3 -c "assert area(2) == 4"', "(no output)") == ("pass", "silent assertions")
    assert test_outcome("python3 -m pytest", "collected 0 items") == ("unknown", "")

    edit = {"path": "sky.txt", "oldString": "red", "newString": "blue"}
    assert edit_applies(edit, {"sky.txt": "a red sky"}, [], "tool_calls") == (True, "known copy")
    assert edit_applies(edit, {"sky.txt": "a red red sky"}, [], None) == (False, "known copy")
    assert edit_applies(edit, {}, ["the red sky"], None) == (True, "shown text")
    assert edit_applies(edit, {}, ["the grey sky"], None) == (False, "shown text")
    assert edit_applies(edit, {"sky.txt": "a red sky"}, [], "length") == (False, "cut reply")
    assert edit_applies({}, {}, [], None) == (False, "broken arguments")
    assert edit_applies({**edit, "newString": "red"}, {"sky.txt": "a red sky"}, [], None) == (False, "no change")
    assert edit_applies({**edit, "path": "n" * 300}, {}, ["red"], None) == (False, "long name")

    # A session: a shell call with no command, a read, then an edit in a reply that the output limit cut.
    calls = [{"id": "s", "function": {"name": "shell", "arguments": "{}"}},
             {"id": "r", "function": {"name": "read", "arguments": '{"path": "sky.txt"}'}},
             {"id": "e", "function": {"name": "edit", "arguments": json.dumps(edit)}}]
    results = ["(no output)", "Read file sky.txt, lines 1-1\n1: a red sky", "Edited sky.txt (1 replacement)"]
    messages = [{"role": "user", "content": "Change the sky."}]
    for call, result in zip(calls, results):
        messages += [{"role": "assistant", "tool_calls": [call]},
                     {"role": "tool", "tool_call_id": call["id"], "content": result}]
    cut = ('data: {"choices": [{"delta": {"tool_calls": [{"id": "e"}]}}]}\n'
           'data: {"choices": [{"delta": {}, "finish_reason": "length"}]}\ndata: [DONE]\n')
    rows = session_rows([{"body": {"messages": messages}, "reply": cut}] * 2)
    assert [row.tool for row in rows] == ["shell", "read", "edit"]
    assert command_text(rows[0].args) == ""
    assert test_sign(command_text(rows[0].args), rows[0].text) == ""
    assert command_text({"command": ["ls", "-l"]}) == '["ls", "-l"]'
    assert rows[2].old_applies
    assert (rows[2].applies, rows[2].applies_sign) == (False, "cut reply")

    lines = [{"row": 1, "tool": "edit", "result": "x" * BATCH_CHARACTERS},
             {"row": 2, "tool": "shell", "command": "ls", "result": "a"}, {"row": 3, "tool": "edit", "result": "b"}]
    assert [[line["row"] for line in group] for group in batches(lines)] == [[1], [2, 3]]
    check_labels(lines[1:], [{"row": 2, "test": True, "outcome": "pass"}, {"row": 3, "applies": False}])
    for wrong in ([{"row": 2, "test": True}], [{"row": 2, "test": False, "outcome": "pass"}], [{"row": 3, "applies": 1}]):
        try:
            check_labels(lines[1:2] if "test" in wrong[0] else lines[2:], wrong)
        except ValueError:
            continue
        raise AssertionError(f"the label check took {wrong}")

    votes = [{"row": 7, "test": True, "outcome": "pass"}, {"row": 7, "test": True, "outcome": "fail"},
             {"row": 7, "test": False}]
    assert reference_label(votes) == {"row": 7, "test": True, "outcome": "unknown"}
    assert reference_label(votes[:1] * 2) == votes[0]
    assert reference_label([{"row": 8, "applies": a} for a in (True, False, False)]) == {"row": 8, "applies": False}
    low, high = wilson(95, 100)
    assert math.isclose(low, 0.8882, abs_tol=1e-4)
    assert math.isclose(high, 0.9785, abs_tol=1e-4)
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="check the rules on invented text")
    steps = parser.add_subparsers(dest="step")
    steps.add_parser("develop", help="score the rules on the development pool")
    steps.add_parser("counts", help="print the held-out counts and digests")
    steps.add_parser("reader-file", help="write the reader file").add_argument("out", type=Path)
    step = steps.add_parser("batches", help="cut a reader file into batches")
    step.add_argument("reader_file", type=Path)
    step.add_argument("folder", type=Path)
    step = steps.add_parser("check", help="check the form of the labels of one batch")
    step.add_argument("reader_file", type=Path)
    step.add_argument("batch", type=int)
    step.add_argument("labels", type=Path)
    step = steps.add_parser("disagreements", help="write the rows for the third reader")
    step.add_argument("reader_file", type=Path)
    step.add_argument("first", type=Path)
    step.add_argument("second", type=Path)
    step.add_argument("out", type=Path)
    step = steps.add_parser("reference", help="merge the labels of the three readers")
    step.add_argument("labels", type=Path, nargs=3)
    step.add_argument("out", type=Path)
    step = steps.add_parser("compare", help="run the one comparison")
    step.add_argument("reader_file", type=Path)
    step.add_argument("reference", type=Path)
    step.add_argument("first", type=Path)
    step.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.self_check:
        self_check()
    elif args.step == "develop":
        develop()
    elif args.step == "counts":
        print_counts()
    elif args.step == "reader-file":
        write_private(args.out, reader_text(held_out_rows()))
    elif args.step == "batches":
        write_batches(args.reader_file, args.folder)
    elif args.step == "check":
        check_labels(batches(read_jsonl(args.reader_file))[args.batch - 1], read_jsonl(args.labels))
        print("labels fit the batch")
    elif args.step == "disagreements":
        write_disagreements(args.reader_file, args.first, args.second, args.out)
    elif args.step == "reference":
        write_reference(args.labels, args.out)
    elif args.step == "compare":
        compare(args.reader_file, args.reference, args.first, args.second)
    else:
        parser.error("give --self-check or a step")


if __name__ == "__main__":
    main()
