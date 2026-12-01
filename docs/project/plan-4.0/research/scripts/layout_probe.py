"""Throwaway probe: why does the growing layout lose names, and does a mixed layout get them back?"""
import load_sessions
import recall_cap as C
from cache_and_path import ORDER, median, packet_text, report, score

CAP = 8096 * 4
STABLE, TAIL = ["users", "old", "files"], ["state", "recent"]


def lines_of(row, keys):
    return "\n".join(row["no map"]["texts"][key] for key in keys).split("\n")


CONTEXT = 0     # lines around a new line that go with it, so that a changed region stays in one piece


def new_lines(wanted, present):
    flags, last_was_new = [], False
    for line in wanted:
        last_was_new = last_was_new if len(line) < 12 else line not in present
        flags.append(last_was_new)
    return [line for i, line in enumerate(wanted) if any(flags[max(0, i - CONTEXT):i + CONTEXT + 1])]


def size(lines):
    return sum(len(line) + 1 for line in lines)


def mixed(full, small, tail_cap):
    """The stable part only grows. The tail (state and recent regions, cut to tail_cap) is built new in each turn."""
    rows, texts, evaluated, rebuilds = [], [], [], 0
    for session, session_small in zip(full, small):
        stable = []
        for row, row_small in zip(session, session_small):
            tail = "\n".join(row["no map"]["texts"][key] for key in TAIL)[-tail_cap:].split("\n")
            new = new_lines(lines_of(row, STABLE), set(stable))
            if size(stable + new) + size(tail) > CAP:
                stable, cost, rebuilds = lines_of(row_small, STABLE), size(lines_of(row_small, STABLE)), rebuilds + 1
            else:
                stable, cost = stable + new, size(new)
            rows.append(row); texts.append("\n".join(stable + tail)); evaluated.append((cost + size(tail)) // 4)
    report(f"mixed, tail {tail_cap // 4} tokens", rows, texts, evaluated, rebuilds)


def missed(full, small):
    """Which names does the pure growing layout miss that the new-built packet has?"""
    for session, session_small in zip(full, small):
        packet = []
        for row, row_small in zip(session, session_small):
            wanted = packet_text(row_small).split("\n")
            new = new_lines(wanted, set(packet))
            packet = wanted if size(packet + new) > CAP else packet + new
            text, fresh = "\n".join(packet), packet_text(row)
            lost = [name for name in row["names"] if name in fresh and name not in text]
            lost_anchor = [a[:50] for a in row["anchors"] if a in fresh and a not in text]
            gained = [name for name in row["names"] if name not in fresh and name in text]
            if lost or lost_anchor or gained:
                print("  turn", row["turn"], "lost", lost, "lost anchors", len(lost_anchor), "gained", gained,
                      "| in the small new-built packet:", [name in packet_text(row_small) for name in lost])


if __name__ == "__main__":
    sessions = [events for _, events in load_sessions.all_sessions()]
    C.VARIANTS = {"no map": C.VARIANTS["no map"]}
    C.CAP = CAP
    full = [C.replay(events) for events in sessions]
    rows = [row for session in full for row in session]
    for key in ORDER:
        sizes = [row["no map"]["parts"][key] for row in rows]
        print(f"part {key}: median {median(sizes)}, 90th {median(sizes, 0.9)}, largest {max(sizes)}")
    C.CAP = int(CAP * 0.75)
    small = [C.replay(events) for events in sessions]
    small_rows = [row for session in small for row in session]
    print("new-built at 75 % of the cap:", score(small_rows, [packet_text(row) for row in small_rows]))
    missed(full, small)
    for context in (0, 3, 8):
        globals()["CONTEXT"] = context
        print("lines of context:", context)
        mixed(full, small, 2000 * 4)
