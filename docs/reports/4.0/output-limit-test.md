# Registration of the test of a higher output limit for the client

Registered on 2026-12-18, before the first run. The rule on this page is frozen before the first run. This page holds no result, and no scored run exists.
Changed on 2026-12-18, before the first run: three points are now exact, the image IDs, the commit order and the reason for 4,096. Each point links to its section: [fixed settings](#fixed-settings), [commands](#commands), [start conditions](#start-conditions), [count before the round](#count-before-the-round) and [part 3, only after Gain](#part-3-only-after-gain). No threshold, seed, task, setting, run order or outcome changed.
The round ran on 2026-12-18. The [result page](output-limit-test-results.md) gives its outcome.
Changed on 2026-12-18, after the round: a [second round](output-limit-test-second-round.md) is registered on its own page. No rule of this page changed.
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 3c, section 3c.6 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** When OpenCode gives each reply 12,288 generated tokens and not 4,096, does the endpoint deliver more runs with correct work?

## Why there is a test

The **output limit** is the largest number of generated tokens for one reply. `atlas connect opencode` writes 4,096 into the configuration of the client.
A reply that stops at this limit is a **cut reply**. A reply that is cut in its reasoning gives no action.
The client stops a run after three cut replies in a row.

- The [replay of the cut requests](run-limit-causes.md#result-of-the-replay) sent 30 cut requests again with more space. 26 of the 30 replies ended by themselves.
  Its registered rule selected the value 12,288.
- The replay did not grade a reply, and it sent only the first cut request of each run again. With 12,288, 9 of the 30 replies are still cut.
- In 40 of 180 stored endpoint runs on the 36 development tasks, a work reply is cut at 4,096 tokens. 22 of these 40 runs, in 16 tasks, are not delivered.

**The hypothesis.** With 12,288 tokens, more runs deliver correct work. No graded run shows this yet.
So the default changes only after this test. [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) asks for a measured gain.

## Arms

| Arm | Client configuration |
| --- | --- |
| 4,096 | `--output-tokens 4096` of `scripts/eval/phase0.py` |
| 12,288 | `--output-tokens 12288` of `scripts/eval/phase0.py` |

- The two arms differ only in `--output-tokens`. The harness writes this value as the output limit into the configuration of the client.
- Both arms use harness arm B (the endpoint), `--context-tokens 32768` and `--generated-token-budget`.
- Both arms use the same endpoint program, built one time from the commit of the round, with no change. All switches are as on `dev` at that commit.
- Each arm has its own endpoint process, `HOME` folder, key file, port and log.
- The [pipeline inventory](pipeline-inventory.md) names the parts of the endpoint that are on, off and not built. The result is about the output limit only. It makes no statement about ATLAS as a whole.

### Two effects of the higher limit are part of the test

1. **Less space for the prompt.** The endpoint keeps the output limit of the request free in the slot of 32,768 tokens.
   So masking has 20,480 tokens for the prompt in arm 12,288, and 28,672 tokens in arm 4,096. Masking shortens more requests in arm 12,288.
2. **Earlier compaction of the client.** A longer reply makes the session of the client longer. The client then compacts its session earlier.

The test does not remove these effects. A user with the higher limit gets them too.

### The fit check

[The advice for the context limit](client-compaction.md#result-the-context-limit-to-name) gives the condition for a full reply in the slot:
context limit <= W - O - D + 16,001. W is the slot window, O is the output limit and D is the tokens that the client does not count.

With the context limit 32,768 and the slot window 32,768, this is: O + D <= 16,001.

| Output limit O | Space left for D |
| ---: | ---: |
| 4,096 | 11,905 |
| 12,288 | 3,713 |

D was not measured. With 12,288, a request can be longer than the slot more often. The engine then gives its context error, and masking tries to make the request fit first.

### Part 3, only after Gain

If the outcome is Gain, part 3 changes `atlas connect opencode`:

- It writes the output limit 12,288 when the served context limit is 32,768 or more.
- It writes 4,096 when the served context limit is smaller.

Below 32,768, the reason depends on the context limit. From 32,000 to 32,767, the buffer of the client is still 16,000, so the condition is the same as for 32,768, and 12,288 fits. The rule keeps 4,096 there, because the result of this round does not apply below 32,768 ([known risks and limits](#known-risks-and-limits)). Below 32,000, the buffer is 15 percent of the context limit, so 12,288 does not fit ([the corrected rule](client-compaction.md#the-corrected-rule)).

No registered page changes its value 4,096. The second Level 1 round and experiment V1 keep 4,096.

## Rule

### Primary measure: delivery

A run is **delivered** when `delivered()` in `scripts/eval/phase0_compare.py` says so: its status is `ok` and its grade is `pass`.

1. For each of the 36 tasks, take the delivered runs of arm 12,288 minus the delivered runs of arm 4,096, over the three seeds.
2. Do the paired sign-change test of `sign_test()` on the 36 differences, one-sided, one time for each direction (Part 5, section 5.5).
3. The limit is 0.10.

### Definitions

- A **work request** is a request of the client with tools. Its **engine calls** are the calls of the endpoint to the engine for that request.
- The part **acts** in a run of arm 4,096 when one engine call of a work request ends with the finish reason `length` at 4,096 generated tokens.
- A run has a **final claim** when its last work request got a reply that ended by itself (finish reason `stop`) with no tool call.
  A refused or withheld request does not count: the client got the refusal text of the harness in place of the reply.
- A **delivered task** of an arm is a task with one or more delivered runs in that arm.
- The **GPU seconds** of a run are the field `gpu_s` of its row. The **cost** of an arm is its GPU seconds for each 1,000 generated tokens.
- A reply is **cut at the output limit** when its engine call ends with the finish reason `length` at the output limit of the arm.
  Each other engine call with the finish reason `length` is **cut by the rest of the run budget**.

### Results

Use the first row whose condition is true.

| Result | Condition | Effect |
| --- | --- | --- |
| No result | The cap stops the round, a run is missing, or a validity check fails | The default stays 4,096. A new round needs a new registration |
| Harm | Arm 12,288 is below, p is 0.10 or less, and the part acts in four or more tasks, in delivered or undelivered runs of arm 4,096 | The default stays 4,096 |
| Not tested | Fewer than four tasks have an undelivered run of arm 4,096 in which the part acts | The default stays 4,096 |
| Gain | Arm 12,288 is above, p is 0.10 or less, and the guard is met | Part 3 changes the default |
| No difference | Each other case | The default stays 4,096. The search for a cause follows ADR 0024 |

**The guard.** When the costs of the two arms differ by more than 5 %, Gain also needs at least as many delivered tasks for each GPU hour in arm 12,288 as in arm 4,096.
The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) give this guard and the rows Not tested and Harm.

A run in which the client stops after three cut replies counts as not delivered. It is not repeated.
A client can also stop because it cannot use a reply that ended at the token limit of the run. Rule 2 of [the two counting rules](../../../scripts/eval/README.md#the-two-counting-rules) gives that row the stop `token_limit`, and the grade of the final work folder counts.

### Validity checks

The calculation block stops with "No result" when one of these checks fails:

- Each row has the registered suite, model, context limit, images and budget, and the output limit of its arm. Both arms have the same commit of the harness.
- The two folders hold 216 rows, one for each task, seed and arm, and the runs started in the registered order.
- Each work request of the client asks for the output limit of its arm.

These checks are done by hand, before the calculation:

- The cap did not stop the round.
- In the log of each endpoint, each line with `stage=mask` and a budget other than 0 has the budget 28,672 in arm 4,096 and 20,480 in arm 12,288.

### Count before the round

The run rules ask for four or more tasks with an undelivered run of arm 4,096 in which the part acts.
The [count block](#count-block) reads the endpoint arm of three stored sets: the [Level 1 check](level-1-check-results.md), the [masking check](level-1-masking-check-results.md) and the count on the 12 new tasks. All three used the output limit 4,096.

The plan session counted 17 of 36 tasks, in 180 runs, before this rule was written. So the rule was written with this count known.
The commit of this rule is before the count of the build. The count follows in a later commit. One commit after the count adds one sentence to the [rule](#results). The sentence names rule 2 of [the two counting rules](../../../scripts/eval/README.md#the-two-counting-rules). That rule was on `dev` before the first commit of this page, in [pull request #1675](https://github.com/inferstep/ATLAS/pull/1675). The sentence changes no threshold and no outcome. The order is in [pull request #1676](https://github.com/inferstep/ATLAS/pull/1676), and the commit is `17f7614e`.

The count block gave the same totals in two runs on 2026-12-18:

| Measure | Count |
| --- | ---: |
| Runs | 180 |
| Work requests that ask for another output limit | 0 |
| Runs in which the part acts | 40, in 22 tasks |
| Undelivered runs in which the part acts | 22, in 16 tasks |

The plan session counted 48 runs, 25 undelivered runs and 17 tasks. Its count used each engine call with the finish reason `length`.
The 8 runs of the difference have a cut only in a side request of the client, for example a title. The engine cut these replies at their own smaller allowance, not at 4,096.
The rule counts only work requests, so 16 tasks is the count of the rule. It is more than the four tasks that the rule needs.

### Power

Only a task with a difference between the arms adds evidence.

| Tasks that gain by the same number of runs, with no task that loses | p | Result |
| ---: | ---: | --- |
| 3 | 1/8 | No difference |
| 4 | 1/16 | Gain |

The part acts in fewer than half of the tasks. In the other tasks the difference comes only from chance and from the two effects above. These tasks can hide a gain.

## Tasks

The round has all 36 tasks of the private suite tag `phase0-development-split-v3`: the 24 first tasks and the 12 new tasks.

- No task is selected by its cut replies, because the higher limit can also do harm in the other tasks.
- The claim trial exercises are not in the round. They selected the value 12,288, and they have no size group.
- The private round record holds the identifiers, because the suite is private.

## Seeds and run order

The seeds are 56, 57 and 58. The round has 36 tasks, three seeds and two arms, thus 216 runs.

- Other rounds used or reserved the seeds 20 to 55.
- On 2026-12-18 a scan of the 181 stored files `runs.jsonl` on the development server found no run with the seed 56, 57 or 58.
- A new scan before the first scored run must find no run with one of these seeds.

Run seed 56 for all 36 tasks in the order of the task identifier, then seed 57, then seed 58.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 56, 58 | 4,096, 12,288 |
| 57 | 12,288, 4,096 |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Fixed settings

The model file, the engine and the engine settings are those of the [second round of the reasoning loop check](reasoning-loop-check-second-round.md#fixed-settings), the same in both arms.
The rows of that table for the suite, the client, the output limit and the limits of a task do not apply. This table gives them:

| Input | Setting |
| --- | --- |
| Suite | `phase0-development-split-v3`, commit `3f149fde8dfa847a09e1bcf5a24fccbdff56c567`, all 36 tasks. SHA-256 of `suite.json`: `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |
| Client | OpenCode 2.2.7 with ripgrep, image ID `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader | Image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Context limit of the client | 32,768 tokens in both arms |
| Output limit of the client | 4,096 or 12,288 tokens, by the arm |
| Limits of a task | `--generated-token-budget`: short 36 calls and 13,000 generated tokens, medium 64 calls and 16,000, long 120 calls and 25,000 |

The suite and its SHA-256 are those of [experiment V1](candidate-path-v1.md). The limits of a task are those of [the limits of a run](generated-token-budget.md#the-limits-of-a-run).
The budget is equal for both arms, and it does not change in the round.

Compare the engine build, the image, the flags, the slots and the SHA-256 of the model file with the table of the second round before the first run of each booking or rental.
The rows of the harness do not hold these values. So this step by hand is their only check. Give the client image and the grader image to the harness by the image IDs of this table, not by a tag. The harness writes the given name in the field `ref` of each row, and the calculation block compares `ref` with the ID. With a tag, the round ends with "No result" only after all 216 runs.

### Machine

All runs are on one machine. A dated amendment on this page names the machine before the first scored run.
The times of the two arms are then comparable, because they come from the same card.

The hidden tests never go to a rented machine. On a rented machine, the rules for [the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply.
The development server then grades the packed work folders, as in the [amendment of the second round](reasoning-loop-check-second-round.md#amendment-before-the-first-scored-run).

## Amendment before the first scored run

Added on 2026-12-18 at 07:35 UTC. No scored run of this round exists at this time.
It changes no limit, seed, task, run order, setting, outcome, fault rule, GPU cap or line of the calculation block.

**Commit.** The harness and the program use the commit `04173dde7aab349a67788541dd9cb9ba742d52cb` of `dev`.
The commit does not change after this amendment, also when newer code merges.
The program `atlas-endpoint` was built from this commit with Go 1.26.2. Its SHA-256 is `17b7553e7be20ada1e98bc29980b6b9de578d2e6e75c9687b92e40f01b97fc06`.
Both arms use this one program.

**Machine.** Both arms run on one rented machine, because other tests use the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66562846, host id 863486, machine id 159124 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.1385 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 06:39 UTC.
  Both replies are equal to those of the development server.
- The [smoke check](#start-conditions) passed on this machine at 07:13 UTC. Both programs stopped after it.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**Money.** The limit for all rented machines together is 50 dollars. They used 12.64 dollars before this rental.

**The hidden tests stay on the development server.** The rules for
[the rented machine and the hidden tests](candidate-path-v1.md#the-rented-machine-and-the-hidden-tests) apply:

- The machine gets the 36 tasks with no hidden test and no reference solution. The fields that give a part of an answer are empty.
- The check file on the machine tests nothing. At each point where the harness grades, it packs the work folder into the private record.
- The SHA-256 of `suite.json` on the machine is `75d48aaca3610566425bb04dd73d6218e61195198a2e2ba2c8d4b41a05469399`.
  The smoke check compares its rows with this SHA-256.
- After the last run, the development server opens each packed folder and runs the hidden tests on its processor.
  It uses the registered suite, the grader image and the grading functions of the harness.
- The hand checks and the [calculation](#calculation) read the rows that the development server graded. These rows have the SHA-256 of the registered suite.
- No key, token or secret of the project goes to the machine. The endpoint keys are made there.

**Grading at home with the generated-token limits.** The grading on the development server gives the function `delivery` the generated tokens of each row.
It also gives the generated-token limits of the row, as the harness does with `--generated-token-budget`.
The reason: the grading script of the earlier rented rounds compared all tokens of a run with the limits of the suite for all tokens.

Before this amendment, this method graded 60 stored runs again: the 24 runs of the seed 50 of the [second Level 1 round](level-1-second-round.md) and the 36 runs on the 12 new tasks of [experiment V1](candidate-path-v1.md).
Each grade, check and grade reason was equal to the stored one. An invented row with the budget `generated_tokens` and generated tokens equal to its limit got the grade pass.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`. The commit of the round contains it, and the harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of the program, the 36 identifiers and the result of the seed scan.
3. The new seed scan found none of the seeds 56, 57 and 58.
4. The amendment that names the machine is published.
5. The smoke check passed.

**Smoke check.** Run one short, one medium and one long task in both arms with the seed 99. These runs do not count, and nobody reads their grades.
The check passes when all of these points are true:

- The work requests of the client ask for 4,096 tokens in arm 4,096 and for 12,288 tokens in arm 12,288.
- Each row passes `check_settings(row, "B", registered(arm))`, the check of the [calculation block](#calculation). So it has the registered suite, model, context limit, both image IDs, the budget `generated_tokens` and the output limit of its arm.
- The log of each endpoint has lines with `stage=mask`, with the budget of its arm.

On a rented machine, the amendment that names the machine gives the SHA-256 of `suite.json` there. The smoke check compares the rows with that value.

Each smoke check has a new folder of its own in `ROUND`: `$ROUND/smoke-1`, then `$ROUND/smoke-2` for the next one.
Before the first scored run, stop both programs. Start them again with `$ROUND/home-4096` and `$ROUND/home-12288`, and with new logs.
The folders of the round then hold no row of a smoke check. With such a row, the calculation block stops with "No result".

## Faults, GPU cap and result

- **GPU cap.** The cap is 30 GPU hours, with setup and smoke check included. If the cap stops the round, there is no result.
- **No early result.** Nobody calculates a result or reads a grade before all 216 runs are complete. The calculation runs one time.
- **Client exit.** The client can stop after three cut replies, or end with an error after replies of the model. This is not a harness fault. The run counts as not delivered, with no repeat.
- **Repeated run.** The rules for [the row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) apply. `ARM` is `4096` or `12288`.
- **Lost machine.** Before the first scored run, start again on a different machine with a new amendment and a new smoke check.
  After the first scored run, stop. The round continues on a different machine only with a new dated amendment, before a person reads a grade.

| Cost | Value |
| --- | ---: |
| Engine seconds for each 1,000 generated tokens in the stored endpoint runs | about 24 |
| Estimate for 216 runs with the old run limits | about 12 GPU hours |
| Estimate for 216 runs that use all of their generated tokens | about 28 GPU hours |
| Price of one hour on a rented machine | about 0.2 dollars |
| Estimate for the round on a rented machine | about 3 to 7 dollars |

Check the money that is left for rented machines before a rental.

## Commands

`ROUND` is the private folder of the round, and `CHECKOUT` is the clean checkout of its commit. Build the program and write down its SHA-256:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint"
```

Start one process of the program for each arm. `DOOR` is the engine door of the harness as HOST:PORT.

```sh
HOME="$ROUND/home-4096" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-4096" \
  ATLAS_PROXY_PORT=8090 "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-4096.log"
HOME="$ROUND/home-12288" ATLAS_INFERENCE_URL="http://$DOOR" ATLAS_ENDPOINT_KEY_FILE="$ROUND/endpoint-key-12288" \
  ATLAS_PROXY_PORT=8091 "$ROUND/atlas-endpoint" 2>> "$ROUND/endpoint-12288.log"
```

Do one run of each arm for each pair, in the order of the table. `ARM` is `4096` or `12288`.
`ENDPOINT` is the address of the program of that arm, and `PHASE0_API_KEY` holds its key. `CLIENT` and `GRADER` are the image IDs of the [fixed settings](#fixed-settings).

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm B --tasks "$TASK" --seeds "$SEED" --out "$ROUND/$ARM" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --endpoint-url "$ENDPOINT" --engine-door "$DOOR" \
  --model default --context-tokens 32768 --output-tokens "$ARM" --generated-token-budget >> "$ROUND/harness.log"
```

The harness prints the grade of each run on its standard output. Nobody reads `harness.log` before all 216 runs are complete.

After all runs are complete, count the outcomes and the budgets of masking in the log of each arm:

```sh
for arm in 4096 12288; do
  echo "$arm"
  grep 'stage=mask ' "$ROUND/endpoint-$arm.log" | grep -oE 'outcome=[a-z_]+|budget=[0-9]+' | sort | uniq -c
done
```

The requests that the endpoint masked or cut have the outcomes `masked`, `overflow_masked`, `overflow_cut` and `overflow_unfitted`.

### Calculation

After all runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`.
The file `tasks.txt` in `ROUND` holds the 36 task identifiers, one on each line. Run the block from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/4096" "$ROUND/12288" "$ROUND/tasks.txt"
```

```python
import sys
from fractions import Fraction
from pathlib import Path
from client_compaction import SUMMARY, marks
from phase0_compare import STRATA, SIGNIFICANCE, check_settings, delivered, measure, read_jsonl, sign_test
from phase0_relay import ENGINE_CALL, read_reply
from reasoning_loop_gain import read_run

ARMS = ("4096", "12288")
SEEDS, LOW_FIRST = (56, 57, 58), (56, 58)
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
folders = dict(zip(ARMS, (Path(sys.argv[1]), Path(sys.argv[2]))))
tasks = sorted(Path(sys.argv[3]).read_text().split())


def registered(arm):
    """The registered settings of one arm: check_settings stops when a row has another value."""
    return {
        "suite_sha256": "daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00",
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
        check_settings(row, "B", references[arm])
        key = arm, row["task"], row["seed"]
        rows[key] = row
        records[key] = read_jsonl(folder / row["requests_file"], "request file")
        starts.append((row["started_utc"], key))
        if any(r["kind"] == "work" and asked_limit(r) != int(arm) for r in records[key]):
            sys.exit("No result: a work request asks for another output limit than its arm")
order = {seed: ARMS if seed in LOW_FIRST else ARMS[::-1] for seed in SEEDS}
planned = [(arm, task, seed) for seed in SEEDS for task in tasks for arm in order[seed]]
if len(tasks) != 36 or len(starts) != len(planned) or [key for _, key in sorted(starts)] != planned:
    sys.exit("No result: a run is missing, or the runs did not start in the registered order")
if references["4096"].get("driver commit") != references["12288"].get("driver commit"):
    sys.exit("No result: the two arms have different commits of the harness")


def work_calls(key):
    """(generated tokens, finish reason) of each engine call of a work request."""
    run = read_run(rows[key], records[key])
    return [(call.generated, call.finish) for request in run.requests for call in request.calls]


def final_claim(key):
    """The last work request got a reply that ended by itself with no tool call."""
    work = [r for r in records[key] if r["kind"] == "work"]
    last = max(work, key=lambda r: r["request"], default={})
    if "refused" in last or last.get("withheld", True):
        return False  # the client got the refusal text of the harness, or no reply
    _, finish, tool_call = read_reply(last["reply"])
    return finish == "stop" and not tool_call


def compactions(key):
    client = [r for r in records[key] if r["kind"] != ENGINE_CALL]
    return sum(label == SUMMARY for label in marks(client).values())


runs = {key: measure(rows[key], records[key]) for key in rows}
won = {key for key in rows if delivered(rows[key])}
acting = {key for key in rows if key[0] == "4096" and (4096, "length") in work_calls(key)}


def differences(arm_up, arm_down):
    """For each task, the delivered runs of arm_up minus those of arm_down."""
    return [sum(((arm_up, task, seed) in won) - ((arm_down, task, seed) in won) for seed in SEEDS) for task in tasks]


p_above, p_below = sign_test(differences("12288", "4096")), sign_test(differences("4096", "12288"))
tasks_acting = len({task for _, task, _ in acting})
tasks_acting_undelivered = len({key[1] for key in acting if key not in won})

totals = {}
print(f"Pairs: {len(planned) // 2}")
for arm in ARMS:
    keys = [key for key in rows if key[0] == arm]
    calls = [call for key in keys for call in work_calls(key)]
    gpu_s = sum(runs[key].gpu_s for key in keys)
    generated = sum(runs[key].generated_tokens for key in keys)
    delivered_tasks = len({key[1] for key in keys if key in won})
    totals[arm] = {"cost": Fraction(gpu_s) * 1000 / generated, "per_hour": Fraction(delivered_tasks) * 3600 / Fraction(gpu_s)}
    print(f"Arm {arm}")
    print(f"  Runs with a final claim: {sum(final_claim(key) for key in keys)}")
    print(f"  Delivered runs: {sum(key in won for key in keys)}")
    print(f"  Delivered tasks: {delivered_tasks}")
    print(f"  Delivered tasks for each GPU hour: {float(totals[arm]['per_hour']):.3f}")
    print(f"  Replies cut at the output limit: {sum(call == (int(arm), 'length') for call in calls)}")
    print(f"  Replies cut by the rest of the run budget: {sum(c[1] == 'length' and c[0] != int(arm) for c in calls)}")
    print(f"  Compactions of the client: {sum(compactions(key) for key in keys)}")
    print(f"  Prompt tokens: {sum(sum(runs[key].tokens) for key in keys)}")
    print(f"  Generated tokens: {generated}")
    print(f"  Model calls: {sum(rows[key]['calls'] for key in keys)}")
    print(f"  GPU seconds: {gpu_s:.1f}")
    print(f"  Wall-clock seconds: {sum(runs[key].wall_s for key in keys):.1f}")
    print(f"  GPU seconds for each 1,000 generated tokens: {float(totals[arm]['cost']):.3f}")
    for stratum in STRATA:
        group = [key for key in keys if rows[key]["stratum"] == stratum]
        print(f"  {stratum}: runs {len(group)}, delivered {sum(key in won for key in group)}, "
              f"final claims {sum(final_claim(key) for key in group)}")
print(f"12,288 above 4,096: p = {p_above}")
print(f"12,288 below 4,096: p = {p_below}")
print(f"Tasks with a 4,096 run in which the part acts: {tasks_acting}")
print(f"Tasks with an undelivered one of these runs: {tasks_acting_undelivered}")

cost_ratio = totals["12288"]["cost"] / totals["4096"]["cost"]
guard_met = abs(cost_ratio - 1) <= Fraction(5, 100) or totals["12288"]["per_hour"] >= totals["4096"]["per_hour"]
print(f"Cost of 12,288 divided by cost of 4,096: {float(cost_ratio):.3f}. Guard met: {guard_met}")
if p_below <= SIGNIFICANCE and tasks_acting >= 4:
    outcome = "Harm"
elif tasks_acting_undelivered < 4:
    outcome = "Not tested"
elif p_above <= SIGNIFICANCE and guard_met:
    outcome = "Gain"
else:
    outcome = "No difference"
print(f"Outcome, if the checks by hand passed: {outcome}")
```

The block prints no task identifier and no text of a record. It gives the outcome only for the rows of the [results table](#results) after No result.
The validity checks by hand come first.

### Count block

This block gives the [count before the round](#count-before-the-round). It reads the endpoint arm of stored sets with the output limit 4,096.
Each argument is one output folder of `scripts/eval/phase0.py`. Run it from a checkout of this commit:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 count.py FOLDER...
```

```python
import sys
from pathlib import Path
from phase0_compare import delivered, read_jsonl
from reasoning_loop_gain import read_run

runs = tasks = 0
acting_tasks, acting_undelivered_tasks = set(), set()
acting_runs = acting_undelivered_runs = other_limits = 0
for folder in map(Path, sys.argv[1:]):
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        if row["arm"] != "B" or row["output_tokens"] != 4096:
            sys.exit("A row is not an endpoint run with the output limit 4,096")
        records = read_jsonl(folder / row["requests_file"], "request file")
        other_limits += sum(r["kind"] == "work" and r["body"].get("max_completion_tokens") != 4096 for r in records)
        calls = [call for request in read_run(row, records).requests for call in request.calls]
        runs += 1
        if any(call.generated == 4096 and call.finish == "length" for call in calls):
            acting_runs += 1
            acting_tasks.add(row["task"])
            if not delivered(row):
                acting_undelivered_runs += 1
                acting_undelivered_tasks.add(row["task"])
print(f"Runs: {runs}")
print(f"Work requests that ask for another output limit: {other_limits}")
print(f"Runs in which the part acts: {acting_runs}, in {len(acting_tasks)} tasks")
print(f"Undelivered runs in which the part acts: {acting_undelivered_runs}, in {len(acting_undelivered_tasks)} tasks")
```

## What the results page must publish

- The count after the round, by the definition of this page, before the outcome.
- The unchanged output of the calculation block, the commit, the program hash, the GPU hours and the cost in dollars.
- For each arm, side by side: the runs with a final claim, the delivered runs, the delivered tasks and the delivered tasks for each GPU hour.
- For each arm: the replies cut at the output limit and the replies cut by the rest of the run budget, as two numbers.
- For each arm: the compactions of the client, and the requests that the endpoint masked or cut, from the log.
- For each arm: the prompt tokens, the generated tokens, the model calls, the GPU seconds and the wall-clock time.
- For each arm: the numbers of the short, medium and long tasks. They are descriptive.
- The runs of each arm that the token limit, the call limit or a client exit stopped.
- The repeated and stopped attempts of each arm with their causes.
- The parts that were on, off and not built, with a link to the pipeline inventory.
- The SHA-256 of the manifest of the private records. The records stay private, because the suite is private.

## Known risks and limits

- **A short task has 13,000 generated tokens.** One reply of 12,288 tokens uses almost the full run. Then little is left for the next reply.
  The budget is equal for both arms and does not change. So this limit of the design counts against arm 12,288 in the short tasks.
- **The two effects of the higher limit.** Less space for the prompt and an earlier compaction can count against arm 12,288. The test measures them together with the gain.
- **Few tasks with a cut reply.** In the stored runs, the part acts in fewer than half of the tasks. A gain in these tasks can be too small to show in a test of 36 tasks.
- **The replay was not graded.** The replay of the cut requests showed that most cut replies end with more space. It did not show that the work is correct.
- The result applies to this model file, this client, these limits and these 36 tasks. It does not apply to a context limit below 32,768.
- No difference does not prove that the arms are equal. A test with 36 tasks and three seeds can miss a true gain or a true loss.
