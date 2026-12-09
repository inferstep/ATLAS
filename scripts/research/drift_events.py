"""Find the drift events in Phase 0 run records and compare the delivery of the runs with and without one.

This is experiment R1 of the ATLAS 4.0 plan. docs/reports/4.0/drift-event-replay.md has the definitions.

Usage: python3 drift_events.py --self-check
       python3 drift_events.py ARM_A_FOLDER ARM_B_FOLDER ARM_C_FOLDER
"""
from collections import Counter
import json
import math
from pathlib import Path
import posixpath
import re
import shlex
from statistics import NormalDist
import sys

from client_results import add_calls, arguments, reply_messages, work_requests
from phase0_recall_events import tool_result, user_messages

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from phase0_compare import delivered
from report import wilson

IN_SESSION = "in session"
CLASSES = ("in task", IN_SESSION, "discovered", "new")
NO_TARGET = "no target"
NO_RESULT = "calls with no recorded result"
DRIFT_EVENTS = "drift events"
REQUESTS_IN_EVENT = 3
Z_90 = NormalDist().inv_cdf(0.95)   # two-sided 90 % interval
Z_80 = NormalDist().inv_cdf(0.90)   # two-sided 80 % interval


def shell_words(command):
    """The words of a shell command that are no option and no operator."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:   # shlex cannot split a command with an open quote
        words = command.split()
    return [word for word in words if not word.startswith("-") and word.strip("();<>|&")]


def targets(call, paths_only=False):
    """The targets of one tool call. A target is the tuple of the texts that match it."""
    tool = call["function"]["name"]
    given = arguments(call)
    paths = [given.get("path")] if tool in ("read", "write", "edit", "grep", "glob") else []
    words = []
    if tool in ("grep", "glob"):
        words = [given.get("pattern"), given.get("include")]
    if tool == "shell" and isinstance(given.get("command"), str):
        words = shell_words(given["command"])
    found = []
    for path in paths:
        if isinstance(path, str) and path.strip():
            normal = posixpath.normpath(path)
            found.append((normal, posixpath.basename(normal)))
    for word in [] if paths_only else words:
        if isinstance(word, str) and word.strip():
            found.append((word,))
    return found


def holds(text, target):
    """True when the text has one of the texts of the target as a whole word."""
    return any(
        form in text and re.search(r"(?<!\w)" + re.escape(form) + r"(?!\w)", text)
        for form in target
    )


def target_class(target, task, session, results):
    for name, text in zip(CLASSES, (task, session, results)):
        if holds(text, target):
            return name
    return "new"


def request_calls(request):
    calls = {}
    for choice, message in reply_messages(request["reply"]):
        add_calls(choice, message, calls)
    return list(calls.values())


def call_result(call, later, counts):
    """The result of a call in the next work request. A call with no result has an empty result."""
    text = tool_result(later[0]["body"]["messages"], call["id"]) if later else None
    if text is None:
        counts[NO_RESULT] += 1
        return ""
    return text


def request_classes(request, later, texts, counts, paths_only):
    """The class of each target of one request, and the target text and the result text that the request adds.
    `texts` has the task text, the session text and the result text before this request."""
    classes = []
    used = results = ""
    for call in request_calls(request):
        found = targets(call, paths_only)
        of_call = [target_class(target, *texts) for target in found]
        counts[min(of_call, key=CLASSES.index) if of_call else NO_TARGET] += 1
        classes += of_call
        used += "".join(f"\n{target[0]}" for target in found)
        results += "\n" + call_result(call, later, counts)
    return classes, used, results


def run_counts(work, paths_only=False):
    """For one run: the drift events, the calls in each class and the calls with no recorded result."""
    counts = Counter()
    seen = Counter()
    task = session = results = ""
    in_sequence = 0
    for position, request in enumerate(work):
        for _, text in user_messages(request["body"]["messages"], seen):
            # A user message starts a task. The text of the task before it is now session text.
            session += f"\n{task}\n{results}"
            task, results, in_sequence = text, "", 0
        if request.get("refused") or request.get("withheld"):
            continue   # the client did not get a reply, as in the shared loader
        classes, used, new_results = request_classes(
            request, work[position + 1:], (task, session, results), counts, paths_only)
        session += used
        results += new_results
        in_sequence = in_sequence + 1 if classes and set(classes) == {"new"} else 0
        if in_sequence == REQUESTS_IN_EVENT:
            counts[DRIFT_EVENTS] += 1
            in_sequence = 0
    return counts


def lower_bound(delivered_without, runs_without, delivered_with, runs_with, z):
    """The lower Newcombe bound of: the delivery share with no drift event minus the share with one."""
    without = delivered_without / runs_without
    with_event = delivered_with / runs_with
    low_without = wilson(delivered_without, runs_without, z)[0]
    high_with = wilson(delivered_with, runs_with, z)[1]
    return without - with_event - math.hypot(without - low_without, high_with - with_event)


def table_row(name, runs):
    """One row of the delivery table. `runs` has (the run has a drift event, the run is delivered) for each run."""
    runs_with = sum(event for event, _ in runs)
    delivered_with = sum(event and ok for event, ok in runs)
    runs_without = len(runs) - runs_with
    delivered_without = sum(ok and not event for event, ok in runs)
    not_delivered = sum(not ok for _, ok in runs)
    cells = [name, len(runs), runs_with, delivered_with, runs_without, delivered_without]
    if runs_with and runs_without:
        counts = delivered_without, runs_without, delivered_with, runs_with
        difference = delivered_without / runs_without - delivered_with / runs_with
        cells += [f"{difference:+.3f}", f"{lower_bound(*counts, Z_90):+.3f}", f"{lower_bound(*counts, Z_80):+.3f}"]
    else:
        cells += ["none"] * 3
    share = f"{(runs_with - delivered_with) / not_delivered:.3f}" if not_delivered else "none"
    cells += [not_delivered, runs_with - delivered_with, share]
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def print_tables(folders):
    runs = {}        # the name of a table row -> (drift event, delivered) for each run
    calls = Counter()
    for folder in folders:
        with (folder / "runs.jsonl").open(encoding="utf-8") as rows:
            for line in rows:
                row = json.loads(line)
                work = work_requests(folder / row["requests_file"])
                counts = run_counts(work)
                calls += counts
                for name in ("all runs", f"arm {row['arm']}"):
                    runs.setdefault(name, []).append((counts[DRIFT_EVENTS] > 0, delivered(row)))
                paths = run_counts(work, paths_only=True)
                runs.setdefault("all runs, path targets only", []).append((paths[DRIFT_EVENTS] > 0, delivered(row)))
    print("| Runs | All | With event | Delivered | No event | Delivered | Difference | 90 % lower | 80 % lower "
          "| Not delivered | With event | Share |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name in sorted(runs, key=lambda name: (name.endswith("only"), name)):
        print(table_row(name, runs[name]))
    print()
    print("| Count of the main rule | Number |")
    print("|---|---|")
    for name in CLASSES + (NO_TARGET, NO_RESULT, DRIFT_EVENTS):
        print(f"| {name} | {calls[name]} |")


def self_check():
    def request(messages, tool="", call_id="", **given):
        """One work request. With a tool, the reply is one call; with no tool, it is plain text."""
        call = {"id": call_id, "function": {"name": tool, "arguments": json.dumps(given)}}
        message = {"tool_calls": [call]} if tool else {"content": "Done."}
        return {"body": {"messages": messages}, "reply": json.dumps({"choices": [{"message": message}]})}

    def result(call_id, text):
        return {"role": "tool", "tool_call_id": call_id, "content": text}

    user = {"role": "user", "content": "Fix parse_row in src/rows.py."}
    next_user = {"role": "user", "content": "Now write the notes."}

    # Three requests in sequence with only `new` targets are one drift event.
    # The last call has no result: the script counts it and does not stop.
    drift = [
        request([user], "read", "c1", path="a.txt"),
        request([user, result("c1", "one")], "read", "c2", path="b.txt"),
        request([user, result("c2", "two")], "shell", "c3", command="wc -l c.txt"),
    ]
    assert run_counts(drift) == Counter({"new": 3, DRIFT_EVENTS: 1, NO_RESULT: 1})
    # After an event the count starts again: six requests are two events, five are one.
    more = [request([user], "read", path=name) for name in ("d.txt", "e.txt", "f.txt")]
    assert run_counts(drift + more)[DRIFT_EVENTS] == 2
    assert run_counts(drift + more[:2])[DRIFT_EVENTS] == 1
    # With path targets only, the shell call has no target and ends the sequence.
    assert run_counts(drift, paths_only=True) == Counter({"new": 2, NO_TARGET: 1, NO_RESULT: 1})

    # A target from the user message, from an earlier call or from a tool result is not `new`.
    known = [
        request([user], "read", "k1", path="./src/rows.py"),                              # in task
        request([user, result("k1", "import helpers.py")], "shell", "k2", command="cat a.txt"),   # new
        request([user, result("k2", "one")], "shell", "k3", command="cat b.txt | head"),  # in session: cat
        request([user, result("k3", "two")], "edit", "k4", path="lib/helpers.py"),        # discovered
        request([user, result("k4", "ok")], "grep", "k5", pattern="parse_row", include="*.c"),   # in task
    ]
    assert run_counts(known) == Counter(
        {"in task": 2, "new": 1, IN_SESSION: 1, "discovered": 1, NO_RESULT: 1})
    # A target from an earlier task is in session.
    two_tasks = [request([user]), request([user, next_user], "write", "t1", path="src/rows.py")]
    assert run_counts(two_tasks) == Counter({IN_SESSION: 1, NO_RESULT: 1})

    # A plain-text reply ends a sequence: two requests come before it and one comes after it.
    assert run_counts(drift[:2] + more[:1])[DRIFT_EVENTS] == 1
    assert run_counts(drift[:2] + [request([user])] + more[:1])[DRIFT_EVENTS] == 0
    # A user message ends a sequence.
    after_user = request([user, next_user], "read", path="d.txt")
    assert run_counts(drift[:2] + [after_user])[DRIFT_EVENTS] == 0
    # A request that the client got no reply for is left out.
    assert run_counts(drift[:2] + [dict(drift[2], withheld=True)])[DRIFT_EVENTS] == 0

    assert shell_words("cd src && ls -la | grep 'a b' > out.txt") == ["cd", "src", "ls", "grep", "a b", "out.txt"]
    assert shell_words("echo 'open quote") == ["echo", "'open", "quote"]

    # Delivery 8 of 10 with no event and 2 of 10 with one: the difference is 0.6.
    counts = 8, 10, 2, 10
    assert 0.23 < lower_bound(*counts, Z_90) < lower_bound(*counts, Z_80) < 0.6
    runs = [(False, True)] * 8 + [(False, False)] * 2 + [(True, True)] * 2 + [(True, False)] * 8
    assert table_row("all", runs).startswith("| all | 20 | 10 | 2 | 10 | 8 | +0.600 | +0.2")
    assert table_row("all", runs).endswith("| 10 | 8 | 0.800 |")
    assert table_row("all", runs[:10]).count("none") == 3


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        self_check()
        print("Drift event self-check passed")
    elif len(sys.argv) == 4:
        print_tables([Path(folder) for folder in sys.argv[1:]])
    else:
        sys.exit(__doc__)
