# Registration of the second round of the test of a higher output limit for the client

Registered on 2026-12-18, before the first run. This page holds no result.
The round ran on 2026-12-18 and 2026-12-19. The [result page](output-limit-test-second-round-results.md) gives its outcome.
Added on 2026-12-19: a third round is registered on [its own page](output-limit-test-third-round.md). No rule of this page changed.
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 3c, section 3c.6 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** The question is that of the [first registration](output-limit-test.md): when OpenCode gives each reply 12,288 generated tokens and not 4,096, does the endpoint deliver more runs with correct work?
The [result page of the first round](output-limit-test-results.md) gives No result.

## Why there is a second round

The first round stopped after 66 of the 216 registered runs. Two validity checks failed:

- A work request of the client asked for an output limit that is not the limit of its arm.
- The log of each endpoint has `stage=mask` lines with a budget other than the budget of its arm.

The **budget** of a `stage=mask` line is the number of prompt tokens that masking keeps in the slot of 32,768 tokens.
It is 32,768 minus the output limit of the request. The endpoint writes the budget 0 when the request has no tool result.

The causes of the two failures are known. Neither cause is a fault.
The first round has no outcome, and nobody read a grade of it.

### Cause 1: the client asks for a smaller limit when its context is almost full

OpenCode 2.2.7 is the client of the [fixed settings](output-limit-test.md#fixed-settings).
It sets the output limit of each request with tools to the smaller of two values: its configured limit, and the space that it counts as free.
The limit is never below 1,024 tokens.

- For a [summary request](client-compaction.md#the-recognizer), the free space is the context limit minus the count of the client.
- For other requests, the free space is 99 % of the context limit minus the count. The count adds 15 % to the part that the client estimates.

One work request of the first round asked for 9,469 tokens. It is request 17 of the run of arm 12,288 in the 33rd task of seed 56.

- It was a summary request.
- The reply before it stopped at 12,288 generated tokens, after a prompt of 10,290 tokens. Together, this is 22,578 tokens.
- The client counted 23,299 tokens and asked for 32,768 - 23,299 = 9,469 tokens.
- The other 721 tokens of the count are not traced. They fit the estimate of the client for the messages after its last reply.

This behaviour is a third effect of the higher limit. It is part of the test, as are the [two effects of the first registration](output-limit-test.md#two-effects-of-the-higher-limit-are-part-of-the-test).
The reason is the same: a user with the higher limit gets it too.

### Cause 2: the endpoint masks a second engine call of a request again

The first round has 11 lines with `stage=mask` whose budget is not 0 and not the budget of the arm.
10 of these 11 lines are the second `stage=mask` line of one client request.

- After some replies, the endpoint makes a second engine call for the same client request.
  `services/proxy/internal/endpoint/form_selection.go` does this after a form check fails, also for a cut reply.
- `services/proxy/internal/endpoint/form_request.go` subtracts the generated tokens of the first engine call from the asked limit.
  The endpoint masks the request again with the rest of the limit.
- So each of the 10 budgets is 32,768 minus the asked limit plus the generated tokens of the first engine call.
- 2 of the 10 lines are form repair calls. 8 lines are calls after a reply that the rest of the run budget cut.
  The relay refused these 8 calls at the token limit of the run.

The 11th line is the first line of request 17: 32,768 - 9,469 = 23,299.

## What stays the same

These parts are those of the first registration. This page links to them and does not change them:

- the [arms](output-limit-test.md#arms) and the [two effects](output-limit-test.md#two-effects-of-the-higher-limit-are-part-of-the-test) of the higher limit,
- the [primary measure](output-limit-test.md#primary-measure-delivery), the [definitions](output-limit-test.md#definitions), the [result table and the guard](output-limit-test.md#results),
- the [power](output-limit-test.md#power), the [tasks](output-limit-test.md#tasks), the [fixed settings](output-limit-test.md#fixed-settings) and the [machine rules](output-limit-test.md#machine),
- the [faults and the GPU cap of 30 hours](output-limit-test.md#faults-gpu-cap-and-result), and the [commands](output-limit-test.md#commands), except the command of the [calculation](#calculation),
- [what the results page must publish](output-limit-test.md#what-the-results-page-must-publish) and the [known risks and limits](output-limit-test.md#known-risks-and-limits).

On a rented machine, the rules of the [amendment of the first round](output-limit-test.md#amendment-before-the-first-scored-run) for the hidden tests and for the grading at home apply.
A dated amendment on this page names the commit, the program and the machine before the first scored run.

## Differences from the first round

| Difference | First round | This round | Reason |
| --- | --- | --- | --- |
| Seeds | 56, 57, 58 | 62, 63, 64. See [seeds and run order](#seeds-and-run-order) | A new round needs new seeds |
| Check of the work requests | Each work request asks for the limit of its arm | The first work request of a run asks for the limit of its arm. A later one can ask for a smaller limit. See [point 2](#validity-checks) | Cause 1 |
| Check of the mask budgets | By hand: one budget for each arm | In the calculation block: the limit of each client request gives its first budget. See [point 3](#validity-checks) | Causes 1 and 2 |
| Two counts for each arm | None | The block prints them. See [counts](#counts-of-the-two-causes) | They show how often the two causes occur |
| Smoke check | The work requests ask for the limit of the arm | The checks of points 2 and 3. See [smoke check](#start-conditions) | Causes 1 and 2 |
| Checks by hand | The cap and the mask budgets | The cap only | Point 3 moves into the block |
| Count before the round | The count block ran | No new count. See [count before the round](#count-before-the-round) | The tasks and the definition of the count did not change |

There is no other difference.

## Seeds and run order

The seeds are 62, 63 and 64. The round has 36 tasks, three seeds and two arms, thus 216 runs.

| Seeds | Use |
| --- | --- |
| 20 to 61 | Used or reserved by other rounds |
| 99 | Smoke checks, with no score |

On 2026-12-18, a scan read 254 `runs.jsonl` files on the development server. No file had a run with the seed 62, 63 or 64.
A new scan before the first scored run must find no run with one of these seeds.

Run seed 62 for all 36 tasks in the order of the task identifier, then seed 63, then seed 64.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 62, 64 | 4,096, 12,288 |
| 63 | 12,288, 4,096 |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Amendment before the first scored run

Added on 2026-12-18 at 17:38 UTC. No scored run of this round exists at this time.
It changes no limit, seed, task, run order, setting, result row, validity check, fault rule, GPU cap or line of the calculation block.

**Commit.** The harness and the program use the commit `2ca9bd2190078705de08d9a383955cd85a2a29b3` of `dev`.
The commit does not change after this amendment, also when newer code merges.
The program `atlas-endpoint` was built from this commit with Go 1.26.2. Its SHA-256 is `1d3e520c0db4af29e3da7269f5ed6097d779f88c4f703f9cffbe89cb6c7d4083`.
Both arms use this one program.

**Machine.** Both arms run on one rented machine, because other tests use the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66644791, host id 863486, machine id 159124 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.1385 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 17:02 UTC.
  Both replies are equal to those of the development server. The comparison found 0 different replies.
- The [smoke check](#start-conditions) passed on this machine at 17:34 UTC. Both programs stopped after it.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**Money.** The limit for all rented machines together is 50 dollars. They used 13.58 dollars before this rental.

**The hidden tests stay on the development server.** The rules of the [amendment of the first round](output-limit-test.md#amendment-before-the-first-scored-run)
for the hidden tests and for the grading at home apply:

- The machine has no hidden test, no reference solution and no key, token or secret of the project.
- The SHA-256 of `suite.json` on the machine is `5c3fc15065593f5aed93593aeb68bbf8d73e46360a5955decf493743d991d095`.
- The smoke check and the checks after each block use the [calculation block](#calculation) with only this value changed in `registered`.
- The check by hand and the calculation read the rows that the development server graded. These rows have the SHA-256 of the registered suite.
- Before this amendment, the grading at home graded the 60 stored runs of the first amendment again.
  Each grade, check and grade reason was equal to the stored one.
  An invented row with the budget `generated_tokens`, a check that passes and generated tokens equal to its limit got the grade pass.

**Early stop.** After each block of runs, a check runs the calculation block on the rows and the endpoint logs of the round until then.
While the round has fewer than 216 runs, the block must stop with "No result: a run is missing, or the runs did not start in the registered order".
When it stops with a different text, a check of [point 1, 2 or 3](#validity-checks) failed. Then the round stops, and the result is No result.
The reason: the registered block gives No result for such a failure at the end of the round too. So the early stop changes no result. It only saves machine time.
The block does these checks before it reads a grade, so the check after a block reads no grade.

## Amendment after the loss of the first machine

Added on 2026-12-18 at 20:51 UTC. The round has 43 scored runs at this time. Nobody read a grade, a total or the log of the harness.
It changes no limit, seed, task, run order, setting, result row, validity check, fault rule, GPU cap or line of the calculation block.
The commit, the program and the rules for the hidden tests of the [first amendment](#amendment-before-the-first-scored-run) stay.

**The loss.** On 2026-12-18 at 19:50 UTC, the watchdog of the rented machines stopped the machine of the first amendment.
The machine had reached its planned hours, because the operator did not raise them after the setup. This was an error of the operator.
The watchdog then copied the records to the development server and destroyed the machine. Each copied file has an equal SHA-256.

- At the loss, the first 21 pairs of seed 62 were complete. The run of arm 4,096 of the 22nd pair had its row.
- The run of arm 12,288 of the 22nd pair had started a few seconds before. Its client had sent one request. The run has no row and no request file.
- The endpoint log of arm 12,288 has 3 lines of this request. None of them is a `stage=mask` line.
- The check after the block ran on the copy, with these 3 lines in the log. The calculation block stopped with "No result: a run is missing, or the runs did not start in the registered order".
  So points 1, 2 and 3 passed for the 43 rows.

**The second machine.** The round continues by the rule for a [lost machine](output-limit-test.md#faults-gpu-cap-and-result), on a new virtual machine of the same host.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66673059, host id 863486, machine id 159124 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.1385 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 20:40 UTC.
  Both replies are equal to those of the development server. The comparison found 0 different replies.
- The machine got the records of the first machine: the rows, the request files, the work folders, the bookings, both endpoint logs and the log of the harness.
  Each file has the SHA-256 of the copy on the development server.
- The two endpoint processes get new home folders and new key files. The endpoint keys each saved session to the session header of the client, and each run of the client has a new value.
  So no later run uses a saved session of the first machine.
- The rule for a lost machine after the first scored run asks for no new smoke check. The checks after each block stay.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**The stopped run.** The first run on the second machine is the run of arm 12,288 of the 22nd pair of seed 62.
The [rules for a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) apply: the work folder of the stopped attempt moves to the folder of the attempts, and the run starts again before any other run.
The [known limit](#known-limits-of-the-new-checks) "a repeated run gives No result" comes from a `stage=mask` line of a stopped attempt with no client record.
This attempt has no such line. So the calculation block decides the result, as registered.

**Money.** The rented machines used 14.01 dollars before this rental. The first machine of this round cost 0.43 dollars.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`. The commit of the round contains it, and the harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of the program, the 36 identifiers and the result of the seed scan.
3. The new seed scan found none of the seeds 62, 63 and 64.
4. The amendment that names the machine is published.
5. The smoke check passed.

**Smoke check.** Run one short, one medium and one long task in both arms with the seed 99. These runs do not count, and nobody reads their grades.
Each smoke check has a new folder of its own in `ROUND`, as in the [first registration](output-limit-test.md#start-conditions). Its endpoint logs are in that folder.
The check passes when all of these points are true:

- The first work request of each smoke run asks for the limit of its arm.
- The checks of [points 2 and 3](#validity-checks) pass on the rows and the logs of the smoke check.
  Run the [calculation block](#calculation) on the folders and the logs of the smoke check. The checks passed when the block stops with "No result: a run is missing, or the runs did not start in the registered order".
- Each row passes `check_settings(row, "B", registered(arm))`, the check of the calculation block.
- The log of each endpoint has lines with `stage=mask`.

On a rented machine, the amendment that names the machine gives the SHA-256 of `suite.json` there. The smoke check compares the rows with that value.
For the smoke check, the block then has that value in `registered`.
Before the first scored run, stop both programs. Start them again with `$ROUND/home-4096` and `$ROUND/home-12288`, and with new logs.

## Validity checks

The calculation block stops with "No result" when one of these checks fails:

1. Each row has the registered suite, model, context limit, images and budget, and the output limit of its arm.
   Both arms have the same commit of the harness. The two folders hold 216 rows, one for each task, seed and arm, and the runs started in the registered order.
2. **The work requests.** The first work request of each run asks for the output limit of its arm.
   Each later work request asks for the output limit of its arm, or for a smaller limit L with 1,024 <= L <= max(1,024, 32,768 - T).
   T is `prompt_tokens` plus `completion_tokens` in the usage of the reply to the previous work request of the same run. T is 0 when that reply has no usage.
3. **The mask budgets.** The block reads `endpoint-4096.log` and `endpoint-12288.log`.
   For each `request_id`, take its `stage=mask` lines with a budget other than 0, in the order of the log.
   - The first budget is 32,768 minus the limit that the client request with that reply id asked.
   - Each later budget is larger than the budget before it, and 32,768 or less.
   - A `request_id` with no client record fails the check.

The reply id of a client request is the `id` in the first part of its reply. The endpoint writes its `request_id` there.

This check is done by hand, before the calculation: the cap did not stop the round.

### Counts of the two causes

For each arm, the block prints two counts:

- the number of work requests that ask for a smaller limit than the arm,
- the number of mask lines of point 3 after the first line of a request.

These counts are descriptions. They are not outcome measures, and they decide nothing.

### Count before the round

The count before the round is the [count of the first registration](output-limit-test.md#count-before-the-round): 16 tasks with an undelivered run of arm 4,096 in which the part acts.
The tasks and the definition of the count did not change, so this page does not count again.

## Calculation

After all runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`.
The file `tasks.txt` in `ROUND` holds the 36 task identifiers, one on each line. Run the block from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/4096" "$ROUND/12288" "$ROUND/tasks.txt" \
  "$ROUND/endpoint-4096.log" "$ROUND/endpoint-12288.log"
```

The block is the [block of the first registration](output-limit-test.md#calculation) with these changes: the seeds, the checks of points 2 and 3, and the two counts.

```python
import re
import sys
from fractions import Fraction
from pathlib import Path
from client_compaction import SUMMARY, marks
from phase0_compare import STRATA, SIGNIFICANCE, check_settings, delivered, measure, read_jsonl, sign_test
from phase0_relay import ENGINE_CALL, read_reply, reply_parts
from reasoning_loop_gain import read_run

ARMS = ("4096", "12288")
SEEDS, LOW_FIRST = (62, 63, 64), (62, 64)
FLOOR, WINDOW = 1024, 32768
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
MASK_LINE = re.compile(r"request_id=(\S+) stage=mask .*budget=(\d+)")
folders = dict(zip(ARMS, (Path(sys.argv[1]), Path(sys.argv[2]))))
tasks = sorted(Path(sys.argv[3]).read_text().split())
logs = dict(zip(ARMS, (Path(sys.argv[4]), Path(sys.argv[5]))))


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
        if any(not before < after <= WINDOW for before, after in zip(budgets, budgets[1:])):
            sys.exit("No result: a later mask budget of a request is not larger than the budget before it")
        later += len(budgets) - 1
    return later


rows, records, starts, references = {}, {}, [], {}
smaller = dict.fromkeys(ARMS, 0)
for arm, folder in folders.items():
    references[arm] = registered(arm)
    for row in read_jsonl(folder / "runs.jsonl", "runs file"):
        check_settings(row, "B", references[arm])
        key = arm, row["task"], row["seed"]
        rows[key] = row
        records[key] = read_jsonl(folder / row["requests_file"], "request file")
        starts.append((row["started_utc"], key))
        smaller[arm] += smaller_limits(records[key], arm)
later_masks = {arm: later_mask_lines(arm) for arm in ARMS}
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
    print(f"  Work requests that ask for a smaller output limit than the arm: {smaller[arm]}")
    print(f"  Mask lines after the first line of a request: {later_masks[arm]}")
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

The block prints no task identifier and no text of a record. It gives the outcome only for the rows of the [results table](output-limit-test.md#results) after No result.
The check by hand comes first.

## Known limits of the new checks

- **A repeated run gives No result.** The [rules for a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) move the row and the request file of the stopped attempt.
  The endpoint log keeps the lines of that attempt. So point 3 finds a `request_id` with no client record.
  In the first round, no run was repeated.
- **An error reply of the endpoint has no reply id.** When the engine refuses a request or is not available, the endpoint sends an error reply with no `id`.
  If such a request has a `stage=mask` line with a budget, point 3 fails. The first round had no such reply.
- **Point 2 uses the usage of the previous reply, not the count of the client.** When the client removes a part of its session, its count can fall below T.
  A smaller limit can then be above the bound, and point 2 fails. In the first round, the one smaller limit was inside its bound.
