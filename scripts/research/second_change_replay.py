#!/usr/bin/env python3
"""Select, control and check power for the registered second-change replay. No model calls.

select and control need the private records. Only power reads a public count file.
See docs/reports/4.0/second-change-integrated-round.md for the inputs and rules.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
import tempfile
from types import SimpleNamespace
from unittest import TestCase

import second_change_collaboration as collab
from client_results import reply_calls
from masking_replay import request_hash
from grading import CONCLUSIVE, FAIL, GRADER_ERROR, PASS, grade, read_grader_state, resolve_image
from phase0 import obligations_met
from phase0_compare import InputError, read_jsonl, result_text
from phase0_relay import read_reply
from suite import SuiteError, load_suite

ROWS_SHA256 = "b8ec3427321f6ac38da0042581c75f94de240ac8825e35e7c81e173c752a04ae"
PACKS = {"bare": "7a783809dab87bca8821b81d54aa07364d9eca02cbabab7e72729fd0db26551a",
         "level1": "3196a9c8e5cc5cf286931a4950f79a68e0cdc31276101ebaba23a495a2b4fbed"}
GRADER_IMAGE = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
MANIFEST, SUMMARY, CONTROL = "manifest.jsonl", "selection.json", "control.jsonl"
GOOD, UNKNOWN, SELECTED = "good", "unknown", "selected"
NO_CHANGE, NO_FIT, REFUSED, OUTPUT_LIMIT = "no change", "edit does not fit", "refused path", "output limit"
CHECK_DIFFERS, MET_DIFFERS, GRADER_FAULT = "check differs", "met differs", "grader error"
CLASSES = (collab.DECIDED, CHECK_DIFFERS, MET_DIFFERS, GRADER_FAULT, NO_CHANGE, NO_FIT, REFUSED, OUTPUT_LIMIT)
VISIBLE = "visible against hidden"


# The change and control rules come from the tag research/4.0/candidate-step.

class ChangeError(Exception):
    """A change that the client could not make. The text is the class of the candidate."""


def safe_target(workspace, path):
    """The file of a change. Refuse each path that can leave the work folder."""
    path = PurePosixPath(path)
    if path.is_absolute():
        try:
            path = path.relative_to("/workspace")  # the work folder in the client container
        except ValueError:
            raise ChangeError(REFUSED) from None
    if not path.parts or ".." in path.parts or "\0" in str(path):
        raise ChangeError(REFUSED)
    target = workspace
    for part in path.parts:
        target = target / part
        if target.is_symlink():
            raise ChangeError(REFUSED)
    return target


# The client reads these characters as the plain character when the exact text is not in the file.
PLAIN = {ord(character): plain for characters, plain in (
    ("\u2018\u2019\u201a\u201b", "'"), ("\u201c\u201d\u201e\u201f", '"'),
    ("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
    ("\u00a0\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000", " "),
) for character in characters}


def edited(text, change):
    """The text after an edit, by the rule of the OpenCode 2.2.7 client: look for the exact text, then
    ignore the form of quotes, dashes and spaces, then also ignore white space at the end of a line.
    shortcut: for files with LF line ends only, as in this suite; a file with CRLF needs the client's rule for them."""
    old, new = change["oldString"], change["newString"]
    if not old:
        raise ChangeError(NO_FIT)
    lines = [re.escape(line.rstrip()) + r"[^\S\n]*" for line in old.translate(PLAIN).split("\n")]
    if old.endswith("\n"):
        whole_lines = "^" + "\n".join(lines[:-1]) + "\n"
    else:
        whole_lines = "^" + "\n".join(lines) + "$"
    places = (list(re.finditer(re.escape(old), text))
              or list(re.finditer(re.escape(old.translate(PLAIN)), text.translate(PLAIN)))
              or list(re.finditer(whole_lines, text.translate(PLAIN), re.MULTILINE)))
    if not places or (len(places) > 1 and change.get("replaceAll") is not True):
        raise ChangeError(NO_FIT)
    for place in reversed(places):
        text = text[:place.start()] + new + text[place.end():]
    return text


def make_change(workspace, change):
    """Make the change in the work folder and give the path of the file in this folder."""
    target = safe_target(workspace, change["path"])
    if "content" in change:
        text = change["content"]
    elif target.is_file():
        text = edited(target.read_bytes().decode(), change)
    else:
        raise ChangeError(NO_FIT)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode(errors="replace"))
    except (FileExistsError, IsADirectoryError, NotADirectoryError):
        raise ChangeError(REFUSED) from None
    return target.relative_to(workspace).as_posix()


def messages_sent(messages, client_requests):
    """The number of the last message of the task that these client requests hold."""
    texts = [result_text(row) for record in client_requests for row in record["body"]["messages"]
             if row["role"] == "user"]
    return max(number for number, message in enumerate(messages, 1)
               if any(message.strip() in text for text in texts))


