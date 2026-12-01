"""Sweep of the cap with the frozen arm "+ small" of recall_cap.py. The method does not change, only the cap."""
import load_sessions
import recall_cap as C

ARM = "+ small"
frozen = {ARM: C.VARIANTS[ARM]}
C.VARIANTS.clear()
C.VARIANTS.update(frozen)
sessions = list(load_sessions.all_sessions())
for tokens in (8096, 10000, 12000, 16000):       # below 8,096 the fixed parts alone can be larger than the cap
    C.CAP = tokens * 4
    rows = [row for _, events in sessions for row in C.replay(events)]
    names = sum(len(row["names"]) for row in rows)
    found = sum(1 for row in rows for name in row["names"] if name in row[ARM]["content"])
    complete = sum(all(name in row[ARM]["content"] for name in row["names"]) for row in rows)
    anchors = sum(1 for row in rows for anchor in row["anchors"] if anchor in row[ARM]["content"])
    sizes = sorted(row[ARM]["size"] for row in rows)
    print(f"cap {tokens:6}  names {found / names:.3f}  outputs {complete}/{len(rows)}  anchors {anchors}/38"
          f"  tokens: median {sizes[len(sizes) // 2]}  p90 {sizes[len(sizes) * 9 // 10]}  largest {sizes[-1]}"
          f"  at or below 8,096: {sum(size <= 8096 for size in sizes)}/{len(sizes)}")
