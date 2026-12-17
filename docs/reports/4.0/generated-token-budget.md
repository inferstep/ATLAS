# Is the number of generated tokens a fair budget?

Date 2026-12-17. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored runs, made after the results of the runs were known.**
It is not a registered test. It changes no registered rule, no threshold and no published result.

## The question

Isaac decided on 2026-12-17 that new experiments use the number of generated tokens as their primary inference budget.
The decision has a condition. Two configurations that generate the same number of tokens must also use about the same GPU time.
This page checks the condition on stored runs.

## Terms

- A **run** is one task with one seed in one configuration. A **round** is a set of runs that one registration planned.
- A **configuration** is one arm of a round: the bare engine, or the ATLAS endpoint with its switch positions.
- A **call** is one request that the harness passed on to the model. All calls count, also the calls for the title of a session.
  The rule is the same for all configurations: a stored request is a call when its record has a `call` number.
  A client request that the endpoint answers has no such number. Only the calls of the endpoint to the engine have one.
- **Prompt tokens** are the tokens of the full prompt. **Cached** prompt tokens come from the cache of the engine.
  **Processed** prompt tokens are the other prompt tokens. The engine must calculate them.
- **Prompt seconds** and **generation seconds** are the two times that the engine gives in its reply (`prompt_ms` and `predicted_ms`).
- **GPU seconds** are the sum of the prompt seconds and the generation seconds.
- The **cost** is the GPU seconds for each 1,000 generated tokens.
  The **generation cost** is the generation seconds for each 1,000 generated tokens.
- The **ratio** of a pair is the value of the second configuration divided by the value of the first configuration.

A call whose reply has no engine times adds nothing to the sums. The page gives the number of these calls.

## The rule

The rule was written before the script read a record.

| Verdict | Condition |
| --- | --- |
| FAIR | The ratio of the cost is from 0.95 to 1.05. |
| FAIR WITH THE GUARD | The ratio of the cost is outside 0.95 to 1.05, but the ratio of the generation cost is inside. The difference then comes from the prompts. |
| NOT FAIR | The ratio of the generation cost is also outside 0.95 to 1.05. |

- Each pair gets one verdict, from the sums over all its runs.
- A pair is two configurations of the same round. The pairs are a and b of the Level 1 check, and a and b, b and c, a and c of the masking check.
- The runs on the 12 new tasks have one configuration. Their values are a description. The check cannot compare two configurations on these tasks.
- The ratio of each seed shows the uncertainty. The page names each pair in which a seed gives a different verdict.
- If one pair is NOT FAIR, the budget is not confirmed, and the rules for new experiments do not get it.

**The reason for 5 %.** An arm has about 40 delivered runs, and 5 % of 40 runs is 2 runs.
The paired test at the limit 0.10 cannot find a difference of 2 runs. So a smaller difference of the compute cannot decide an experiment.

**Cache misses.** The script also calculates the GPU seconds of each configuration if no call used the cache.
It multiplies all prompt tokens by the measured prompt seconds for each processed prompt token, and it adds the generation seconds.

## What was known before

