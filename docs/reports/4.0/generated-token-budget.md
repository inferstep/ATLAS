# Is the number of generated tokens a fair budget?

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-17. The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

**This page is a count on stored runs, made after the results of the runs were known.**
It is not a registered test. It changes no registered rule, no threshold and no published result.

## The answer in short

**All four pairs are FAIR. The budget is confirmed for these configurations, with a guard for cache misses.**

- Generated tokens cost the same GPU time in all configurations: the ratio of the generation cost is from 0.999 to 1.001.
- The ratio of the cost is from 0.965 to 1.043. The difference comes from the prompts.
- The pair with the highest ratio is the bare engine and the endpoint with masking on, at 1.043. This is near the limit of 1.05.
  In 2 of its 9 seeds, the ratio is above the limit.
- So the [rules for new experiments](../../../scripts/eval/README.md#registered-run-rules) use this budget, and each result page also gives the cost of both arms.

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
  The report with that plan also gave 174.6, 174.9 and 170.5 for the masking check, with all stored calls.
  These three values do not give the ratio of the cost, because that report did not give the generated tokens.
- The earlier count gave about 0.1 s for 1,000 prompt tokens and about 22 s for 1,000 generated tokens.
  Prompt tokens were 94 % to 96 % of the tokens that the present limit counts.

The ratios of the cost for the masking check and for each seed were not calculated before.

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

## The result

| Input | Value |
| --- | --- |
| Commit with the rule and the script | `2d021cb021d45445b6c5f85a073a1e6c7adf9bb4`, 2026-12-17 at 18:32:05 UTC |
| First run of the script | 2026-12-17 at 18:32:06 UTC |
| Second run of the script | 2026-12-17 at 18:32:16 UTC, with the same output |
| SHA-256 of the script | `9356274d6c26e24d68216b57e55e491cc90aec6bd7cc7285af7e43f31033e674` |
| SHA-256 of the output | `eb208b3b9ae7c3af6b588e3893c5a360cb3330639e4e9c57ea657c8f92e755ad` |

The script is the text of the code block above, without the two lines that mark the block.
The two tables below are its unchanged output.

### The sums of each configuration

In the Level 1 check, `a` is the bare engine and `b` is the endpoint. In the masking check, `a` is the bare engine,
`b` is the endpoint with masking on and `c` is the endpoint with masking off. `new tasks b` is one arm on the 12 new tasks.

| Value | Level 1 a | Level 1 b | masking a | masking b | masking c | new tasks b |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| runs | 72 | 72 | 72 | 72 | 72 | 36 |
| calls | 993 | 1043 | 1021 | 1081 | 1076 | 844 |
| calls with no engine times | 0 | 0 | 1 | 0 | 0 | 0 |
| prompt tokens | 8929320 | 9475284 | 9292765 | 10228471 | 10040401 | 8301287 |
| cached | 7958584 | 7841018 | 8282903 | 8398643 | 9020663 | 7651143 |
| processed | 970736 | 1634266 | 1009862 | 1829828 | 1019738 | 650144 |
| generated | 594676 | 620410 | 529284 | 508495 | 513390 | 377260 |
| prompt s | 911.4 | 1336.1 | 1108.9 | 1583.8 | 1150.3 | 639.9 |
| generation s | 13167.9 | 13723.1 | 11463.0 | 11011.1 | 11123.8 | 8258.0 |
| GPU s | 14079.3 | 15059.2 | 12571.9 | 12594.9 | 12274.2 | 8897.9 |
| GPU s for each run | 195.5 | 209.2 | 174.6 | 174.9 | 170.5 | 247.2 |
| cost | 23.676 | 24.273 | 23.753 | 24.769 | 23.908 | 23.586 |
| generation cost | 22.143 | 22.119 | 21.658 | 21.654 | 21.667 | 21.889 |
| prompt s for 1,000 processed | 0.939 | 0.818 | 1.098 | 0.866 | 1.128 | 0.984 |
| GPU s with no cache | 21551.4 | 21469.5 | 21667.5 | 19864.4 | 22449.9 | 16428.4 |
| cost with no cache | 36.241 | 34.605 | 40.937 | 39.065 | 43.729 | 43.547 |

- The sums of the Level 1 check agree with its result page.
- One call of 6,058 has no engine times. The engine refused it, because its prompt was too long for the context.

### The verdicts

| Pair | Seed | Ratio of the cost | Ratio of the generation cost | Verdict |
| --- | --- | ---: | ---: | --- |
| Level 1 a, b | all | 1.0252 | 0.9989 | FAIR |
| Level 1 a, b | 20 | 1.0144 | 0.9979 | FAIR |
| Level 1 a, b | 21 | 1.0288 | 1.0001 | FAIR |
| Level 1 a, b | 22 | 1.0323 | 0.9989 | FAIR |
| masking a, b | all | 1.0428 | 0.9998 | FAIR |
| masking a, b | 26 | 1.0440 | 1.0014 | FAIR |
| masking a, b | 27 | 1.0838 | 0.9964 | FAIR WITH THE GUARD |
| masking a, b | 28 | 1.0469 | 0.9986 | FAIR |
| masking a, b | 29 | 1.0345 | 0.9997 | FAIR |
| masking a, b | 30 | 1.0243 | 0.9986 | FAIR |
| masking a, b | 31 | 1.0408 | 1.0022 | FAIR |
| masking a, b | 32 | 1.0334 | 1.0023 | FAIR |
| masking a, b | 33 | 1.0528 | 1.0004 | FAIR WITH THE GUARD |
| masking a, b | 34 | 1.0245 | 1.0001 | FAIR |
| masking b, c | all | 0.9652 | 1.0006 | FAIR |
| masking b, c | 26 | 0.9553 | 1.0006 | FAIR |
| masking b, c | 27 | 0.9301 | 0.9988 | FAIR WITH THE GUARD |
| masking b, c | 28 | 0.9750 | 1.0009 | FAIR |
| masking b, c | 29 | 0.9696 | 1.0002 | FAIR |
| masking b, c | 30 | 0.9802 | 0.9987 | FAIR |
| masking b, c | 31 | 0.9811 | 1.0008 | FAIR |
| masking b, c | 32 | 0.9651 | 1.0027 | FAIR |
| masking b, c | 33 | 0.9600 | 1.0002 | FAIR |
| masking b, c | 34 | 0.9737 | 1.0027 | FAIR |
| masking a, c | all | 1.0065 | 1.0005 | FAIR |
| masking a, c | 26 | 0.9973 | 1.0020 | FAIR |
| masking a, c | 27 | 1.0081 | 0.9952 | FAIR |
| masking a, c | 28 | 1.0207 | 0.9995 | FAIR |
| masking a, c | 29 | 1.0030 | 1.0000 | FAIR |
| masking a, c | 30 | 1.0040 | 0.9973 | FAIR |
| masking a, c | 31 | 1.0211 | 1.0029 | FAIR |
| masking a, c | 32 | 0.9974 | 1.0049 | FAIR |
| masking a, c | 33 | 1.0107 | 1.0006 | FAIR |
| masking a, c | 34 | 0.9975 | 1.0028 | FAIR |

- **Level 1, a and b: FAIR.** Each seed gives the same verdict.
- **Masking, a and b: FAIR.** The seeds 27 and 33 give a different verdict, FAIR WITH THE GUARD.
- **Masking, b and c: FAIR.** The seed 27 gives a different verdict, FAIR WITH THE GUARD.
- **Masking, a and c: FAIR.** Each seed gives the same verdict.
- No pair and no seed is NOT FAIR.
- **New tasks:** there is one arm, so there is no verdict. Its cost of 23.59 s is near the costs of the other configurations.

### Cache misses

- The engine time for 1,000 processed prompt tokens is from 0.82 s to 1.13 s.
- The measurement in [the page about the prompt cache](host-prompt-cache-memory.md) gives 17.5 s for about 26,000 tokens. This is 0.67 s for 1,000 tokens.
  The rate of the stored runs is higher. A possible reason is a fixed time for each call, because the mean call processed only 770 to 1,693 tokens. This page does not test it.
- With no cache, the GPU seconds of a configuration are 1.43 to 1.85 times its measured GPU seconds.
  With the lower rate of 0.67 s, they are 1.3 to 1.6 times. So the table gives a high estimate.
- A configuration with many cache misses can thus use about 1.3 to 1.9 times the GPU time of the other arm at an equal number of generated tokens.
- The endpoint with masking on processed 1,829,828 prompt tokens, and the endpoint with masking off processed 1,019,738.
  The two arms differ only in the masking switch.

So an equal number of generated tokens alone does not prove equal compute.
The rules for new experiments need the cost of both arms on each result page, and a statement when the costs differ by more than 5 %.

## The check of the comparison program

The comparison program `phase0_compare.py` calculates the GPU seconds in a different way: it adds the times that the harness measured around each call.
The changed program read the two arms of the Level 1 check.

| Arm | Delivered | GPU seconds, comparison program | GPU seconds, script | Difference |
| --- | ---: | ---: | ---: | ---: |
| a | 44 of 72 | 14,114.3 | 14,079.3 | 0.25 % |
| b | 38 of 72 | 15,096.0 | 15,059.2 | 0.24 % |

The limit for this difference was 2 %. The delivered numbers, all old columns and the result for line 5 of Gate G2 are equal to the published output.

## Limits

- All configurations used one model file and one graphics card, and the harness sent one call at a time.
  The page does not show the cost of parallel calls, for example for candidates.
- A configuration that is not on this page can have more cache misses. The guard finds this after a round, and not before it.
- The seeds are not independent tests of the rule. Each seed has the same tasks.
- The page compares the compute. It does not show that one configuration delivers more than another.

## The limits of a run

The check above says that generated tokens are a fair budget. This section sets the number of generated tokens that one run can use.
The option `--generated-token-budget` of [the Phase 0 harness](../../../scripts/eval/README.md#the-two-counting-rules) applies the values.

**The rule for the values came after a look at the data.** The plan session of this work saw the totals of generated tokens before it wrote the rule.
It also counted how many runs reach each call limit before it chose the number four. It used no delivery result.

### The rule for the values

- The input is each valid stored run (`status` is `ok`) of the bare engine on the 36 tasks of the private tag `phase0-development-split-v3`.
  The runs come from the Level 1 check, from the masking check and from the two calibration rounds of the 12 new tasks.
- **The limit of generated tokens.** For each task, take the median of the generated tokens of its runs. For each size group, take the median of these task medians.
  Multiply it by two, and round it up to the next 1,000. So a run has space for about two usual tries.
- **The call limit.** It is four times the call limit of the task files: 9 calls for a short task, 16 for a medium task and 30 for a long task.
  It stops a run that makes many small calls. The generated tokens are the primary budget, so few runs must reach the call limit first.
- **Which limit comes first.** The second table of the script answers this question for one, two, three and four times the old call limit.
  It takes the calls for each generated token of a run, and calculates the calls of that run at the new limit of generated tokens.
  The run counts when this number is at or above the call limit.

### The script for the values

The script uses Python 3.9 and the standard library. It prints totals only.
From the row of a run it uses the task identifier, the size group, the status, the stop, the number of calls and the two token counts.
The generated tokens are the total tokens without the prompt tokens. The script uses no grade and no check result.

```python
"""Count the generated tokens of stored runs of the bare engine, and calculate the limits of a run."""
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

OLD_CALL_LIMITS = {"short": 9, "medium": 16, "long": 30}  # limit_calls in the task files


def read_runs(suite, folders):
    """(task, size group, stop, calls, generated tokens) of each valid run of a task in the suite."""
    tasks = {task["id"] for task in json.loads(Path(suite).read_text(encoding="utf-8"))["tasks"]}
    runs = []
    for folder in folders:
        for line in (Path(folder) / "runs.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["status"] == "ok" and row["task"] in tasks:
                generated = row["tokens"] - row["prompt_tokens"]
                runs.append((row["task"], row["stratum"], row["stop"], row["calls"], generated))
    return runs


def describe(group, runs):
    """The values of one size group, in the order of the two tables."""
    by_task = {}
    for task, _, _, _, generated in runs:
        by_task.setdefault(task, []).append(generated)
    middle = median(median(values) for values in by_task.values())
    token_limit = ceil(2 * middle / 1000) * 1000
    stops = [stop for _, _, stop, _, _ in runs]
    limits = [len(by_task), len(runs), stops.count("call_limit"), stops.count("token_limit"), middle, token_limit,
              sum(generated >= token_limit for *_, generated in runs), 4 * OLD_CALL_LIMITS[group]]
    # At its own rate, a run makes calls * token_limit / generated calls before it reaches the token limit.
    calls_first = [sum(calls * token_limit >= times * OLD_CALL_LIMITS[group] * generated
                       for _, _, _, calls, generated in runs) for times in (1, 2, 3, 4)]
    return limits, calls_first


def main():
    """Arguments: the suite.json of the tag, and the folder of each set of runs."""
    runs = read_runs(sys.argv[1], sys.argv[2:])
    groups = {group: describe(group, [run for run in runs if run[1] == group]) for group in OLD_CALL_LIMITS}
    print("| Size group | Tasks | Runs | Stopped by the old call limit | Stopped by the old token limit "
          "| Median of the task medians | Limit of generated tokens | Runs at or above it | Call limit |")
    print("| --- |" + " ---: |" * 8)
    for group, (limits, _) in groups.items():
        print(f"| {group} | " + " | ".join(map(str, limits)) + " |")
    print("\n| Size group | 1 times | 2 times | 3 times | 4 times |")
    print("| --- |" + " ---: |" * 4)
    for group, (_, calls_first) in groups.items():
        print(f"| {group} | " + " | ".join(map(str, calls_first)) + " |")


main()
```

### The result for the values

| Input | Value |
| --- | --- |
| Commit with the rule and the script | `b8d1e9227c9aa3494f03ff917f1e5ddd4eba2aa5`, 2026-12-17 at 20:54:17 UTC |
| First run of the script | 2026-12-17 at 20:54:24 UTC |
| Second run of the script | 2026-12-17 at 20:54:27 UTC, with the same output |
| SHA-256 of the script | `607a9d2a5e1e0edf553fff522c8d081c696c4faf91516e6ccf39e3aa2629caae` |
| SHA-256 of the output | `286c94654dc15551368998582c71335cbc9f7442e18859cac13bb42243002b0a` |

The two tables below are the unchanged output of the script.

| Size group | Tasks | Runs | Stopped by the old call limit | Stopped by the old token limit | Median of the task medians | Limit of generated tokens | Runs at or above it | Call limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| short | 8 | 32 | 3 | 1 | 6086.0 | 13000 | 2 | 36 |
| medium | 12 | 68 | 5 | 13 | 7679.5 | 16000 | 1 | 64 |
| long | 16 | 65 | 25 | 0 | 12249.0 | 25000 | 1 | 120 |

| Size group | 1 times | 2 times | 3 times | 4 times |
| --- | ---: | ---: | ---: | ---: |
| short | 24 | 8 | 3 | 1 |
| medium | 64 | 19 | 5 | 0 |
| long | 62 | 39 | 9 | 1 |

The second table gives the runs that reach the call limit first, for one, two, three and four times the old call limit.
With four times the old limit, 2 of the 165 runs reach the call limit first. With three times, 17 runs do.

These are the limits of a run with the option:

| Size group | Generated tokens | Calls |
| --- | ---: | ---: |
| short | 13,000 | 36 |
| medium | 16,000 | 64 |
| long | 25,000 | 120 |

### The limits of these values

- The old limits stopped 47 of the 165 runs. These runs can need more tokens than they generated, so the medians can be too low.
- The second table assumes that a run keeps its number of calls for each generated token. No run was made with the new limits.
- The bare engine can deliver more tasks with the new limits than with the old limits. So compare a new round only with arms that have the same limits.
- The GPU time of a round with the new limits is not measured.
- The values come from one model and one client. They apply to the size groups of the task specification, and not to other tasks.
