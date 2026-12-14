# The claim test of the turn verifier: the registration

Date 2026-12-12. Issue #1152. Part 3c, section 3c.6. Part 8, section 8.9.
This file registers one test of the turn verifier on new public exercises, before any run.
Changed on 2026-12-14, before the first run: the model file.
**At the commit of this file, no run of the test exists and no score exists.**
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
