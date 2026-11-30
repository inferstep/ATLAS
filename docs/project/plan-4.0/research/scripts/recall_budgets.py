"""Run the replay with smaller budgets, to see where the recall starts to fall."""
import recall_replay as R
from load_sessions import all_sessions

sessions = list(all_sessions())
base = (R.PART4, R.PART7, R.RESULT)
print("budget  K  arm        names  turns_complete  median_tokens  largest_tokens")
for share in (1, 0.5, 0.25, 0.125):
    for k in (4, 2):
        R.PART4, R.PART7, R.RESULT, R.K = int(base[0] * share), int(base[1] * share), int(base[2] * share), k
        rows = [row for _, events in sessions for row in R.replay(events)]
        names = sum(len(demand) for demand, _, _ in rows)
        for arm in ("recency", "rank only", "+excerpts"):
            hits = sum(len(found[arm]) for _, found, _ in rows)
            complete = sum(found[arm] == demand for demand, found, _ in rows)
            sizes = sorted(size[arm] // 4 for _, _, size in rows)
            print(f"{share:<6}  {k}  {arm:10} {hits / names:.3f}  {complete}/{len(rows)}  {sizes[len(sizes) // 2]}  {sizes[-1]}")
