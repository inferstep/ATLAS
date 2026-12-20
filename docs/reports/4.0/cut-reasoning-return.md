# Registration of the test of returning cut reasoning to the model

Registered on 2026-12-20, before the first run. This page holds no result.
Result of 2026-12-20: Gain. See the [results page](cut-reasoning-return-results.md).
[Issue #1152](https://github.com/inferstep/ATLAS/issues/1152). Part 4, section 4.5 and Part 5, section 5.5 of the 4.0 plan.
The plan files are not in the repository. This page cites the plan by part and section only.

**The question.** On the 12 exercises of the claim trials, does the endpoint deliver more runs when it gives the cut reasoning of a reply back to the model in the next request?

A **cut reply** is a work reply that stopped at its output limit of generated tokens.
The **reasoning** is the thinking text that the model server sends in the `reasoning_content` field of an assistant message.
The **endpoint** is the program `atlas-endpoint` between the coding client and the model server.
The **switch** is the Go boolean field `ReturnCutReasoning` in `services/proxy/internal/endpoint/chat.go`. The switch is off (`false`) in `services/proxy/cmd/atlas-endpoint/main.go`.
The **budget** of a `stage=mask` line in the endpoint log is the number of prompt tokens that masking keeps in the slot of 32,768 tokens.
It is 32,768 minus the output limit that the endpoint asks for that engine call. The endpoint writes the budget 0 when the request has no tool result.

## Why there is a test

The [report on the run limit causes](run-limit-causes.md#the-output-limit-the-cut-reasoning-is-lost) established a cause of repeated cut replies:

1. When a reply is cut in its reasoning, the client sends the cut reasoning back in the assistant message and adds a user row that starts with `"Your last response hit the output token limit"`.
2. The chat template of the model shows reasoning only after the last user message. The added user row hides the cut reasoning, so the next reply starts again.
3. In the stored claim trials, 111 of 150 next replies after such a cut were cut again, and the client stopped 47 runs after three cut replies in a row.

The [second round on the 12 claim trial exercises](output-limit-exercises-second-round.md#result) tested a higher output limit (12,288 against 4,096) and gave No difference.
Its calculation block printed 7 exercises with an undelivered 12,288 run that still had a reply cut at 12,288.
By the [rule after No difference or Not tested](output-limit-exercises.md#after-no-difference-or-not-tested) of the first exercises registration, 4 or more exercises ask for a test of returning the cut reasoning.
The [third round of the first output limit test](output-limit-test-third-round-results.md) also gave No difference, so the default output limit stays 4,096 tokens.

**The hypothesis.** When the model sees its cut reasoning in the next request, it continues from where it stopped, and the endpoint delivers more runs.
No graded run tests this hypothesis yet. [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) requires a switch, a test in both switch positions, and a measured gain before a mechanism turns on.

## The mechanism

The code lives in `services/proxy/internal/endpoint/cut_reasoning.go` and runs inside `engineBody` before masking.

- **Pair.** A **pair** is two adjacent messages:
  1. an assistant message with non-empty `reasoning_content`, no tool calls, and empty `content`;
  2. directly after it, a user message whose text starts with the output-limit client row (`"Your last response hit the output token limit"`, read from `profiles.Compaction`).
- **Trailing pairs only.** With `ReturnCutReasoning` on, the endpoint acts only on pairs at the end of the messages.
  The last message must be the user row of a pair, and any earlier pairs that it changes must follow with no other message between them.
- **Added text.** For each trailing pair, the endpoint appends two newlines, one fixed line, one newline, and the assistant's `reasoning_content` to the text of the user row.
  The exact fixed line is:

  ```text
  Reasoning of the cut reply (continue from where it stopped):
  ```

  When the user row's content is a list of parts, the endpoint appends the text to the last text part.
- **Engine body only.** Only the request body for the engine changes. The client history, session store, request record, and transcript keep the client row unchanged.
- **Mask budget fallback.** Masking counts the tokens of the request with the added text. If the request with the added text does not fit the mask budget after masking, the endpoint drops the added text and sends the request without it.
- **Log line.** For each engine body on which the mechanism keeps the added text, the endpoint writes one log line with `stage=cut_reasoning`, `request_id`, `pairs`, and `added_chars`. The line holds no text of the reasoning. With the switch off, no such line is written and `engineBody` returns the same bytes as before.

## Arms

| Arm | Program `atlas-endpoint` |
| --- | --- |
| OFF | Built from the commit of the round unchanged (`ReturnCutReasoning: false`) |
| ON | Built from a scratch copy of the commit of the round with one changed line: `ReturnCutReasoning: true` in `services/proxy/cmd/atlas-endpoint/main.go` |

- Both arms use harness arm B of `scripts/eval/phase0.py`, `--context-tokens 32768`, `--output-tokens 4096`, and `--generated-token-budget`.
- Both arms use the output limit **4,096** tokens. The [result page of the third round of the first output limit test](output-limit-test-third-round-results.md) gave No difference (not Gain), which selects 4,096 rather than 12,288.
- The scratch copy for arm ON changes only one line of `services/proxy/cmd/atlas-endpoint/main.go` using this exact command:

  ```sh
  sed -i -E 's/(ReturnCutReasoning: +)false/\1true/' "$ROUND/on-source/services/proxy/cmd/atlas-endpoint/main.go"
  ```

  A diff of the two source trees (`git -C "$ROUND/on-source" diff --numstat`) must show one changed line in `services/proxy/cmd/atlas-endpoint/main.go`.
- All other switches stay equal in both arms, as on `dev` at the commit of the round.
- Each arm has its own endpoint process, `HOME` folder, key file, port, and log.
- The [pipeline inventory](pipeline-inventory.md) names all parts that are on, off, and not built. The result is about `ReturnCutReasoning` only. It makes no statement about ATLAS as a whole.

## What stays the same

These parts come from the [first exercises registration](output-limit-exercises.md) and the [second exercises registration](output-limit-exercises-second-round.md). This page links to them and does not change them:

- the [12 exercises](output-limit-exercises.md#exercises), the [size group `long`](output-limit-exercises.md#the-size-group) (120 calls and 25,000 generated tokens), and the [suite copy](output-limit-exercises.md#the-program-of-the-suite-copy) whose `suite.json` has SHA-256 `f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525`,
- the [fixed settings](output-limit-exercises.md#fixed-settings) for the client image, grader image, model file, engine, and engine settings, and the [machine rules](output-limit-exercises.md#machine),
- the [fault rules and GPU cap of 17 hours](output-limit-exercises.md#faults-gpu-cap-and-result) and the [rules for the row of a repeated run](reasoning-loop-check-second-round.md#row-of-a-repeated-run) (with `ARM` equal to `off` or `on`),
- the rules for a rented machine, the hidden tests, and the grading at home, as in the [amendment of the second exercises round](output-limit-exercises-second-round.md#amendment-before-the-first-scored-run) and the [amendment of the first test](output-limit-test.md#amendment-before-the-first-scored-run),
- points 2 and 3 of the [validity checks of the third output limit registration](output-limit-test-third-round.md#validity-checks) and the [counts of the two causes](output-limit-exercises-second-round.md#counts-of-the-two-causes),
- the [early stop rule](output-limit-exercises-second-round.md#early-stop) after each block of runs.

## Differences from the second exercises round

| Difference | Second exercises round | This round | Reason |
| --- | --- | --- | --- |
| Arms | 4,096 and 12,288, one endpoint program | OFF and ON, two endpoint programs differing by one line (`ReturnCutReasoning`), both at 4,096 tokens | Tests the new switch at the decided default output limit (4,096 from [the third output limit result](output-limit-test-third-round-results.md)) |
| Seeds | 65, 66, 67 | 71, 72, 73. See [seeds and run order](#seeds-and-run-order) | A new round needs new seeds |
| Used or reserved seeds | 20 to 64 and 68 to 70 | 20 to 70 | Earlier rounds used or reserved seeds 20 to 70 |
| Seed scan | 280 files on 2026-12-19 | 222 files on 2026-12-20. See [seeds and run order](#seeds-and-run-order) | The new seeds need a new scan |
| Definition of when the part acts | A work engine call ends at 4,096 with finish `length` | A client request holds a trailing cut-reasoning pair at the end of its messages | Measures the exact condition under which `ReturnCutReasoning` acts |
| Count before the round | 11 exercises from bare-engine claim trials | 8 exercises from arm 4,096 of the second exercises round. See [count before the round](#count-before-the-round) | Uses the new definition on stored endpoint runs with the registered settings |
| Validity check for `stage=cut_reasoning` | None | Point 4: arm OFF log has no `stage=cut_reasoning` line; arm ON log has one or more, or arm ON has 0 trailing pairs. See [validity checks](#validity-checks) | Verifies that the switch was off in OFF and active in ON |
| Smoke check | Checks `stage=mask`, limits, and points 2 and 3 | Also requires a `stage=cut_reasoning` line in arm ON (or states that no reply was cut) and none in arm OFF. See [start conditions](#start-conditions) | Verifies the new log check before scored runs |
| Compute guard | GPU seconds per 1,000 generated tokens within 5 %, or delivered exercises per GPU hour >= | Total GPU time of the arms within 5 %, or delivered exercises per GPU hour strictly higher in ON. See [results](#results) | Accounts for prompt-length overhead from returned reasoning |
| Final claim rule | Finish reason `stop` and no tool call | Also requires `usage.completion_tokens > 0`, by the [rule for later registrations](run-limit-causes.md#final-claims-at-the-run-limit) | Excludes empty relay refusals at the run token budget |
| Second measures | Includes replay-split delivery and cut-at-12,288 count | Drops replay split and cut-at-12,288 count; adds next replies after a pair that are cut again and `stage=cut_reasoning` log lines | Matches the hypothesis of this mechanism |
| Effects of outcomes | Keeps or reviews default output limit; triggers cut-reasoning test | Gain turns `ReturnCutReasoning` on and updates inventory; Harm or No difference follows ADR 0024 to repair or delete | Follows [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) for a switched mechanism |
| Calculation block | [Block of the second exercises round](output-limit-exercises-second-round.md#calculation) | Changed lines are listed below the block. See [calculation](#calculation) | Reflects the new arms, seeds, acting definition, point 4, guard, and second measures |

There is no other difference.

## Rule

### Primary measure: delivery

A run is **delivered** when `delivered()` in `scripts/eval/phase0_compare.py` returns true: its status is `ok` and its grade is `pass`.

1. For each of the 12 exercises, take the delivered runs of arm ON minus the delivered runs of arm OFF over the three seeds.
2. Run the one-sided paired sign-change test (`sign_test()`) on the 12 differences, one time for each direction (Part 5, section 5.5), as on [the first exercises page](output-limit-exercises.md#primary-measure-delivery).
3. The limit is 0.10.

### Definitions

- The part **acts** in a run when one or more of its client requests hold a trailing pair at the end of the messages, by the definition in [the mechanism](#the-mechanism).
- A **pair of runs** is the two runs of one exercise and one seed, one in arm OFF and one in arm ON.
- A **recovered pair** is not delivered in arm OFF and delivered in arm ON. A **harmed pair** has the opposite outcome.
- A **next reply after a pair** is the reply to a client work request that holds one or more trailing pairs at the end of its messages. It is **cut again** when its last engine call ends with finish reason `length` at 4,096 generated tokens.
- A **final claim** is a run whose last client work request was not refused or withheld and got a reply with finish reason `stop`, no tool call, and `usage.completion_tokens > 0` ([rule for later registrations](run-limit-causes.md#final-claims-at-the-run-limit)).
- A **delivered exercise** of an arm is an exercise with one or more delivered runs in that arm.
- The **GPU seconds** of a run are the field `gpu_s` of its row.

### Results

Use the first row whose condition is true. The rows Not tested and Harm follow the [registered run rules](../../../scripts/eval/README.md#registered-run-rules).

| Result | Condition | Effect |
| --- | --- | --- |
| No result | The cap stops the round, a run is missing, or a validity check fails | The page gives the cause. The switch stays off. A new round needs a new registration |
| Harm | Arm ON is below arm OFF, p is 0.10 or less, and the part acts in four or more exercises, in delivered or undelivered runs of arm OFF | The cause is searched in the records by [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md), and a new item repairs the mechanism or deletes the code |
| Not tested | Fewer than four exercises have an undelivered run of arm OFF in which the part acts | Nothing is deleted. The switch stays off |
| Gain | Arm ON is above arm OFF, p is 0.10 or less, and the guard is met | The pull request of the result sets `ReturnCutReasoning` to `true` and changes its row in the [pipeline inventory](pipeline-inventory.md) |
| No difference | Each other case | The cause is searched in the records by [ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md), and a new item repairs the mechanism or deletes the code |

**The guard.** When the total GPU time of arm ON and arm OFF differs by more than 5 %, Gain also requires strictly more delivered exercises for each GPU hour in arm ON than in arm OFF.

### Second measures

These counts are for description only. They have no effect on the outcome. The calculation block prints each one for arm OFF and arm ON:

- replies cut at the output limit (4,096 tokens),
- next replies after a pair that are cut again at 4,096 tokens,
- runs that the client stopped after three cut replies,
- runs with a final claim,
- prompt tokens.

The block also prints the other descriptive totals from the second exercises round (generated tokens, model calls, GPU seconds, wall-clock time, GPU seconds per 1,000 generated tokens, replies cut by the rest of the run budget, smaller output limits, later mask lines, and `stage=cut_reasoning` log lines).

### Count before the round

The [registered run rules](../../../scripts/eval/README.md#registered-run-rules) require four or more exercises with an undelivered switch-off run in which the part acts.
The [count block](#count-block) ran twice on 2026-12-20 on the 36 stored runs of arm 4,096 from the [second exercises round](output-limit-exercises-second-round.md).
The SHA-256 of the count script is `bcbbdcbde212d5c711f7fdb0ca95b097b02b6503bccdd3a42f57535078f170dd`. Both runs gave the same counts:

| Measure | Count |
| --- | ---: |
| Runs | 36 |
| Requests with a trailing pair | 39 (51 trailing pairs in total) |
| Runs in which the part acts | 22, in 8 exercises |
| Undelivered runs in which the part acts | 18, in 8 exercises |

8 exercises is 4 or more, so the round can start.
The count after the round uses the same definition on arm OFF of this round.

### Power

Only an exercise with a difference between the arms adds evidence.

| Exercises that gain by the same number of runs, with no exercise that loses | p | Result |
| ---: | ---: | --- |
| 3 | 1/8 | No difference |
| 4 | 1/16 | Gain |

With 12 exercises, the test can miss a gain that occurs in fewer than four exercises.

## Seeds and run order

The seeds are 71, 72, and 73. The round has 12 exercises, three seeds, and two arms, thus 72 runs.

| Seeds | Use |
| --- | --- |
| 20 to 70 | Used or reserved by other rounds |
| 99 | Smoke checks, with no score |

On 2026-12-20, a scan read 222 `runs.jsonl` files on the development server. No file had a run with seed 71, 72, or 73.
A new scan before the first scored run must find no run with one of these seeds.

Run seed 71 for all 12 exercises in alphabetical order of the exercise name, then seed 72, then seed 73.
Finish both arms of an exercise and seed (one pair) before starting the next pair.

| Seeds | Order in each pair |
| --- | --- |
| 71, 73 | OFF, ON |
| 72 | ON, OFF |

Start a new pair only when the booking or the rental has at least 30 minutes left.

## Start conditions

Do not start a scored run before all of these points are true:

1. This page is on `dev`. The commit of the round contains it, and the harness runs from a clean checkout of that commit.
2. The private round record is complete. It holds the commit, the Go version, the SHA-256 of both programs (`atlas-endpoint-off` and `atlas-endpoint-on`), the one-line diff check, the switch positions, and the result of the seed scan.
3. A new seed scan before the first scored run found none of the seeds 71, 72, and 73.
4. A dated amendment on this page names the commit, both program hashes, and the machine.
   On a rented machine, the amendment also gives the proof check of the [check of a rented machine](rented-gpu-worker-check.md), the SHA-256 of `suite.json` on the machine, and the rules for the hidden tests and grading at home.
5. The smoke check passed.

**Smoke check.** Run `go-series` and `python-change` in both arms with seed 99. These runs do not count, and nobody reads their grades.
The smoke check has its own folder in `ROUND`, with its own endpoint logs. The check passes when all of these points are true:

- The first work request of each smoke run asks for 4,096 tokens.
- Points 1, 2, 3, and 4 of the [validity checks](#validity-checks) pass on the rows and logs of the smoke check.
  Run the [calculation block](#calculation) on the smoke folders and logs. The checks pass when the block stops with `"No result: a run is missing, or the runs did not start in the registered order"`.
- Each row passes `check_settings(row, "B", registered(arm))` and has the limits of the group `long`: 120 calls and 25,000 tokens.
- The log of each endpoint has lines with `stage=mask`.
- The log of arm OFF has no `stage=cut_reasoning` line. The log of arm ON has one or more `stage=cut_reasoning` lines, or the private smoke record states that no reply was cut in arm ON.

On a rented machine, the smoke check compares the rows with the SHA-256 of `suite.json` on that machine.
Before the first scored run, stop both programs. Start them again with `$ROUND/home-off` and `$ROUND/home-on`, and with new logs.

## Validity checks

The calculation block runs these checks before it reads any grade, and stops with `"No result"` if any check fails:

1. **Settings and order.** Each row has the registered suite, model, context limit (32,768), output limit (4,096), images, and budget (`generated_tokens`).
   Both arms have the same commit of the harness. The two folders hold 72 rows, one for each exercise, seed, and arm, and the runs started in the registered order.
2. **Work requests.** The first work request of each run asks for 4,096 tokens.
   Each later work request asks for 4,096 tokens, or for a smaller limit L with `1,024 <= L <= max(1,024, 32,768 - T)`, as in [point 2 of the third registration](output-limit-test-third-round.md#validity-checks).
3. **Mask budgets.** The block reads `endpoint-off.log` and `endpoint-on.log` and checks each `stage=mask` line with budget other than 0, as in [point 3 of the third registration](output-limit-test-third-round.md#validity-checks).
4. **Cut-reasoning log lines.** The log `endpoint-off.log` has no line with `stage=cut_reasoning`.
   The log `endpoint-on.log` has one or more lines with `stage=cut_reasoning`, or the count of trailing pairs across the requests of arm ON is 0.
5. **Pair consistency.** The recovered pairs minus the harmed pairs equals the delivered runs of arm ON minus those of arm OFF.

This check is done by hand before the calculation: the 17-hour GPU cap did not stop the round.

## Early stop

After each block of runs, run the calculation block on the rows and endpoint logs collected so far.
While the round has fewer than 72 runs, the block must stop with `"No result: a run is missing, or the runs did not start in the registered order"`.
Any other text stops the round with the outcome No result. The block runs all validity checks before reading a grade, so this check reads no grade.

## Commands

`ROUND` is the private folder of the round, and `CHECKOUT` is the clean checkout of its commit. Build both programs and record their SHA-256:

```sh
(cd "$CHECKOUT/services/proxy" && go build -o "$ROUND/atlas-endpoint-off" ./cmd/atlas-endpoint)
git -C "$CHECKOUT" worktree add --detach "$ROUND/on-source" HEAD
sed -i -E 's/(ReturnCutReasoning: +)false/\1true/' "$ROUND/on-source/services/proxy/cmd/atlas-endpoint/main.go"
git -C "$ROUND/on-source" diff --numstat   # must print one line: 1 1 services/proxy/cmd/atlas-endpoint/main.go
(cd "$ROUND/on-source/services/proxy" && go build -o "$ROUND/atlas-endpoint-on" ./cmd/atlas-endpoint)
sha256sum "$ROUND/atlas-endpoint-off" "$ROUND/atlas-endpoint-on"
```

Start one endpoint process for each arm on ports 19977 (`off`) and 19978 (`on`), with `HOME="$ROUND/home-off"` and `HOME="$ROUND/home-on"`, and logs `$ROUND/endpoint-off.log` and `$ROUND/endpoint-on.log`.
Run each pair with `scripts/eval/phase0.py` using `--arm B`, `--context-tokens 32768`, `--output-tokens 4096`, and `--generated-token-budget`, redirecting standard output to `$ROUND/harness.log`.
Nobody reads `harness.log` before all 72 runs are complete.

### Calculation

After all 72 runs are complete and graded, run this calculation one time. Save the block as `calculation.py` in `ROUND` and run it from `CHECKOUT`:

```sh
PYTHONPATH=scripts/research:scripts/eval python3 "$ROUND/calculation.py" "$ROUND/off" "$ROUND/on" \
  "$ROUND/endpoint-off.log" "$ROUND/endpoint-on.log"
```

```python
import re
import sys
from fractions import Fraction
from pathlib import Path
from phase0_compare import SIGNIFICANCE, InputError, check_settings, delivered, measure, read_jsonl, sign_test
from phase0_relay import ENGINE_CALL, read_reply, reply_parts
from reasoning_loop_gain import read_run

ARMS = ("off", "on")
SEEDS, OFF_FIRST = (71, 72, 73), (71, 73)
LIMIT, FLOOR, WINDOW = 4096, 1024, 32768
LIMIT_PREFIX = "Your last response hit the output token limit"
EXERCISES = ("go-book-store", "go-bowling", "go-change", "go-circular-buffer", "go-flatten-array",
             "go-pascals-triangle", "go-pig-latin", "go-series", "python-book-store", "python-change",
             "python-circular-buffer", "python-pascals-triangle")
CLIENT = "sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d"
GRADER = "sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b"
MASK_LINE = re.compile(r"request_id=(\S+) stage=mask .*budget=(\d+)")
CUT_REASONING_LINE = re.compile(r"request_id=(\S+) stage=cut_reasoning\b")
folders = dict(zip(ARMS, (Path(sys.argv[1]), Path(sys.argv[2]))))
logs = dict(zip(ARMS, (Path(sys.argv[3]), Path(sys.argv[4]))))


def registered(_arm):
    """The registered settings of one arm: check_settings stops when a row has another value."""
    return {
        "suite_sha256": "f6311496c8671b9002366f75ba7d32a1beaf8f3be75c5609d2c240e7c2138525",
        "model": "default",
        "context_tokens": 32768,
        "output_tokens": LIMIT,
        "client_image": {"ref": CLIENT, "id": CLIENT},
        "grader_image": {"ref": GRADER, "id": GRADER},
        "budget": "generated_tokens",
    }


def asked_limit(record):
    return record["body"].get("max_completion_tokens", record["body"].get("max_tokens"))


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))
    return ""


def is_cut_reasoning_pair(assistant, user):
    if assistant.get("role") != "assistant" or user.get("role") != "user":
        return False
    reasoning = assistant.get("reasoning_content")
    if not isinstance(reasoning, str) or not reasoning.strip():
        return False
    if assistant.get("tool_calls"):
        return False
    if text_of(assistant.get("content")) != "":
        return False
    return text_of(user.get("content")).startswith(LIMIT_PREFIX)


def trailing_pairs(messages):
    count, i = 0, len(messages) - 1
    while i >= 1 and is_cut_reasoning_pair(messages[i - 1], messages[i]):
        count += 1
        i -= 2
    return count


def run_trailing_pairs(run_records):
    return sum(trailing_pairs(r.get("body", {}).get("messages", [])) for r in run_records if r["kind"] != ENGINE_CALL)


def smaller_limits(run_records):
    """Point 2: stop when a work request asks for a limit that the rule does not allow.
    Give the number of work requests that ask for a smaller limit than the registered limit."""
    work = sorted((r for r in run_records if r["kind"] == "work"), key=lambda r: r["request"])
    if work and asked_limit(work[0]) != LIMIT:
        sys.exit("No result: the first work request of a run does not ask for the output limit of its arm")
    smaller = 0
    for previous, record in zip(work, work[1:]):
        limit = asked_limit(record)
        if limit == LIMIT:
            continue
        usage, _, _ = read_reply(previous.get("reply", ""))
        used = usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0)
        if not (isinstance(limit, int) and FLOOR <= limit < LIMIT and limit <= max(FLOOR, WINDOW - used)):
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


def cut_reasoning_log_lines(arm):
    """Point 4: count stage=cut_reasoning lines in the endpoint log of arm."""
    with open(logs[arm], encoding="utf-8") as lines:
        return sum(1 for line in lines if CUT_REASONING_LINE.search(line))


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
        smaller[arm] += smaller_limits(records[key])
later_masks = {arm: later_mask_lines(arm) for arm in ARMS}
cut_log_lines = {arm: cut_reasoning_log_lines(arm) for arm in ARMS}
if cut_log_lines["off"] > 0:
    sys.exit("No result: the log of arm OFF has a stage=cut_reasoning line")
if sum(run_trailing_pairs(records[key]) for key in rows if key[0] == "on") > 0 and cut_log_lines["on"] == 0:
    sys.exit("No result: the log of arm ON has no stage=cut_reasoning line, although its requests hold trailing pairs")
order = {seed: ARMS if seed in OFF_FIRST else ARMS[::-1] for seed in SEEDS}
planned = [(arm, exercise, seed) for seed in SEEDS for exercise in EXERCISES for arm in order[seed]]
if len(starts) != len(planned) or [key for _, key in sorted(starts)] != planned:
    sys.exit("No result: a run is missing, or the runs did not start in the registered order")
if references["off"].get("driver commit") != references["on"].get("driver commit"):
    sys.exit("No result: the two arms have different commits of the harness")


def work_requests(key):
    """For each work request, the (generated tokens, finish reason) of each of its engine calls."""
    return [[(call.generated, call.finish) for call in request.calls] for request in read_run(rows[key], records[key]).requests]


def work_calls(key):
    return [call for request in work_requests(key) for call in request]


def work_client_records(key):
    """The client work records of a run, in the order of read_run."""
    clients = sorted(
        (r for r in records[key] if r["kind"] != ENGINE_CALL and "calls_before" in r),
        key=lambda r: r["calls_before"],
    )
    return [r for r in clients if r["kind"] == "work"]


def next_replies_after_pair(key):
    """(work requests with a trailing pair, of which the last engine call ended at LIMIT)."""
    total = cut_again = 0
    for client, calls in zip(work_client_records(key), work_requests(key)):
        if trailing_pairs(client.get("body", {}).get("messages", [])) > 0:
            total += 1
            if calls[-1:] == [(LIMIT, "length")]:
                cut_again += 1
    return total, cut_again


def final_claim(key):
    """The last work request got a reply that ended by itself with no tool call and generated tokens."""
    work = [r for r in records[key] if r["kind"] == "work"]
    last = max(work, key=lambda r: r["request"], default={})
    if "refused" in last or last.get("withheld", True):
        return False  # the client got the refusal text of the harness, or no reply
    usage, finish, tool_call = read_reply(last["reply"])
    return finish == "stop" and not tool_call and usage.get("completion_tokens", 0) > 0


def stopped_after_three_cuts(key):
    """The client ended with an error, and each of the last three work requests ends at the output limit."""
    last_three = work_requests(key)[-3:]
    exits = rows[key]["client_exits"]
    return (bool(exits) and exits[-1] != 0 and len(last_three) == 3
            and all(request[-1:] == [(LIMIT, "length")] for request in last_three))


runs = {key: measure(rows[key], records[key]) for key in rows}
won = {key for key in rows if delivered(rows[key])}
acting = {key for key in rows if key[0] == "off" and run_trailing_pairs(records[key]) > 0}


def differences(arm_up, arm_down):
    """For each exercise, the delivered runs of arm_up minus those of arm_down."""
    return [sum(((arm_up, exercise, seed) in won) - ((arm_down, exercise, seed) in won) for seed in SEEDS)
            for exercise in EXERCISES]


p_above, p_below = sign_test(differences("on", "off")), sign_test(differences("off", "on"))
exercises_acting = len({exercise for _, exercise, _ in acting})
exercises_acting_undelivered = len({key[1] for key in acting if key not in won})
pairs = [(exercise, seed) for exercise in EXERCISES for seed in SEEDS]
recovered = sum(("off", *pair) not in won and ("on", *pair) in won for pair in pairs)
harmed = sum(("off", *pair) in won and ("on", *pair) not in won for pair in pairs)
if recovered - harmed != sum(key[0] == "on" for key in won) - sum(key[0] == "off" for key in won):
    sys.exit("No result: the pairs do not agree with the delivered runs")

totals = {}
print(f"Pairs: {len(pairs)}. Recovered pairs: {recovered}. Harmed pairs: {harmed}")
for arm in ARMS:
    keys = [key for key in rows if key[0] == arm]
    calls = [call for key in keys for call in work_calls(key)]
    gpu_s = sum(runs[key].gpu_s for key in keys)
    generated = sum(runs[key].generated_tokens for key in keys)
    cut = [call for call in calls if call == (LIMIT, "length")]
    after_pair = [next_replies_after_pair(key) for key in keys]
    after_pair_total = sum(total for total, _ in after_pair)
    after_pair_cut = sum(again for _, again in after_pair)
    delivered_exercises = len({key[1] for key in keys if key in won})
    totals[arm] = {
        "gpu_s": Fraction(gpu_s),
        "cost": Fraction(gpu_s) * 1000 / generated,
        "per_hour": Fraction(delivered_exercises) * 3600 / Fraction(gpu_s),
    }
    print(f"Arm {arm.upper()}")
    print(f"  Work requests that ask for a smaller output limit than the arm: {smaller[arm]}")
    print(f"  Mask lines after the first line of a request: {later_masks[arm]}")
    print(f"  Cut-reasoning log lines: {cut_log_lines[arm]}")
    print(f"  Runs with a final claim: {sum(final_claim(key) for key in keys)}")
    print(f"  Delivered runs: {sum(key in won for key in keys)}")
    print(f"  Delivered exercises: {delivered_exercises}")
    print(f"  Delivered exercises for each GPU hour: {float(totals[arm]['per_hour']):.3f}")
    print(f"  Replies cut at the output limit: {len(cut)}")
    print(f"  Generated tokens in these replies: {sum(g for g, _ in cut)}, "
          f"share {float(Fraction(sum(g for g, _ in cut), generated)):.3f}")
    print(f"  Next replies after a pair that are cut again: {after_pair_cut} of {after_pair_total}")
    print(f"  Replies cut by the rest of the run budget: {sum(c[1] == 'length' and c[0] != LIMIT for c in calls)}")
    print(f"  Runs in which the client stopped after three cut replies: {sum(stopped_after_three_cuts(k) for k in keys)}")
    print(f"  Prompt tokens: {sum(sum(runs[key].tokens) for key in keys)}")
    print(f"  Generated tokens: {generated}")
    print(f"  Model calls: {sum(rows[key]['calls'] for key in keys)}")
    print(f"  GPU seconds: {gpu_s:.1f}")
    print(f"  Wall-clock seconds: {sum(runs[key].wall_s for key in keys):.1f}")
    print(f"  GPU seconds for each 1,000 generated tokens: {float(totals[arm]['cost']):.3f}")
print(f"ON above OFF: p = {p_above}")
print(f"ON below OFF: p = {p_below}")
print(f"Exercises with an OFF run in which the part acts: {exercises_acting}")
print(f"Exercises with an undelivered one of these runs: {exercises_acting_undelivered}")

gpu_ratio = totals["on"]["gpu_s"] / totals["off"]["gpu_s"]
guard_met = abs(gpu_ratio - 1) <= Fraction(5, 100) or totals["on"]["per_hour"] > totals["off"]["per_hour"]
print(f"GPU time of ON divided by GPU time of OFF: {float(gpu_ratio):.3f}. Guard met: {guard_met}")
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
The check by hand comes first.

Before the commit of this registration, the block ran on invented rows. Every case from the [second exercises round](output-limit-exercises-second-round.md#calculation) gave the same output, and the new cases gave the expected output:

| Case | Output |
| --- | --- |
| ON delivers more in 5 exercises in which the part acts | Gain, p = 1/32 |
| ON delivers less in 5 exercises | Harm |
| The part acts in only 3 exercises with an undelivered run | Not tested |
| 4 recovered pairs and 2 harmed pairs in different exercises | No difference |
| 4 recovered pairs and 1 harmed pair | Recovered 4, harmed 1, delivered runs 32 and 35 |
| One run is missing | "No result: a run is missing, or the runs did not start in the registered order" |
| One row has the wrong output limit | No result |
| A work request asks for the wrong output limit | No result |
| A later mask budget is equal to the budget before it | The check passes |
| A later mask budget is smaller than the budget before it | "No result: a later mask budget of a request is smaller than the budget before it" |
| New: the log of arm OFF has a `stage=cut_reasoning` line | "No result: the log of arm OFF has a stage=cut_reasoning line" |
| New: the log of arm ON has no `stage=cut_reasoning` line when its requests hold trailing pairs | "No result: the log of arm ON has no stage=cut_reasoning line, although its requests hold trailing pairs" |
| New: fewer than 72 runs (with valid logs) | "No result: a run is missing, or the runs did not start in the registered order" |

**Changed lines against the source block.** The block is the [block of the second exercises round](output-limit-exercises-second-round.md#calculation) with only these changes:

- `ARMS` changes from `("4096", "12288")` to `("off", "on")`; `SEEDS, LOW_FIRST` changes to `SEEDS, OFF_FIRST = (71, 72, 73), (71, 73)`.
- `LIMIT = 4096`, `LIMIT_PREFIX`, and `CUT_REASONING_LINE` are added; `REPLAY` is removed; `registered` sets `"output_tokens": LIMIT` for both arms.
- The helper functions `text_of`, `is_cut_reasoning_pair`, `trailing_pairs`, `run_trailing_pairs`, `cut_reasoning_log_lines`, `work_client_records`, and `next_replies_after_pair` are added; `cut_at_limit` is removed.
- `smaller_limits`, `stopped_after_three_cuts`, and the cut-reply counts use `LIMIT` instead of `int(arm)`.
- Before the run-count and run-order check, the block runs point 4 (`cut_log_lines`): it stops if arm OFF's log has any `stage=cut_reasoning` line, or if arm ON has trailing pairs and 0 `stage=cut_reasoning` lines.
- `final_claim` adds `and usage.get("completion_tokens", 0) > 0` by the [rule for later registrations](run-limit-causes.md#final-claims-at-the-run-limit).
- `acting` checks `key[0] == "off" and run_trailing_pairs(records[key]) > 0` instead of `cut_at_limit(key)`.
- `differences`, `recovered`, `harmed`, and the print labels use `"off"` and `"on"` instead of `"4096"` and `"12288"`.
- Per-arm output adds `Cut-reasoning log lines` and `Next replies after a pair that are cut again`, and removes the two replay-split lines and the `cut_again` (12,288) line.
- The guard checks `gpu_ratio = totals["on"]["gpu_s"] / totals["off"]["gpu_s"]` within 5 %, or `totals["on"]["per_hour"] > totals["off"]["per_hour"]`.

### Count block

This block produced the [count before the round](#count-before-the-round). Its SHA-256 is `bcbbdcbde212d5c711f7fdb0ca95b097b02b6503bccdd3a42f57535078f170dd`. Run it as `python3 count.py FOLDER 4096`:

```python
"""Count before the round for docs/reports/4.0/cut-reasoning-return.md.

Reads one arm folder of scripts/eval/phase0.py and prints counts only.
"""
import json
import sys
from pathlib import Path

LIMIT_PREFIX = "Your last response hit the output token limit"


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))
    return ""


def is_cut_reasoning_pair(assistant, user):
    if assistant.get("role") != "assistant" or user.get("role") != "user":
        return False
    reasoning = assistant.get("reasoning_content")
    if not isinstance(reasoning, str) or not reasoning.strip():
        return False
    if assistant.get("tool_calls"):
        return False
    if text_of(assistant.get("content")) != "":
        return False
    return text_of(user.get("content")).startswith(LIMIT_PREFIX)


def trailing_pairs(messages):
    count = 0
    i = len(messages) - 1
    while i >= 1 and is_cut_reasoning_pair(messages[i - 1], messages[i]):
        count += 1
        i -= 2
    return count


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def delivered(row):
    return row["status"] == "ok" and row["grade"] == "pass"


folder = Path(sys.argv[1])
expected_limit = int(sys.argv[2])
runs = acting_runs = acting_undelivered_runs = requests_with_pair = total_pairs = 0
acting_exercises, acting_undelivered_exercises = set(), set()
for row in read_jsonl(folder / "runs.jsonl"):
    if row["arm"] != "B" or row["output_tokens"] != expected_limit:
        sys.exit(f"A row is not an endpoint run with the output limit {expected_limit}")
    records = read_jsonl(folder / row["requests_file"])
    client = [r for r in records if r["kind"] != "engine_call"]
    pair_counts = [trailing_pairs(r.get("body", {}).get("messages", [])) for r in client]
    runs += 1
    requests_with_pair += sum(c > 0 for c in pair_counts)
    total_pairs += sum(pair_counts)
    if any(c > 0 for c in pair_counts):
        acting_runs += 1
        acting_exercises.add(row["task"])
        if not delivered(row):
            acting_undelivered_runs += 1
            acting_undelivered_exercises.add(row["task"])
print(f"Runs: {runs}")
print(f"Requests with a trailing pair: {requests_with_pair} (total trailing pairs: {total_pairs})")
print(f"Runs in which the part acts: {acting_runs}, in {len(acting_exercises)} exercises")
print(f"Undelivered runs in which the part acts: {acting_undelivered_runs}, in {len(acting_undelivered_exercises)} exercises")
```

## What the results page must publish

- The count after the round, by the definition of this page, before the outcome.
- The unchanged output of the calculation block, the commit, the SHA-256 of both endpoint programs, the switch positions, the GPU hours, and the cost in dollars.
- For each arm, side by side: the delivered runs, the delivered exercises, the GPU seconds, and the delivered exercises for each GPU hour.
- The recovered pairs and the harmed pairs.
- For each arm: the replies cut at 4,096 tokens (with generated tokens and share), the next replies after a pair that are cut again, and the replies cut by the rest of the run budget.
- For each arm: the runs in which the client stopped after three cut replies, and the runs with a final claim (by the updated rule with `completion_tokens > 0`).
- For each arm: the prompt tokens, the generated tokens, the model calls, the GPU seconds for each 1,000 generated tokens, and the wall-clock time.
- The gains, the regressions, and the uncertainty as three separate parts.
- The two counts of the causes from points 2 and 3, the requests that the endpoint masked or cut, and the `stage=cut_reasoning` log lines.
- The repeated and stopped attempts of each arm with their causes.
- The parts that were on, off, and not built, with a link to the [pipeline inventory](pipeline-inventory.md).
- The SHA-256 of the manifest of the private records. The records stay private because the suite is private.

## Amendment of 2026-12-20: one log line for each engine body

The first text of this page said: "For each request on which the mechanism keeps the added text, the endpoint writes one log line".
That sentence was not exact. `engineBody` runs one time for each engine body, and a form repair sends a second engine body for the same request.
The test `TestCutReasoningLogLineForEachEngineBody` shows it: one request with one trailing pair and one form repair writes two `stage=cut_reasoning` lines with the same `request_id`.
The page now says one line for each engine body. This agrees with the `stage=mask` line, which is also written for each engine body.
The endpoint program does not change. This amendment changes no limit, seed, exercise, run order, setting, validity check or line of the calculation block.
Point 4 of the validity checks only tests whether the count of lines is zero.
The count of `stage=cut_reasoning` log lines in the second measures is a count of engine bodies, not of requests.
No scored run of this round exists at this time.

## Amendment before the first scored run

Added on 2026-12-20 at 08:41 UTC. No scored run of this round exists at this time.
It changes no limit, seed, exercise, run order, setting, result row, validity check, fault rule, GPU cap or line of the calculation block.

**Commit.** The harness and both programs use the commit `5c2effaaf188319e3e0fbac4817f61082904a7d6` of `dev`. This commit contains the registration.
The commit does not change after this amendment, also when newer code merges.
Both programs were built from this commit with Go 1.26.2.

| Program | Switch `ReturnCutReasoning` | SHA-256 |
| --- | --- | --- |
| `atlas-endpoint-off` | `false` | `5baad8b9ce26bdd118f4a708e3ca1533b27a8dad4e6c3489a10f96c8e56246e5` |
| `atlas-endpoint-on` | `true` | `6be6e72e8175c18218a49c43eca1f08cf39d4b737dba11d54ad8c107fedf9135` |

The source of `atlas-endpoint-on` differs from the commit in one line. `git diff --numstat` printed exactly `1	1	services/proxy/cmd/atlas-endpoint/main.go`.

**Machine.** Both arms run on one rented machine, because the nightly test uses the card of the development server.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 66916994, host id 838611, machine id 156805 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3, 6.8.0-87, 3.10.12 |
| Price | 0.1704 dollars for each hour |

- The machine answered the two proof requests of the [check of a rented machine](rented-gpu-worker-check.md) at 08:11 and 08:12 UTC.
  Both replies are equal to those of the development server. The comparison found 0 different replies.
- The [smoke check](#start-conditions) passed on this machine at 08:34 UTC. Both programs stopped after it.
  Each log has `stage=mask` lines. No log has a `stage=cut_reasoning` line.
  The private smoke record states that no reply was cut in arm ON: the requests of each arm hold 0 trailing pairs.
- The new seed scan at 08:39 UTC read 231 `runs.jsonl` files on the development server. No file had a run with the seed 71, 72 or 73.
  No file was unreadable.
- The times of this round are descriptive. Do not compare them with times of the development server or of other rounds.

**Money.** The limit for all rented machines together is 50 dollars. They used 19.76 dollars before this rental.

**The hidden tests stay on the development server.** The rules of the [amendment of the first round of the first test](output-limit-test.md#amendment-before-the-first-scored-run)
for the hidden tests and for the grading at home apply:

- The machine has no hidden test, no reference solution and no key, token or secret of the project.
- The SHA-256 of `suite.json` on the machine is `0a8bdffef3d4716d064cad7cfa240d31870186b403e020201ce75e32035f87f8`.
- The smoke check and the checks after each block use the [calculation block](#calculation) with only this value changed in `registered`.
- The calculation reads the rows that the development server graded. These rows have the SHA-256 of the registered suite.
- Before this amendment, the grading at home graded the 4 rows of the smoke check again. Each grade agreed with the rules of the grade.
  The check printed no grade.

## Known risks and limits

- **Longer prompts.** Adding the cut reasoning makes the next prompt longer by up to 4,096 tokens per trailing pair.
  Longer prompts increase prompt evaluation time and bring the request closer to masking and the 32,768-token slot limit.
- **Prompt cache re-read after a later turn.** When a later tool result or user message follows the pair, the pair is no longer at the end of the messages, so the endpoint stops adding the reasoning to that earlier user row.
  Because that earlier row reverts to the client text, the engine must re-read the prompt from that row onward.
- **Few exercises.** A round with 12 exercises and three seeds can miss a gain that occurs in fewer than four exercises.
  No difference does not prove that the two arms are equal.
- **Scope.** The result applies to this model file, this client, these limits, and these 12 exercises.
