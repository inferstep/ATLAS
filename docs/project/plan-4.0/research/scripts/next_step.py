"""Next-step hint, second test on a CPU. Can a table tell the KIND of the next step, and does it know when it is sure?

Changes from the first test (cache_and_path.py):
1. The answer is the kind of the step (run, change, look, web), not the tool name. `shell` and `bash` are one kind.
2. The state holds the result of the last step (failed or not) and "a file changed after the last run".
3. The table gives a hint only when it is sure: the share of its first answer is at or above a threshold.
Each session is tested with a table built from the other sessions.
"""
from collections import Counter

import load_sessions

KIND = {"shell": "run", "bash": "run", "edit": "change", "write": "change", "read": "look", "grep": "look",
        "glob": "look", "list": "look", "websearch": "web", "webfetch": "web"}


def steps_of(events):
    """One (state, kind) pair for each tool call. The state is what ATLAS knows before the call."""
    steps, before, last, changed_after_run = [], "start", "start", False
    for kind, payload in events:
        if kind == "user":
            before, last = last, "user"
            continue
        for call in payload:
            if call["tool"] == "text":
                continue
            now = KIND.get(call["tool"], "other")
            steps.append(((before, last, changed_after_run), now))
            changed_after_run = now == "change" or (changed_after_run and now != "run")
            before, last = last, now + ("-failed" if call["failed"] else "")
    return steps


def table_of(sessions):
    """Counts for the full state, for the last step alone, and for no state (the back-off order)."""
    full, short, every = {}, {}, Counter()
    for steps in sessions:
        for (before, last, changed), now in steps:
            full.setdefault((before, last, changed), Counter())[now] += 1
            short.setdefault(last, Counter())[now] += 1
            every[now] += 1
    return full, short, every


def answer(table, state, least=5):
    """The first answer and its share. A count needs `least` examples, or the next smaller state answers."""
    full, short, every = table
    for counts in (full.get(state), short.get(state[1]), every):
        if counts and sum(counts.values()) >= least:
            kind, n = counts.most_common(1)[0]
            return kind, n / sum(counts.values())
    return None, 0.0


def test(sessions):
    results = []                                     # (share, correct, most-frequent-kind correct)
    for held, steps in enumerate(sessions):
        table = table_of(sessions[:held] + sessions[held + 1:])
        usual = table[2].most_common(1)[0][0]
        for state, now in steps:
            kind, share = answer(table, state)
            results.append((share, kind == now, usual == now))
    total = len(results)
    print(f"{total} steps in {len(sessions)} sessions. Kinds:", Counter(now for steps in sessions for _, now in steps).most_common())
    print(f"the most frequent kind: {sum(r[2] for r in results) / total:.3f}")
    print(f"the table, each step: {sum(r[1] for r in results) / total:.3f}")
    for threshold in (0.5, 0.6, 0.7, 0.8):
        sure = [r for r in results if r[0] >= threshold]
        if sure:
            print(f"the table, only when its share is {threshold:.0%} or more: a hint in {len(sure)} of {total} steps "
                  f"({len(sure) / total:.0%}), correct {sum(r[1] for r in sure) / len(sure):.3f}")
    after_fail = [(s, n) for steps in sessions for s, n in steps if s[1].endswith("-failed")]
    print("after a failed step:", Counter(n for _, n in after_fail).most_common())
    stale = [(s, n) for steps in sessions for s, n in steps if s[2]]
    print("when a file changed after the last run:", Counter(n for _, n in stale).most_common())


def test_online(sessions, weight):
    """The table also learns from the earlier steps of the session under test. Each of those steps counts `weight` times."""
    results = []
    for held, steps in enumerate(sessions):
        table = table_of(sessions[:held] + sessions[held + 1:]) if weight < 99 else ({}, {}, Counter())
        for state, now in steps:
            kind, share = answer(table, state, least=5 if weight < 99 else 2)
            results.append((share, kind == now))
            add = weight if weight < 99 else 1
            table[0].setdefault(state, Counter())[now] += add
            table[1].setdefault(state[1], Counter())[now] += add
            table[2][now] += add
    total = len(results)
    sure = [r for r in results if r[0] >= 0.7]
    label = "this session only" if weight >= 99 else f"other sessions, and this session with weight {weight}"
    print(f"online table ({label}): each step {sum(r[1] for r in results) / total:.3f}; "
          f"when 70% sure: a hint in {len(sure)} of {total} steps, correct {sum(r[1] for r in sure) / max(len(sure), 1):.3f}")


if __name__ == "__main__":
    sessions = [steps_of(events) for _, events in load_sessions.all_sessions()]
    test(sessions)
    for weight in (1, 3, 99):
        test_online(sessions, weight)
    print("steps for each session:", [len(steps) for steps in sessions])
