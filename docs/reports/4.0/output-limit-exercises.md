# Registration of the output limit test on the 12 claim trial exercises

**Evaluation class:** [Class 3, modified external evaluation](../README.md#evaluation-classes). This result is not an official benchmark score.

Registered on 2026-12-18, before the first run. The rule on this page is frozen before the first run. This page holds no result, and no scored run exists.
This round does not change the default output limit. If the result is Harm, a new item reviews the default output limit, before or after a change of it.
Changed on 2026-12-18, before the first run: the count before the round is added, and [start condition 1](#start-conditions) names the commit of the round. No threshold, seed, exercise, setting, run order or outcome changed.
Changed on 2026-12-18, before the first run: the two programs of the endpoint listen on other ports, see [commands](#commands). A service of the development server uses the port 8090. The listen port has no effect on the measure.
The round ran on 2026-12-18. The outcome is No result. The [result](#result) is at the end of this page. No registered rule changed after the first scored run.
Added on 2026-12-19: the [second round](output-limit-exercises-second-round.md) of this test has a registration page of its own. No rule of this page changes.
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 3c, section 3c.6 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** On the 12 exercises of the claim trials, does the endpoint deliver more runs when OpenCode gives each reply 12,288 generated tokens and not 4,096?

## Why there is a test

The [replay of the cut requests](run-limit-causes.md#result-of-the-replay) used 6 of these 12 exercises. Its registered rule selected the value 12,288.
The replay did not grade a reply. So the replay does not show that more runs deliver correct work. This round grades complete runs on the same exercises.

The [test of a higher output limit](output-limit-test.md) asks the same question on the 36 development tasks. It left the claim trial exercises out.
This round uses the same arms, rule and settings on the 12 exercises.

**What this round does not test.** The run-limit page names three other candidates. This round tests none of them:

- the return of the cut reasoning to the model;
- a continuation of the cut reply by the engine;
- a budget that ends the reasoning.

## Arms

| Arm | Client configuration |
| --- | --- |
| 4,096 | `--output-tokens 4096` of `scripts/eval/phase0.py` |
| 12,288 | `--output-tokens 12288` of `scripts/eval/phase0.py` |

- The two arms differ only in `--output-tokens`.
- Both arms use harness arm B (the endpoint), `--context-tokens 32768` and `--generated-token-budget`.
- Both arms use the same endpoint program, built one time from the commit of the round, with no change. All switches are as on `dev` at that commit.
- Each arm has its own endpoint process, `HOME` folder, key file, port and log.
- The [pipeline inventory](pipeline-inventory.md) names the parts of the endpoint that are on, off and not built. The result is about the output limit only.

The two effects of the higher limit on the [page of the first test](output-limit-test.md#two-effects-of-the-higher-limit-are-part-of-the-test) are also part of this test: less space for the prompt and an earlier compaction of the client.

## Rule

The measure, the test, the limit 0.10, the guard and the definitions are those of the [rule of the first test](output-limit-test.md#rule). Read "exercise" in place of "task".

### Primary measure: delivery

A run is **delivered** when `delivered()` in `scripts/eval/phase0_compare.py` says so: its status is `ok` and its grade is `pass`.

1. For each of the 12 exercises, take the delivered runs of arm 12,288 minus the delivered runs of arm 4,096, over the three seeds.
2. Do the paired sign-change test of `sign_test()` on the 12 differences, one-sided, one time for each direction (Part 5, section 5.5).
3. The limit is 0.10.

### Definitions

The [definitions of the first test](output-limit-test.md#definitions) apply. These terms are added:

- A **pair** is the two runs of one exercise and one seed, one in each arm.
- A **recovered pair** has an undelivered run in arm 4,096 and a delivered run in arm 12,288. A **harmed pair** has the opposite.
  The recovered pairs minus the harmed pairs is equal to the delivered runs of arm 12,288 minus those of arm 4,096. The calculation block checks this.
- A run in which the **client stopped after three cut replies** has a last exit status of the client other than 0. Each of its last three work requests ends with an engine call that is cut at the output limit.
- The **replay exercises** are the 6 exercises of the replay: `go-change`, `go-circular-buffer`, `go-flatten-array`, `go-pig-latin`, `python-circular-buffer` and `python-pascals-triangle`.

### Results

Use the first row whose condition is true.

| Result | Condition | Effect |
| --- | --- | --- |
| No result | The cap stops the round, a run is missing, or a validity check fails | The page gives the cause. A new round needs a new registration |
| Harm | Arm 12,288 is below, p is 0.10 or less, and the part acts in four or more exercises, in delivered or undelivered runs of arm 4,096 | A new item reviews the default output limit, before or after a change of it |
| Not tested | Fewer than four exercises have an undelivered run of arm 4,096 in which the part acts | See [after No difference or Not tested](#after-no-difference-or-not-tested) |
| Gain | Arm 12,288 is above, p is 0.10 or less, and the guard is met | See [after Gain](#after-gain) |
| No difference | Each other case | See [after No difference or Not tested](#after-no-difference-or-not-tested) |

**The guard.** When the costs of the two arms differ by more than 5 %, Gain also needs at least as many delivered exercises for each GPU hour in arm 12,288 as in arm 4,096.

A run in which the client stops after three cut replies counts as not delivered. It is not repeated.
A client can also stop because it cannot use a reply that ended at the token limit of the run. Rule 2 of [the two counting rules](../../../scripts/eval/README.md#the-two-counting-rules) gives that row the stop `token_limit`, and the grade of the final work folder counts.

#### After Gain

The default does not change because of this round. Only the [first test](output-limit-test.md#part-3-only-after-gain) can change it.
If the round of the first test does not give Gain, a new item plans one test that can decide between the two results.
If the first test has no result yet, the item that publishes the later of the two results makes this comparison.

#### After No difference or Not tested

No new output limit is tested because of this round.
A new item for the return of the cut reasoning is made only if 4 or more exercises have an undelivered run of arm 12,288 with a work reply cut at 12,288.

### Validity checks

The calculation block stops with "No result" when one of these checks fails:

- Each row has the registered suite, model, context limit, images and budget, and the output limit of its arm. Both arms have the same commit of the harness.
- The two folders hold 72 rows, one for each exercise, seed and arm, and the runs started in the registered order.
- Each work request of the client asks for the output limit of its arm.
- The recovered pairs and the harmed pairs agree with the delivered runs.

These checks are done by hand, before the calculation:

- The cap did not stop the round.
- In the log of each endpoint, each line with `stage=mask` and a budget other than 0 has the budget 28,672 in arm 4,096 and 20,480 in arm 12,288.

### Count before the round

The run rules ask for four or more exercises with an undelivered run of arm 4,096 in which the part acts.
No endpoint run exists on these exercises. So the [count block](#count-block) reads the bare-engine runs of the two claim trials: 72 runs of the first trial and 54 runs of the second trial.
All these runs used the output limit 4,096. The part acts in a bare-engine run when a work request ends with the finish reason `length` at 4,096 generated tokens.

The plan session counted 11 of 12 exercises before this rule was written. So the rule was written with this count known.
The commit of this rule is `72ab5aef`. The count of the build follows in a later commit.

The count block gave the same totals in two runs on 2026-12-18:

| Measure | Count |
| --- | ---: |
| Runs | 126 |
| Work requests that ask for another output limit | 0 |
| Runs in which the part acts | 82, in 11 exercises |
| Undelivered runs in which the part acts | 74, in 11 exercises |

The count agrees with the count of the plan session. The part does not act in `go-series`. 11 exercises is more than the four exercises that the rule needs.

The rule of the round counts the runs of arm 4,096 in the round, not these stored runs. A bare-engine run can differ from an endpoint run.

### Power

Only an exercise with a difference between the arms adds evidence.

| Exercises that gain by the same number of runs, with no exercise that loses | p | Result |
| ---: | ---: | --- |
| 3 | 1/8 | No difference |
| 4 | 1/16 | Gain |

The test has 12 exercises. So it can miss a gain that is in fewer than four exercises.

## Exercises

The round has exactly the 12 exercises of the [second claim trial](verifier-claim-test.md#the-12-exercises-of-the-second-trial):
`go-book-store`, `go-bowling`, `go-change`, `go-circular-buffer`, `go-flatten-array`, `go-pascals-triangle`, `go-pig-latin`, `go-series`,
`python-book-store`, `python-change`, `python-circular-buffer` and `python-pascals-triangle`.

- These are the first 12 exercises of the order of [suite version 2](verifier-claim-test.md). They have the names 1 to 8 of the order. The round uses no exercise with name 9 or a later name.
- The private suite version 2 has no size group. The private copy of this round adds the field `stratum` with the value `long` to each `task.json`. It changes nothing else.

### The size group

The size group comes from the token rule of [the limits of a run](generated-token-budget.md#the-limits-of-a-run), applied to the 126 stored runs of the two claim trials.
For each exercise, take the median of the generated tokens of its runs. Take the median of these medians, multiply it by 2, and round it up to the next 1,000.
Then take the first group whose limit of generated tokens is at or above this value.

| Runs | Exercises | Value | Group |
| --- | ---: | ---: | --- |
| Valid runs only (status `ok`) | 11 | 19,000 | `long` |
| All runs | 12 | 24,000 | `long` |

Both values give the group `long`: 120 calls and 25,000 generated tokens.
The group name is only a way to select the limits of a run. It does not say that the exercises are long tasks.

### The program of the suite copy

The program copies the 12 exercises of suite version 2 and adds the size group. Run it as `python3 make_suite.py SUITE_VERSION_2 NEW_FOLDER`.

```python
"""Copy the 12 trial exercises of suite version 2 of the claim test and add the size group "long".

Run: python3 make_suite.py SUITE_VERSION_2 NEW_FOLDER. Each task.json gets only the field "stratum".
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

EXERCISES = ("go-book-store", "go-bowling", "go-change", "go-circular-buffer", "go-flatten-array",
             "go-pascals-triangle", "go-pig-latin", "go-series", "python-book-store", "python-change",
             "python-circular-buffer", "python-pascals-triangle")

source, new = Path(sys.argv[1]), Path(sys.argv[2])
suite = json.loads((source / "suite.json").read_text())
entries = []
for exercise in EXERCISES:
    target = new / "tasks" / exercise
    shutil.copytree(source / "tasks" / exercise, target)
    meta = json.loads((target / "task.json").read_text())
    meta["stratum"] = "long"
    (target / "task.json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")
    files = {path.relative_to(target).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in sorted(target.rglob("*")) if path.is_file()}
    entries.append({"id": exercise, "files": files})
suite["tasks"] = entries
(new / "suite.json").write_text(json.dumps(suite, indent=1, sort_keys=True) + "\n")
```

| Suite | SHA-256 of `suite.json` |
| --- | --- |
| Version 2, the input | `2f312446673c77404f56e503e158ea96ed30fa6c8433521f5fb5f3cf10ca2fcb` |
| The copy of this round | `f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525` |

On 2026-12-18 the copy was compared with version 2. It has 12 exercises. Each other file is equal, and the only changed key of each `task.json` is `stratum`.
The loader `load_suite()` of `scripts/eval/suite.py` accepts the copy, and each of its 12 tasks has the size group `long`.

## Seeds and run order

The seeds are 59, 60 and 61. The round has 12 exercises, three seeds and two arms, thus 72 runs.

- Other rounds used or reserved the seeds 20 to 58.
- On 2026-12-18 a scan of the 230 stored files `runs.jsonl` on the development server found no run with the seed 59, 60 or 61.
- A new scan before the first scored run must find no run with one of these seeds.

Run seed 59 for all 12 exercises in the order of the exercise name, then seed 60, then seed 61.
Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 59, 61 | 4,096, 12,288 |
| 60 | 12,288, 4,096 |

Start a new pair only when the booking has at least 30 minutes left.

## Fixed settings

The images, the model file, the engine and the engine settings are those of the [fixed settings of the first test](output-limit-test.md#fixed-settings).
The rows of that table for the suite and for the limits of a task do not apply. This table gives them:

| Input | Setting |
| --- | --- |
| Suite | The private copy of this round, 12 exercises. SHA-256 of `suite.json`: `f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525` |
| Limits of a task | `--generated-token-budget`, group `long`: 120 calls and 25,000 generated tokens |

The budget is equal for both arms, and it does not change in the round.
Before the first run of each booking, compare the engine build, the image, the flags, the slots and the SHA-256 of the model file with the table of the first test.
Give the client image and the grader image to the harness by their image IDs, not by a tag.

### Machine

All runs are on the development server, one machine. The GPU is used only through a booking.
The time of each booking counts against the GPU cap.

A rented machine is used only with a dated amendment on this page, before its first scored run.
On a rented machine, the rules for [the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply.
The grading is on the development server only.

## Start conditions

Do not start a scored run before all of these points are true:

1. The commit of the round is a commit of this branch after the count before the round. The harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of the program and the result of the seed scan.
3. The new seed scan found none of the seeds 59, 60 and 61.
4. The smoke check passed.

**Smoke check.** Run `go-series` and `python-change` in both arms with the seed 99. These runs do not count, and nobody reads their grades.
The check passes when all of these points are true:

- The work requests of the client ask for 4,096 tokens in arm 4,096 and for 12,288 tokens in arm 12,288.
- Each row passes `check_settings(row, "B", registered(arm))`, the check of the [calculation block](#calculation). So it has the registered suite, model, context limit, both image IDs, the budget `generated_tokens` and the output limit of its arm.
- Each row has the limits of the group `long`: 120 calls and 25,000 tokens.
- The log of each endpoint has lines with `stage=mask`, with the budget of its arm.

The smoke check has its own folder in `ROUND`. Before the first scored run, stop both programs.
Start them again with `$ROUND/home-4096` and `$ROUND/home-12288`, and with new logs.

## Faults, GPU cap and result

- **GPU cap.** The cap is 17 GPU hours, with setup and smoke check included. If the cap stops the round, there is no result.
- **No early result.** Nobody calculates a result or reads a grade before all 72 runs are complete. The calculation runs one time.
- **Client exit.** The client can stop after three cut replies, or end with an error after replies of the model. This is not a harness fault. The run counts as not delivered, with no repeat.
- **Repeated run.** The rules for [the row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) apply. `ARM` is `4096` or `12288`.
- **Lost machine.** After the first scored run, the round continues on a different machine only with a new dated amendment, before a person reads a grade.

| Cost | Value |
| --- | ---: |
| Wall-clock seconds for each 1,000 generated tokens in stored endpoint runs of the group `long` | about 26 |
| Most generated tokens of a run | 25,000 |
| Estimate for 72 runs and the smoke check, if each run uses all its tokens | about 14 GPU hours |

## Commands

The commands are those of the [commands of the first test](output-limit-test.md#commands), with these changes:

- `SUITE` is the private copy of this round.
- `TASK` is one exercise name.
- The programs of the arms listen on the ports 19977 (arm 4,096) and 19978 (arm 12,288), not on 8090 and 8091.
- The harness gets the seed of the pair, in the order of [seeds and run order](#seeds-and-run-order).
- Nobody reads `harness.log` before all 72 runs are complete.

### Calculation

After all runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`. Run it from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/4096" "$ROUND/12288"
```

```python
import sys
from fractions import Fraction
from pathlib import Path
from phase0_compare import SIGNIFICANCE, InputError, check_settings, delivered, measure, read_jsonl, sign_test
from phase0_relay import read_reply
from reasoning_loop_gain import read_run

ARMS = ("4096", "12288")
SEEDS, LOW_FIRST = (59, 60, 61), (59, 61)
EXERCISES = ("go-book-store", "go-bowling", "go-change", "go-circular-buffer", "go-flatten-array",
             "go-pascals-triangle", "go-pig-latin", "go-series", "python-book-store", "python-change",
             "python-circular-buffer", "python-pascals-triangle")
REPLAY = ("go-change", "go-circular-buffer", "go-flatten-array", "go-pig-latin",
          "python-circular-buffer", "python-pascals-triangle")
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
folders = dict(zip(ARMS, (Path(sys.argv[1]), Path(sys.argv[2]))))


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


rows, records, starts, references = {}, {}, [], {}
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
        if any(r["kind"] == "work" and asked_limit(r) != int(arm) for r in records[key]):
            sys.exit("No result: a work request asks for another output limit than its arm")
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

The block prints no record text. It gives the outcome only for the rows of the [results table](#results) after No result.
The validity checks by hand come first.

**The changes from the block of the first test.** The seeds, the suite, the 12 exercise names and the number of rows are new. The size groups and the compactions are not counted.
These counts are added: the recovered and harmed pairs, the generated tokens in the cut replies and their share, the runs in which the client stopped after three cut replies, the delivered runs of the replay exercises and of the other exercises, and the exercises that still have an undelivered run with a reply cut at 12,288.
A row with another setting gives "No result" and not an error.

Before this commit, the block ran on invented rows. Each case gave the expected output:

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

### Count block

This block gives the [count before the round](#count-before-the-round). It reads the bare-engine runs of the two claim trials, with the output limit 4,096.
Each argument is one output folder of `scripts/eval/phase0.py`. Run it from a checkout of this commit:

```sh
PYTHONPATH=scripts/eval python3 count.py FOLDER...
```

```python
import sys
from pathlib import Path
from phase0_compare import delivered, read_jsonl

runs = acting_runs = acting_undelivered_runs = other_limits = 0
acting_exercises, acting_undelivered_exercises = set(), set()
for folder in map(Path, sys.argv[1:]):
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        if row["arm"] != "A" or row["output_tokens"] != 4096:
            sys.exit("A row is not a bare-engine run with the output limit 4,096")
        work = [r for r in read_jsonl(folder / row["requests_file"], "request file") if r["kind"] == "work"]
        other_limits += sum(r["body"].get("max_completion_tokens", r["body"].get("max_tokens")) != 4096 for r in work)
        runs += 1
        if any(r.get("completion_tokens") == 4096 and r.get("finish_reason") == "length" for r in work):
            acting_runs += 1
            acting_exercises.add(row["task"])
            if not delivered(row):
                acting_undelivered_runs += 1
                acting_undelivered_exercises.add(row["task"])
print(f"Runs: {runs}")
print(f"Work requests that ask for another output limit: {other_limits}")
print(f"Runs in which the part acts: {acting_runs}, in {len(acting_exercises)} exercises")
print(f"Undelivered runs in which the part acts: {acting_undelivered_runs}, in {len(acting_undelivered_exercises)} exercises")
```

## What the results page must publish

- The count after the round, by the definition of this page, before the outcome.
- The unchanged output of the calculation block, the commit, the program hash, the GPU hours and the cost in dollars.
- For each arm, side by side: the delivered runs, the delivered exercises, the GPU seconds and the delivered exercises for each GPU hour.
- The recovered pairs and the harmed pairs.
- For each arm: the replies cut at the output limit, the generated tokens in them and their share of all generated tokens. The replies cut by the rest of the run budget are a separate number.
- For each arm: the runs in which the client stopped after three cut replies, and the runs with a final claim.
- For each arm: the prompt tokens, the generated tokens, the model calls, the GPU seconds for each 1,000 generated tokens and the wall-clock time. All inference that the endpoint starts is counted.
- For each arm: the delivered runs of the 6 replay exercises and of the 6 other exercises. These numbers are descriptive.
- The gains, the regressions and the uncertainty, as three separate parts.
- The requests that the endpoint masked or cut, from the log of each arm.
- The repeated and stopped attempts of each arm with their causes.
- The parts that were on, off and not built, with a link to the [pipeline inventory](pipeline-inventory.md).
- If the results of the [first test](output-limit-test.md) are published, one table with its totals beside the totals of this round.
- The SHA-256 of the manifest of the private records. The records stay private, because the suite is private.

## Known risks and limits

- **The replay selected 12,288 on 6 of these exercises.** These 6 exercises can favor arm 12,288. So the page gives the replay exercises and the other exercises as separate numbers.
- **The count before the round used bare-engine runs.** The endpoint can cut replies in other runs than the bare engine did. The rule uses the count of the round.
- **The two effects of the higher limit.** Less space for the prompt and an earlier compaction can count against arm 12,288. The test measures them together with the gain.
- **Few exercises.** A test with 12 exercises and three seeds can miss a true gain or a true loss. No difference does not prove that the arms are equal.
- The result applies to this model file, this client, these limits and these 12 exercises. It does not apply to a context limit below 32,768.

## Result

**The outcome is No result.** A validity check failed: two work requests of arm 12,288 asked for a smaller output limit.
The check by hand of the masking budgets also failed. The default output limit of the client stays 4,096 tokens.
By the [results table](#results), a new round needs a new registration.

No result says nothing about the two arms. It shows no gain, no harm and no equality.
The causes of both failures are the causes that the [second round of the first test](output-limit-test-second-round.md#why-there-is-a-second-round) found in its first round. Neither cause is a fault.

| Point | Value |
| --- | --- |
| Outcome | No result |
| Row of the [results table](#results) | "A validity check fails" |
| Failed checks | "Each work request of the client asks for the output limit of its arm", and the check by hand of the `stage=mask` budgets |
| Effect | None. The round gives no comparison of the two arms, and nobody read a grade |

### Output of the calculation block

The [calculation block](#calculation) ran one time, on 2026-12-18 at 17:06 UTC, after all 72 runs were complete and graded on the development server.
It ran in a clean checkout of the commit of the round. This is its unchanged output:

```text
No result: a work request asks for another output limit than its arm
```

The block stops at its first failed check. So it prints no count after the round, no value of an arm and no p-value.
The block read the rows in the order of the runs file of each arm. It checked the registered settings of all 36 rows of arm 4,096 and of the rows of arm 12,288 before the first failed row.

### The two work requests with a smaller limit

The relay records each request of the client. These counts come from the field `body` of the records. They hold no grade.

| Measure | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| Work requests | 251 | 270 |
| Work requests that ask for another output limit | 0 | 2 |

| Run of arm 12,288 | Record | Asked limit | 32,768 minus the asked limit |
| --- | ---: | ---: | ---: |
| go-pig-latin, seed 61 | 7 | 12,037 | 20,731 |
| python-book-store, seed 61 | 7 | 11,274 | 21,494 |

- The endpoint log marks both requests with `compaction=true`: the endpoint recognized them as summary requests of the client.
- For a summary request, OpenCode 2.2.7 asks for the context limit minus its own count of the prompt. This is [cause 1](output-limit-test-second-round.md#cause-1-the-client-asks-for-a-smaller-limit-when-its-context-is-almost-full) of the second round of the first test.
- Both values agree with that rule. This page did not trace the count of the client for these two requests.
- The script of the round stopped after each of these runs. The session of the round read the asked limits in the records, but no grade, and let the round continue. Both runs stay in the rows. No run is repeated.

### Checks before the calculation

| Check | Output |
| --- | --- |
| Rows of each arm | 36 and 36 |
| The cap did not stop the round | Passed: 28,193 of 61,200 GPU seconds |
| Endpoint log lines with `stage=mask` and a budget other than 0 | Failed. Arm 4,096: 209 lines with 28,672 and no other budget. Arm 12,288: 214 lines with 20,480 and 6 lines with other budgets |

The 6 other budgets of arm 12,288 have two causes:

- 2 lines are the two summary requests above: 20,731 and 21,494.
- 4 lines are the second `stage=mask` line of one client request: 26,682, 31,019, 31,248 and 31,860. Each line follows a form check with an empty reply and comes before a form repair call.
  The endpoint subtracts the generated tokens of the first engine call from the asked limit. This is [cause 2](output-limit-test-second-round.md#cause-2-the-endpoint-masks-a-second-engine-call-of-a-request-again) of the second round of the first test.

The log of arm 12,288 has 7 form repair calls. The log of arm 4,096 has none.

### The round

| Input | Value |
| --- | --- |
| Commit of the round | `0ab1594aec535d3e1f2971553b4eb7699781ca0e`, 2026-12-18 |
| SHA-256 of the program `atlas-endpoint` | `6b66886fc2ccc812fd36d59eb1b6acd95ceef1d63efdcfc4cfa080292dd4df89` |
| SHA-256 of the suite copy | `f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525` |
| Switches that are on | `FormChecks`, `Masking`, `AgentSlot`, `SessionSlots`, as in the [first test](output-limit-test-results.md#the-round) |
| Switches that are off | `LoopChecks`, `Candidates` |
| Machine | The development server, for all runs and for the grading. No machine was rented, so the round needs no amendment |
| First scored run | 2026-12-18 at 09:01 UTC |
| Last scored run | Ended on 2026-12-18 at 16:59 UTC |
| Runs | 72 of 72, in the registered order |
| Cost in dollars | 0. The round used no rented machine |

- The manifest of the private records has 1,197 files. SHA-256 of the manifest of the private records: `f040c525c0b3c2501585c7136c1262c6ea731ab88900c8b5f507b4811203ded0`.
  The records stay private, because the suite is private.

| Booking | Start (UTC) | Booked seconds | Completed runs | End |
| --- | --- | ---: | ---: | --- |
| Smoke check | 2026-12-18 06:08 | 1,142 | 4, with no score | Complete |
| 1 | 2026-12-18 09:01 | 6,067 | 16 | Complete |
| 2 | 2026-12-18 10:49 | 6,089 | 18 | Complete |
| 3 | 2026-12-18 12:35 | 6,136 | 16 | Complete |
| 4 | 2026-12-18 14:23 | 4,763 | 12 | Stopped after the first summary request |
| 5 | 2026-12-18 15:49 | 2,551 | 4 | Stopped after the second summary request |
| 6 | 2026-12-18 16:35 | 1,445 | 6 | Complete |
| Total | | 28,193 | 72 scored | |

The total is 7.83 GPU hours. The cap of the round is 17 GPU hours.
An earlier booking 1 was cancelled at 08:00 UTC, before a scored run, when a rented machine was examined. No offer was below the price limit of the guard.

### How the runs ended

These counts come from the fields `status`, `stop` and `error` of the rows. They hold no grade.

| Status | Stop | Arm 4,096 | Arm 12,288 |
| --- | --- | ---: | ---: |
| `ok` | `client_ended`: the client program ended the run | 24 | 29 |
| `ok` | `token_limit`: the generated-token budget of the exercise | 1 | 7 |
| `infra_error` | `client_ended`, with the error "the client exited 1 on message 1" | 11 | 0 |

- The 11 client exits of arm 4,096 count as not delivered, and are not repeated. The [client exit](#faults-gpu-cap-and-result) rule applies.
- No run stopped at the call limit.

### Requests that the endpoint masked or cut

These counts come from the `stage=mask` lines of the log of each endpoint.

| Outcome in the log | Arm 4,096 | Arm 12,288 |
| --- | ---: | ---: |
| `masked` | 2 | 14 |
| `overflow_cut` | 2 | 0 |
| `unchanged` | 247 | 264 |
| All `stage=mask` lines | 251 | 278 |

### Repeated and stopped attempts

| Arm | Repeated attempts | Stopped attempts |
| --- | ---: | ---: |
| 4,096 | 0 | 0 |
| 12,288 | 0 | 0 |

No booking had an engine stop, a memory stop or a harness fault.

### Items that the registration asks for

The registration lists [what the results page must publish](#what-the-results-page-must-publish).

| Item | Where |
| --- | --- |
| The count after the round | Not printed: the calculation block stops before this line |
| The output of the calculation block, the commit, the program hash, the GPU hours and the cost | [Output of the calculation block](#output-of-the-calculation-block), [the round](#the-round) |
| Delivered runs, delivered exercises, GPU seconds and delivered exercises for each GPU hour | Not printed: the calculation block stops before these lines. The GPU time of the bookings is in [the round](#the-round) |
| Recovered and harmed pairs | Not printed |
| Replies cut at the output limit and replies cut by the rest of the run budget | Not printed |
| Client stops after three cut replies, and final claims | Not printed. The client exits are in [how the runs ended](#how-the-runs-ended) |
| Prompt tokens, generated tokens, model calls, GPU seconds for each 1,000 generated tokens and wall-clock time | Not printed |
| Delivered runs of the 6 replay exercises and of the 6 other exercises | Not printed |
| Gains, regressions and uncertainty | None: the round gives no comparison |
| Requests that the endpoint masked or cut | [Requests that the endpoint masked or cut](#requests-that-the-endpoint-masked-or-cut) |
| Repeated and stopped attempts | [Repeated and stopped attempts](#repeated-and-stopped-attempts) |
| Parts on, off and not built | [Parts on, off and not built](#parts-on-off-and-not-built) |
| The totals of the first test | The [first test](output-limit-test-results.md) also gave No result and printed no totals. So there is no table to compare |
| SHA-256 of the manifest of the private records | [The round](#the-round) |

This page calculates no other value from the rows. The registration has one calculation, and it stopped.
The grades stay unread, so that they cannot affect the design of a new registration.

### Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism.
The commit of the round changes only this page after the commit of the first test. So the state is that of the [first test](output-limit-test-results.md#parts-on-off-and-not-built): 16 mechanisms are on, 18 are off, 40 are not built and 17 are deleted.

### What follows

- The default output limit stays 4,096 tokens.
- By the [results table](#results), a new round on these exercises needs a new registration. The [second round of the first test](output-limit-test-second-round.md) shows how the two checks can accept both causes.
- This page makes no new item for the return of the cut reasoning. That rule applies only after No difference or Not tested.
