# Result of the second round of the Level 1 check

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

**The outcome is NOT BELOW.** Line 5 of Gate G2 is met.

On the development split, the ATLAS endpoint at Level 1 delivered 84 of 144 runs. The bare engine delivered 81 of 144 runs.
The probability of the registered test is 27/32 (0.84), and the limit of the rule is 0.10.

This page is the result of the [registration of the second round](level-1-second-round.md). [Issue #1143](https://github.com/inferstep/ATLAS/issues/1143).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

Level 1 means that the endpoint checks the form of each reply and can ask the engine for a repair.
**Arm A** is the bare engine. **Arm B** is the endpoint in front of the same engine. A **run** is one task with one seed in one arm.

## What the outcome means

| Point | Value |
| --- | --- |
| Outcome | NOT BELOW |
| Effect | Arm B delivered 3 of 144 runs more than arm A: 58.3 % against 56.3 %, a difference of +2.1 percentage points |
| Tasks | Arm B delivered fewer runs than arm A on 4 tasks, more on 5 tasks, and the same number on 15 tasks |
| Next step of the registration | The result goes to the Gate G2 report ([issue #1177](https://github.com/inferstep/ATLAS/issues/1177)), together with the BELOW of the first round. |

| Round | Tasks and seeds | Delivered by the endpoint | Delivered by the bare engine | p | Outcome |
| --- | --- | ---: | ---: | ---: | --- |
| [First round](level-1-check-results.md) | 24 tasks, seeds 20 to 22 | 38 of 72 | 44 of 72 | 7/128 | BELOW |
| This round | 24 tasks, seeds 50 to 55 | 84 of 144 | 81 of 144 | 27/32 | NOT BELOW |

Limits of the outcome:

- NOT BELOW does not prove that the two arms are equal. By the [power estimate](level-1-second-round.md#power) of the registration, six seeds miss a true loss of 8 points in about 4 of 10 rounds.
- This is the second look at one question. Two looks make a wrong pass more probable than one look.
- The rule for a repair round uses only the runs of this round (Part 5, section 5.5). The runs of the first round are not added, and this page calculates no test of both rounds together.
- The outcome decides only this configuration: the commit with its switch positions, the selected model file, the engine settings, the limits of the tasks and the rented machine.
- No cause of the difference between the two rounds is established. Chance in one or both rounds is possible.
  So are the [differences of the registration](level-1-second-round.md#differences-from-the-first-round), for example two engine slots in place of one. The records cannot separate these explanations.

## Output of the comparison command

The command ran one time on 2026-12-18 at 02:30 UTC, after all 288 runs were complete and the validity checks had passed.
It ran in a checkout of the commit of the round, with Python 3.12. This is its unchanged output.

```sh
python3 scripts/eval/phase0_compare.py --a "$ROUND/a" --b "$ROUND/b"
```
### Table 1, all

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 144 | 81 | 8 | 0.698611 | 10.5 | 1598 | 103 | 202 / 1.402778 | 107 / 0.743056 | 7 / 0.048611 | 33 / 0.229167 | 9058 | 31219 | 110 | 5.796 | 192.65 | 0 | 25 | 144 | 92 | 52 | 0 | 0 | 0 | 0.6389 |
| B | 144 | 84 | 7 | 0.736111 | 10 | 1635 | 102 | 258 / 1.791667 | 156 / 1.083333 | 8 / 0.055556 | 8 / 0.055556 | 9216 | 28671 | 33 | 5.844 | 193.3 | 0 | 20 | 144 | 99 | 45 | 0 | 0 | 0 | 0.6875 |

### Table 1, short

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 48 | 38 | 4 | 0.895833 | 5 | 158 | 18 | 18 / 0.375 | 0 / 0 | 4 / 0.083333 | 6 / 0.125 | 7701.5 | 12705 | 0 | 16.563 | 145.6 | 0 | 4 | 48 | 43 | 5 | 0 | 0 | 0 | 0.8958 |
| B | 48 | 36 | 4 | 0.916667 | 5 | 161 | 22 | 22 / 0.458333 | 0 / 0 | 4 / 0.083333 | 2 / 0.041667 | 6776 | 13876 | 0 | 16.386 | 146.45 | 0 | 4 | 48 | 44 | 4 | 0 | 0 | 0 | 0.9167 |

### Table 1, medium

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 48 | 27 | 1 | 0.6875 | 10.5 | 436 | 15 | 41 / 0.854167 | 16 / 0.333333 | 1 / 0.020833 | 15 / 0.3125 | 10019.5 | 26599 | 30 | 7.195 | 174.15 | 0 | 10 | 48 | 33 | 15 | 0 | 0 | 0 | 0.6875 |
| B | 48 | 29 | 0 | 0.75 | 10 | 444 | 21 | 50 / 1.041667 | 24 / 0.5 | 3 / 0.0625 | 0 / 0 | 9719 | 28665 | 7 | 7.164 | 166.05 | 0 | 7 | 48 | 36 | 12 | 0 | 0 | 0 | 0.75 |

### Table 1, long

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 48 | 16 | 3 | 0.5125 | 26 | 1004 | 70 | 143 / 2.979167 | 91 / 1.895833 | 2 / 0.041667 | 12 / 0.25 | 9162 | 31219 | 80 | 3.975 | 268.95 | 0 | 11 | 48 | 16 | 32 | 0 | 0 | 0 | 0.3333 |
| B | 48 | 19 | 3 | 0.541667 | 27 | 1030 | 59 | 186 / 3.875 | 132 / 2.75 | 1 / 0.020833 | 6 / 0.125 | 10184 | 28671 | 26 | 4.366 | 269.1 | 0 | 9 | 48 | 19 | 29 | 0 | 0 | 0 | 0.3958 |

### Table 1, session scripts

| Arm | Runs | Delivered | Unverified | Mean hidden share | Median turns | Tool calls | Failed calls | Repeated calls (sum / mean) | Repeated reads (sum / mean) | Repeated failed actions (sum / mean) | Regressions (sum / mean) | Median prompt tokens | Max prompt tokens | Prompts > 16,384 | Median turn (s) | Median run (s) | Work observations without a verdict | False completions | Conclusive | PASS | FAIL | UNCHECKED | INDETERMINATE | Missing check evidence | Measured pass rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 24 | 2 | 2 | 0.441667 | 30 | 597 | 48 | 101 / 4.208333 | 69 / 2.875 | 1 / 0.041667 | 0 / 0 | 8627.5 | 23178 | 57 | 4.662 | 370.45 | 0 | 3 | 24 | 2 | 22 | 0 | 0 | 0 | 0.0833 |
| B | 24 | 5 | 1 | 0.5 | 29.5 | 601 | 40 | 127 / 5.291667 | 95 / 3.958333 | 1 / 0.041667 | 6 / 0.25 | 10640 | 28671 | 17 | 5.239 | 335.1 | 0 | 1 | 24 | 5 | 19 | 0 | 0 | 0 | 0.2083 |

Completion note false-alarm rate is not measured: the prototype adds no completion note.

Gate G2, line 5: **NOT BELOW**, B below A (p) = 27/32

| Stratum | Delivered runs, B minus A |
| --- | --- |
| short | [-1, -1, 0, 0, 0, 0, 0, 0] |
| medium | [-1, 0, 0, 0, 0, 0, 1, 2] |
| long | [-1, 0, 0, 0, 0, 1, 1, 2] |

## The round

| Input | Value |
| --- | --- |
| Harness commit and endpoint commit | `1db62c47f503fa6c0e9ccf269f3c144f95c42aff`, 2026-12-17 at 04:54 UTC |
| SHA-256 of the program `atlas-endpoint` | `ed6870ecfbb0544538a742ed253aa5581d96194d79ea0d468e58edb96a5e431b`, built with Go 1.26.2 |
| Switches that are on | `FormChecks`, `Masking`, `AgentSlot` |
| Switches that are off | `LoopChecks`, `ReasoningLoops`, `Candidates` (the start command sets `ATLAS_CANDIDATES=false`) |
| Engine slots | 2, from `ATLAS_PARALLEL_SLOTS=2` of the start command |
| Machine | One rented machine for all runs, as named in the [amendment](level-1-second-round.md#amendment-before-the-first-scored-run) |
| First scored run | 2026-12-17 at 06:03 UTC |
| Last scored run | Started on 2026-12-18 at 01:51 UTC |

- The amendment of the registration named the commit and the machine. It was committed at 06:02 UTC and posted on issue #1143 at 06:03 UTC, before the first scored run.
- One endpoint program did all runs of arm B. Each switch has its position in `services/proxy/cmd/atlas-endpoint/main.go` at that commit.
- Later merges of `dev` are not part of the round. For example, [#1654](https://github.com/inferstep/ATLAS/pull/1654) gives each session its own engine slot,
  and [#1661](https://github.com/inferstep/ATLAS/pull/1661) deletes the reasoning loop check.
- The round has 288 rows: 24 tasks, the seeds 50 to 55, and two arms. Each task and seed has one row in each arm. The start times show the registered order.
- The machine got the tasks with no hidden test and no reference solution. After the last run, the development server graded each packed work folder with the registered suite.
  A search before the first copy found no key, token or secret of the project in the files for the machine.
  It flagged example values in public test files of the two source checkouts. Each flagged file is equal to the public file on GitHub.
- Before its first run, each booking compared the engine with the registration: the model file, the image, the host prompt cache, the slots and the start command.
- The manifest of the private records has 6,343 files, and its check passed. SHA-256 of the manifest of the private records: `804b1c9d9349624aba9b8f38a87a897b6e3d1024ea50dd910ac6585260990614`.
  The records stay private, because the development split is private.

### Validity checks

The [validity checks](level-1-second-round.md#validity-checks) ran on the graded records before the calculation. Each check passed.

| Check | Output |
| --- | --- |
| Rows of each arm | 144 and 144 |
| Order of the runs | The registered order |
| Registered settings of each row | `true` |
| Endpoint log lines with `stage=mask` | 1,877 |
| Endpoint log lines of a reasoning loop failure or a candidate request | 0 |
| Scored runs of arm B with a saved turn | 144 |
| Search for excluded records in the saved turns | Exit status 1, so none |
| Engine values of each of the 13 bookings | The registered model file, image, host prompt cache, slots and switch positions |

### GPU time and cost

The booked seconds are the measured GPU time, from the start to the end of the script of each booking.

| Booking | Start (UTC) | Booked seconds | Completed runs |
| --- | --- | ---: | ---: |
| Preflight | 2026-12-17 05:47 | 582 | 2, with no score |
| 1 | 2026-12-17 06:03 | 6,486 | 36 |
| 2 | 2026-12-17 07:52 | 5,564 | 26 |
| 3 | 2026-12-17 09:25 | 5,842 | 24 |
| 4 | 2026-12-17 11:03 | 5,520 | 20 |
| 5 | 2026-12-17 12:36 | 2,352 | 15 |
| 6 | 2026-12-17 15:31 | 5,914 | 23 |
| 7 | 2026-12-17 17:12 | 5,674 | 32 |
| 8 | 2026-12-17 18:49 | 5,643 | 20 |
| 9 | 2026-12-17 20:25 | 5,872 | 32 |
| 10 | 2026-12-17 22:05 | 983 | 3 |
| 11 | 2026-12-17 22:24 | 5,691 | 27 |
| 12 | 2026-12-18 00:01 | 5,651 | 26 |
| 13 | 2026-12-18 01:37 | 1,194 | 4 |
| Total | | 62,968 | 288 scored |

The total is 17.49 GPU hours. The cap of the round is 24 GPU hours.

| Rounds | GPU hours |
| --- | ---: |
| First round | 9.20 |
| This round | 17.49 |
| Both rounds together | 26.69 |

Part 5, section 5.8 gives 29 hours for this check. Both rounds together stay below it.

The rented machine cost 4.51 dollars, at 0.2185 dollars for each hour. It ran from 05:26 UTC on 2026-12-17 to 02:03 UTC on 2026-12-18.
This time contains the proof requests, the preflight and 2 hours and 15 minutes with no booking after booking 5. These hours are not GPU time of a booking.

A different number is the estimate from the engine times. It is the sum of the prompt times and the generation times of the scored runs.
It is 8.21 hours for arm A and 7.86 hours for arm B, 16.08 hours together. It does not contain the engine starts, the checks and the grading.

## Values that each arm used

These totals are descriptive. They change no rule. The two arms have the same limits of calls and tokens for each task.
Thus the totals show only what each arm used. They support no claim of a gain at equal compute.

| Total of 144 runs | Arm A | Arm B |
| --- | ---: | ---: |
| Model calls | 2,009 | 2,021 |
| Side calls (contained in the model calls) | 144 | 144 |
| Prompt tokens | 18,194,689 | 18,651,290 |
| Cached prompt tokens (contained in the prompt tokens) | 16,318,140 | 15,484,129 |
| Generated tokens | 1,326,847 | 1,235,335 |
| Engine prompt time (s) | 1,778.9 | 2,450.9 |
| Engine generation time (s) | 27,792.8 | 25,855.7 |
| Sum of `wall_s` (s) | 31,232.5 | 30,246.9 |

A **side call** is a call of the client that is not a step of the task, for example the title of the session.

| Arm | Model calls with a reply of status 200 | Of these, calls with all five values | Calls with the status 400 |
| --- | ---: | ---: | ---: |
| A | 2,007 | 2,007 | 2 |
| B | 2,021 | 2,021 | 0 |

The five values are the prompt tokens, the cached prompt tokens, the generated tokens, the prompt time and the generation time.
The two calls with the status 400 are in the section [Undelivered runs by type of stop](#undelivered-runs-by-type-of-stop).

## Exposure of the form checks in arm B

| Count | Value |
| --- | ---: |
| Form repairs | 0 |
| Replies at Level 0 | 0 |
| Replies at Level 1 (all saved requests, minus the replies at Level 0) | 1,877 |
| Client requests with tools in the relay records | 1,877 |

The saved requests are 1,714 in finished turns and 163 in turns that stayed open. Their sum agrees with the client requests with tools.

Observations:

- A form check found a fault in 68 of the 1,877 replies. In 58 replies it found no text and no tool call. In 10 replies the output limit cut a tool call.
- No fault got a repair. The client got the first reply, and the saved requests have the outcome `unrepaired`.
- Replies that used all 4,096 generated tokens: 73 in 48 runs of arm A, and 72 in 41 runs of arm B.
- In 140 of the 144 runs of arm B, the number of faults is equal to the number of replies with 4,096 generated tokens. In 4 runs, the two numbers differ.

Established cause: each of the 68 replies with a fault came from an engine call that used all 4,096 tokens of its output limit.
The [commands](#commands-of-the-two-exposures) match each reply to its engine call, and the endpoint log gives `repairs=0` for each of the 68 faults.
At commit `1db62c47`, `spend` in `services/proxy/internal/endpoint/form_request.go` refuses a repair when no output token is left.
Thus no token was left for a repair, as in the [first round](level-1-check-results.md#exposure-of-the-form-checks-in-arm-b).
The endpoint log has no fault for the other 4 of the 72 replies with 4,096 tokens, so the two numbers differ in 4 runs.
Thus the form checks changed no reply in this round, and the gain of a form repair stays unmeasured.

## Exposure of masking in arm B

**Masking** shortens old tool results in a request before the endpoint sends it to the engine.

| Count | Requests | Runs with at least one | Delivered | Not delivered |
| --- | ---: | ---: | ---: | ---: |
| Saved turns: a `mask` stage record | 21 | 12 | 5 | 7 |
| Log: `unchanged` | 1,656 | 144 | 84 | 60 |
| Log: `masked` | 200 | 43 | 13 | 30 |
| Log: `overflow_masked` | 16 | 7 | 1 | 6 |
| Log: `overflow_cut` | 5 | 5 | 4 | 1 |

The log has 1,877 requests, one for each request with tools. The 144 side calls have no line.
The 21 `mask` stage records are the 16 requests with `overflow_masked` and the 5 requests with `overflow_cut`.

The next table was not registered. It repeats a table of the first round for comparison, and it is description only.
Masking **changed** a pair when at least one request of its arm B run has an outcome other than `unchanged`.

| Pairs | Number | Arm A delivered | Arm B delivered | Only arm A delivered | Only arm B delivered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Masking changed no request | 95 | 67 | 67 | 6 | 6 |
| Masking changed a request | 49 | 14 | 17 | 4 | 7 |

This table does not show an effect of masking. Masking acts only when a run has long tool results, so the 49 pairs are not a random part.

### Commands of the two exposures

The relay records are the files `requests/*.jsonl` in the folder of each arm.

```sh
cd "$ROUND"
sessions=home/.local/share/atlas/sessions
events() { cat $sessions/*/record $sessions/*/open-turn | jq -c '.events[]?'; }

# Form repairs, and requests that fell to Level 0.
events | jq -c 'select(.payload.record_type == "repair" and .payload.gate == "form")' | wc -l
events | jq -c 'select(.payload.outcome == "level_down")' | wc -l

# Saved requests with tools: 1,714 in finished turns and 163 in turns that stayed open. Faults without a repair.
events | jq -c 'select(.payload.record_type == "request")' | wc -l
cat $sessions/*/open-turn | wc -l
events | jq -c 'select(.payload.record_type == "request" and .payload.outcome == "unrepaired")' | wc -l

# Client requests with tools in the relay records.
cat b/requests/*.jsonl | jq -c 'select(.kind != "engine_call" and (.body.tools | length) > 0 and (.refused | not)) | .request' | wc -l

# Faults by reply. The endpoint log and the reply to the client hold the request ID of each fault.
# The first engine call with tools after the request answers it. Output: 68 repairs=0 and 68 "4096 of 4096".
grep 'form check' endpoint.log | grep -o 'repairs=[0-9]*' | sort | uniq -c
grep 'form check' endpoint.log | grep -o 'chatcmpl-[A-Za-z0-9]*' > faults.txt
for f in b/requests/*.jsonl; do
  jq -s -r --rawfile faults faults.txt '
    ($faults | split("\n") | map(select(length > 0))) as $ids
    | . as $records | range(length) as $i | $records[$i] as $request
    | select($request.kind == "work" and any($ids[]; . as $id | $request.reply // "" | contains($id)))
    | first($records[$i + 1:][] | select(.kind == "engine_call" and (.body.tools | length) > 0))
    | "\(.completion_tokens) of \(.body.max_completion_tokens)"' "$f"
done | sort | uniq -c
# Engine calls with tools that used all tokens of their limit: 72.
cat b/requests/*.jsonl | jq -c 'select(.kind == "engine_call" and (.body.tools | length) > 0 and .completion_tokens == .body.max_completion_tokens)' | wc -l

# Requests with a mask stage record, and requests with each masking outcome.
events | jq -c 'select(.stage == "mask")' | wc -l
grep 'stage=mask ' endpoint.log | grep -o 'outcome=[a-z_]*' | sort | uniq -c

# Runs with a masking outcome, all and delivered. The reply to the client holds the request ID of the log line.
jq -r 'select(.status == "ok" and .grade == "pass") | .run' b/runs.jsonl > delivered.txt
# The last pattern matches the 21 requests with a mask stage record.
for outcome in unchanged masked overflow_masked overflow_cut 'overflow_[a-z]*'; do
  grep "stage=mask .*outcome=$outcome\b" endpoint.log | grep -o 'chatcmpl-[A-Za-z0-9]*' |
    grep -lFf - b/requests/*.jsonl | xargs -n 1 basename -s .jsonl > runs.txt
  echo "$outcome: $(wc -l < runs.txt) runs, $(grep -cxFf delivered.txt runs.txt) delivered"
done
```

## Undelivered runs by type of stop

| Type of stop | Arm A | Arm B |
| --- | ---: | ---: |
| The client ended the run, and the grader gave FAIL | 20 | 14 |
| The client ended with the exit status 1 | 6 | 7 |
| The engine answered a request with the status 400, and the client ended with the exit status 1 | 2 | 0 |
| The call limit of the task | 20 | 15 |
| The token limit of the task | 15 | 24 |
| Total | 63 | 60 |

The **final check** is the hidden tests on the final work folder (`grader_state` is `PASS`).

| Runs whose final check passed | Arm A | Arm B |
| --- | ---: | ---: |
| Undelivered, stopped by the token limit | 10 of 15 | 14 of 24 |
| Undelivered, ended with the exit status 1 | 1 of 6 | 1 of 7 |
| Undelivered, other types of stop | 0 | 0 |
| All runs | 92 of 144 | 99 of 144 |

The same sign-change test on the runs whose final check passed, in place of the delivered runs, gives B below A (p) = 127/128. It decides nothing.

Observations:

- A run that passed its final check is still not delivered when it used more tokens than its limit.
- The delivered runs contain 4 runs of arm A and 8 runs of arm B that stopped at the call limit. Their status is `ok` and their grade is `pass`.
- In 12 of the 15 runs with the exit status 1, the last three replies each used 4,096 generated tokens: 5 runs of arm A and all 7 of arm B.
  The engine answered each of these calls with the status 200.
- In 1 run of arm A, the client stopped because its compaction summary reached the output token limit.
  The last reply had the status 200 and ended at the size of the slot: 31,219 prompt tokens and 1,549 generated tokens are 32,768 tokens.
- In 2 runs of arm A, the engine answered a request of 40,631 tokens and a request of 34,353 tokens with the status 400, because the slot has 32,768 tokens.
  The engine still ran. By the fault rules, each of these runs counts as not delivered, with no repeat.
- The harness gives each run with the exit status 1 the status `infra_error`.

Causes: this page establishes no cause of a difference between the arms. The type of stop is an observation, and it does not show why a task failed.

## Repeated and stopped attempts

| Arm | Repeated attempts | Stopped attempts |
| --- | ---: | ---: |
| A | 0 | 0 |
| B | 0 | 0 |

No booking had an engine stop, a memory stop or a harness fault.

- The other 13 runs with the exit status 1 are not harness faults. The client container worked, and the client program ended after the replies of the model. The rule is the same in both arms.
- Bookings 5 and 10 ended early, after the two runs with the status 400 from the engine. The engine still ran, so these runs are no engine stop.
  Each row stayed, and it counts as not delivered, by the [fault rules](level-1-second-round.md#faults-gpu-cap-and-result) of the registration.
- After booking 5, the next booking started 2 hours and 15 minutes later, after a check of the log. After booking 10, a script checked this cause and started the next booking.

## Parts on, off and not built

The [pipeline inventory](pipeline-inventory.md) gives the state of each mechanism. At the commit of the round, it lists 15 mechanisms that are on, 19 that are off, 41 that are not built and 16 that are deleted.

- On: the form checks with the private form repair, masking, the agent slot and 11 mechanisms with no switch of their own, for example the pass-through at Level 0 and the token budget with the overflow cut.
- Off: the loop checks, the reasoning loop check, the candidate step, the V3 stages, the save of the engine requests and 4 other mechanisms, for example the steering vector.
- Not built: for example the ledger, the obligations and the completion note.

The result applies to the combined configuration of this commit only. It gives no measurement of one mechanism alone.

## Changes of the method

| Time (UTC) | Change |
| --- | --- |
| 2026-12-17 06:02 | The amendment of the registration: the commit, the machine, and the text of one validity check. |
| 2026-12-17, after booking 5 | A script starts the next booking after a run that the fault rules count as not delivered with no repeat. It checks only the engine reply with the status 400 while the engine still runs. The rules did not change. |
| 2026-12-18, after the result | The table of pairs by masking and the count of replies with 4,096 generated tokens. They are not registered, and they change no outcome. |

No registered rule changed after the first scored run.
