"""Predict the next tool kind from earlier steps in the same session."""
import argparse
from collections import Counter, defaultdict
import hashlib
from pathlib import Path

from client_results import Result, record_files, succeeded, transcript_events, work_requests


KINDS = {
    "shell": "run", "bash": "run", "edit": "change", "write": "change",
    "read": "look", "grep": "look", "glob": "look", "list": "look",
    "websearch": "web", "webfetch": "web",
}
BASELINE_ANSWERS = "baseline answers"
BASELINE_CORRECT = "baseline correct"


def next_hint(levels):
    for counts in levels:
        examples = sum(counts.values())
        if examples >= 2:
            first, votes = counts.most_common(1)[0]
            return first if 10 * votes >= 7 * examples else None
    return None


def replay(events):
    full, short, every = defaultdict(Counter), defaultdict(Counter), Counter()
    totals = Counter()
    before, last, changed = "start", "start", False
    for event in events:
        if isinstance(event, str):
            before, last = last, "user"
            continue
        kind = KINDS.get(event.tool, "other")
        levels = full[before, last, changed], short[last], every
        if every:
            totals[BASELINE_ANSWERS] += 1
            totals[BASELINE_CORRECT] += every.most_common(1)[0][0] == kind
        hint = next_hint(levels)
        if hint is not None:
            totals["hints"] += 1
            totals["correct"] += hint == kind
        for counts in levels:
            counts[kind] += 1
        totals["steps"] += 1
        totals[kind] += 1
        changed = kind == "change" or (changed and kind != "run")
        before, last = last, kind if succeeded(event.tool, event.text) else kind + "-failed"
    return totals


def self_check():
    look = Result("read", {}, "ok")
    run = Result("shell", {}, "ok")
    counts = replay(["user", look, look, look, run, run])
    assert counts["steps"] == 5
    assert counts["look"] == 3
    assert counts["run"] == 2
    assert counts["hints"] == 3
    assert counts["correct"] == 1
    assert counts[BASELINE_CORRECT] == 2
    assert counts[BASELINE_ANSWERS] == 4
    assert replay([look])["hints"] == 0
    assert replay(["user"])["steps"] == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    if args.self_check:
        self_check()
        return
    if not args.folder:
        parser.error("give a record folder")
    files = record_files(args.folder)
    totals = Counter()
    work = 0
    for path in files:
        requests = work_requests(path)
        work += len(requests)
        totals.update(replay(transcript_events(requests)))
    print("sessions", len(files), "work requests", work, "steps", totals["steps"])
    for kind in ("run", "change", "look", "web", "other"):
        print(kind, totals[kind])
    for name, denom in (("hints", "steps"), ("correct", "hints"), (BASELINE_CORRECT, "steps"),
                        (BASELINE_CORRECT, BASELINE_ANSWERS)):
        hits, total = totals[name], totals[denom]
        share = f"{hits / total:.2%}" if total else "undefined"
        print(f"{name}: {hits} of {total} {denom} ({share})")
    for path in files:
        print(hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
