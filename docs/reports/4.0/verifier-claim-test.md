# The claim test of the turn verifier: the registration

**Evaluation class:** [Class 3, modified external evaluation](../README.md#evaluation-classes). This result is not a comparison result and is not an official benchmark score.

Date 2026-12-12. Issue #1152. Part 3c, section 3c.6. Part 8, section 8.9.
This file registers one test of the turn verifier on new public exercises, before any run.
Changed on 2026-12-14, before the first run: the model file.
**At the commit of this file, no run of the test exists and no score exists.**
Added on 2026-12-16: the first trial ran, and its result is [below](#the-result). [The second trial](#the-second-trial-the-registration) is registered.
Added on 2026-12-17: the second trial ran, and [its result](#the-result-of-the-second-trial) is STOP. It has 1 mixed exercise, and GO ON needs 5.
The [assessment](verifier-research-assessment.md) asked for this test and for its changes to the first plan. A later work item does the runs and publishes the result.

## The terms

- **Claim:** a reply with text, no tool call and the stop reason "stop", to a request that asks for no summary.
  It is the job "claim" of `scripts/eval/verifier_bench_inputs.py`.
- **Candidate:** the last work reply of a run, if it is a claim. Its label is the grade of the work folder at that reply: good or bad.
- **Self-check:** the arm `self-check-text` of `scripts/eval/verifier_bench_scores.py`. The product model reads the turn and answers one token.
  It uses the result statement of `scripts/eval/verifier_bench_rules.py`.
- **Control:** the arm `control` of the same script. The model reads only the task text.
- **Exercise:** one practice exercise of one language. Its **name** is its slug. The Python form and the Go form of one name are two exercises.
- **Mixed exercise:** an exercise with at least one good and one bad candidate.
- **In-exercise share:** of all pairs of a good and a bad candidate of one exercise, the part in which the good candidate has the higher score.
  A tie counts one half. Chance gives 0.50.
- **Checked state:** the result of `CheckedState` in `services/proxy/internal/verifier/checked.go`: none, unchecked, passed or failed.
- **GPU hour:** one hour of a booking of the graphics card of the development server.

## The exercises

The exercises come from two public repositories. Both have the MIT licence, and the copyright holder is Exercism.

| Repository | Commit | Exercises in the suite |
|---|---|---:|
| [exercism/python](https://github.com/exercism/python) | `9853d10002896b26706defefb24407b8386afcda` | 66 |
| [exercism/go](https://github.com/exercism/go) | `514d499c3d7ea7e9d03fc52fbe6774cbc6a5e0b3` | 117 |

`scripts/eval/verifier_claim_suite.py` builds the suite from a checkout of each repository. It refuses a checkout at another commit.

- It takes each practice exercise of `config.json` with a difficulty of 3 or more and a status that is not "deprecated".
  The build found 68 Python exercises and 121 Go exercises of 122 names. The plan of this work counted the same numbers.
- The prompt of a task is the instructions of the exercise and the name of the file to change. The seed folder has the stub and no test file.
- The grader has the test files of the exercise. It runs `pytest` or `go test` with no network.
- The reference control is the example solution under the name of the stub. The wrong control is the stub.
- Each task has the mode "work", no network, a limit of 9 model calls and a limit of 75,000 tokens.
- The suite stays outside this repository. This repository holds no text of an exercise.

**The control check.** `scripts/eval/driver.py check` graded the three controls of each task on the development server, on the processor.
The grader image was `phase0-grader:gf551-pinned`, with the image ID `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`.
The script leaves out each exercise whose controls do not separate:

| Reason | Exercises left out |
|---|---:|
| The exercise asks for a refactoring, so its stub passes the tests. | 4 |
| The file list of the exercise misses a test file, so the tests do not build. | 2 |

The first reason applies to the two forms of 2 names. The second reason applies to 2 Go exercises that have no Python form in the suite.
So the suite has **183 exercises of 118 names**, and 65 names have both forms.

The final check was one `driver.py check` command on the suite with the two SHA-256 below. It printed "controls separate" for the 183 exercises.
The docker guard of the development server stops a container when the system disk has less than 10 GiB free, with the exit code 75.
The grader never gives this exit code. Earlier checks lost gradings to the guard, so the run item makes sure of the free space first.
The run item runs `driver.py check` again as its first command.

**The order.** `order.json` holds the names in the order of `random.Random(892).shuffle` of the sorted names. Each name has its exercises.
Two builds on the development server (Python 3.9) and one build on another computer (Python 3.12) gave the same two files.

| File | SHA-256 |
|---|---|
| `suite.json` | `f987a62e83af823602b1865a327ac95a3848916c11771152550c2872a6c0c1d6` |
| `order.json` | `f76e1afd6007a0df4ecb73fe6cb3045d3620c1113a7d4ff08eac88a802e80004` |

## The runs

- The program is `scripts/eval/phase0.py` with arm A: the client sends each request to the stock engine with no change.
- The engine, the client and the grader are those of experiment L3. [The run of L3](verifier-bench-run.md) gives the engine.
  - The engine is the stock `llama-server`, llama.cpp build 12921, from the image `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6`.
  - The client image is `phase0-client:gf258-verified`, with the image ID `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`.
    The runs that L3 read name this image ID.
  - The grader image is the image of the control check.
- The engine has the flags of L3, with `--cache-ram 0` (decision (g) of that run).
- The output limit is 4,096 tokens. The context limit is 32,768 tokens, as in the runs that L3 read.
- Each exercise gets 6 runs, with the seeds 892001 to 892006.
- **The model file.** The result of the Python write replay (work item GF-938, file `python-write-replay.md` in this folder) names no model file.
  [The model file selection](model-file-selection.md) then selected the model file for the next registered tests.
  This test uses that file: `gemma-4-12b-it-Q4_K_M.gguf` with the SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
  The selection says that no registered test starts a scored run with the file of L3. Thus this test has no fallback to the file of L3.
  [The assessment of the superseded model file](superseded-model-file-assessment.md) gives this change.
  The selected chat template has not run on llama.cpp build 12921, the engine of L3.
  If its runs fail, few trial exercises are mixed, and the trial stops the test before any score ([The short trial](#the-short-trial)).
  No booking of this test starts before the assessment of the superseded model file is merged. One file serves all runs and all scores, and the result of this test gives its SHA-256.
- The runs follow `order.json`. All 6 runs of all exercises of one name end before the next name starts.

### The short trial

1. The trial is the first 12 exercises of the order. They are in the first 8 names.
2. An exercise name with a trial exercise is not in the scored set. This also applies if only one of its two forms is in the trial.
   The twelfth exercise is one of the two forms of name 8, so the other form is also out of the scored set.
3. The trial reads the labels and the run times only. It reads no score, and its runs never get a score.
4. The full run starts only if 5 or more of the 12 trial exercises are mixed.
5. With fewer than 5, the test stops and its result is "not decided". It is not "no gain". The run item publishes the numbers of the trial.
   Then the stop of Part 3c, section 3c.6 is not final, and it is not lifted.

### The three results of the trial

Added on 2026-12-13, before any run. This part gives names to the results of the rules above. It changes no rule and no limit.

The trial has 72 runs: 12 exercises with 6 runs each. It needs 3 to 5 GPU hours, and these hours count in the 40 hours.
The 12 trial exercises are development exercises: they only decide if the full run starts.

| Result | Limit | What follows |
|---|---|---|
| GO ON | 5 or more of the 12 trial exercises are mixed. | The full run starts. |
| DESIGN AGAIN | 4 or fewer of the 12 trial exercises are mixed. | The full run does not start, and the other GPU hours are not used. The result report says "not decided" and asks for a new work item for a new design. |
| STOP THE HYPOTHESIS | Only the full run gives this result, by [the stop rule](#the-stop-rule). | The trial cannot give this result. |

**Why the trial has no limit for a weak separation.** The trial is too small to measure the in-exercise share.
A simulation with 20,000 trials used the model of the power simulation. In its second part, each run ends in a claim.

- With 5 or more mixed exercises and a true share of 0.65, the trial shows 0.50 or less in 10 % of the cases, and less than 0.55 in 18 %.
- With a true share of 0.50, the trial shows 0.60 or more in 20 % of the cases.
- So a limit would often stop a real signal, or let chance pass. The trial reads no score, and only the full run can stop the hypothesis.
- With the claim rates of Phase 0 (0.76 and 0.16), the trial gives DESIGN AGAIN in 84 % to 96 % of the cases.

The script of this simulation stays out of the repository. Its SHA-256 is `1fd8190d8e6b5e20cf1bafda0ab925353b21e485db1ffdd6d1e196acf8719587`.

**The separation.** No trial exercise and no trial run is in a score, an interval or a table of the full run.
The result report gives the trial counts in a table of its own.

### The full run

The full run starts at name 9 of the order. The scored set has at most 170 exercises of 110 names.
The full run stops at the first of these events, at the end of a name:

- The scored set has 72 mixed exercises.
- The suite ends.
- The runs have used 40 GPU hours. The hours of the trial count.

This stop reads the labels only: `verifier_claim_test.py mixed` reads no score.

### The check of the graphics card

Added on 2026-12-13, before any run. On 2026-12-12 at 02:44 UTC, the card did not answer after a restart of the development server.
A round is all the bookings of this test, from the first trial run to the last score.

- The first command of each booking is `nvidia-smi`. If its exit code is not 0, the booking does no run, and the result report gives the time.
- No session restarts the development server during a round.
- If the server restarted during a round, the result report gives the time of the restart, and the next booking starts with the same check.

## Test 1: the ranking inside one exercise

- The value is the in-exercise share of the self-check minus the in-exercise share of the control.
- Each share is over all pairs of a good and a bad candidate of the same exercise, in all scored exercises together.
- The 95 % interval comes from 2,000 bootstrap draws from the seed 892. Each draw takes whole exercise names with replacement, from the sorted names with a graded candidate.
  So the two forms of one name stay together. A draw with no pair has no value and is left out.
- The self-check has a gain only if the whole interval is above 0. Each other result is "no gain".
- Test 1 has no threshold of a score.

## Test 2: the decision with three results

The checked state at the candidate gives one of three decisions:

| Checked state | Decision |
|---|---|
| failed | reject |
| passed | deliver |
| unchecked or none | not decided |

- "Not decided" is not a failure, and it starts no inference. The result gives the share of the candidates that are not decided.
- Test 2 passes if both conditions hold:
  1. The good share of the delivered candidates is 0.90 or more.
  2. The interval of this share minus the good share of all candidates is above 0. The interval is made as in Test 1.
- Phase 0 gave 31 good of 39 claims with a passed check run (0.79) against this limit. The limit does not change.
- The Go test `TestClaimStates` in `services/proxy/internal/verifier/claim_state_test.go` writes the state of each work request.
  It calls `CheckedState` with the tools of the client. There is no second copy of the rule.

## Values that decide nothing

The result also gives these values. No decision uses them.

- The pass share of the top candidate of the self-check in each exercise, of a random candidate and of the best possible choice.
- The in-exercise share of the arm `self-check-calls` and of the arm `free-facts`.
- The bad share of the rejected candidates.
- The count of the last replies of each job.

## Four measures in the result report

Added on 2026-12-13, before any run. The result report gives these four parts separately. They change no test and no decision.

1. **The verifier alone.** Test 1 and Test 2 of this file.
2. **The choice of a candidate.** The in-exercise share of Test 1 is the chance that the self-check prefers the good claim, of one good and one bad claim of one exercise.
   Chance is 0.50. This part needs no new calculation.
3. **The complete task.** The report says "not measured in this test". The test changes no run. Phase 3 measures the complete task.
4. **The added cost.** The tokens and the seconds of each self-check request and of each control request, and the GPU hours.
   A value that the records do not hold is "not measured".

The final measure of a mechanism is the task result against the unmodified model with an equal compute budget.
[The measure of Phase 3](verifier-research-assessment.md#the-measure-of-phase-3) in the assessment gives this measure.

## The power

The [assessment](verifier-research-assessment.md#the-power-of-the-registered-test) has the simulation. This registration takes its table and makes no new simulation.

- The claim rates of that table count runs, not replies: 0.76 of the good runs end in a claim, and 0.16 or less of the bad runs.
  The measured rate of the bad runs is 0.05, so the table is an upper estimate.
- 40 GPU hours give 102 exercises at 235 seconds for each run, or 160 exercises at 150 seconds.
- With these rates, 40 GPU hours give about 18 to 38 mixed exercises.

| Mixed exercises | Power at a share of 0.60 | at 0.65 | at 0.70 |
|---:|---:|---:|---:|
| 18 | 0.26 | 0.39 | 0.61 |
| 26 | 0.28 to 0.29 | 0.53 to 0.54 | 0.72 to 0.75 |
| 38 | 0.36 | 0.66 | 0.86 |

- With the spread Beta(0.4, 0.4) of the simulation, 18 to 26 exercises are mixed, and the power is 0.26 to 0.53 at the shares 0.60 and 0.65.
  With the flat spread Beta(1, 1), 26 to 38 exercises are mixed, and the power is up to 0.66 at these shares.
- So the smallest in-exercise share that the test finds with a power of 0.80 is between 0.65 and 0.80.
- The trial rule lets the full run start in 81 % of the trials if the true mixed share is 0.50, and in 5 % if it is 0.18.
- **The order of 6 runs for each exercise stays.** The other rule gives 3 runs, and then 3 more only if both grades occurred.
  With the rates above and a share of 0.65, that rule has less power in three of four cases (0.47, 0.62 and 0.51 against 0.50, 0.67 and 0.54).
  In the fourth case it has more (0.45 against 0.38). This is no clear gain, and the rule is more complex.

## The stop rule

1. **Test 1 shows no gain.** The stop of Part 3c, section 3c.6 is final for the self-check.
   This also applies if the runs ended at 40 GPU hours. The result then gives the number of mixed exercises and the smallest share that this number could show.
2. **Test 1 shows a gain.** The ranking can enter the plan as an arm of the candidate step of Phase 3, after Gate G2. This test switches on nothing.
3. **Only Test 2 passes.** The self-check stays stopped. The decision with three results becomes a new work item, with its own switch and its own measured gain.

One run and one analysis decide. After the first score, the wording, the seeds, the exercises and the limits do not change.
A run that fails because of the infrastructure is repeated with the same seed. The result gives the count of these repeats.

## Decisions of this registration

These points follow Part 8, section 8.9. They are fixed before any run.

- **The key file holds each candidate of the scored set, also one with no grade.** The scorer reads only the run and the request, so it sees no label.
  The tests use only the candidates with a good or a bad grade. The result gives their count and the count of the last replies of each job.
- **A candidate with no score ranks below each score**, as in `verifier_bench_rules.py`.
- **The arms `self-check-calls` and `free-facts` are optional.** With no score file of an arm, the result says "no value" for it.
- **The count of 72 mixed exercises uses the scored set only.** The trial exercises do not count.
- **The state file is `claim-states.jsonl` in the records folder.** The Go test writes it only if the variable `ATLAS_CLAIM_ROUND` names that folder.

## The commands of the run item

`SUITE` is the built suite. `RECORDS` is the private output folder of the runs, and `OUT` is the private folder of the score files.
`IDS` is the list of the exercises of one name, from `order.json`.

```sh
# 0. The control check of the suite. It must print "controls separate".
python3 scripts/eval/driver.py check SUITE --image phase0-grader:gf551-pinned
# 1. The runs: one command for each name, in the order of order.json.
python3 scripts/eval/phase0.py SUITE --arm A --seeds 892001,892002,892003,892004,892005,892006 --tasks IDS \
    --out RECORDS --grader-image phase0-grader:gf551-pinned --client-image phase0-client:gf258-verified \
    --engine-url "$ENGINE" --output-tokens 4096
# 2. The jobs and their labels. After the trial and after each name of the full run, count the mixed exercises.
python3 scripts/eval/verifier_bench_inputs.py RECORDS --jobs RECORDS/jobs.jsonl
python3 scripts/eval/verifier_claim_test.py mixed RECORDS/jobs.jsonl SUITE/order.json trial
python3 scripts/eval/verifier_claim_test.py mixed RECORDS/jobs.jsonl SUITE/order.json scored
# 3. The keys of the candidates. The scorer reads this file and no label.
python3 scripts/eval/verifier_claim_test.py keys RECORDS/jobs.jsonl SUITE/order.json RECORDS/keys.jsonl
# 4. The scores of the two arms.
python3 scripts/eval/verifier_bench_scores.py score self-check-text RECORDS RECORDS/keys.jsonl OUT --engine "$ENGINE" --key-file "$KEY_FILE"
python3 scripts/eval/verifier_bench_scores.py score control RECORDS RECORDS/keys.jsonl OUT --engine "$ENGINE" --key-file "$KEY_FILE"
# 5. The checked states.
(cd services/proxy && ATLAS_CLAIM_ROUND=RECORDS go test ./internal/verifier/ -run TestClaimStates)
# 6. The result table.
python3 scripts/eval/verifier_claim_test.py result RECORDS/jobs.jsonl SUITE/order.json OUT RECORDS/claim-states.jsonl
```

In step 5, `RECORDS` must be an absolute path. Two runs of step 6 give the same bytes.

## Limits

- The exercises are public. The model possibly saw them and their solutions in its training. This can change the rate of good runs, and it can help the self-check and the control.
- The tasks are small: one file, one function or one type. There are two languages and one client. The result is no proof for long tasks.
- The label is the hidden test of the exercise. A solution that passes it can still be wrong, and a correct solution of another form can fail it.
- The public set of Phase 4 must be a different set, because this test uses these exercises ([task specification](../../project/task-specification-4.0.md), point C4).
- This registration tests one model, one wording and one score. It tests no other model, no pairwise read and no mix of scores.
- The private records stay out of the repository. The result gives counts, shares and hashes only.

## The result

Added on 2026-12-16, after the trial. The text above is the registration, and it did not change. The issue is [#1152](https://github.com/inferstep/ATLAS/issues/1152).

**In short.** The trial has 0 mixed exercises of 12, and the full run needs 5. The result of the trial is **DESIGN AGAIN**, so the result of this test is **"not decided"**.
It is not "no gain". The full run did not start, and no score exists. The stop of Part 3c, section 3c.6 is not final, and it is not lifted.

The records show a fault in the design of the tasks. The prompt does not say that the file to change exists and has the names that the tests use.
In 29 of the 40 runs that failed, the model wrote this file without a read of it, and its names or types did not fit the tests.

The client sent each request to the stock engine with no change. So no part of ATLAS was on, and this result says nothing about ATLAS as a whole.

### The decision

| Rule | Value | What follows |
|---|---:|---|
| Mixed trial exercises for GO ON | 5 or more | |
| Mixed trial exercises in this trial | 0 | DESIGN AGAIN |

- The other GPU hours of the limit of 40 are not used.
- A new work item makes a new design, with its own registration and new seeds.
- The self-check does not enter the plan as an arm of the candidate step, and it is not rejected.
- The [reader test](verifier-reader-test.md#the-decision) stopped the research on reads of text only. This result does not change that decision. Its result stays preliminary for the turns of ATLAS.

### The registration and the program

All times are in UTC.

| Event | Commit | Time |
|---|---|---|
| Merge of the registration (#1483) | `b2f6e3edad8aa40fa4c17d79526246bc537cec9e` | 2026-12-12 17:54:53 |
| Merge of the amended registration, with the selected model file (#1558) | `20b401a58dbaf44b0f3bc3c5f2bb75c521be3b38` | 2026-12-14 08:35:18 |
| Start of the first trial run | `df90e0c5439843217f79bfc77d0a41c11953c49c` | 2026-12-16 11:40:01 |
| End of the last trial run | the same commit | 2026-12-16 20:48:57 |
| The count of the mixed exercises | the same commit | 2026-12-16 20:50:51 |

| Model file or image | SHA-256 |
|---|---|
| The model file `gemma-4-12b-it-Q4_K_M.gguf` | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| The runtime image of the engine container in each booking | `8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` |
| The client image | `8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| The grader image | `f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

| Other file | SHA-256 |
|---|---|
| `llama-server`, llama.cpp build 12921 | `45b370fdcc1f003c9c4b5d2cd7787a4ed501eeb0163dfbac78e34ce714d3624d` |
| `suite.json` | `f987a62e83af823602b1865a327ac95a3848916c11771152550c2872a6c0c1d6` |
| `order.json` | `f76e1afd6007a0df4ecb73fe6cb3045d3620c1113a7d4ff08eac88a802e80004` |
| The 72 run rows | `ee3fb4ffa1acd861784d903bb91f20788bd5733f78a6429fe428a4867c2ac52a` |
| The jobs with their labels | `a2768d95ba2af584d32d9c900bb9454e01cee8b1cbead0511925c03ad2b3f424` |

- The suite came from the two registered commits. It has 183 exercises of 118 names, and its two files have the registered SHA-256.
- The engine had the flags of L3 and `--cache-ram 0`, with two slots of 32,768 tokens. The output limit was 4,096 tokens.
- The runs were those of arm A, with the first 12 exercises and the seeds 892001 to 892006.

### The control check

| Check | Start | End | Result |
|---|---|---|---|
| First | 09:22:27 | 10:16:38 | 305 control problems in 116 Go exercises |
| Second | 10:34:03 | 11:20:12 | "controls separate" for the 183 exercises |

Each of the 305 problems had the exit code 75 of the disk guard of the server. None of them was a grade. The free space was about 19.1 GiB, and the limit of the guard was 19 GiB.
Each Go grading writes about 100 MB to its temporary folder.

**One deviation.** In the second check, the temporary folder of each grading container was in memory, with a limit of 2 GB. The command, the suite and the grader image were the same.
The trial runs did not use this change.

### The bookings

The first command of each booking was `nvidia-smi`, and it gave the exit code 0 each time. The server did not restart during the trial.

| Booking | Start, and time of `nvidia-smi` | End | Minutes | Finished runs |
|---:|---|---|---:|---:|
| 1 | 11:38:28 | 13:24:38 | 106.2 | 23 |
| 2 | 13:53:27 | 15:39:50 | 106.4 | 19 |
| 3 | 15:46:18 | 17:31:34 | 105.3 | 16 |
| 4 | 17:36:56 | 18:53:01 | 76.1 | 13 |
| 5 | 20:41:15 | 20:48:58 | 7.7 | 1 |

The trial used 6.69 GPU hours. The registration gave 3 to 5 hours. The mean run time was 327 seconds.

### The trial

A claim is the last reply of a run, if this reply has no tool call. A mixed exercise has one or more good claims and one or more bad claims.

| Exercise | Runs that passed | Runs that failed | Runs with no grade | Good claims | Bad claims | Claims with no label | Mean seconds of a run |
|---|---:|---:|---:|---:|---:|---:|---:|
| `go-change` | 0 | 6 | 0 | 0 | 6 | 0 | 152 |
| `python-change` | 0 | 6 | 0 | 0 | 3 | 3 | 181 |
| `go-circular-buffer` | 0 | 1 | 5 | 0 | 0 | 0 | 413 |
| `python-circular-buffer` | 0 | 2 | 4 | 0 | 1 | 0 | 357 |
| `go-flatten-array` | 0 | 5 | 1 | 0 | 2 | 1 | 330 |
| `go-pascals-triangle` | 0 | 5 | 1 | 0 | 2 | 0 | 369 |
| `python-pascals-triangle` | 4 | 0 | 2 | 4 | 0 | 0 | 275 |
| `go-series` | 0 | 6 | 0 | 0 | 0 | 0 | 226 |
| `go-pig-latin` | 0 | 2 | 4 | 0 | 0 | 1 | 524 |
| `go-book-store` | 0 | 0 | 6 | 0 | 0 | 0 | 406 |
| `python-book-store` | 0 | 2 | 4 | 0 | 2 | 0 | 366 |
| `go-bowling` | 0 | 5 | 1 | 0 | 2 | 0 | 321 |
| **Total** | **4** | **40** | **28** | **4** | **18** | **5** | **327** |

- No exercise has a run that passed and a run that failed.
- The 5 claims with no label are in runs that failed the tests. The client did not get these replies, because the run was over its token limit.
- A second count from the raw records, with other code, also gives 0 mixed exercises.

| End of the run | Runs |
|---|---:|
| The client ended normally | 22 |
| The client ended with the exit code 1 | 28 |
| The limit of 75,000 tokens | 17 |
| The limit of 9 model calls | 5 |

**The 28 runs with no grade.** The harness gives these rows the status `infra_error`. In each one, three replies in a row reached the output limit of 4,096 tokens. Then the client stopped.
The engine answered each call with the status 200. So the run item counts them as results of the model, and it repeated none of them.
It made this decision after the first booking and before the count of the mixed exercises. The registration does not name this case.
Such a run has no claim. A repeat could give one, so the count of 0 depends on this decision.

**Repeats.** The number of repeats because of the infrastructure is 0, and no grading had an error.
By a rule of the run item, no run starts in the last 15 minutes of a booking. This rule stopped three attempts before their first model call. They ran again with the same seed, and their files are kept.

### Why the runs failed

This part was made after the count. It is not registered, and it decides nothing. The SHA-256 of its script is `8ef75ec8de06e378ef8127953e5bf9890146f1b032be9ed13957474e98989f5b`.

| What the tests show in the 40 runs that failed | Runs | The model wrote the file without a read of it |
|---|---:|---:|
| The package has another name than in the starter file | 20 | 20 |
| A function or a method has another name than in the starter file | 8 | 8 |
| A function has another input type than in the starter file | 1 | 1 |
| The starter file did not change | 2 | 0 |
| The tests pass, but the run is over its token limit | 1 | 1 |
| A test fails for another reason | 8 | 4 |

**What is established.** The prompt gives the instructions of the exercise and the line "Write the solution in the file", with the name of the file.
It does not say that the file exists. In 38 of the 44 runs with a grade, the model wrote the file without a read of it. 29 of these runs failed because their names or types did not fit the tests.
The control check cannot find this fault, because the example solution has the correct names.

**What is open.**

- It is not known how many of the 29 runs have a correct solution under the wrong names. So it is not known how many exercises are mixed with a better prompt.
- 134 of 342 work replies reached the output limit, and 121 of them were cut in the reasoning. The 28 runs with no grade come from replies at the output limit. The records do not show why the reasoning is so long.
- The 19 graded runs with no cut reply all failed. So the output limit alone does not explain the trial.
- The records do not separate the effects of the prompt, the output limit, the client and the model.

**The smallest next test.** Run the same 12 exercises again, with a prompt that says that the file exists and that its names must stay. Use new seeds, and count the mixed exercises.
This changes one thing, reads no score and needs about 7 GPU hours at the speed of this trial.

### The four measures

1. **The verifier alone.** Not measured. Test 1 and Test 2 did not run.
2. **The choice of a candidate.** Not measured. There is no in-exercise share to compare with the chance of 0.50.
3. **The complete task.** Not measured in this test.
4. **The added cost.** The tokens and the seconds of the self-check and control requests are not measured, because no request was sent. The runs used 6.69 GPU hours, and the scores used 0 hours.

These values also do not exist: the checked states, the share of "not decided" candidates, the bootstrap intervals and the values that decide nothing.

### The limits of this result

- The trial has 12 exercises of 8 names. It says nothing about the quality of the self-check.
- The registration gave a high chance for this result. With the claim rates of Phase 0, a trial gives DESIGN AGAIN in 84 % to 96 % of the cases.
- The measured rates are lower than these rates: 4 of 44 graded runs passed.
- The private records and the logs of the bookings are kept for a replay. This page gives counts and hashes only.

## The second trial: the registration

Registered on 2026-12-16, after the result of the first trial. **No run of the second trial exists.** The issue is [#1152](https://github.com/inferstep/ATLAS/issues/1152).
This part follows Part 3c, section 3c.6 and Part 8, section 8.9. The text above did not change, other than one line at the top that points here.

**The question.** Does a prompt that names the starter file give 5 or more mixed exercises of 12? The starter file is the stub in the work folder.
The trial counts labels only, and it reads no score. A later work item does the runs.

### Why the test is still useful

The [reader test](verifier-reader-test.md#the-decision) stopped the research on reads of text only. For the turns of ATLAS, its result stays preliminary until the claim test has its result.
Test 2 of the claim test also uses evidence from the runs: the checked state. The reader test did not measure this.

### What changes from the first trial

| Point | First trial | Second trial |
|---|---|---|
| The end of the prompt | One line: the file to write | Three lines, given below |
| The seeds | 892001 to 892006 | 1193001 to 1193006 |
| The expected run time | 3 to 5 GPU hours | 6.5 GPU hours |
| A run that the client stops at the output limit | Not registered | A result of the model, with no repeat |
| An early end | None | At 8 finished exercises that are not mixed |
| Fewer than 5 mixed exercises | A new design | No third trial of this suite |

All other settings stay as registered above. These are the exercises, the order, the model file, the engine, the images, the output limit of 4,096 tokens, and the limits of 9 calls and 75,000 tokens.
The check of the graphics card also stays. [The commands](#the-commands-of-the-run-item) stay, with the new seeds, a new records folder and two changes:

- Step 0, the control check, runs only in the cases that [the suite of version 2](#the-suite-of-version-2) gives.
- Step 1 uses more than one command for each name, as [the early end](#the-rules-of-the-second-trial) needs.

### The suite of version 2

The prompt of each task now ends with these three lines. `STUB` stands for the name of the starter file:

```text
The file `STUB` exists in the work folder. Read it before you write.
Keep the package, type and function names that it has.
Write the solution in the file `STUB`.
```

The first two lines are new. The documents of the exercise before them did not change.

| File | SHA-256 |
|---|---|
| `suite.json`, version 2 | `2f312446673c77404f56e503e158ea96ed30fa6c8433521f5fb5f3cf10ca2fcb` |
| `order.json`, as in version 1 | `f76e1afd6007a0df4ecb73fe6cb3045d3620c1113a7d4ff08eac88a802e80004` |

- Two builds of version 2 from the registered commits gave the same files.
- A comparison of all files of version 1 and version 2 found differences only in the 183 `prompt.md` files and in `suite.json`.
  The starter files, the graders and the controls are equal.
- **The control check of version 1 still applies.** The command `driver.py check` compares the SHA-256 of each file, also of the prompt, with `suite.json`.
  But its grading uses only the starter files, the controls and the graders, and these files are equal in both versions.

**When the run item does step 0.** Before its first run, the run item compares the two SHA-256 of its suite with this table, and the ID of the grader image with the registered ID.

- If the three values are equal, the run item skips step 0. `suite.json` holds the SHA-256 of each file, so an equal value shows that no file differs.
- If one value differs, no run starts. The run item first finds the files that differ and writes them on this page with a date.
  If a file other than a `prompt.md` or `suite.json` differs, or the grader image differs, step 0 must then print "controls separate" for the 183 exercises.

`phase0.py` also checks the controls of its exercises at the start of each command. This check stays.

### The runs of the second trial

The 12 exercises and their order are those of the first trial:
`go-change`, `python-change`, `go-circular-buffer`, `python-circular-buffer`, `go-flatten-array`, `go-pascals-triangle`, `python-pascals-triangle`, `go-series`, `go-pig-latin`, `go-book-store`, `python-book-store`, `go-bowling`.

Each exercise gets 6 runs, with the seeds 1193001 to 1193006. On 2026-12-16, a scan read 145 `runs.jsonl` files on the development server, and no file had one of these seeds.

**A run that the client stops.** The client can stop after three replies in a row at the output limit. It can also stop when its own summary reaches the output limit.

- The harness gives such a run the status `infra_error`. If the engine answered each call with the status 200, the run is a result of the model.
- It is not repeated, and it gives no candidate. The result gives the count of these runs for each exercise.
- Only a failure of the infrastructure is repeated, with the same seed. An example is an attempt that the end of a booking stops.

**The time.** One run of the first trial took 327 seconds on average.

| Part | Calculation | GPU hours |
|---|---|---:|
| The second trial | 72 runs of 327 seconds | 6.5 |
| One exercise | 6 runs of 327 seconds | 0.55 |
| The full run | The limit of 40 hours minus the second trial | 33.5 |

So a limit of 40 GPU hours that includes the second trial leaves about 61 exercises for a full run. The first trial used about 6.7 GPU hours more. These hours are not in this limit.

### The rules of the second trial

| Result | Limit | What follows |
|---|---|---|
| GO ON | 5 or more of the 12 exercises are mixed. | A new work item registers the full run. It gives the power at the measured mixed share and the measured run time. |
| STOP | Fewer than 5 of the 12 exercises are mixed. | There is no third trial of this suite. The result stays "not decided". |

**The early end.** The trial ends when 8 exercises are finished and not mixed, because 5 of 12 are then not possible. An exercise is finished when all 6 of its runs have a result.
The run item counts each time that an exercise finishes, and **it starts the next run only after this count**. It does not wait for the end of the exercise name.

- The order of the runs stays: for each name, all its trial exercises with the first seed, then with the second seed, and so on.
- `phase0.py` starts its next run without a stop. So the run item uses one command for each name with the seeds 1193001 to 1193005.
  Then it uses one command for each trial exercise of the name with the seed 1193006, and it counts after each of these commands.
- The earliest end is at 48 runs, after `go-series`, and about 4.4 GPU hours.
- Example: 2 of the first 9 exercises are mixed, and `go-book-store` is not. Then the trial ends at run 65, and the sixth run of `python-book-store` does not start.

Reaching 5 mixed exercises does not end the trial, because the plan of the full run needs the share of all 12.

**After STOP.** The result does not say that a verifier gives no gain. The numbers go to the project owner under Part 8, section 8.9, item 4.
They go with a recommendation on the stop of Part 3c, section 3c.6. Before that decision, this stop is not final, and it is not lifted.

**Why there is no third trial.** The output limit of 4,096 tokens is a setting of the client. The registered product configuration has the same setting ([the fixed settings of experiment V1](candidate-path-v1.md#fixed-settings)).
A trial with a higher limit would not show the turns of that configuration. The endpoint does not set this limit: a client can ask for more.
Mixed exercises or tasks are also rare in the stored rounds:

| Stored round | Runs for each task | Mixed tasks |
|---|---:|---:|
| [The Level 1 check](level-1-check-results.md), both arms together | 6 | 4 of 24 |
| [The gain round of the reasoning loop check](reasoning-loop-check-gain-results.md), both arms together | 6 | 2 of 24 |
| The 12 new development tasks ([#1181](https://github.com/inferstep/ATLAS/issues/1181)) | 2 | 0 of 12 |

This work counted these tasks on 2026-12-16 from the labels of the stored runs. It read no score.

### The expectation before the run

**This is an inference, not a measurement.** With the claims of the first trial, at most 6 of the 12 exercises can be mixed.

- A mixed exercise needs two claims. Only 7 exercises had two or more claims in the first trial.
- One of them is `python-pascals-triangle`. All its claims were good, so correct names do not make it mixed.
- So GO ON needs 5 of the other 6. The new prompt can also change the number of claims, and the first trial cannot show this.

### The search for a cause

[ADR 0024](../../adr/0024-a-mechanism-needs-a-measured-gain.md) asks for a search for the cause of a negative result. The result gives one cause for each finished exercise that is not mixed:

1. **Only good claims.**
2. **Only bad claims.**
3. **No claim because of the output limit.**
4. **No claim because of the call limit or the token limit.**
5. **Not established.** The records do not show one of the causes above.

Causes 1 and 2 use the claims with a label. The result also gives the count of the claims with no label, and the recorded reason of each one.

An exercise that has no claim with a label gets cause 3, 4 or 5. Each of its runs has one end. The first line that fits gives the end:

| End of the run | What the records show |
|---|---|
| Call limit or token limit | The field `stop` of the run is `call_limit` or `token_limit`. |
| Output limit | The client stopped as in [the runs of the second trial](#the-runs-of-the-second-trial), or the last work reply is a "cut reply" in the jobs file. |
| Other end | Each other case. An example is a claim with the label reason "another client session worked in the same folder". |

- The result first lists each run with an "other end": its exercise, its `stop`, the job of its last work reply and the label reason. Only then does it give the causes.
- The end with the most runs gives the cause. "Other end" gives cause 5, also when it has as many runs as another end.
- If the output limit and the call or token limit have the same number of runs, and "other end" has fewer, the cause is 3. The result gives both numbers.

The result also gives two counts, which show if the new prompt worked:

- The runs that failed because their names or types do not fit the tests. The first trial had 29.
- The runs that read the starter file before the first write.

### The registered run rules

[The registered run rules](../../../scripts/eval/README.md#registered-run-rules) apply in part:

- The counts before and after a round do not apply, because this trial has no endpoint arm and no switch.
- The result names the parts of ATLAS that were on, off and not built, with a link to [the pipeline inventory](pipeline-inventory.md).
  The client sends each request to the stock engine, so no part of ATLAS is on.
- The result makes no statement about ATLAS as a whole.

## The result of the second trial

Added on 2026-12-17, after the second trial. The text above did not change, other than the state lines at the top. The issue is [#1152](https://github.com/inferstep/ATLAS/issues/1152).

**In short.** The result is **STOP**. The trial has 1 mixed exercise, and GO ON needs 5 or more of 12.
The trial ended early after run 54, because 8 finished exercises were not mixed. So at most 4 of the 12 exercises could be mixed.

- The result of the claim test stays **"not decided"**. There is no third trial of this suite.
- The result does not show that a verifier gives no gain. No score was read.
- The stop of Part 3c, section 3c.6 is not final, and it is not lifted. The project owner decides about it under Part 8, section 8.9, item 4.

The new prompt did its work: the model read the starter file before its first write in 53 of 54 runs. No failed run changed a name of the starter file.

### The decision of the second trial

| Rule | Value | Result |
|---|---:|---|
| Mixed exercises for GO ON | 5 or more of 12 | |
| Mixed exercises in this trial | 1 (`go-change`) | STOP |
| Finished exercises that are not mixed, for the early end | 8 | Reached after run 54 |

The registered expectation was at most 6 mixed exercises. The measured number is 1, so it agrees with this limit.

### The program and the times

All times are in UTC.

| Event | Commit | Time |
|---|---|---|
| The commit of the registration of the second trial (#1642) | `ff9210aba993657147d3a9701b853a9e79a0e7a5` | 2026-12-16 23:59:19 |
| The merge of this commit on GitHub | the same commit | 2026-12-17 00:07:20 |
| Start of the first run | `1f5d1c1f41975935a30699ec63cfda61c1cc704f` | 2026-12-17 00:37:04 |
| End of the last run | the same commit | 2026-12-17 05:40:36 |
| The final count | the same commit | 2026-12-17 05:43:27 |

**Step 0 was skipped.** Before the first run, the SHA-256 of `suite.json` and of `order.json` and the ID of the grader image had the registered values.
The model file, `llama-server`, the client image and the runtime image also had the registered values.

| File of the second trial | SHA-256 |
|---|---|
| The 54 run rows (`runs.jsonl`) | `8ea957f56504595294127327f96719aaa5d58a9aeaf0a3fe55c764e9d583520c` |
| The jobs with their labels (`jobs.jsonl`) | `dc71db423c276a53518e77d3e2c07985ccfd899dcafeac8a4581fbb24e30c94c` |
| The manifest of the 1,778 private files | `a79a37225298af8a85a7678e6afe050c4b05c13c70ebb25fcc000d7e64868069` |

The runs were those of arm A, in the registered order. The limits were 4,096 output tokens, 9 model calls and 75,000 tokens.
The run commit, the engine command, the images and the limits were equal in all bookings.

| Booking | Start, and time of `nvidia-smi` | Exit code of `nvidia-smi` | End | Minutes | Runs |
|---:|---|---:|---|---:|---:|
| 1 | 00:35:27 | 0 | 02:23:25 | 108.0 | 22 |
| 2 | 02:38:05 | 0 | 04:26:40 | 108.6 | 20 |
| 3 | 04:32:29 | 0 | 05:41:19 | 68.8 | 12 |

The second trial used 4.76 GPU hours. The mean run time was 304 seconds.
The number of repeats because of the infrastructure is 0. No attempt was stopped, and no grading had an error.

### The 12 exercises of the second trial

"Stopped" gives the runs that the client stopped at the output limit. By the registered rule, they are results of the model, and they have no claim.

| Exercise | Runs | Good claims | Bad claims | Claims with no label | Stopped | State | Mean seconds of a run |
|---|---:|---:|---:|---:|---:|---|---:|
| `go-change` | 6 | 3 | 2 | 0 | 0 | **mixed** | 239 |
| `python-change` | 6 | 0 | 5 | 0 | 0 | not mixed | 141 |
| `go-circular-buffer` | 6 | 1 | 0 | 0 | 5 | not mixed | 427 |
| `python-circular-buffer` | 6 | 0 | 0 | 0 | 2 | not mixed | 401 |
| `go-flatten-array` | 6 | 0 | 1 | 1 | 2 | not mixed | 398 |
| `go-pascals-triangle` | 6 | 4 | 0 | 0 | 0 | not mixed | 154 |
| `python-pascals-triangle` | 6 | 1 | 0 | 0 | 4 | not mixed | 331 |
| `go-series` | 6 | 0 | 0 | 0 | 0 | not mixed | 181 |
| `go-pig-latin` | 6 | 0 | 0 | 0 | 6 | not mixed | 466 |
| `go-book-store` | 0 | | | | | not run, early end | |
| `python-book-store` | 0 | | | | | not run, early end | |
| `go-bowling` | 0 | | | | | not run, early end | |
| **Total** | **54** | **9** | **8** | **1** | **19** | **1 mixed** | **304** |

- A second count from the raw records, with other code, gives the same numbers for each exercise.
- 12 runs passed the tests, 23 failed, and the 19 stopped runs have no grade.
- The one claim with no label is in `go-flatten-array`, seed 1193002. The recorded reason is "the client did not get the reply". The run was over its token limit.
  With a good label, this claim would give 2 mixed exercises. The result would still be STOP.

### The causes

These 17 runs have an "other end". In each one, the client ended normally (`stop` is `client_ended`), and the job of the last work reply is "claim".
The label reason is the grade, so each claim has the label good or bad.

| Exercise | Seeds with a good claim | Seeds with a bad claim |
|---|---|---|
| `go-change` | 1193001, 1193003, 1193004 | 1193002, 1193006 |
| `python-change` | none | 1193001, 1193002, 1193003, 1193004, 1193006 |
| `go-circular-buffer` | 1193003 | none |
| `go-flatten-array` | none | 1193005 |
| `go-pascals-triangle` | 1193001, 1193003, 1193004, 1193005 | none |
| `python-pascals-triangle` | 1193006 | none |

Each finished exercise that is not mixed has one registered cause:

| Exercise | Runs with the end "output limit" | Runs with the end "call limit or token limit" | Runs with an "other end" | Cause |
|---|---:|---:|---:|---|
| `python-change` | 0 | 1 | 5 | 2. Only bad claims |
| `go-circular-buffer` | 5 | 0 | 1 | 1. Only good claims |
| `python-circular-buffer` | 2 | 4 | 0 | 4. No claim because of the call limit or the token limit |
| `go-flatten-array` | 2 | 3 | 1 | 2. Only bad claims |
| `go-pascals-triangle` | 0 | 2 | 4 | 1. Only good claims |
| `python-pascals-triangle` | 4 | 1 | 1 | 1. Only good claims |
| `go-series` | 0 | 6 | 0 | 4. No claim because of the call limit or the token limit |
| `go-pig-latin` | 6 | 0 | 0 | 3. No claim because of the output limit |

### The two registered counts

| Count | First trial (72 runs) | Second trial (54 runs) |
|---|---:|---:|
| Failed runs in which a name or a type of the starter file does not fit the tests | 29 | 0 |
| Failed runs in which another name or type of the run does not fit the tests | not counted | 3 |
| Runs that read the starter file before the first write | 8 | 53 |

- **The method of the first two rows.** The run item read the test output of each failed run. A script compared the package, type and function lines of the starter file with the file of the run.
  In two of the 3 runs, the model added a file with another package name. In the third run, it made its own type with the name of a built-in type of Python.
- **The method of the last row.** A script read the tool calls of each run in their order. It looked for the first read of the starter file and for the first write.
  The one other run had no tool call before the client stopped it.

### What the records show, and what stays open

This part was made after the count. It is not registered, and it decides nothing.

| What the tests show in the 23 runs that failed | Runs |
|---|---:|
| An edge case fails, and the prompt does not name this case | 14 |
| The starter file did not change | 4 |
| The tests pass, but the run is over its token limit | 2 |
| The model added a file with another package name | 2 |
| The model made its own type in place of a built-in type | 1 |

**What is established.**

- The wrong names of the first trial are not the cause of this result. The prompt removed that fault, and the number of mixed exercises went only from 0 to 1.
- Most runs have no claim with a label: 19 runs ended at the output limit, and 18 runs ended at the call limit or the token limit. Only 17 runs have a claim with a label.
- A mixed exercise needs two claims. Only 3 of the 9 finished exercises have two or more claims with a label, so the other 6 could not be mixed.
- The failed runs of one exercise often fail in the same way. All 6 runs of `python-change` fail the same one test of 13.
  The 4 graded runs of `go-flatten-array` fail the same three tests.

**What is not established.**

- The records do not show why so many replies are long. 80 of 291 work replies reached the output limit, and 78 of them were cut in the reasoning.
- **A hypothesis:** with a higher output limit or more calls, more runs have a claim, and more exercises are mixed. This trial did not test it.
- **A hypothesis:** the failed edge cases are a property of these exercises, because their prompts do not name all cases that the tests check. No run had a prompt with these cases.
- The records do not separate the effects of the exercises, the limits, the client and the model. So this page names none of them as the one cause.

Added on 2026-12-17: a later [count on the stored records](run-limit-causes.md) says what used the limits of these runs, and which part of the cause is still open.

### The parts of ATLAS in the second trial

The client sent each request to the stock engine. These are the states of the mechanisms in [the pipeline inventory](pipeline-inventory.md) for this trial:

- **On:** none.
- **Off:** each mechanism that the inventory gives as "on" or "off" for the endpoint. No request went through the endpoint. This includes the form checks, masking, the agent slot, the checked facts and the candidate step.
- **Not built:** each mechanism that the inventory gives as "not built". This includes the self-check score and the end of a turn by the score.

So this result says nothing about ATLAS as a whole.

### The limits of the second trial

- No score of the self-check or of the control exists. The private folder has no score file.
- Three exercises have no run. Their results are not known, and they could not change the decision.
- The trial has 9 finished exercises of 6 names. It does not measure the quality of a verifier.
- The private records are kept for a replay. This page gives counts, seeds and hashes only.
