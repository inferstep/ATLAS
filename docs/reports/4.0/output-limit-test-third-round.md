# Registration of the third round of the test of a higher output limit for the client

Registered on 2026-12-19, before the first run. This page holds no result.
The round ran on 2026-12-19 and 2026-12-20. The [result page](output-limit-test-third-round-results.md) gives its outcome.
The [search for the cause](output-limit-test-third-round-causes.md) follows the result.
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 3c, section 3c.6 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** The question is that of the [first registration](output-limit-test.md): when OpenCode gives each reply 12,288 generated tokens and not 4,096, does the endpoint deliver more runs with correct work?
The [second registration](output-limit-test-second-round.md) asked it again. Its [result page](output-limit-test-second-round-results.md) gives No result.

The **budget** of a `stage=mask` line of the endpoint log is the number of prompt tokens that masking keeps in the slot of 32,768 tokens.
It is 32,768 minus the output limit that the endpoint asks for that engine call. The endpoint writes the budget 0 when the request has no tool result.
The **relay** is the part of the harness between the client, the endpoint and the engine. It counts the generated tokens of each run.
When a run has used its generated-token budget, the relay refuses each later engine call of the run. The run is then at its **token limit**.

## Why there is a third round

The second round gave No result at [point 3](output-limit-test-second-round.md#validity-checks) after 78 of the 216 registered runs.
One request failed the check: work request 37 of 38 of the run of arm 12,288 in the 32nd task of seed 62. It asked for 12,288 tokens.
Its budgets other than 0 are 20,480, 21,286 and 21,286, in the order of the log.
Point 3 asks for each later budget to be larger than the budget before it. The third budget is equal to the second.

### The cause

The endpoint log and the records of the relay show this sequence for the failed request:

1. The relay gave the first engine call of the request an allowance of 806 tokens, the rest of the generated-token budget of the run.
   The engine stopped at 806 tokens with the finish reason `length`. Budget: 32,768 - 12,288 = 20,480.
2. The form check "length" failed, because the limit cut a tool call.
   The endpoint subtracted the 806 generated tokens from the asked 12,288 and asked 11,482 tokens for a repair. Budget: 32,768 - 11,482 = 21,286.
3. The relay refused the repair at the token limit of the run. Its refusal reply has 0 generated tokens and no tool call.
4. The form check "scope" failed on that reply, because a repair must keep the calls of the first reply.
   The endpoint subtracted 0 tokens and asked 11,482 tokens for a second repair. Budget: 21,286 again.
5. The relay refused the second repair. The limit of two repairs was reached, and the client got the first reply: 806 generated tokens, finish reason `length`.

The records show each step:

- For this request, the endpoint log has three `stage=mask` lines, three `form check` lines with the checks `length`, `scope` and `scope`, and two `form repair` lines.
  Its `form outcome` line has the outcome `unrepaired`.
- The records of the relay have three engine calls for this request. The first call has the allowance 806 and 806 generated tokens. The relay refused the other two at the token limit.
- The relay also refused work request 38 of 38. The run ended with the status `ok` and the stop `token_limit`.

### Where the code does this

- `services/proxy/internal/endpoint/form_request.go` (`spend`) subtracts the generated tokens of each engine call from the asked limit. The next repair asks for the rest.
- `services/proxy/internal/endpoint/form_selection.go` allows two repairs (`formRepairLimit`).
- `services/proxy/internal/endpoint/form_scope.go` fails a repair with the check "scope" when it has a different number of tool calls than the first reply.
- `scripts/eval/phase0_relay.py` (`refusal_reply`) answers a refused call with a short text, no tool call and 0 generated tokens.

So each later budget is the budget before it plus the generated tokens of the engine call between them. That number can be 0.

### Decision

The endpoint works as designed, and the same in both arms. Point 3 of the second registration is wrong.
The word "larger" expects that each engine call generates at least one token. A refused call generates none.
The endpoint does not change. The repair after a refused call acts the same in both arms, and a change of the endpoint needs a switch and a measured gain.
This registration corrects point 3: each later budget is equal to or larger than the budget before it.

### Why it occurred once

The three earlier rounds have six endpoint logs: one for each arm of both rounds of this test and of the [round on the 12 claim trial exercises](output-limit-exercises.md).
In these logs, 25 requests have more than one budget other than 0.
Each of the other 24 requests has one failed check "empty" and one repair, so it has two mask lines.
Only the failed request has a failed check after a repair.

## What stays the same

These parts are those of the first registration. This page links to them and does not change them:

- the [arms](output-limit-test.md#arms) and the [two effects](output-limit-test.md#two-effects-of-the-higher-limit-are-part-of-the-test) of the higher limit,
- the [primary measure](output-limit-test.md#primary-measure-delivery), the [definitions](output-limit-test.md#definitions), the [result table and the guard](output-limit-test.md#results),
- the [power](output-limit-test.md#power), the [tasks](output-limit-test.md#tasks), the [fixed settings](output-limit-test.md#fixed-settings) and the [machine rules](output-limit-test.md#machine),
- the [faults and the GPU cap of 30 hours](output-limit-test.md#faults-gpu-cap-and-result), and the [commands](output-limit-test.md#commands), except the command of the [calculation](#calculation),
- [what the results page must publish](output-limit-test.md#what-the-results-page-must-publish) and the [known risks and limits](output-limit-test.md#known-risks-and-limits).

On a rented machine, the rules of the [amendment of the first round](output-limit-test.md#amendment-before-the-first-scored-run) for the hidden tests and for the grading at home apply.
A dated amendment on this page names the commit, the program and the machine before the first scored run, as in the [second round](output-limit-test-second-round.md#amendment-before-the-first-scored-run).

These parts are those of the second registration. This page links to them and does not change them:

- [cause 1](output-limit-test-second-round.md#cause-1-the-client-asks-for-a-smaller-limit-when-its-context-is-almost-full) and [cause 2](output-limit-test-second-round.md#cause-2-the-endpoint-masks-a-second-engine-call-of-a-request-again) of the first round,
- the [counts of the two causes](output-limit-test-second-round.md#counts-of-the-two-causes), which the block prints for each arm,
- the [count before the round](output-limit-test-second-round.md#count-before-the-round): 16 tasks, the count of the first registration,
- the [known limits of the new checks](output-limit-test-second-round.md#known-limits-of-the-new-checks).

## Differences from the second round

| Difference | Second round | This round | Reason |
| --- | --- | --- | --- |
| Seeds | 62, 63, 64 | 68, 69, 70. See [seeds and run order](#seeds-and-run-order) | A new round needs new seeds |
| Seeds that other rounds used or reserved | 20 to 61 | 20 to 67 | The second round used or reserved 62 to 64. 65 to 67 are reserved for the second round on the 12 claim trial exercises |
| Seed scan | 254 files on 2026-12-18 | 282 files on 2026-12-19. See [seeds and run order](#seeds-and-run-order) | The new seeds need a new scan |
| Later mask budgets in [point 3](#validity-checks) | Each later budget is larger than the budget before it | Each later budget is equal to or larger than the budget before it | [The cause](#the-cause): a refused repair generates 0 tokens |
| Early stop | A rule of the [first amendment](output-limit-test-second-round.md#amendment-before-the-first-scored-run) | A rule of this registration. See [early stop](#early-stop) | The rule is part of the registration before the first run |
| Calculation block | The [block of the second registration](output-limit-test-second-round.md#calculation) | Three lines change: the seeds, the comparison of point 3 and its stop text. See [calculation](#calculation) | The new seeds and the corrected point 3 |

There is no other difference.

## Seeds and run order

The seeds are 68, 69 and 70. The round has 36 tasks, three seeds and two arms, thus 216 runs.

| Seeds | Use |
| --- | --- |
| 20 to 67 | Used or reserved by other rounds. 65 to 67 are reserved for the second round on the 12 claim trial exercises |
| 99 | Smoke checks, with no score |

On 2026-12-19, a scan read 282 `runs.jsonl` files on the development server. No file had a run with the seed 68, 69 or 70.
A new scan before the first scored run must find no run with one of these seeds.

Run seed 68 for all 36 tasks in the order of the task identifier, then seed 69, then seed 70.
The two runs of a task and a seed are a **pair**. Finish a pair before you start the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 68, 70 | 4,096, 12,288 |
| 69 | 12,288, 4,096 |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`. The commit of the round contains it, and the harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of the program, the 36 identifiers and the result of the seed scan.
3. The new seed scan found none of the seeds 68, 69 and 70.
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
   - Each later budget is equal to or larger than the budget before it, and 32,768 or less.
   - A `request_id` with no client record fails the check.

The reply id of a client request is the `id` in the first part of its reply. The endpoint writes its `request_id` there.

This check is done by hand, before the calculation: the cap did not stop the round.

## Early stop

After each block of runs, a check runs the calculation block on the rows and the endpoint logs of the round until then.
While the round has fewer than 216 runs, the block must stop with "No result: a run is missing, or the runs did not start in the registered order".
Any other text stops the round, and the result is No result. For example, a failed check of [point 1, 2 or 3](#validity-checks) gives another text.
The reason: the registered block gives No result for such a failure at the end of the round too. So the early stop changes no result. It only saves machine time.
The block does these checks before it reads a grade, so the check after a block reads no grade.

## Calculation

After all runs are complete and graded, do this calculation one time. Save the block as `calculation.py` in `ROUND`.
The file `tasks.txt` in `ROUND` holds the 36 task identifiers, one on each line. Run the block from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/4096" "$ROUND/12288" "$ROUND/tasks.txt" \
  "$ROUND/endpoint-4096.log" "$ROUND/endpoint-12288.log"
```

The block is the [block of the second registration](output-limit-test-second-round.md#calculation) with these changes: the seeds and the check of point 3.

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
SEEDS, LOW_FIRST = (68, 69, 70), (68, 70)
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
        if any(not before <= after <= WINDOW for before, after in zip(budgets, budgets[1:])):
            sys.exit("No result: a later mask budget of a request is smaller than the budget before it")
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

## Amendment before the first scored run

Added on 2026-12-19 at 08:24 UTC. No scored run of this round exists at this time.
It changes no limit, seed, task, run order, setting, result row, validity check, fault rule, GPU cap, early-stop rule or line of the calculation block.
The [early stop](#early-stop) is a rule of this page, so this amendment does not add it.

**Commit.** The harness and the program use the commit `18095c770929929300398e1cffbd2538a1fb0dca` of `dev`.
The commit does not change after this amendment, also when newer code merges.
The program `atlas-endpoint` was built from this commit with Go 1.26.2. Its SHA-256 is `d36849c263d514a56b7d46f32cf5b2be988f9e581fb2787fddd57a5ce359b394`.
Both arms use this one program.

**Machine.** Both arms run on one rented machine, because other tests use the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66745650, host id 120071, machine id 21018 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.2185 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 07:29 UTC.
  Both replies are equal to those of the development server. The comparison found 0 different replies.
- The [smoke check](#start-conditions) passed on this machine at 08:22 UTC. Both programs stopped after it.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**Money.** The limit for all rented machines together is 50 dollars. They used 14.61 dollars before this rental.

**The hidden tests stay on the development server.** The rules of the [amendment of the first round](output-limit-test.md#amendment-before-the-first-scored-run)
for the hidden tests and for the grading at home apply:

- The machine has no hidden test, no reference solution and no key, token or secret of the project.
- The SHA-256 of `suite.json` on the machine is `5c3fc15065593f5aed93593aeb68bbf8d73e46360a5955decf493743d991d095`.
- The smoke check and the checks after each block use the [calculation block](#calculation) with only this value changed in `registered`.
- The check by hand and the calculation read the rows that the development server graded. These rows have the SHA-256 of the registered suite.
- Before this amendment, the grading at home graded the 60 stored runs of the first amendment again.
  Each grade, check and grade reason was equal to the stored one.
  An invented row with the budget `generated_tokens`, a check that passes and generated tokens equal to its limit got the grade pass.
