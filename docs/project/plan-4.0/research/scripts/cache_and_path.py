"""Two CPU measures on the stored personal-model sessions.

1. Prompt-cache reuse of the capped packet. The engine reuses only the start of the prompt that is equal,
   byte for byte, to the prompt of the request before. So the cost of a turn is the tokens after the first change.
2. Next-step hint. Can a table of paths (counts of "tool after the last two tools") tell the next tool?
   Each session is tested with a table built from the other sessions.
"""
import os
from collections import Counter

import load_sessions
import recall_cap as C
import recall_replay as R

ORDER = ["users", "old", "state", "files", "recent"]      # the order of the turn packet in Part 3b, section 3b.7


def common_prefix(a, b):
    return len(os.path.commonprefix([a, b]))


def median(values, share=0.5):
    values = sorted(values)
    return values[min(int(len(values) * share), len(values) - 1)]


def packet_text(row):
    return "\n".join(row["no map"]["texts"][key] for key in ORDER)


def score(rows, texts):
    names = sum(len(row["names"]) for row in rows)
    found = sum(name in text for row, text in zip(rows, texts) for name in row["names"])
    complete = sum(all(name in text for name in row["names"]) for row, text in zip(rows, texts))
    anchors = sum(len(row["anchors"]) for row in rows)
    anchor_hits = sum(anchor in text for row, text in zip(rows, texts) for anchor in row["anchors"])
    return f"names {found / names:.3f}, outputs complete {complete}/{len(rows)}, anchors {anchor_hits}/{anchors}"


def report(label, rows, texts, evaluated, rebuilds=None):
    sizes = [len(text) // 4 for text in texts]
    print(f"{label}: {score(rows, texts)}; size median {median(sizes)}, largest {max(sizes)}; "
          f"tokens to evaluate in a turn: median {median(evaluated)}, 90th {median(evaluated, 0.9)}, largest {max(evaluated)}"
          + (f"; rebuilds {rebuilds} in {len(rows)} outputs" if rebuilds is not None else ""))


def cache_reuse(sessions, low_share):
    """Three layouts. 'rebuilt': the packet is built new in each turn. 'append': new lines go to the end of the
    packet of the turn before; when the packet is above the cap, it is built new at low_share of the cap."""
    C.VARIANTS = {"no map": C.VARIANTS["no map"]}
    C.CAP = 8096 * 4
    full = [C.replay(events) for events in sessions]
    C.CAP = int(8096 * 4 * low_share)
    small = [C.replay(events) for events in sessions]
    C.CAP = 8096 * 4

    rows, texts, evaluated, transcript = [], [], [], []
    for session in full:
        before, before_full = "", 0
        for row in session:
            text = packet_text(row)
            rows.append(row); texts.append(text)
            evaluated.append((len(text) - common_prefix(before, text)) // 4)
            transcript.append(row["full"] - before_full)
            before, before_full = text, row["full"]
    print(f"growing transcript: new tokens in a turn: median {median(transcript)}, 90th {median(transcript, 0.9)}, largest {max(transcript)}")
    report("rebuilt in each turn, order of Part 3b", rows, texts, evaluated)

    rows, texts, evaluated, rebuilds = [], [], [], 0
    for session in small:
        packet, present = [], set()
        for row in session:
            wanted = packet_text(row).split("\n")
            new, last_was_new = [], False
            for line in wanted:
                # A short line ("}", "else:") is not a key. It goes with the new line before it.
                is_new = last_was_new if len(line) < 12 else line not in present
                if is_new:
                    new.append(line)
                last_was_new = is_new
            if sum(len(line) + 1 for line in packet + new) > 8096 * 4:
                packet, cost, rebuilds = wanted, sum(len(line) + 1 for line in wanted), rebuilds + 1
            else:
                packet, cost = packet + new, sum(len(line) + 1 for line in new)
            present = set(packet)
            rows.append(row); texts.append("\n".join(packet)); evaluated.append(cost // 4)
    report(f"append, rebuild at {low_share:.0%} of the cap", rows, texts, evaluated, rebuilds)


def tool_sequences(sessions):
    out = []
    for events in sessions:
        tools = [call_item["tool"] for kind, payload in events if kind != "user"
                 for call_item in (R.make_item(0, 0, call) for call in payload) if call_item["tool"] != "text"]
        out.append(tools)
    return out


def next_tool(sequences):
    hit1 = hit2 = base = total = 0
    for held in range(len(sequences)):
        pair, single, every = Counter(), Counter(), Counter()
        for number, tools in enumerate(sequences):
            if number == held:
                continue
            for i, tool in enumerate(tools):
                every[tool] += 1
                if i >= 1:
                    single[(tools[i - 1], tool)] += 1
                if i >= 2:
                    pair[(tools[i - 2], tools[i - 1], tool)] += 1
        tools = sequences[held]
        for i in range(2, len(tools)):
            ranked = Counter({t: n for (a, b, t), n in pair.items() if (a, b) == (tools[i - 2], tools[i - 1])})
            if not ranked:
                ranked = Counter({t: n for (a, t), n in single.items() if a == tools[i - 1]}) or every
            best = [t for t, _ in ranked.most_common(2)]
            hit1 += tools[i] == best[0]
            hit2 += tools[i] in best
            base += bool(every) and tools[i] == every.most_common(1)[0][0]
            total += 1
    print(f"next tool, {total} steps in {len(sequences)} sessions: path table top-1 {hit1 / total:.3f}, top-2 {hit2 / total:.3f}; "
          f"most frequent tool {base / total:.3f}")
    print("tools:", Counter(t for s in sequences for t in s).most_common(8))


if __name__ == "__main__":
    sessions = [events for _, events in load_sessions.all_sessions()]
    for low_share in (0.5, 0.6, 0.75):
        cache_reuse(sessions, low_share)
    next_tool(tool_sequences(sessions))
