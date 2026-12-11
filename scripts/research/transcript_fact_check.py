"""Measure which facts survive in the last work request of a calibration run.

Use seed 1 of arm A. Take the four long session scripts, four long single
requests, first six short tasks and first six medium tasks, in task ID order
within each group. Ten of twenty sessions make a yes. Eight yes rows keep
the gates as candidates. Empty obligations pass. For the reading, sample five
nonempty present facts in (session, fact) order with random.Random(266).
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
from tempfile import TemporaryDirectory


ROWS = (
    ("exit.repairGate", "PARTIAL", ("F4",)),
    ("exit.handoffGate", "PARTIAL", ("F2", "F6")),
    ("exit.unreadCitationGate", "TRANSCRIPT", ("F2",)),
    ("exit.unshownSymbolGate", "TRANSCRIPT", ("F3", "F7")),
    ("exit.scopeGate", "TRANSCRIPT", ("F1", "F2")),
    ("exit.runFirstGateAtExit", "PARTIAL", ("F2", "F4")),
    ("exit.prepareContract", "TRANSCRIPT", ("F1",)),
    ("exit.redirectGate", "TRANSCRIPT", ("F2",)),
    ("exit.artifactGate", "PARTIAL", ("F2", "F3", "F5")),
    ("exit.verificationGate", "TRANSCRIPT", ("F1", "F3", "F5")),
    ("exit.contractVerificationGate", "TRANSCRIPT", ("F1", "F3", "F5")),
    ("exit.orphanGate", "PARTIAL", ("F4",)),
    ("exit.planGate", "TRANSCRIPT", ("F2",)),
    ("exit.actionGate", "TRANSCRIPT", ("F1", "F3")),
    ("exit.outputGate", "PARTIAL", ("F1", "F3", "F4")),
)

CUT_READ = re.compile(r"^\[Output truncated\. Continue reading with offset: \d+\]$"
                      r"|\.\.\. \(line truncated to \d+ chars\)$", re.MULTILINE)
EXIT_CODE = re.compile(r"(?:^|\n)Exit code: (-?\d+(?: \(SIG\w+\))?|unknown)\s*\Z")
CLEARED_TOOL_RESULT = "[Old tool result content cleared]"


def select_sessions(runs, suite):
    digest = hashlib.sha256((suite / "suite.json").read_bytes()).hexdigest()
    rows = sorted((r for r in runs if r["arm"] == "A" and r["seed"] == 1),
                  key=lambda r: r["task"])
    if len({r["task"] for r in rows}) != len(rows) or any(r["suite_sha256"] != digest for r in rows):
        raise ValueError("Duplicate task or mismatched suite")
    long = [r for r in rows if r["stratum"] == "long"]
    scripts = [r for r in long if r["messages"] > 1]
    singles = [r for r in long if r["messages"] == 1]
    short = [r for r in rows if r["stratum"] == "short"][:6]
    medium = [r for r in rows if r["stratum"] == "medium"][:6]
    if (len(long), len(scripts), len(singles), len(short), len(medium)) != (8, 4, 4, 6, 6):
        raise ValueError("The selection does not give the required twenty sessions")
    return scripts + singles + short + medium


def work_requests(path):
    with path.open(encoding="utf-8") as records:
        rows = [json.loads(line) for line in records]
    sessions = {r["session"] for r in rows}
    work = [r["body"]["messages"] for r in rows if r["kind"] == "work"]
    if len(sessions) != 1 or not all(sessions) or not work:
        raise ValueError("Expected work requests from one client session")
    return work


def message_text(message):
    content = message["content"]
    if isinstance(content, str):
        return content
    if any(part["type"] != "text" for part in content):
        raise ValueError("Unexpected message part")
    return "".join(part["text"] for part in content)


def calls(messages):
    for message in messages:
        if message["role"] == "assistant":
            for call in message.get("tool_calls", []):
                function = call["function"]
                yield call["id"], function["name"], json.loads(function["arguments"])


def tool_results(messages):
    by_id = {i: (name, args) for i, name, args in calls(messages)}
    for message in messages:
        if message["role"] == "tool":
            name, args = by_id[message["tool_call_id"]]
            yield name, args, message_text(message)


def coverage(work, entries):
    """Keep duplicate entries within a request. Prior requests repeat history."""
    needed = Counter()
    for request in work:
        visible = Counter(entries(request))
        needed |= visible
    if not needed:
        return "empty"
    return "absent" if needed - visible else "present"


def task_text(work):
    return coverage(work, lambda ms: (message_text(m) for m in ms if m["role"] == "user"))


def tool_calls(work):
    # Call IDs identify repeated observations of one call. Match by name and arguments.
    known = {(i, name, json.dumps(args, sort_keys=True)) for ms in work for i, name, args in calls(ms)}
    if not known:
        return "empty"
    needed = Counter((name, args) for _, name, args in known)
    visible = Counter((name, json.dumps(args, sort_keys=True)) for _, name, args in calls(work[-1]))
    return "absent" if needed - visible else "present"


def result_text(work):
    return coverage(work, lambda ms: ((m["tool_call_id"], message_text(m)) for m in ms if m["role"] == "tool"))


def read_start(text):
    """Decode only complete numbered UTF-8 lines, using one final line feed."""
    header, *lines = text.split("\n")
    expected = f"lines 1-{len(lines)}" if lines else "0 lines"
    match = re.fullmatch(rf"Read file (.+), {expected}", header)
    if not match or CUT_READ.search(text):
        return None
    decoded = []
    for n, line in enumerate(lines, 1):
        prefix = f"{n}: "
        if not line.startswith(prefix):
            return None
        decoded.append(line[len(prefix):] + "\n")
    return match[1], "".join(decoded).encode()


def apply_edit(content, args):
    old, new = args["oldString"].encode(), args["newString"].encode()
    if not old or old not in content:
        return None
    if not args.get("replaceAll") and content.count(old) != 1:
        return None
    return content.replace(old, new, -1 if args.get("replaceAll") else 1)


def file_events(results, cwd):
    for name, args, result in results:
        if name == "read":
            start = read_start(result)
            if start is None:
                continue
            path, value = start
        elif name == "write" and result.startswith(("Wrote file successfully:", "Created file successfully:")):
            path, value = args["path"], args["content"].encode()
        elif name == "edit" and re.fullmatch(r"Edited .+ \(\d+ replacements?\)", result):
            path, value = args["path"], args
        else:
            continue
        yield name, posixpath.relpath(posixpath.join(cwd, path), cwd), value


def workspace_bytes(results, cwd):
    files = {}
    written = set()
    for name, path, value in file_events(results, cwd):
        if name == "write":
            files[path] = value
            written.add(path)
        elif name == "read" and path not in written:
            files[path] = value
        elif name == "edit" and files.get(path) is not None:
            files[path] = apply_edit(files[path], value)
    return files


def changed_files(workspace, seed):
    if not workspace.is_dir() or not seed.is_dir():
        raise ValueError("Missing final or seed workspace")
    for file in sorted(workspace.rglob("*")):
        path = file.relative_to(workspace)
        if {"__pycache__", ".pytest_cache"}.intersection(path.parts) or path.suffix == ".pyc":
            continue
        if file.is_file():
            final = file.read_bytes()
            original = seed / path
            if not original.is_file() or original.read_bytes() != final:
                yield path.as_posix(), final


def file_bytes(results, cwd, workspace, seed):
    reconstructed = workspace_bytes(results, cwd)
    changed = dict(changed_files(workspace, seed))
    if not changed:
        return "empty"
    return "present" if all(reconstructed.get(p) == data for p, data in changed.items()) else "absent"


def shell_outcome(results):
    shells = [(args, text) for name, args, text in results if name == "shell"]
    if not shells:
        return "empty"
    for args, text in shells:
        if EXIT_CODE.search(text):
            continue
        # A completed command with no notice exited zero in OpenCode 2.2.7.
        if not args.get("command") or text.startswith(('{"error":', "Command moved to the background",
                                                        CLEARED_TOOL_RESULT)):
            return "absent"
    return "present"


def workspace_listing(messages, results):
    system = (message_text(m) for m in messages if m["role"] == "system")
    if any(re.search(r"<files>\s*\S.*?</files>", text, re.DOTALL) for text in system):
        return "present"
    for name, args, text in results:
        if text.startswith(('{"error":', CLEARED_TOOL_RESULT)):
            continue
        if name == "glob":
            return "present"
        status = EXIT_CODE.search(text)
        if name == "shell" and (not status or status[1] == "0"):
            if re.match(r"\s*(?:/(?:usr/)?bin/)?(?:ls|find)(?:\s|$)", args.get("command", "")):
                return "present"
    return "absent"


def uncut_reads(results):
    reads = [text for name, _, text in results if name == "read"]
    if not reads:
        return "empty"
    return "absent" if any(CUT_READ.search(text) for text in reads) else "present"


def measure(work, workspace, seed):
    messages = work[-1]
    system = "\n".join(message_text(m) for m in messages if m["role"] == "system")
    cwd = re.search(r"^\s*Working directory: (/[^\n]*)$", system, re.MULTILINE)
    if not cwd:
        raise ValueError("Missing working directory")
    results = list(tool_results(messages))
    return {"F1": task_text(work), "F2": tool_calls(work), "F3": result_text(work),
            "F4": file_bytes(results, cwd[1], workspace, seed), "F5": shell_outcome(results),
            "F6": workspace_listing(messages, results), "F7": uncut_reads(results)}


def run(records, suite):
    with (records / "runs.jsonl").open(encoding="utf-8") as source:
        sessions = select_sessions(map(json.loads, source), suite)
    measured = []
    requests = 0
    print("session stratum F1 F2 F3 F4 F5 F6 F7")
    for number, row in enumerate(sessions, 1):
        work = work_requests(records / row["requests_file"])
        facts = measure(work, records / "workspaces" / row["run"], suite / "tasks" / row["task"] / "seed")
        print(number, row["stratum"], *facts.values())
        requests += len(work)
        measured.append(facts)
    print("work requests", requests)
    yes = strict = 0
    print("row inventory facts present empty yes/no")
    for row, verdict, facts in ROWS:
        states = [[session[f] for f in facts] for session in measured]
        present = sum("absent" not in s for s in states)
        empty = sum(all(state == "empty" for state in s) for s in states)
        print(row, verdict, "+".join(facts), present, empty, "yes" if present >= 10 else "no")
        yes += present >= 10
        strict += present >= 18
    print("yes rows", yes, "of 15; the condition", "holds" if yes >= 8 else "does not hold")
    print("yes rows at 18 of 20", strict)


def self_check():
    first = {"role": "user", "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}
    assert task_text([[first], [{"role": "user", "content": "ab"}]]) == "present"
    assert task_text([[first], [{"role": "user", "content": "summary"}]]) == "absent"
    tool = {"role": "tool", "tool_call_id": "1", "content": "value"}
    assert result_text([[tool], [dict(tool, content=CLEARED_TOOL_RESULT)]]) == "absent"
    actions = [("write", {"path": "/work/sample", "content": "old"}, "Created file successfully: sample"),
               ("edit", {"path": "sample", "oldString": "old", "newString": "new"}, "Edited sample (1 replacement)")]
    with TemporaryDirectory() as tmp:
        workspace, seed = Path(tmp) / "end", Path(tmp) / "start"
        workspace.mkdir()
        seed.mkdir()
        (workspace / "sample").write_bytes(b"new")
        assert file_bytes(actions, "/work", workspace, seed) == "present"
        (workspace / "extra").write_bytes(b"shell only")
        assert file_bytes(actions, "/work", workspace, seed) == "absent"
    assert shell_outcome([("shell", {"command": "false"}, "Exit code: 1")]) == "present"
    assert shell_outcome([("shell", {"command": "true"}, "")]) == "present"
    assert read_start("Read file sample, lines 1-2\n1: a\n2: b") == ("sample", b"a\nb\n")
    cut = "Read file sample, lines 1-1\n1: a\n[Output truncated. Continue reading with offset: 2]"
    assert read_start(cut) is None
    assert uncut_reads([("read", {}, cut)]) == "absent"
    print("Self-check passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="?", type=Path)
    parser.add_argument("suite", nargs="?", type=Path)
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
    elif args.records and args.suite:
        try:
            run(args.records, args.suite)
        except (OSError, KeyError, ValueError, TypeError):
            sys.exit("Invalid calibration input. Check the selection, suite and request format.")
    else:
        parser.error("Supply the record and suite directories, or --self-check.")
