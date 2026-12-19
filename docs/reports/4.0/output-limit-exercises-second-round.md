# Registration of the second round of the output limit test on the 12 claim trial exercises

Registered on 2026-12-19, before the first run. This page holds no result.
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 3c, section 3c.6 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** The question is that of the [first registration](output-limit-exercises.md): on the 12 exercises of the claim trials, does the endpoint deliver more runs when OpenCode gives each reply 12,288 generated tokens and not 4,096?
The first registration has its [result](output-limit-exercises.md#result) at its end. The result is No result.
This round uses the checks of the work requests and of the mask budgets of the [third registration of the first test](output-limit-test-third-round.md).

The **budget** of a `stage=mask` line of the endpoint log is the number of prompt tokens that masking keeps in the slot of 32,768 tokens.
It is 32,768 minus the output limit that the endpoint asks for that engine call. The endpoint writes the budget 0 when the request has no tool result.

## Why there is a second round

The calculation block of the first round stopped with "No result: a work request asks for another output limit than its arm".
Two work requests of arm 12,288 asked for a smaller limit. They were summary requests of the client.
This is [cause 1](output-limit-test-second-round.md#cause-1-the-client-asks-for-a-smaller-limit-when-its-context-is-almost-full) of the second round of the first test.
The check by hand of the mask budgets also failed, because of cause 1 and [cause 2](output-limit-test-second-round.md#cause-2-the-endpoint-masks-a-second-engine-call-of-a-request-again).
Neither cause is a fault. The [result of the first round](output-limit-exercises.md#result) gives the details.

The first registration has no rule for these two causes. By its [results table](output-limit-exercises.md#results), a new round needs a new registration.
Points 2 and 3 of the [validity checks of the third registration](output-limit-test-third-round.md#validity-checks) accept both causes and a refused repair.
This round uses these two checks on the 12 exercises. Nobody read a grade of the first round, so the grades cannot affect this registration.

## What stays the same

These parts are those of the [first registration](output-limit-exercises.md). This page links to them and does not change them:

- the [arms](output-limit-exercises.md#arms), the [primary measure](output-limit-exercises.md#primary-measure-delivery) and the [definitions](output-limit-exercises.md#definitions),
- the [results table and the guard](output-limit-exercises.md#results), the rule [after Gain](output-limit-exercises.md#after-gain) and the rule [after No difference or Not tested](output-limit-exercises.md#after-no-difference-or-not-tested).
  After No difference or Not tested, a new item for the return of the cut reasoning is made only if 4 or more exercises have an undelivered run of arm 12,288 with a work reply cut at 12,288,
- the [count before the round](output-limit-exercises.md#count-before-the-round): 11 exercises. This round makes no new count, because the exercises and the definition of the count did not change,
- the [power](output-limit-exercises.md#power), the [exercises](output-limit-exercises.md#exercises) and the [size group](output-limit-exercises.md#the-size-group),
- the [suite copy](output-limit-exercises.md#the-program-of-the-suite-copy). The SHA-256 of its `suite.json` is `f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525`,
- the [fixed settings](output-limit-exercises.md#fixed-settings) and the [machine rules](output-limit-exercises.md#machine),
- the [faults and the GPU cap of 17 hours](output-limit-exercises.md#faults-gpu-cap-and-result), and the [commands](output-limit-exercises.md#commands), except the command of the [calculation](#calculation),
- [what the results page must publish](output-limit-exercises.md#what-the-results-page-must-publish) and the [known risks and limits](output-limit-exercises.md#known-risks-and-limits).

## Differences from the first round

| Difference | First round | This round | Reason |
| --- | --- | --- | --- |
| Seeds | 59, 60, 61 | 65, 66, 67. See [seeds and run order](#seeds-and-run-order) | A new round needs new seeds. The third registration of the first test reserved 65 to 67 for this round |
| Seeds that other rounds used or reserved | 20 to 58 | 20 to 64 and 68 to 70 | Other rounds used or reserved more seeds after the first round |
| Seed scan | 230 files on 2026-12-18 | 280 files on 2026-12-19. See [seeds and run order](#seeds-and-run-order) | The new seeds need a new scan |
| Time left before a new pair | The booking has at least 30 minutes left | The booking or the rental has at least 30 minutes left | The round can run on a rented machine |
| Check of the work requests | Each work request asks for the limit of its arm | The first work request of a run asks for the limit of its arm. A later one can ask for a smaller limit by the rule of the third registration. See [point 2](#validity-checks) | Cause 1 stopped the first round |
| Check of the mask budgets | By hand: one budget for each arm | In the calculation block, by the rule of the third registration. See [point 3](#validity-checks) | Cause 1, cause 2 and a refused repair |
| Checks by hand | The cap and the mask budgets | The cap only | Point 3 moves into the block |
| Two counts for each arm | None | The block prints them, as the block of the third registration does. See [counts](#counts-of-the-two-causes) | They show how often the two causes occur |
| Early stop | None. The calculation runs only after all 72 runs | After each block of runs, the calculation block runs as a check. See [early stop](#early-stop) | It saves machine time and changes no result |
| Smoke check | The work requests ask for the limit of the arm, and each mask line has the budget of the arm | The first work request asks for the limit of the arm, and the checks of points 2 and 3 pass. See [smoke check](#start-conditions) | The smoke check tests the new checks before the round |
| Calculation block | The [block of the first registration](output-limit-exercises.md#calculation) | The changed lines are in a list below the block. See [calculation](#calculation) | The new seeds, points 2 and 3, and the two counts |
| Calculation command | Two arguments | Four arguments: the two folders and the two endpoint logs | Point 3 reads the endpoint logs |
| Amendment before the first scored run | Only for a rented machine | Always. It names the commit, the program and the machine. See [start conditions](#start-conditions) | As in the [second round of the first test](output-limit-test-second-round.md#amendment-before-the-first-scored-run) |

There is no other difference.

## Seeds and run order

The seeds are 65, 66 and 67. The round has 12 exercises, three seeds and two arms, thus 72 runs.

| Seeds | Use |
| --- | --- |
| 20 to 64 and 68 to 70 | Used or reserved by other rounds |
| 99 | Smoke checks, with no score |

On 2026-12-19, a scan read 280 `runs.jsonl` files on the development server. No file had a run with the seed 65, 66 or 67.
A new scan before the first scored run must find no run with one of these seeds.

Run seed 65 for all 12 exercises in the order of the exercise name, then seed 66, then seed 67.
The two runs of an exercise and a seed are a **pair**. Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 65, 67 | 4,096, 12,288 |
| 66 | 12,288, 4,096 |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Amendment before the first scored run

Added on 2026-12-19 at 08:21 UTC. No scored run of this round exists at this time.
It changes no limit, seed, exercise, run order, setting, result row, validity check, fault rule, GPU cap or line of the calculation block.

**Commit.** The harness and the program use the commit `89122b11da159b9cb5abdbb5d8bd76576e0cfec3` of this branch. This commit contains the registration.
The commit does not change after this amendment, also when newer code merges.
The program `atlas-endpoint` was built from this commit with Go 1.26.2. Its SHA-256 is `b2bcc0c6437076560dd73b37a03aef3e787090d3488e84f773a9e86210d02b14`.
Both arms use this one program.

**Machine.** Both arms run on one rented machine, because other tests use the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66745538, host id 838611, machine id 156805 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.1704 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 07:21 and 07:22 UTC.
  Both replies are equal to those of the development server. The comparison found 0 different replies.
- The [smoke check](#start-conditions) passed on this machine at 08:16 UTC. Both programs stopped after it.
- The new seed scan at 08:20 UTC read 295 `runs.jsonl` files on the development server. No file had a run with the seed 65, 66 or 67.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**Money.** The limit for all rented machines together is 50 dollars. They used 14.61 dollars before this rental.

**The hidden tests stay on the development server.** The rules of the [amendment of the first round of the first test](output-limit-test.md#amendment-before-the-first-scored-run)
for the hidden tests and for the grading at home apply:

- The machine has no hidden test, no reference solution and no key, token or secret of the project.
- The SHA-256 of `suite.json` on the machine is `0a8bdffef3d4716d064cad7cfa240d31870186b403e020201ce75e32035f87f8`.
- The smoke check and the checks after each block use the [calculation block](#calculation) with only this value changed in `registered`.
- The calculation reads the rows that the development server graded. These rows have the SHA-256 of the registered suite.
- Before this amendment, the grading at home graded the 4 rows of the smoke check again. Each grade agreed with the rules of the grade.
  The check printed no grade.

## Start conditions

Do not start a scored run before all of these points are true:

1. The commit of the round is a commit of this branch. It contains this page. The harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of the program and the result of the seed scan.
3. A new seed scan before the first scored run found none of the seeds 65, 66 and 67.
4. A dated amendment on this page names the commit, the SHA-256 of the program and the machine.
   On a rented machine, it also gives the proof check of the [check of a rented machine](rented-gpu-worker-check.md) and the SHA-256 of `suite.json` on the machine.
   It also gives the rules for the hidden tests and for the grading at home, as the [amendment of the second round of the first test](output-limit-test-second-round.md#amendment-before-the-first-scored-run) does.
5. The smoke check passed.

**Smoke check.** Run `go-series` and `python-change` in both arms with the seed 99. These runs do not count, and nobody reads their grades.
The smoke check has its own folder in `ROUND`. Its endpoint logs are in that folder.
The check passes when all of these points are true:

- The first work request of each smoke run asks for the limit of its arm.
- The checks of [points 2 and 3](#validity-checks) pass on the rows and the logs of the smoke check.
  Run the [calculation block](#calculation) on the folders and the logs of the smoke check. The checks passed when the block stops with "No result: a run is missing, or the runs did not start in the registered order".
- Each row passes `check_settings(row, "B", registered(arm))`, the check of the calculation block.
- Each row has the limits of the group `long`: 120 calls and 25,000 tokens.
- The log of each endpoint has lines with `stage=mask`.

On a rented machine, the smoke check compares the rows with the SHA-256 of `suite.json` on the machine. For the smoke check, the block then has that value in `registered`.
Before the first scored run, stop both programs. Start them again with `$ROUND/home-4096` and `$ROUND/home-12288`, and with new logs.

## Validity checks

The calculation block stops with "No result" when one of these checks fails:

1. Each row has the registered suite, model, context limit, images and budget, and the output limit of its arm.
   Both arms have the same commit of the harness. The two folders hold 72 rows, one for each exercise, seed and arm, and the runs started in the registered order.
2. **The work requests.** The first work request of each run asks for the output limit of its arm.
   Each later work request asks for the output limit of its arm, or for a smaller limit L with 1,024 <= L <= max(1,024, 32,768 - T).
   T is `prompt_tokens` plus `completion_tokens` in the usage of the reply to the previous work request of the same run. T is 0 when that reply has no usage.
3. **The mask budgets.** The block reads `endpoint-4096.log` and `endpoint-12288.log`.
   For each `request_id`, take its `stage=mask` lines with a budget other than 0, in the order of the log.
   - The first budget is 32,768 minus the limit that the client request with that reply id asked.
   - Each later budget is equal to or larger than the budget before it, and 32,768 or less.
   - A `request_id` with no client record fails the check.
4. The recovered pairs and the harmed pairs agree with the delivered runs.

Points 2 and 3 are those of the [third registration](output-limit-test-third-round.md#validity-checks).
The reply id of a client request is the `id` in the first part of its reply. The endpoint writes its `request_id` there.
The [known limits of the new checks](output-limit-test-second-round.md#known-limits-of-the-new-checks) apply to this round too. For example, a repeated run gives No result.

This check is done by hand, before the calculation: the cap did not stop the round.

### Counts of the two causes

For each arm, the block prints two counts, as the block of the third registration does:

- the number of work requests that ask for a smaller limit than the arm,
- the number of mask lines of point 3 after the first line of a request.

These counts are descriptions. They are not outcome measures, and they decide nothing. The results page gives them for each arm.

## Early stop

After each block of runs, a check runs the calculation block on the rows and the endpoint logs of the round until then.
While the round has fewer than 72 runs, the block must stop with "No result: a run is missing, or the runs did not start in the registered order".
Any other text stops the round, and the result is No result. For example, a failed check of [point 1, 2 or 3](#validity-checks) gives another text.
The reason: the registered block gives No result for such a failure at the end of the round too. So the early stop changes no result. It only saves machine time.
The block does these checks before it reads a grade, so the check after a block reads no grade.

## Calculation

After all runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`. Run it from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/4096" "$ROUND/12288" \
  "$ROUND/endpoint-4096.log" "$ROUND/endpoint-12288.log"
```

```python
import re
import sys
from fractions import Fraction
from pathlib import Path
from phase0_compare import SIGNIFICANCE, InputError, check_settings, delivered, measure, read_jsonl, sign_test
from phase0_relay import ENGINE_CALL, read_reply, reply_parts
from reasoning_loop_gain import read_run

ARMS = ("4096", "12288")
SEEDS, LOW_FIRST = (65, 66, 67), (65, 67)
FLOOR, WINDOW = 1024, 32768
EXERCISES = ("go-book-store", "go-bowling", "go-change", "go-circular-buffer", "go-flatten-array",
             "go-pascals-triangle", "go-pig-latin", "go-series", "python-book-store", "python-change",
             "python-circular-buffer", "python-pascals-triangle")
REPLAY = ("go-change", "go-circular-buffer", "go-flatten-array", "go-pig-latin",
          "python-circular-buffer", "python-pascals-triangle")
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
MASK_LINE = re.compile(r"request_id=(\S+) stage=mask .*budget=(\d+)")
folders = dict(zip(ARMS, (Path(sys.argv[1]), Path(sys.argv[2]))))
logs = dict(zip(ARMS, (Path(sys.argv[3]), Path(sys.argv[4]))))


def registered(arm):
    """The registered settings of one arm: check_settings stops when a row has another value."""
    return {
        "suite_sha256": "f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525",
        "model": "default",
        "context_tokens": 32768,
        "output_tokens": int(arm),
        "client_image": {"ref": CLIENT, "id": CLIENT},
        "grader_image": {"ref": GRADER, "id": GRADER},
        "budget": "generated_tokens",
    }


def asked_limit(record):
    return record["body"].get("max_completion_tokens", record["body"].get("max_tokens"))


def smaller_limits(run_records, arm):
    """Point 2: stop when a work request asks for a limit that the rule does not allow.
    Give the number of work requests that ask for a smaller limit than the arm."""
    work = sorted((r for r in run_records if r["kind"] == "work"), key=lambda r: r["request"])
    if work and asked_limit(work[0]) != int(arm):
        sys.exit("No result: the first work request of a run does not ask for the output limit of its arm")
    smaller = 0
    for previous, record in zip(work, work[1:]):
        limit = asked_limit(record)
        if limit == int(arm):
            continue
        usage, _, _ = read_reply(previous.get("reply", ""))
        used = usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
        if not (isinstance(limit, int) and FLOOR <= limit < int(arm) and limit <= max(FLOOR, WINDOW - used)):
            sys.exit("No result: a work request asks for an output limit that the rule does not allow")
        smaller += 1
    return smaller


def mask_budgets(log):
    """The budgets other than 0 of the stage=mask lines of a log, for each request_id, in the order of the log."""
    budgets = {}
    with open(log, encoding="utf-8") as lines:
        for line in lines:
            match = MASK_LINE.search(line)
            if match and int(match[2]) != 0:
                budgets.setdefault(match[1], []).append(int(match[2]))
    return budgets


def reply_id(record):
    """The id of the first part of the reply. The endpoint uses it as the request_id of its log."""
    return next((part["id"] for part in reply_parts(record.get("reply", "")) if "id" in part), None)


def later_mask_lines(arm):
    """Point 3: stop when a mask budget does not follow from the limit of its client request.
    Give the number of mask lines after the first line of a request."""
    client = [r for key in rows if key[0] == arm for r in records[key] if r["kind"] != ENGINE_CALL]
    asked = {reply_id(r): asked_limit(r) for r in client}
    later = 0
    for request_id, budgets in mask_budgets(logs[arm]).items():
        if request_id not in asked:
            sys.exit("No result: a mask line has no client record")
        if asked[request_id] is None or budgets[0] != WINDOW - asked[request_id]:
            sys.exit("No result: the first mask budget of a request does not follow from its limit")
        if any(not before <= after <= WINDOW for before, after in zip(budgets, budgets[1:])):
            sys.exit("No result: a later mask budget of a request is smaller than the budget before it")
        later += len(budgets) - 1
    return later


rows, records, starts, references = {}, {}, [], {}
smaller = dict.fromkeys(ARMS, 0)
for arm, folder in folders.items():
    references[arm] = registered(arm)
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        try:
            check_settings(row, "B", references[arm])
        except InputError as error:
            sys.exit(f"No result: {error}")
        key = arm, row["task"], row["seed"]
        rows[key] = row
        records[key] = read_jsonl(folder / row["requests_file"], "request file")
        starts.append((row["started_utc"], key))
        smaller[arm] += smaller_limits(records[key], arm)
later_masks = {arm: later_mask_lines(arm) for arm in ARMS}
order = {seed: ARMS if seed in LOW_FIRST else ARMS[::-1] for seed in SEEDS}
planned = [(arm, exercise, seed) for seed in SEEDS for exercise in EXERCISES for arm in order[seed]]
if len(starts) != len(planned) or [key for _, key in sorted(starts)] != planned:
    sys.exit("No result: a run is missing, or the runs did not start in the registered order")
if references["4096"].get("driver commit") != references["12288"].get("driver commit"):
    sys.exit("No result: the two arms have different commits of the harness")


def work_requests(key):
    """For each work request, the (generated tokens, finish reason) of each of its engine calls."""
    return [[(call.generated, call.finish) for call in request.calls] for request in read_run(rows[key], records[key]).requests]


def work_calls(key):
    return [call for request in work_requests(key) for call in request]


def cut_at_limit(key):
    """A work request has an engine call that ends at the output limit of the arm."""
    return (int(key[0]), "length") in work_calls(key)


def final_claim(key):
    """The last work request got a reply that ended by itself with no tool call."""
    work = [r for r in records[key] if r["kind"] == "work"]
    last = max(work, key=lambda r: r["request"], default={})
    if "refused" in last or last.get("withheld", True):
        return False  # the client got the refusal text of the harness, or no reply
    _, finish, tool_call = read_reply(last["reply"])
    return finish == "stop" and not tool_call


def stopped_after_three_cuts(key):
    """The client ended with an error, and each of the last three work requests ends at the output limit."""
    last_three = work_requests(key)[-3:]
    exits = rows[key]["client_exits"]
    return (bool(exits) and exits[-1] != 0 and len(last_three) == 3
            and all(request[-1:] == [(int(key[0]), "length")] for request in last_three))


runs = {key: measure(rows[key], records[key]) for key in rows}
won = {key for key in rows if delivered(rows[key])}
acting = {key for key in rows if key[0] == "4096" and cut_at_limit(key)}


def differences(arm_up, arm_down):
    """For each exercise, the delivered runs of arm_up minus those of arm_down."""
    return [sum(((arm_up, exercise, seed) in won) - ((arm_down, exercise, seed) in won) for seed in SEEDS)
            for exercise in EXERCISES]


p_above, p_below = sign_test(differences("12288", "4096")), sign_test(differences("4096", "12288"))
exercises_acting = len({exercise for _, exercise, _ in acting})
exercises_acting_undelivered = len({key[1] for key in acting if key not in won})
pairs = [(exercise, seed) for exercise in EXERCISES for seed in SEEDS]
recovered = sum(("4096", *pair) not in won and ("12288", *pair) in won for pair in pairs)
harmed = sum(("4096", *pair) in won and ("12288", *pair) not in won for pair in pairs)
if recovered - harmed != sum(key[0] == "12288" for key in won) - sum(key[0] == "4096" for key in won):
    sys.exit("No result: the pairs do not agree with the delivered runs")

totals = {}
print(f"Pairs: {len(pairs)}. Recovered pairs: {recovered}. Harmed pairs: {harmed}")
for arm in ARMS:
    keys = [key for key in rows if key[0] == arm]
    calls = [call for key in keys for call in work_calls(key)]
    gpu_s = sum(runs[key].gpu_s for key in keys)
    generated = sum(runs[key].generated_tokens for key in keys)
    cut = [call for call in calls if call == (int(arm), "length")]
    delivered_exercises = len({key[1] for key in keys if key in won})
    totals[arm] = {"cost": Fraction(gpu_s) * 1000 / generated,
                   "per_hour": Fraction(delivered_exercises) * 3600 / Fraction(gpu_s)}
    print(f"Arm {arm}")
    print(f"  Work requests that ask for a smaller output limit than the arm: {smaller[arm]}")
    print(f"  Mask lines after the first line of a request: {later_masks[arm]}")
    print(f"  Runs with a final claim: {sum(final_claim(key) for key in keys)}")
    print(f"  Delivered runs: {sum(key in won for key in keys)}")
    print(f"  Delivered exercises: {delivered_exercises}")
    print(f"  Delivered exercises for each GPU hour: {float(totals[arm]['per_hour']):.3f}")
    print(f"  Delivered runs of the 6 replay exercises: {sum(key in won for key in keys if key[1] in REPLAY)}")
    print(f"  Delivered runs of the 6 other exercises: {sum(key in won for key in keys if key[1] not in REPLAY)}")
    print(f"  Replies cut at the output limit: {len(cut)}")
    print(f"  Generated tokens in these replies: {sum(g for g, _ in cut)}, "
          f"share {float(Fraction(sum(g for g, _ in cut), generated)):.3f}")
    print(f"  Replies cut by the rest of the run budget: {sum(c[1] == 'length' and c[0] != int(arm) for c in calls)}")
    print(f"  Runs in which the client stopped after three cut replies: {sum(stopped_after_three_cuts(k) for k in keys)}")
    print(f"  Prompt tokens: {sum(sum(runs[key].tokens) for key in keys)}")
    print(f"  Generated tokens: {generated}")
    print(f"  Model calls: {sum(rows[key]['calls'] for key in keys)}")
    print(f"  GPU seconds: {gpu_s:.1f}")
    print(f"  Wall-clock seconds: {sum(runs[key].wall_s for key in keys):.1f}")
    print(f"  GPU seconds for each 1,000 generated tokens: {float(totals[arm]['cost']):.3f}")
print(f"12,288 above 4,096: p = {p_above}")
print(f"12,288 below 4,096: p = {p_below}")
print(f"Exercises with a 4,096 run in which the part acts: {exercises_acting}")
print(f"Exercises with an undelivered one of these runs: {exercises_acting_undelivered}")
cut_again = {key[1] for key in rows if key[0] == "12288" and key not in won and cut_at_limit(key)}
print(f"Exercises with an undelivered 12,288 run with a reply cut at 12,288: {len(cut_again)}")

cost_ratio = totals["12288"]["cost"] / totals["4096"]["cost"]
guard_met = abs(cost_ratio - 1) <= Fraction(5, 100) or totals["12288"]["per_hour"] >= totals["4096"]["per_hour"]
print(f"Cost of 12,288 divided by cost of 4,096: {float(cost_ratio):.3f}. Guard met: {guard_met}")
if p_below <= SIGNIFICANCE and exercises_acting >= 4:
    outcome = "Harm"
elif exercises_acting_undelivered < 4:
    outcome = "Not tested"
elif p_above <= SIGNIFICANCE and guard_met:
    outcome = "Gain"
else:
    outcome = "No difference"
print(f"Outcome, if the checks by hand passed: {outcome}")
```

The block prints no record text. It gives the outcome only for the rows of the [results table](output-limit-exercises.md#results) after No result.
The check by hand comes first.

Before the commit of the round, the block ran on invented rows. The cases of the [first registration](output-limit-exercises.md#calculation) gave the same output as with its block, and the two new cases gave the expected output:

| Case | Output |
| --- | --- |
| 12,288 delivers more in 5 exercises in which the part acts | Gain, p = 1/32 |
| 12,288 delivers less in 5 exercises | Harm |
| The part acts in only 3 exercises with an undelivered run | Not tested |
| 4 recovered pairs and 2 harmed pairs in different exercises | No difference |
| 4 recovered pairs and 1 harmed pair | Recovered 4, harmed 1, delivered runs 32 and 35 |
| One run is missing | No result |
| One row has the wrong output limit | No result |
| A work request asks for the wrong output limit | No result |
| New: a later mask budget is equal to the budget before it | The check passes |
| New: a later mask budget is smaller than the budget before it | "No result: a later mask budget of a request is smaller than the budget before it" |

**The changed lines.** The block is the [block of the first registration](output-limit-exercises.md#calculation) with only these changes:

- The seeds line is `SEEDS, LOW_FIRST = (65, 66, 67), (65, 67)`.
- These lines come unchanged from the [block of the third registration](output-limit-test-third-round.md#calculation):
  - the line `import re`, the names `ENGINE_CALL` and `reply_parts` in the import from `phase0_relay`, and the constants `FLOOR`, `WINDOW` and `MASK_LINE`,
  - the functions `smaller_limits`, `mask_budgets`, `reply_id` and `later_mask_lines`,
  - the line `smaller = dict.fromkeys(ARMS, 0)` and the line `later_masks = {arm: later_mask_lines(arm) for arm in ARMS}` before the check of the runs and their order,
  - the two lines that print the counts for each arm, after the line `Arm {arm}`.
- In the loop that reads the rows, the call of `smaller_limits` replaces the two lines of the check "a work request asks for another output limit than its arm".
- The line `logs = ...` reads the endpoint logs from the third and the fourth argument. In the block of the third registration, they are the fourth and the fifth argument, because that block also reads a task list.

Against the block of the third registration, all other differences are lines of the block of the first registration: the 12 exercise names, the replay exercises, the suite of the exercises, the stop for a row with another setting, the recovered and harmed pairs and the counts that the first registration added.