def demands(task, message, check, output):
    """Count only the demands of messages the client has sent, as in Relay.label."""
    met = obligations_met(task, output, message)
    sent = sum(demand["message"] <= message for demand in task.obligations)
    later = len(task.obligations) > sent
    return {"check": check, "good": check == PASS or (check == FAIL and later and met == sent), "met": met}


def class_of_reply(reply):
    """Use the first valid change, unless the engine cut the reply."""
    if read_reply(reply)[1] == "length":
        return OUTPUT_LIMIT, None
    for call in reply_calls(reply):
        change = collab.valid_change(call)
        if change:
            return "change", change
    return NO_CHANGE, None


def control_class(stored, again):
    if GRADER_ERROR in (stored["check"], again["check"]):
        return GRADER_FAULT
    if again["check"] != stored["check"]:
        return CHECK_DIFFERS
    return collab.DECIDED if again["met"] == stored["met"] else MET_DIFFERS


def check_hash(path, expected, label):
    collab.require(path.is_file(), f"missing {label}")
    collab.require(collab.sha256(path) == expected, f"the SHA-256 of {label} differs")


def inputs(args):
    """The blind count kept run-list order in each arm. All five runs of each v4 task had a second change."""
    check_hash(args.rows, ROWS_SHA256, "the private rows")
    manifest = args.round / collab.MANIFEST_FILE
    check_hash(manifest, collab.ROUND_MANIFEST_SHA256, "the round manifest")
    frozen = {path: digest for digest, path in (line.split("  ", 1) for line in manifest.read_text().splitlines())}
    suite = args.round / "suite"
    check_hash(suite / collab.SUITE_LIST, collab.V4_SUITE_SHA256, "the suite list")
    tasks = {task.id: task for task in load_suite(suite)}
    rows = [row for row in read_jsonl(args.rows, "private rows") if row["group"] == collab.V4]
    requests = {}
    for name in collab.ROUND_DECIDING:
        blind = [row for row in rows if row["source"] == f"Integrated round, {name}"]
        names = {row["task"] for row in blind}
        runs = [run for run in collab.round_runs(args.round, name, tasks) if run["task"] in names]
        collab.require(len(names) == 24 and len(blind) == len(runs) == 120,
                       f"expected 120 requests on 24 tasks in {name}")
        for row, run in zip(blind, runs):
            collab.require(row["task"] == run["task"], "the private rows and run list differ")
            path = f"{name}/{run['requests_file']}"
            requests[path] = {"group": collab.V4, "arm": name, "task": run["task"], "clean": row["clean"],
                              "sha256": frozen.get("./" + path)}
    collab.require(len(requests) == 240, "duplicate request file")
    return tasks, requests


def graded_records(folder, path, row):
    check_hash(folder / path, row["sha256"], "a request file")
    return read_jsonl(folder / path, "request records")


def message_number(task, records, position):
    work = [record for record in records[:position + 1] if record["kind"] == "work"]
    return messages_sent(task.messages, work)


def stored_state(task, message, record):
    stored = record.get("grade") or {}
    if read_grader_state(stored, "check") not in CONCLUSIVE or not stored.get("check"):
        return {"check": GRADER_ERROR}
    return demands(task, message, stored["check"], stored["output"])


def second_request(records, position, name):
    own = collab.records_until_next_work(records, position)
    return collab.answered_request(own, position, collab.ROUND_ARMS[name])


def selection(task, records, name):
    changes = collab.change_positions(records)
    if len(changes) < 2:
        return None, None
    first, second = changes[:2]
    sent = second_request(records, second, name)
    if not sent:
        return None, None
    state = stored_state(task, message_number(task, records, first), records[first])
    if state["check"] == GRADER_ERROR:
        return UNKNOWN, None
    if state["good"]:
        return GOOD, None
    body = sent["body"]
    collab.require("seed" not in body and 0 < body.get("max_completion_tokens", 0) <= 4096,
                   "a selected request has a seed or an unexpected output limit")
    return SELECTED, {"position": second, "message": message_number(task, records, second),
                      "request": request_hash(body)}


def select(args):
    tasks, requests = inputs(args)
    for name, digest in PACKS.items():
        check_hash(args.packs / f"{name}.tar.gz", digest, f"the {name} pack")
    entries, counts = [], {}
    for name in collab.ROUND_DECIDING:
        groups = {GOOD: [], UNKNOWN: [], SELECTED: []}
        for path, row in requests.items():
            if row["arm"] != name:
                continue
            records = graded_records(args.round, path, row)
            kind, entry = selection(tasks[row["task"]], records, name)
            collab.require(kind is not None, f"fewer than 120 second-change requests in {name}")
            groups[kind].append(row["task"])
            if entry:
                entries.append({"file": path, **row, **entry})
        counts[name] = {"before": sum(map(len, groups.values()))}
        for kind, names in groups.items():
            counts[name][kind] = len(names)
            counts[name][f"tasks {kind}"] = len(set(names))
    args.private.mkdir(mode=0o700)
    manifest = args.private / MANIFEST
    collab.write_private(manifest, entries)
    collab.write_private(args.private / SUMMARY, [{"arms": counts, "manifest": collab.sha256(manifest)}])
    return counts


