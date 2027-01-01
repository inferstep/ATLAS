# Result of the Level 1 check

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**The outcome is BELOW.** Line 5 of Gate G2 is not met.

On the development split, the ATLAS endpoint at Level 1 delivered 38 of 72 runs. The bare engine delivered 44 of 72 runs.
The probability of the registered test is 7/128 (0.055), and the limit of the rule is 0.10.

This page is the result of the [registration of the Level 1 check](level-1-check.md). [Issue #1143](https://github.com/inferstep/ATLAS/issues/1143).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

Level 1 means that the endpoint checks the form of each reply and can ask the engine for a repair.
**Arm A** is the bare engine. **Arm B** is the endpoint in front of the same engine. A **run** is one task with one seed in one arm.

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | BELOW (negative result) |
| Effect | Arm B delivered 6 of 72 runs fewer than arm A: 52.8 % against 61.1 %, a difference of −8.3 percentage points |
| Tasks | Arm B delivered fewer runs than arm A on 8 tasks, more on 2 tasks, and the same number on 14 tasks |
| Next step of the registration | One new work item runs only the 8 tasks where arm B lost, with masking off. It is registered before its first call. No other switch changes before that result. |

Limits of the outcome:

- BELOW decides only this configuration at this budget: the endpoint commit with its switch positions, the selected model file, the engine settings and the limits of the tasks.
- The other outcome, NOT BELOW, would not prove that the two arms are equal. A test with 24 tasks can miss a true loss.
- The check compares the whole configuration of the endpoint with the bare engine. It does not show which part of the endpoint causes the loss.
- The 8 tasks are selected because arm B lost there. A new run of these tasks can come nearer to arm A by chance alone.
  The registration of the next item must control this, for example with new seeds and a second arm with masking on.

## Output of the comparison command

The command ran one time on 2026-12-16 at 05:01 UTC, after all 144 runs were complete. This is its unchanged output.

```sh
python3 scripts/eval/phase0_compare.py --a "$ROUND/a" --b "$ROUND/b"
```

### Table 1, all

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 72 | 44 | 2 | 0.752778 | 12 | 787 | 46 | 90 / 1.25 | 54 / 0.75 | 4 / 0.055556 | 3 / 0.041667 | 9009 | 27904 | 55 | 5.355 | 198.95 | 0 | 12 | 72 | 50 | 22 | 0 | 0 | 0 | 0.6944 |
| B | 72 | 38 | 3 | 0.677778 | 12 | 859 | 74 | 131 / 1.819444 | 81 / 1.125 | 5 / 0.069444 | 5 / 0.069444 | 8728 | 28666 | 18 | 5.025 | 189.9 | 0 | 12 | 72 | 45 | 27 | 0 | 0 | 0 | 0.625 |

### Table 1, short

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 21 | 1 | 0.916667 | 5.5 | 87 | 6 | 6 / 0.25 | 0 / 0 | 1 / 0.041667 | 3 / 0.125 | 7740 | 12027 | 0 | 11.037 | 144.15 | 0 | 1 | 24 | 22 | 2 | 0 | 0 | 0 | 0.9167 |
| B | 24 | 21 | 1 | 0.916667 | 4.5 | 83 | 9 | 8 / 0.333333 | 0 / 0 | 2 / 0.083333 | 5 / 0.208333 | 6858.5 | 11994 | 0 | 15.6055 | 139.95 | 0 | 1 | 24 | 22 | 2 | 0 | 0 | 0 | 0.9167 |

### Table 1, medium

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 14 | 0 | 0.791667 | 12 | 235 | 10 | 23 / 0.958333 | 10 / 0.416667 | 1 / 0.041667 | 0 / 0 | 9902 | 27904 | 22 | 8.04 | 196.45 | 0 | 3 | 24 | 19 | 5 | 0 | 0 | 0 | 0.7917 |
| B | 24 | 11 | 0 | 0.708333 | 12 | 243 | 16 | 26 / 1.083333 | 12 / 0.5 | 0 / 0 | 0 / 0 | 9478.5 | 28666 | 5 | 5.4615 | 165 | 0 | 5 | 24 | 17 | 7 | 0 | 0 | 0 | 0.7083 |

### Table 1, long

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 9 | 1 | 0.55 | 24 | 465 | 30 | 61 / 2.541667 | 44 / 1.833333 | 2 / 0.083333 | 0 / 0 | 9191 | 27330 | 33 | 3.721 | 297.3 | 0 | 8 | 24 | 9 | 15 | 0 | 0 | 0 | 0.375 |
| B | 24 | 6 | 2 | 0.408333 | 28 | 533 | 49 | 97 / 4.041667 | 69 / 2.875 | 3 / 0.125 | 0 / 0 | 9379 | 28149 | 13 | 3.936 | 325.45 | 0 | 6 | 24 | 6 | 18 | 0 | 0 | 0 | 0.25 |

### Table 1, session scripts

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 12 | 2 | 1 | 0.516667 | 29.5 | 279 | 20 | 54 / 4.5 | 40 / 3.333333 | 2 / 0.166667 | 0 / 0 | 9075 | 21276 | 26 | 4.34 | 308.2 | 0 | 3 | 12 | 2 | 10 | 0 | 0 | 0 | 0.1667 |
| B | 12 | 1 | 2 | 0.4 | 30 | 306 | 29 | 70 / 5.833333 | 50 / 4.166667 | 2 / 0.166667 | 0 / 0 | 10087 | 28149 | 9 | 5.0845 | 355.2 | 0 | 2 | 12 | 1 | 11 | 0 | 0 | 0 | 0.0833 |

Completion note false-alarm rate is not measured: the prototype adds no completion note.

Gate G2, line 5: **BELOW**, B below A (p) = 7/128

| Stratum | Delivered runs, B minus A |
| --- | --- |
| short | [-1, 0, 0, 0, 0, 0, 0, 1] |
| medium | [-1, -1, -1, -1, 0, 0, 0, 1] |
| long | [-1, -1, -1, 0, 0, 0, 0, 0] |

## The round

| Input | Value |
| --- | --- |
| Amendment commit, harness commit and endpoint commit | `129674e17fa5586328253e2d492fc9074db1fa02`, 2026-12-15 at 17:37 UTC |
| SHA-256 of the program `atlas-endpoint` | `8e8837d441cb30af38acdb2d6ee860765f375925283cef923c3d32b8aa0d2072`, built with Go 1.26.2 |
| Switches that are on | `FormChecks`, `Masking`, `AgentSlot` |
| Switches that are off | `LoopChecks`, `ReasoningLoops`, `SilentChecks`, `Candidates` |
| Other values | `OutputTokens` 4,096. `EngineSlots` 1, because the registered start command does not set `ATLAS_PARALLEL_SLOTS`. |
| First scored run | 2026-12-15 at 19:17 UTC |
| Last scored run | Started on 2026-12-16 at 04:41 UTC |

- One endpoint program did all runs of arm B. Each switch has its position in `services/proxy/cmd/atlas-endpoint/main.go` at that commit.
- The private round record got the commit, the SHA-256 and the switch positions before the first scored run.
- The round has 144 rows: 24 tasks, the seeds 20, 21 and 22, and two arms. Each task and seed has one row in each arm.
- The start times show the registered order of the pairs.
- Before its first run, each booking compared the engine with the registration: the model file, the build, the image, the flags and the slots.
- The manifest of the private records has 3,182 files, and its check passed. SHA-256 of the manifest of the private records: `33c2115037c9e7c1bf6bfab91bbd06937904e9c140e799b51ca3332ee27a14da`.
  The records stay private, because the development split is private.

### GPU time

The booked seconds are the measured GPU time, from the start to the end of the script of each booking.

| Booking | Start (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Preflight | 2026-12-15 18:53 | 957 | 2, with no score |
| 1 | 2026-12-15 19:16 | 5,574 | 30 |
| 2 | 2026-12-15 21:05 | 5,931 | 20 |
| 3 | 2026-12-15 22:51 | 6,068 | 34 |
| 4 | 2026-12-16 00:36 | 5,559 | 24 |
| 5 | 2026-12-16 02:14 | 5,493 | 24 |
| 6 | 2026-12-16 03:51 | 3,555 | 12 |
| Total | | 33,137 | 144 scored |

The total is 9.20 GPU hours. The cap is 29 GPU hours.
One more booking request did not start, because the disk of the server had too little free space. It used no GPU time.

A different number is the estimate from the engine times. It is the sum of the prompt times and the generation times of the scored runs.
It is 3.91 hours for arm A and 4.18 hours for arm B, 8.09 hours together. It does not contain the engine starts, the checks and the grading.

## Values that each arm used

These totals are descriptive. They change no rule. The two arms have the same limits of calls and tokens for each task.
Thus the totals show only what each arm used. They support no claim of a gain at equal compute.

| Total of 72 runs | Arm A | Arm B |
| --- | ---: | ---: |
| Model calls | 993 | 1,043 |
| Side calls (contained in the model calls) | 72 | 74 |
| Prompt tokens | 8,929,320 | 9,475,284 |
| Cached prompt tokens (contained in the prompt tokens) | 7,958,584 | 7,841,018 |
| Generated tokens | 594,676 | 620,410 |
| Engine prompt time (s) | 911.4 | 1,336.1 |
| Engine generation time (s) | 13,167.9 | 13,723.1 |
| Sum of `wall_s` (s) | 15,242.8 | 16,387.8 |

A **side call** is a call of the client that is not a step of the task, for example the title of the session.

The record of a call must hold `prompt_tokens`, `completion_tokens`, `prompt_tokens_details.cached_tokens`, `timings.prompt_ms` and `timings.predicted_ms`.

| Arm | Model calls with a reply of status 200 | Of these, calls with all five values |
| --- | ---: | ---: |
| A | 993 | 993 |
| B | 1,043 | 1,043 |

There is no exception, and no model call has a different status.

One preflight pair with the seed 99 and no score ran before the first scored run. It showed which values the records hold:

- For each engine call of both arms: prompt tokens, cached prompt tokens, generated tokens, prompt time and generation time.
- For each run: model calls, side calls and wall-clock time.
- **Not available:** a separate count of reasoning tokens. The engine reply has none.
- **Not available:** a record of each count call of masking (`/tokenize`, `/apply-template`, `/props`). The engine door passes these calls with no record.
- **Not in the records:** the seed of each call. The relay adds the seed when it sends the call, and a record keeps the body of the sender.

## Exposure of the form checks in arm B

| Count | Value |
| --- | ---: |
| Form repairs | 0 |
| Replies at Level 0 | 0 |
| Replies at Level 1 (all saved requests, minus the replies at Level 0) | 969 |
| Client requests with tools in the relay records | 969 |

The sum of the replies agrees with the client requests with tools. No request is missing on either side.

Observations:

- A form check found a fault in 40 of the 969 replies. In 30 replies it found no text and no tool call. In 10 replies the output limit cut a tool call.
- No fault got a repair. The client got the first reply, and the saved requests have the outcome `unrepaired`.

Established cause: each of these replies used all 4,096 tokens of the output limit.
The endpoint takes the tokens of a reply from the output limit of the client request. Thus no token was left for a repair (`spend` in `services/proxy/internal/endpoint/form_request.go`).
In each of the 72 runs of arm B, the number of faults is equal to the number of replies with 4,096 generated tokens.

Thus the form checks changed no reply in this round. The result says nothing about the gain of a form repair.

## Exposure of masking in arm B

**Masking** shortens old tool results in a request before the endpoint sends it to the engine.

| Count | Requests | Runs with at least one | Delivered | Not delivered |
| --- | ---: | ---: | ---: | ---: |
| Saved turns: a `mask` stage record | 7 | 5 | 1 | 4 |
| Log: `unchanged` | 865 | 72 | 38 | 34 |
| Log: `masked` | 99 | 26 | 3 | 23 |
| Log: `overflow_masked` | 5 | 3 | 0 | 3 |
| Log: `overflow_cut` | 2 | 2 | 1 | 1 |

The log has 971 requests. Of these, 969 are the requests with tools, and 2 are side calls without tools.
The 7 `mask` stage records are the 5 requests with `overflow_masked` and the 2 requests with `overflow_cut`.

The next table was not registered. It was counted after the result was known, and it is description only.
Masking **changed** a pair when at least one request of its arm B run has an outcome other than `unchanged`.

| Pairs | Number | Arm A delivered | Arm B delivered | Only arm A delivered | Only arm B delivered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Masking changed no request | 45 | 35 | 34 | 6 | 5 |
| Masking changed a request | 27 | 9 | 4 | 6 | 1 |

This table does not prove that masking causes the loss. Masking acts only when a run has long tool results, so the 27 pairs are not a random part.
The two arms also differ in 11 of the 45 pairs that masking did not change.

### Commands of the two exposures

The relay records are the files `requests/*.jsonl` in the folder of each arm.

```sh
cd "$ROUND"
sessions=home/.local/share/atlas/sessions
events() { cat $sessions/*/record $sessions/*/open-turn | jq -c '.events[]?'; }

# Form repairs, and requests that fell to Level 0.
events | jq -c 'select(.payload.record_type == "repair" and .payload.gate == "form")' | wc -l
events | jq -c 'select(.payload.outcome == "level_down")' | wc -l

# Saved requests with tools: 817 in finished turns and 152 in turns that stayed open.
events | jq -c 'select(.payload.record_type == "request")' | wc -l
cat $sessions/*/open-turn | wc -l

# Client requests with tools in the relay records.
cat b/requests/*.jsonl | jq -c 'select(.kind != "engine_call" and (.body.tools | length) > 0 and (.refused | not)) | .request' | wc -l

# Requests with a mask stage record, and requests with each masking outcome.
events | jq -c 'select(.stage == "mask")' | wc -l
grep 'stage=mask ' endpoint.log | grep -o 'outcome=[a-z_]*' | sort | uniq -c

# Runs with a masking outcome, all and delivered. The reply to the client holds the request ID of the log line.
jq -r 'select(.status == "ok" and .grade == "pass" and .check == "pass") | .run' b/runs.jsonl > delivered.txt
# The last pattern matches the 7 requests with a mask stage record.
for outcome in unchanged masked overflow_masked overflow_cut 'overflow_[a-z]*'; do
  grep "stage=mask .*outcome=$outcome\b" endpoint.log | grep -o 'chatcmpl-[A-Z0-9]*' |
    grep -lFf - b/requests/*.jsonl | xargs -n 1 basename -s .jsonl > runs.txt
  echo "$outcome: $(wc -l < runs.txt) runs, $(grep -cxFf delivered.txt runs.txt) delivered"
done
```

## Undelivered runs by type of stop

| Type of stop | Arm A | Arm B |
| --- | ---: | ---: |
| The client ended the run, and the grader gave FAIL | 10 | 9 |
| The client ended with the exit status 1 | 2 | 3 |
| The call limit of the task | 9 | 12 |
| The token limit of the task | 7 | 10 |
| Total | 28 | 34 |

Observations:

- In the five runs with the exit status 1, the last three replies each used 4,096 generated tokens. The engine answered each call with the status 200.
  The final check of these workspaces also failed. The harness gives these rows the status `infra_error`.
- Replies that used all 4,096 tokens: 25 in 16 runs of arm A, and 40 in 24 runs of arm B.
- In 6 of the 7 token-limit runs of arm A and in 7 of the 10 of arm B, the final check passed. These runs count as not delivered, because they used more tokens than their limit.

Causes: this page establishes no cause of the loss of arm B.
One hypothesis is that masking causes a part of the loss. The next item of the registration tests it.
The type of stop is an observation, and it does not show why a task failed.

## Repeated and stopped attempts

| Arm | Repeated attempts | Stopped attempts |
| --- | ---: | ---: |
| A | 0 | 0 |
| B | 0 | 0 |

No booking had an engine stop, a memory stop or a harness fault.
The five runs with the exit status 1 are not harness faults. The client container worked, and the client program ended after the replies of the model.
The driver of the round had this rule before the first scored run. The rule is the same in both arms.

## What the result shows for earlier results

The [assessment of the superseded model file](superseded-model-file-assessment.md) gives some rows to this check.

| Row of the assessment | What this result shows |
| --- | --- |
| [p0-5-first-round.md](../p0-5-first-round.md) | With the selected file, the bare engine delivered 44 of 72 runs and the endpoint 38. That round gave 29 for its bare arm and NO DIFFERENCE between its arms. The prototype arms did not run again, so that decision gets no new test. |
| [phase0-development-split.md](../phase0-development-split.md) | Arm A delivered 44 of 72 runs (61.1 %). This is a little above the band of 20 to 60 % (Part 7, section 7.4). This is description only. |
| [product-masking-replay-results.md](product-masking-replay-results.md) | Masking was on in a configuration that is BELOW. NO HARM counted invalid first replies and not delivered tasks, so this check does not confirm it for delivery. The check does not test masking alone. |
| [product-masking-results.md](product-masking-results.md) | The configuration with masking on delivered 38 of 72 runs. The screen delivered 7 of 24 in each position. No run of this check has the endpoint with masking off, so the comparison of the two positions stays open. |
| `FormChecks` | The form checks made 0 repairs in 969 replies. The delivery of the whole configuration is BELOW the bare engine. The gain of a repair stays unmeasured. |
| `Masking` | Masking changed 106 requests in 27 runs. The delivery of the whole configuration is BELOW the bare engine. The effect of masking alone stays unmeasured. |

## Count of the returned reasoning, added 2026-12-16

This count was made after the result. It changes no number and no outcome of this page. The endpoint removes the last newline of each returned reasoning text, and the bare engine gets the text unchanged. In 58 of 72 pairs, the first different reply follows a request that differs only in this newline and the call ids. 54 of these 58 are at request 3 or 4 of the run (requests with tools only). Of the other 14 pairs, 9 have equal replies in the whole run, and 5 first differ at a request without this difference alone. So the two arms are different runs before masking changes a request. This page does not establish if this change raises or lowers delivery.

## Changes of the method

| Time (UTC) | Change |
| --- | --- |
| 2026-12-15 17:37 | The amendment of the registration: the model file, the next step of each outcome, and the report of masking. |
| 2026-12-16, after the result | Counts that the registration does not ask for: the table of pairs by masking, and the replies with 4,096 generated tokens. They change no outcome. |

No registered rule changed after the first scored run.