- The result page of the [Level 1 check](level-1-check-results.md#values-that-each-arm-used) gives the engine times and the generated tokens of its two arms.
  The cost is 23.68 s in arm A and 24.27 s in arm B, and the ratio is 1.025. So the verdict of this pair was known before the rule.
- An earlier private count gave the GPU seconds for each run: 186 and 208 in the Level 1 check, and 164, 176 and 171 in the masking check.
- The plan of a second private count gave 195.5 and 209.2 for the Level 1 check, with all stored calls.
- The earlier count gave about 0.1 s for 1,000 prompt tokens and about 22 s for 1,000 generated tokens.
  Prompt tokens were 94 % to 96 % of the tokens that the present limit counts.

The ratios of the masking check and of each seed were not calculated before.

## The script

The script uses Python 3.9 and the standard library. It prints totals only.
From the row of a run it uses only the seed and the name of the file of requests. It uses no grade and no reason.

```python
"""Compare the engine seconds for each generated token between the arms of one round."""
import json
from pathlib import Path
import sys

TIMINGS = ("cache_n", "prompt_n", "prompt_ms", "predicted_n", "predicted_ms")
COLUMNS = ("runs", "calls", "calls with no engine times", "prompt tokens", "cached", "processed", "generated",
           "prompt s", "generation s", "GPU s", "GPU s for each run", "cost", "generation cost",
           "prompt s for 1,000 processed", "GPU s with no cache", "cost with no cache")


def engine_times(reply):
    """The engine times of a reply: one JSON object, or the last `data:` line that has them."""
    for line in reversed((reply or "").splitlines()):
        if '"timings"' in line:
            times = json.loads(line[5:] if line.startswith("data:") else line)["timings"]
            return {name: times[name] for name in TIMINGS}
    return None


def read_arm(folder):
    """The sums of each seed of one arm."""
    seeds = {}
    for line in (folder / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        total = seeds.setdefault(row["seed"], dict.fromkeys(("runs", "calls", "missing") + TIMINGS, 0))
        total["runs"] += 1
        with (folder / row["requests_file"]).open(encoding="utf-8") as records:
            for record in map(json.loads, records):
                if "call" not in record:
                    continue
                total["calls"] += 1
                times = engine_times(record.get("reply"))
                if times is None:
                    total["missing"] += 1
                    continue
                for name in TIMINGS:
                    total[name] += times[name]
    return seeds


def add(totals):
    totals = list(totals)
    return {name: sum(total[name] for total in totals) for name in totals[0]}


def cost(total):
    return (total["prompt_ms"] + total["predicted_ms"]) / total["predicted_n"]


def generation_cost(total):
    return total["predicted_ms"] / total["predicted_n"]


def verdict(first, second):
    """The two ratios of a pair and its verdict."""
    ratio = cost(second) / cost(first)
    generation = generation_cost(second) / generation_cost(first)
    if 0.95 <= ratio <= 1.05:
        word = "FAIR"
    elif 0.95 <= generation <= 1.05:
        word = "FAIR WITH THE GUARD"
    else:
        word = "NOT FAIR"
    return f"{ratio:.4f} | {generation:.4f} | {word}"


def table_row(total):
    prompt = total["cache_n"] + total["prompt_n"]
    prompt_s, generation_s = total["prompt_ms"] / 1000, total["predicted_ms"] / 1000
    no_cache_s = prompt * prompt_s / total["prompt_n"] + generation_s
    return [total["runs"], total["calls"], total["missing"], prompt, total["cache_n"], total["prompt_n"],
            total["predicted_n"], f"{prompt_s:.1f}", f"{generation_s:.1f}", f"{prompt_s + generation_s:.1f}",
            f"{(prompt_s + generation_s) / total['runs']:.1f}", f"{cost(total):.3f}", f"{generation_cost(total):.3f}",
            f"{1000 * prompt_s / total['prompt_n']:.3f}", f"{no_cache_s:.1f}",
            f"{1000 * no_cache_s / total['predicted_n']:.3f}"]


def main():
    """Arguments: one `round:arm=folder` for each arm."""
    rounds = {}
    for argument in sys.argv[1:]:
        label, folder = argument.split("=", 1)
        round_name, arm = label.split(":")
        rounds.setdefault(round_name, {})[arm] = read_arm(Path(folder).expanduser())

    rows = {f"{name} {arm}": table_row(add(seeds.values())) for name, arms in rounds.items() for arm, seeds in arms.items()}
    print("| Value | " + " | ".join(rows) + " |")
    print("| --- |" + " ---: |" * len(rows))
    for index, column in enumerate(COLUMNS):
        print(f"| {column} | " + " | ".join(str(row[index]) for row in rows.values()) + " |")

    print("\n| Pair | Seed | Ratio of the cost | Ratio of the generation cost | Verdict |")
    print("| --- | --- | ---: | ---: | --- |")
    for name, arms in rounds.items():
        for first, second in ("ab", "bc", "ac"):
            if first not in arms or second not in arms:
                continue
            pair = f"{name} {first}, {second}"
            print(f"| {pair} | all | {verdict(add(arms[first].values()), add(arms[second].values()))} |")
            for seed in sorted(arms[first]):
                print(f"| {pair} | {seed} | {verdict(arms[first][seed], arms[second][seed])} |")


main()
```