def safe_member(member, target):
    if PurePosixPath(member.name).is_absolute():
        raise InputError("unsafe path in a packed folder")
    return tarfile.data_filter(member, target)


def unpack(record, target):
    output = (record.get("observed") or {}).get("output", "")
    match = re.search(r"^packed:(\S+)$", output, re.MULTILINE)
    collab.require(match, "missing packed folder before the second change")
    try:
        data = base64.b64decode(match[1], validate=True)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(target, filter=safe_member)
    except tarfile.FilterError:
        raise InputError("unsafe path in a packed folder") from None
    except (ValueError, tarfile.TarError):
        raise InputError("invalid packed folder") from None


def control_one(entry, task, packed, records):
    position = entry["position"]
    sent = second_request(records, position, entry["arm"])
    collab.require(sent and request_hash(sent["body"]) == entry["request"], "the selected request differs")
    with tempfile.TemporaryDirectory() as tmp:
        original, copy = Path(tmp) / "original", Path(tmp) / "copy"
        unpack(packed[position], original)
        name, change = class_of_reply(sent["reply"])
        if change is None:
            return name
        shutil.copytree(original, copy, symlinks=True)
        try:
            make_change(copy, change)
        except ChangeError as error:
            return str(error)
        graded = grade(task, copy, GRADER_IMAGE)
    stored = stored_state(task, entry["message"], records[position])
    again = demands(task, entry["message"], graded.outcome, graded.output)
    return control_class(stored, again)


class PackReader(io.FileIO):
    """Hash the compressed bytes as the archive streams past, including any padding at the end."""

    def __init__(self, path):
        super().__init__(path, "r")
        self.digest = hashlib.sha256()

    def read(self, size=-1):
        data = super().read(size)
        self.digest.update(data)
        return data


def packed_requests(path, digest, expected):
    """Read only the registered request files. Never extract a path from the outer archive."""
    missing = set(expected)
    collab.require(path.is_file(), "missing pack")
    with PackReader(path) as stream:
        with tarfile.open(fileobj=stream, mode="r|gz", bufsize=1024 * 1024) as archive:
            for member in archive:
                name = PurePosixPath(member.name).as_posix()
                if name in expected:
                    collab.require(member.isfile() and name in missing, "invalid or duplicate packed request file")
                    missing.remove(name)
                    with archive.extractfile(member) as source:
                        yield name, [json.loads(line) for line in source]
        stream.read()  # Include the trailer after the last member.
        collab.require(stream.digest.hexdigest() == digest, "the SHA-256 of a pack differs")
    collab.require(not missing, "missing request file in a pack")


def compare_replies(packed, records):
    collab.require(len(packed) == len(records), "the packed and graded record counts differ")
    for before, after in zip(packed, records):
        collab.require(before.get("reply") == after.get("reply"),
                       "a stored reply differs between packed and graded records")


def control(args):
    tasks, requests = inputs(args)
    collab.require(resolve_image(GRADER_IMAGE) == GRADER_IMAGE, "missing or different grader image")
    summary, = read_jsonl(args.private / SUMMARY, "selection counts")
    manifest = args.private / MANIFEST
    check_hash(manifest, summary["manifest"], "the selection manifest")
    entries = read_jsonl(manifest, "selection manifest")
    selected = {entry["file"]: entry for entry in entries}
    classes = {}
    for name in collab.ROUND_DECIDING:
        expected = {path for path, row in requests.items() if row["arm"] == name}
        for path, packed in packed_requests(args.packs / f"{name}.tar.gz", PACKS[name], expected):
            row = requests[path]
            records = graded_records(args.round, path, row)
            compare_replies(packed, records)
            if path in selected:
                classes[path] = control_one(selected[path], tasks[row["task"]], packed, records)
    collab.require(len(classes) == len(entries), "missing control rows")
    controls = [{"entry": i, "class": classes[entry["file"]]} for i, entry in enumerate(entries)]
    collab.write_private(args.private / CONTROL, controls)
    return count_controls(summary["arms"], entries, classes)


