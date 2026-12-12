"""Replay the stored Python and JavaScript writes of Phase 0 in the scratch sandbox, and count its refusals.

docs/reports/4.0/scratch-sandbox-review.md registers the method and the decision rule, and it gives the container command.

Usage: python3 scripts/research/scratch_check_replay.py --container <name> --results <new private file> A=<folder> ...
       python3 scripts/research/scratch_check_replay.py --tables <private file>
       python3 scripts/research/scratch_check_replay.py --self-check
The private file holds no text of a file, a message or an error.
"""
from __future__ import annotations

import argparse
import builtins
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import statistics
import subprocess
import tempfile

from client_results import arguments, message_events, record_files, reply_calls, update_files, work_requests


LANGUAGES = {".py": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript"}

TIME_LIMIT = "time limit"
NO_INPUT = "no standard input or argument"
MISSING_FILE = "missing project file"
MISSING_DEPENDENCY = "missing dependency"
WRONG_RUNTIME = "wrong runtime"
OTHER_FILE = "other project file"
FAULT = "fault of the candidate"
NO_REASON = "no reason"
CLASSES = (TIME_LIMIT, NO_INPUT, MISSING_FILE, MISSING_DEPENDENCY, WRONG_RUNTIME, OTHER_FILE, FAULT, NO_REASON)
OPEN = (TIME_LIMIT, MISSING_DEPENDENCY, OTHER_FILE, NO_REASON)

ERROR_LINE = re.compile(r"^([\w.]*(?:[Ee]rror|Exception|Exit|Interrupt))\b.*$", re.MULTILINE)
# The standard library holds _tkinter, so its absence is a wrong runtime.
MISSING_MODULE = re.compile(r"No module named '(?!_tkinter)([^']+)'|Cannot find (?:module|package) '([^']+)'")
SANDBOX_FILE = re.compile(r"tmp/sandbox/[^/\s]+/([^\"':)\s]+)")
RUNTIME_SIGN = re.compile(
    r"(?:document|window|navigator|localStorage|alert|describe|it|test) is not defined|"
    r"_tkinter|libtk|no display|_curses\.error|termios\.error|"
    r"Read-only file system|PermissionError|EACCES|EROFS|"
    r"gaierror|URLError|ConnectionError|ConnectionRefusedError|ECONNREFUSED|ENOTFOUND|EAI_AGAIN|fetch failed|"
    r"require is not defined in ES module|Cannot use import statement"
)

# This program runs in the container, because the sandbox has no port outside it.
# It reads one file as one JSON line and prints the answers for it as one JSON line.
IN_CONTAINER = r'''
import json, sys, urllib.request

def post(route, body):
    request = urllib.request.Request("http://127.0.0.1:8020" + route, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)

def parse_error(code):
    try:
        compile(code, "candidate.py", "exec", dont_inherit=True)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        return type(error).__name__
    return ""

for line in sys.stdin:
    file = json.loads(line)
    code, language, path = file["code"], file["language"], file["path"]
    run = {"code": code, "language": language, "timeout": 15}
    print(json.dumps({
        "parse_error": parse_error(code) if language == "python" else None,
        "syntax": post("/syntax-check", {"code": code, "language": language, "filename": path}),
        "alone": post("/execute", run),
        "with_files": post("/execute", {**run, "files": {**file["files"], path: code}}),
    }), flush=True)
'''


@dataclass
class Write:
    request: int
    path: str
    text: str
    files: dict     # the last known text of each project file, by path
    names: set      # the names of the files that the run shows
    grade: str      # the hidden check at the next request: "pass", "fail" or "missing"
    later: list     # (requests after the write, text) of each later client result


def first_seen_results(requests):
    """Give, for each request, the client results that no earlier request held."""
    seen = set()
    new = []
    for request in requests:
        results = [event for event in message_events(request["body"]["messages"]) if not isinstance(event, str)]
        new.append([result for call_id, result in results if call_id not in seen])
        seen.update(call_id for call_id, _ in results)
    return new


def write_calls(request):
    for call in reply_calls(request.get("reply") or ""):
        args = arguments({"function": call})
        if call["name"] == "write" and isinstance(args.get("path"), str) and isinstance(args.get("content"), str):
            yield args["path"].strip(), args["content"]


def next_grade(requests, number):
    if requests[number].get("withheld") or number + 1 == len(requests):
        return "missing"
    grade = requests[number + 1]["observed"].get("check")
    return grade if grade in ("pass", "fail") else "missing"


def read_writes(requests):
    """Give each write of one run, with what the client showed before it and after it."""
    results = first_seen_results(requests)
    texts = [result.text for new in results for result in new]
    paths = [path for request in requests for path, _ in write_calls(request)]
    # The ending is optional in the pattern, so the search reads a long word only one time.
    words = re.findall(r"([\w-]+)(\.(?:py|[mc]?js)\b)?", "\n".join(texts + paths))
    names = {word for word, ending in words if ending}
    files = {}
    writes = []
    for number, request in enumerate(requests):
        for result in results[number]:
            if result.tool not in ("shell", "execute"):     # update_files() forgets each text after a command
                update_files(files, result)
        later = [(after, result.text) for after, new in enumerate(results[number + 1:], 1) for result in new]
        for path, text in write_calls(request):
            writes.append(Write(number, path, text, dict(files), names, next_grade(requests, number), later))
    return writes


def error_line(stderr):
    """Give the type and the line of the last error in an error text."""
    matches = list(ERROR_LINE.finditer(stderr))
    return (matches[-1][1].rpartition(".")[2], matches[-1][0]) if matches else ("", "")


def missing_module_class(module, names):
    if module.startswith((".", "/")) or PurePosixPath(module.split(".")[0]).stem in names:
        return MISSING_FILE
    return MISSING_DEPENDENCY


def is_in_other_file(stderr, line, names):
    missing_name = re.search(r"cannot import name .* from '([\w-]+)|does not provide an export", line)
    if missing_name:
        return missing_name[1] is None or missing_name[1] in names
    places = SANDBOX_FILE.findall(stderr)
    innermost = 0 if "Node.js v" in stderr else -1      # Node prints the innermost place first, Python last
    return bool(places) and not places[innermost].startswith("solution.")


def refusal_class(answer, names):
    """Give the first class of the report's list that applies to a refusal."""
    if answer["outcome"] != "completed":
        return TIME_LIMIT
    stderr = answer["stderr"]
    kind, line = error_line(stderr)
    if kind == "EOFError" or re.search(r"^usage:", stderr + "\n" + answer["stdout"], re.IGNORECASE | re.MULTILINE):
        return NO_INPUT
    module = MISSING_MODULE.search(line)
    if module:
        return missing_module_class(module[1] or module[2], names)
    if "attempted relative import" in line or kind == "FileNotFoundError" or "ENOENT" in line:
        return MISSING_FILE
    if RUNTIME_SIGN.search(line) or (kind == "KeyError" and "<frozen os>" in stderr):
        return WRONG_RUNTIME
    if is_in_other_file(stderr, line, names):
        return OTHER_FILE
    return FAULT if kind else NO_REASON


def requests_until_named(write, kind):
    """Count the requests until a client result holds the base name of the file and the error type."""
    name = PurePosixPath(write.path).name
    return next((after for after, text in write.later if kind and kind in text and name in text), None)


def run_record(write, answer):
    ms = answer["execution_time_ms"]
    if answer["success"]:
        return {"accepted": True, "class": None, "error": None, "named_after": None, "ms": ms}
    kind, _ = error_line(answer["stderr"])
    return {
        "accepted": False,
        "class": refusal_class(answer, write.names),
        "error": kind if hasattr(builtins, kind) else "other",    # no name from a private file
        "named_after": requests_until_named(write, kind),
        "ms": ms,
    }


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def record(set_name, run, write, answer):
    """Make the private record of one write: no text, only digests, classes and counts."""
    syntax = answer["syntax"]
    return {
        "set": set_name, "run": digest(run), "request": write.request, "path": digest(write.path),
        "text": digest(write.text), "language": LANGUAGES[PurePosixPath(write.path).suffix],
        "files": len(write.files), "grade": write.grade, "parse_error": answer["parse_error"],
        "valid": syntax["valid"], "checked": syntax["status"] == "checked", "syntax_ms": syntax["check_time_ms"],
        "syntax_named_after": (
            None if syntax["valid"] else requests_until_named(write, answer["parse_error"] or "SyntaxError")),
        "alone": run_record(write, answer["alone"]), "with_files": run_record(write, answer["with_files"]),
    }


def replay(sets, container, results):
    command = ["docker", "exec", "-i", container, "python3", "-W", "ignore", "-c", IN_CONTAINER]
    with results.open("x", encoding="utf-8") as out, subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as sandbox:
        for set_name, folder in sets:
            files = record_files(folder)
            joined = "".join(hashlib.sha256(path.read_bytes()).hexdigest() for path in files)
            runs = [(path.stem, read_writes(work_requests(path))) for path in files]
            other = sum(PurePosixPath(write.path).suffix not in LANGUAGES for _, writes in runs for write in writes)
            print(json.dumps({"set": set_name, "runs": len(files), "digest": hashlib.sha256(joined.encode()).hexdigest(),
                              "other_writes": other}), file=out, flush=True)
            for run, writes in runs:
                for write in writes:
                    language = LANGUAGES.get(PurePosixPath(write.path).suffix)
                    if not language:
                        continue
                    print(json.dumps({"code": write.text, "language": language, "path": write.path,
                                      "files": write.files}), file=sandbox.stdin, flush=True)
                    answer = json.loads(sandbox.stdout.readline())
                    print(json.dumps(record(set_name, run, write, answer)), file=out, flush=True)


def limits(rows, run):
    """Give the limits of the real faults and of the false refusals for the files that parse."""
    refused = [(row[run]["class"], row["grade"]) for row in rows if not row[run]["accepted"]]
    passed = sum(grade == "pass" for _, grade in refused)
    return {
        "real_low": sum(name == FAULT and grade == "fail" for name, grade in refused),
        "real_high": sum(name in (FAULT, *OPEN) and grade != "pass" for name, grade in refused),
        "false_low": passed,
        "false_high": passed + sum(name != FAULT and grade != "pass" for name, grade in refused),
    }


def decision(parsing, limit):
    """Apply the registered rule to its favorable and its unfavorable reading."""
    def earns_a_test(real, false):
        return real * 10 >= parsing and real > false

    if not earns_a_test(limit["real_high"], limit["false_low"]):
        return "the favorable reading fails: recommend B with a parse check"
    if earns_a_test(limit["real_low"], limit["false_high"]):
        return "the unfavorable reading passes: propose experiment V1 with the execution step on and off"
    return "only the favorable reading passes: the replay does not decide"


def show_group(title, rows):
    parsing = [row for row in rows if row["valid"]]
    print(f"\n{title}: {len(rows)} files, {len(rows) - len(parsing)} do not parse, {len(parsing)} parse"
          f" ({len({row['text'] for row in parsing})} different texts)")
    for name, part in (("do not parse", [row for row in rows if not row["valid"]]), ("parse", parsing)):
        print(f"  {name}, next hidden check:", dict(Counter(row["grade"] for row in part)))
    for run in ("with_files", "alone"):
        accepted = [row for row in parsing if row[run]["accepted"]]
        classes = Counter(row[run]["class"] for row in parsing if not row[run]["accepted"])
        limit = limits(parsing, run)
        print(f"  {run}: accepted {len(accepted)}, refused {len(parsing) - len(accepted)}")
        print("    accepted, next hidden check:", dict(Counter(row["grade"] for row in accepted)))
        for name in CLASSES:
            grades = Counter(row["grade"] for row in parsing if row[run]["class"] == name)
            print(f"    {name}: {classes[name]}", dict(grades) or "")
        print("    limits:", limit)
        print("    rule:", decision(len(parsing), limit))


def show_named(title, waits):
    named = [wait for wait in waits if wait is not None]
    print(f"{title}: {len(named)} of {len(waits)} named by a later client result; requests until it:",
          dict(sorted(Counter(named).items())))


def show_times(title, times):
    if times:
        print(f"{title}: median {statistics.median(times)} ms, longest {max(times)} ms")


def tables(path):
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    for line in lines:
        if "digest" in line:
            print(f"set {line['set']}: {line['runs']} runs, {line['other_writes']} writes of other languages,"
                  f" digest {line['digest']}")
    rows = [line for line in lines if "digest" not in line]
    show_group("All sets", rows)
    for field in ("set", "language"):
        for value in sorted({row[field] for row in rows}):
            show_group(f"{field} {value}", [row for row in rows if row[field] == value])
    parsing = [row for row in rows if row["valid"]]
    fault_rows = [row for row in parsing if row["with_files"]["class"] == FAULT and row["grade"] == "fail"]
    faults = [row["with_files"] for row in fault_rows]
    print("\nError types of the real faults (lower limit):", dict(Counter(run["error"] for run in faults)),
          "in", len({(row["set"], row["run"]) for row in fault_rows}), "runs")
    show_named("Files that do not parse", [row["syntax_named_after"] for row in rows if not row["valid"]])
    show_named("Real faults (lower limit)", [run["named_after"] for run in faults])
    print("Parser and route disagree:", sum(
        row["parse_error"] is not None and (row["parse_error"] == "") != row["valid"] for row in rows),
        "Route with no verdict:", sum(not row["checked"] for row in rows))
    show_times("/syntax-check", [row["syntax_ms"] for row in rows])
    show_times("/execute with files, files that parse", [row["with_files"]["ms"] for row in parsing])


def self_check():
    call = {"index": 0, "id": "w1", "function": {
        "name": "write", "arguments": json.dumps({"path": "kettle.py", "content": "boil()"})}}
    reply = "data: " + json.dumps({"choices": [{"delta": {"tool_calls": [call]}}]})
    start = [{"role": "user", "content": "Make tea."},
             {"role": "assistant", "tool_calls": [{"id": "r1", "function": {
                 "name": "read", "arguments": '{"path": "cup.py"}'}}]},
             {"role": "tool", "tool_call_id": "r1", "content": "Read file cup.py, lines 1-1\n1: size = 2"}]
    after = start + [{"role": "assistant", "tool_calls": [call]},
                     {"role": "tool", "tool_call_id": "w1", "content": "NameError in kettle.py"}]
    requests = [{"body": {"messages": start}, "reply": reply, "observed": {"check": "fail"}},
                {"body": {"messages": after}, "reply": "", "observed": {"check": "pass"}}]
    [write] = read_writes(requests)
    assert (write.path, write.text, write.files) == ("kettle.py", "boil()", {"cup.py": "size = 2"})
    assert write.grade == "pass"
    assert write.names == {"kettle", "cup"}
    assert requests_until_named(write, "NameError") == 1
    assert requests_until_named(write, "TypeError") is None
    requests[0]["withheld"] = True
    assert next_grade(requests, 0) == "missing"
    assert next_grade(requests, 1) == "missing"

    frame = 'Traceback (most recent call last):\n  File "/tmp/sandbox/tmp1/solution.py", line 1, in <module>\n'
    other_frame = '  File "/tmp/sandbox/tmp1/cup.py", line 4, in fill\n'
    for stderr, expected in (
            (frame + "EOFError: EOF when reading a line", NO_INPUT),
            ("usage: solution.py [-h] size", NO_INPUT),
            (frame + "ModuleNotFoundError: No module named 'cup'", MISSING_FILE),
            (frame + "FileNotFoundError: [Errno 2] No such file or directory: 'tea.txt'", MISSING_FILE),
            (frame + "ModuleNotFoundError: No module named 'numpy'", MISSING_DEPENDENCY),
            ("Error: Cannot find module './cup'", MISSING_FILE),
            ("ReferenceError: document is not defined", WRONG_RUNTIME),
            (frame + "ModuleNotFoundError: No module named '_tkinter'", WRONG_RUNTIME),
            (frame + "ImportError: cannot import name 'lid' from 'cup' (/tmp/sandbox/tmp1/cup.py)", OTHER_FILE),
            (frame + "ImportError: cannot import name 'lid' from 'math' (unknown location)", FAULT),
            (frame + other_frame + "TypeError: fill() takes 0 positional arguments", OTHER_FILE),
            (frame + "NameError: name 'boil' is not defined", FAULT),
            ("the kettle is empty", NO_REASON)):
        answer = {"outcome": "completed", "stderr": stderr, "stdout": ""}
        assert refusal_class(answer, write.names) == expected, stderr
    assert refusal_class({"outcome": "timed_out", "stderr": "", "stdout": ""}, set()) == TIME_LIMIT

    with tempfile.TemporaryDirectory() as folder:
        stored = Path(folder) / "requests" / "run.jsonl"
        stored.parent.mkdir()
        stored.write_text("".join(json.dumps({"kind": "work", **request}) + "\n" for request in requests))
        assert len(read_writes(work_requests(record_files(Path(folder))[0]))) == 1

    def refused(name, grade):
        return {"grade": grade, "with_files": {"accepted": False, "class": name}}

    rows = [refused(FAULT, "fail"), refused(FAULT, "pass"), refused(MISSING_DEPENDENCY, "fail"),
            refused(MISSING_FILE, "fail")]
    assert limits(rows, "with_files") == {"real_low": 1, "real_high": 2, "false_low": 1, "false_high": 3}
    assert decision(100, {"real_low": 1, "real_high": 9, "false_low": 1, "false_high": 3}).startswith("the favorable")
    assert decision(100, {"real_low": 12, "real_high": 14, "false_low": 1, "false_high": 3}).startswith("the unfav")
    assert decision(100, {"real_low": 1, "real_high": 14, "false_low": 1, "false_high": 3}).startswith("only")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sets", nargs="*", metavar="NAME=FOLDER", help="a name and a record folder")
    parser.add_argument("--container", help="the running sandbox container")
    parser.add_argument("--results", type=Path, help="the private result file that the replay makes")
    parser.add_argument("--tables", type=Path, help="print the counts of a private result file")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
    elif args.tables:
        tables(args.tables)
    elif args.sets and args.container and args.results:
        sets = [(name, Path(folder)) for name, _, folder in (item.partition("=") for item in args.sets)]
        replay(sets, args.container, args.results)
        tables(args.results)
    else:
        parser.error("give --container, --results and one or more sets")


if __name__ == "__main__":
    main()