def count_controls(arms, entries, classes):
    decided = [entry for entry in entries if classes[entry["file"]] == collab.DECIDED]
    for name, counts in arms.items():
        results = Counter(classes[entry["file"]] for entry in entries if entry["arm"] == name)
        collab.require(sum(results.values()) == counts[SELECTED], "the number of controls differs from the selection")
        counts["control"] = {key: results[key] for key in CLASSES}
        counts["decided"] = results[collab.DECIDED]
        counts["tasks decided"] = len({entry["task"] for entry in decided if entry["arm"] == name})
    return {"arms": arms, "selected": len(entries), "decided": len(decided),
            collab.TASK_REQUESTS: {"decided": collab.task_counts(decided, None)[collab.V4],
                                   collab.CLEAN_PAIRS: collab.task_counts(decided, "clean")[collab.V4]}}


def power(counts):
    by_task = counts[collab.TASK_REQUESTS]
    collab.require(sum(by_task["decided"]) == counts["decided"] <= counts[SELECTED], "inconsistent decided counts")
    valid = 10 * counts["decided"] >= 9 * counts[SELECTED]
    rows = []
    for kind, divisor in collab.FAMILY.items():
        population = collab.CLEAN_PAIRS if kind == VISIBLE else "decided"
        sizes = by_task[population]
        value = collab.power(sizes, kind, collab.DECISION_GAIN)[0] if sizes else None
        decision = "unavailable"
        if valid and sizes:
            decision = collab.DESCRIPTIVE_ONLY
            if kind in (collab.C_AGAINST_D, collab.MAIN_EFFECT):
                decision = collab.decision(sizes, value)
        rows.append({"comparison": kind, "tasks": len(sizes), "requests": sum(sizes),
                     "level": str(collab.LEVEL / divisor), "power": value, "decision": decision})
    return {"valid": valid, "rounds": collab.ROUNDS, "seed": collab.SIMULATION_SEED, "rows": rows}


def self_check():
    task = SimpleNamespace(messages=["Fix the fee.", "Send it."],
                           obligations=[{"message": 1, "name": "fee"}, {"message": 2, "name": "send"}])
    records = collab.invented_run("")
    records[1]["body"]["max_completion_tokens"] = 4096
    records[0]["grade"] = {"check": FAIL, "output": "fee: met"}
    assert selection(task, records, "bare")[0] == GOOD
    records[0]["grade"]["output"] = ""
    assert selection(task, records, "bare")[0] == SELECTED
    assert selection(task, records[:1], "bare")[0] is None
    records[0]["grade"] = {"check": GRADER_ERROR}
    assert selection(task, records, "bare")[0] == UNKNOWN
    del records[0]["grade"]
    assert selection(task, records, "bare")[0] == UNKNOWN

    state = demands(task, 1, FAIL, "")
    assert control_class(state, state) == collab.DECIDED
    assert control_class(state, demands(task, 1, FAIL, "fee: met")) == MET_DIFFERS
    assert control_class(state, demands(task, 1, PASS, "")) == CHECK_DIFFERS
    assert control_class(state, {"check": GRADER_ERROR}) == GRADER_FAULT
    test = TestCase()
    with test.assertRaisesRegex(InputError, "stored reply differs"):
        compare_replies(records, [records[0], records[1] | {"reply": ""}])
    counts = {SELECTED: 10, "decided": 9, collab.TASK_REQUESTS: {"decided": [9], collab.CLEAN_PAIRS: []}}
    assert power(counts)["valid"]
    assert not power(counts | {SELECTED: 11})["valid"]

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        app = folder / "app.py"
        app.write_text("a")
        _, change = class_of_reply(records[1]["reply"])
        make_change(folder, change)
        assert app.read_text() == "b"
        with test.assertRaisesRegex(ChangeError, NO_FIT):
            make_change(folder, change)
        with test.assertRaisesRegex(InputError, "SHA-256"):
            check_hash(app, "0" * 64, "file")
        with test.assertRaisesRegex(InputError, "missing packed folder"):
            unpack({}, folder)
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w") as archive:
            archive.addfile(tarfile.TarInfo("../outside"))
        packed = "packed:" + base64.b64encode(data.getvalue()).decode()
        with test.assertRaisesRegex(InputError, "unsafe path"):
            unpack({"observed": {"output": packed}}, folder / "work")
        assert not (folder / "outside").exists()
    print("self-check passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name in ("select", "control"):
        command = commands.add_parser(name)
        for arg in ("round", "rows", "packs", "private"):
            command.add_argument("--" + arg, type=Path, required=True)
    commands.add_parser("power").add_argument("counts", type=Path)
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    if args.command is None:
        parser.error("give select, control, power or --self-check")
    if args.command == "select":
        result = select(args)
    elif args.command == "control":
        result = control(args)
    else:
        result = power(json.loads(args.counts.read_text()))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except InputError as error:
        sys.exit(str(error))
    except SuiteError:
        sys.exit("the frozen suite differs")
    except (OSError, KeyError, TypeError, ValueError, EOFError, tarfile.TarError):
        sys.exit("unreadable or invalid input, or private output could not be created")
