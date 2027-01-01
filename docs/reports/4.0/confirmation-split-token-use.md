# Why the confirmation runs reach the token limit

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This result is not a comparison result and is not a result of a confirmation study.

Registered on 2026-12-30, before the first scored run of the limit test.
This page cites the 4.0 plan by part and section only: Part 5, section 5.8, and Part 7, sections 7.4, 7.5, 7.7 and 7.8.

The [calibration of the confirmation split](../confirmation-split.md#result-of-the-calibration) missed its target.
The bare arm delivered 45 of 400 runs, and 357 runs stopped at their limit of generated tokens.
This page answers one question: do the tasks change, or do the limits change?

It has two parts:

1. A comparison of stored runs. It was made after the results were known, so it is a description and no registered test.
2. A registered test of 16 runs with 3 times the limits. Its rules are on this page before its first scored run.

## Terms

- The **bare arm** (arm A) is the coding client that talks directly to the model server, with no ATLAS part between them.
- A **limit** is the largest number of model calls or of generated tokens in one run. The harness ends the run there.
- A **candidate** is a task of the confirmation pool. A **development task** is a task of the development split.
- A **session script** is a long task with more than one user message. The other long tasks have one message.
- The **hidden check** is the test of a task that the model does not see. A run is **delivered** when the check passes on its work folder and the run is inside its limits.
- A run is **unverified** when the harness could not measure it, or when the check gave no verdict.

## Comparison of the stored runs

The comparison reads the 400 runs of the calibration and 277 runs of the bare arm on development tasks, from the
[integrated round with the small parts](integrated-round-small-parts-results.md).
Both rounds have the same limits for each size group.

**These are not two arms of one experiment.** The two rounds used different harness commits (`d3a20484` and `c4504a69`) and different seeds
(1 and 2 for the candidates, 88 to 92 for the development tasks). The tasks are different too. So a difference in the table has no established cause.

### Runs

Values with no unit are medians over the runs of the group.

| Size group | Pool | Runs | Passed | At the token limit | Text to read, tokens | Obligations | File reads | Repeated reads |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | Confirmation | 110 | 44 | 86 | 1,617 | 1 | 4 | 0 |
| Short | Development | 40 | 37 | 4 | 13 | 1 | 0 | 0 |
| Medium | Confirmation | 120 | 1 | 114 | 13,412 | 2 | 18 | 8 |
| Medium | Development | 99 | 72 | 18 | 11,531 | 4 | 6 | 0 |
| Long, one message | Confirmation | 120 | 0 | 108 | 38,367 | 4 | 33 | 20 |
| Long, one message | Development | 54 | 33 | 1 | 44,872.5 | 4 | 8 | 1 |
| Session script | Confirmation | 50 | 0 | 49 | 44,499 | 8 | 30 | 17.5 |
| Session script | Development | 84 | 38 | 20 | 43,824 | 5 | 12 | 4 |

A repeated read is a read of a file that the same run read before.

| Size group | Pool | Generated tokens at the first change of a file | Runs with no change | Share of the generated tokens in cut replies |
| --- | --- | ---: | ---: | ---: |
| Short | Confirmation | 7,263 | 35 | 56 % |
| Short | Development | 3,631 | 3 | 36 % |
| Medium | Confirmation | 5,892 | 18 | 22 % |
| Medium | Development | 2,650 | 0 | 19 % |
| Long, one message | Confirmation | 7,735.5 | 36 | 17 % |
| Long, one message | Development | 2,845 | 0 | 5 % |
| Session script | Confirmation | 7,719 | 9 | 14 % |
| Session script | Development | 2,941 | 1 | 15 % |

A first change is a call of the write tool or of the edit tool. A change by a shell command does not count.
The token count of the first change includes the reply that makes the change. It is a median over the runs that have one.
A cut reply is a reply that ended at an output limit.

### Tasks

Values are medians over the tasks of the group.

| Size group | Pool | Tasks | Files that the reference solution changes | Of these, files that the request names | Changed lines | Characters of the starting files |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Short | Confirmation | 55 | 1 | 1 | 25 | 5,365 |
| Short | Development | 8 | 1 | 1 | 6.5 | 55 |
| Medium | Confirmation | 60 | 6 | 0 | 93 | 40,456 |
| Medium | Development | 21 | 3 | 1 | 70 | 19,803 |
| Long, one message | Confirmation | 60 | 10 | 0 | 333.5 | 107,403 |
| Long, one message | Development | 12 | 5 | 3.5 | 64.5 | 57,495.5 |
| Session script | Confirmation | 25 | 18 | 0 | 483 | 108,189 |
| Session script | Development | 18 | 5 | 5 | 56.5 | 56,311 |

### What the counts say

**Observed.** The medium and long candidates need changes in more files, and their requests name none of these files at the median.
The runs read more files, read many files again, and make their first change later.

**Ruled out as the only explanation of the difference between the two pools:**

- The amount of text to read. It is nearly the same in the medium groups and in the session scripts, and it is lower in the long candidates with one message.
- The number of obligations in the medium and long groups with one message. Medium candidates have fewer obligations than medium development tasks, and the two long groups have the same number.
- Cut replies in the medium group and in the session scripts. The shares are nearly the same in both pools.

**Hypotheses.** No controlled test separates them:

- The limits are too low for the work that these candidates need. The test below examines this one.
- The number of files to change makes the work larger than the limits.
- A request that names no file makes the model search, and the search uses the tokens.
- The work needs more files than the context of 32,768 tokens holds. The client then shortens the conversation, and the model reads the files again.
- The size of the change, in lines, uses the tokens.
- The model does not find the solution with any limit. No measurement here shows this, so it is not an established cause.

## Registration of the limit test

### Runs

| Item | Value |
| --- | --- |
| Tasks | 16 candidates of the tag `confirmation-candidates-v1`: 8 medium and 8 long with one message |
| Draw | In each group, the 8 lowest SHA-256 values of the text `GF-1607:` plus the task identifier |
| Not in the draw | Short candidates, session scripts, and the medium [candidate that is out of the selection](../confirmation-split.md#candidate-left-out-of-the-selection) |
| Runs | One run for each task, all with arm A |
| Seed | 1607001. No stored row of the development server had this seed on 2026-12-30 |
| Order | By the SHA-256 value inside each group, one long run and then one medium run |
| SHA-256 of the list of the 16 tasks, in the run order | `6fb29459c127ee4959929afb95db5527a2d532177220baea89be5558b984562a` |

No ATLAS arm runs on these tasks, and no run has the seed 1 or 2.

### Fixed settings

The settings are those of the [calibration](../confirmation-split.md#fixed-settings). Only the medium and long limits are different.

| Input | Value |
| --- | --- |
| Harness | `scripts/eval/phase0.py` at commit `d3a204849dcf9d9a24864f875dc7a7c39ef53fcf`, with `--generated-token-budget` |
| Private wrapper | It multiplies the medium and long values of `GENERATED_TOKEN_LIMITS` by 3 and calls the harness. SHA-256 `bb3e552d3e6de0524756c24840c37d8843fe776cbc863bf9960bea308a67bdd6` |
| SHA-256 of `suite.json` | `de7cac18ade105387072d6d1bfc9ae66120ef00c35b709c8d7d2665ec72b6dbe` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Engine image | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, 2 slots of 32,768 tokens, host prompt cache off |
| Client image | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Context limit and output limit | 32,768 tokens and 4,096 tokens |

| Size group | Limits of the calibration (1 time) | 2 times | Limits of this test (3 times) |
| --- | --- | --- | --- |
| Medium | 64 calls, 16,000 generated tokens | 128 calls, 32,000 | 192 calls, 48,000 |
| Long, one message | 120 calls, 25,000 generated tokens | 240 calls, 50,000 | 360 calls, 75,000 |

### Delivered at 1, 2 and 3 times the limit

A run is **delivered at k times the limit** when the hidden check passes on the work folder after the last reply that is inside k times both limits. k is 1, 2 or 3.

- A reply is inside when its call number and the sum of all generated tokens up to its end are not above k times the limits. All model calls count, also the calls for a title.
- The harness runs the whole hidden check after each reply of the client's work. The field `grade.check` of a request record gives the verdict on the work folder after the actions of that reply.
  This meaning was checked in `scripts/eval/phase0_relay.py` at the harness commit: `observe` and `complete` set the field, and `finish` sets it for the last reply.
  In all 400 runs of the calibration, the field of the last such record agrees with the final check of the run.
- When the run ended inside k times the limits, its state at k is the final result of the run.
- **The state at 1 and 2 times the limit is an approximation.** A real run with that limit can have a cut last reply, because the harness gives a reply only the tokens that are left. This test does not show that effect.

A run is unverified at k when the check gave no verdict there, or when a fault ended the run inside k times the limits.
An unverified run counts as not delivered. At 3 times the limit, the rules of the calibration for an unverified run and for a second grade apply without a change.
A second grade is possible for the final work folder only. The page reports how many runs needed one.

### Decision rule

The rule uses the 16 runs together. The first line that applies gives the decision.

| Line | Result | Decision |
| ---: | --- | --- |
| 1 | More than 4 runs are unverified at 3 times the limit or not done | **No result.** The tasks change. There is no second round |
| 2 | 4 or more runs are delivered at 2 times the limit | The limits are a sufficient cause. The limits change to 2 times if the cost of the proof run stays inside the budget below. If not, the tasks change |
| 3 | 4 or more runs are delivered at 3 times the limit | The limits have a part. The tasks change, because 3 times the limits cost too much |
| 4 | Fewer than 4 runs are delivered at 3 times the limit | A limit up to 3 times is not enough. The tasks change |

**The reason for the number 4.** With a true delivery rate of 5 %, 4 or more of 16 runs have a chance of 0.7 %. With a true rate of 40 %, the chance is 93.5 %.
The values are from the binomial distribution. They hold for 16 independent runs with one rate, and two size groups can have two rates.

**The budget.** The rental budget of the plan (Part 7, section 7.8) permits at most 449 card hours for the proof run.
This value includes the hours of the development server and the other blocks of the same stage. It uses the higher price of that section and the money that is already spent.

**The estimate of the proof run.** The run has 160 tasks, 3 seeds and 2 arms: 40 short tasks, 50 medium, 50 long with one message and 20 session scripts. Both arms get the time of the bare arm.

- At 1 time the limits: the mean time of a calibration run in each group.
- At 2 times the limits: for the medium and long tasks of this test, the time of the run multiplied by its share of generated tokens inside 2 times the limits. A session script gets 2 times its calibration time. A short task keeps its limits and its time.

### Stopping rule

- The cap is 14 GPU hours, with the smoke run. A booking never gets more time than the cap leaves.
- A run that a booking cut gets at most one repeat, with the same seed. A row that the harness wrote is a result and gets no repeat.
- No long run starts with less than 90 minutes left in the booking, and no medium run with less than 50 minutes left.
- After the first result, the test gets no more tasks and no more seeds.
- The session reads no grade before the last run ended.

One smoke run on a development task with the seed 99 checked the wrapper and the booking script before this registration. It has no score.
Its row has the harness commit, the images and the 3 times limits of this page. It used 162 seconds of GPU time, and this time counts for the cap.

## Result of the limit test

Added on 2026-12-30, after the last run. The registration is commit `69dab9f7` (10:35:19 UTC). The first scored run started at 10:38:02 UTC. No registered rule changed after it.

**No run is delivered at 1, 2 or 3 times the limits.** All 16 runs are done.

| Measure | Medium | Long, one message | Together |
| --- | ---: | ---: | ---: |
| Runs | 8 | 8 | 16 |
| Delivered at 1 time the limit | 0 | 0 | 0 |
| Delivered at 2 times the limit | 0 | 0 | 0 |
| Delivered at 3 times the limit | 0 | 0 | 0 |
| Unverified at 1 time the limit | 0 | 1 | 1 |
| Unverified at 2 times the limit | 0 | 3 | 3 |
| Unverified at 3 times the limit | 0 | 3 | 3 |
| Stopped at the token limit | 7 | 5 | 12 |
| Ended by the client | 1 | 3 | 4 |
| File reads, median | 47.5 | 63 | 50.5 |
| Repeated reads, median | 40 | 51 | 43 |
| Runs with no change of a file | 2 | 2 | 4 |
| Hours of the runs | 3.70 | 3.93 | 7.63 |

- No run stopped at the limit of calls.
- The 3 unverified runs are the 3 long runs that the client ended with an error. In 2 of them, three replies in a row reached the output limit of 4,096 tokens.
  In the third one, the client's summary of the conversation reached that limit. The hidden check failed on the last work folder of all three.
- The medium run that the client ended has no error. The model finished its answer after 43,875 generated tokens, and the check failed.
- The hidden check did not pass after any reply of any run. So the approximation at 1 and 2 times the limit does not hide a passed state.
- 8 runs needed a second grade. All 8 second grades are valid, and none changed a result.
- A second, independent reading of the 16 rows and their request records gives the same delivered counts.
- The test used 7.8 GPU hours of the cap of 14, with the smoke run. No run was cut by a booking, and no run was repeated.

The same 16 tasks had 32 runs in the calibration, and none of them was delivered.
The medians of those runs are 11.5 repeated reads (medium) and 18 (long). With 3 times the limits, they are 40 and 51.
The seeds are different, so this is a description.

## Decision

**The tasks change. The limits stay.** Line 4 of the registered rule applies: 0 of 16 runs are delivered at 3 times the limit, and this is fewer than 4.
Line 1 does not apply, because 3 runs are unverified and the rule needs more than 4.
The 3 unverified runs cannot change the decision: with all 3 as delivered, the count is still fewer than 4.

What the result shows, and what it does not show:

- **Shown.** For these medium and long tasks, limits up to 3 times are not enough. Low limits alone do not explain the result of the calibration.
- **Uncertain.** With 0 of 16, the 95 % interval of the delivery rate goes up to 21 % (exact binomial). A small effect of the limits is possible.
- **Not tested.** Short tasks, session scripts, another output limit and another context limit.
- **Not separated.** The number of files, the names in the request, the context and the size of the change stay hypotheses. This test does not show that the model cannot do these tasks.

### Properties for the next part

The next part changes one property at a time and keeps the others, in this order:

1. **The number of files that the reference solution changes.** The medians are 6 against 3 in the medium group and 10 against 5 in the long group.
   Each more file can add reads and changes, and the runs of this test read files again and again.
2. **The number of these files that the request names.** The medians are 0 against 1 in the medium group and 0 against 3.5 in the long group.
   A name can remove a part of the search. The median first change of the candidates comes after 5,892 generated tokens (medium) and 7,735.5 (long).

These two come first because they have a clear difference in both groups. The amount of text to read has no such difference.
The changed lines come later, because the medium groups are near each other (93 against 70).

### Estimated cost of the proof run

The method is the registered one. The hours are hours of one card with the speed of the development server.

| Size group | Runs | Minutes of a run, 1 time | Hours, 1 time | Minutes of a run, 2 times | Hours, 2 times |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short | 240 | 5.7 | 22.7 | 5.7 | 22.7 |
| Medium | 300 | 9.6 | 47.9 | 18.4 | 91.8 |
| Long, one message | 300 | 14.5 | 72.3 | 21.4 | 106.8 |
| Session script | 120 | 14.4 | 28.8 | 28.8 | 57.5 |
| **Together** | **960** | | **172** | | **279** |

- Both values are inside the registered budget of 449 card hours. So the cost is not the reason for the decision.
- The long value at 2 times is low, because the client ended 3 of the 8 runs early.
- A lower spending limit applies today to all work together, and it permits about 199 card hours. A proof run above that value needs a decision of the owner before the rental.

### Private records

The records stay private, because they hold the text of the tasks.

| Record | SHA-256 |
| --- | --- |
| Manifest of the private folder (744 files) | `3e0a3c21d94486b079edec36c5bf50797d94bb12020fec11ac609fff80be0a84` |
| The 16 rows | `1de9d13a00c4e68b82b3b1339cd99d7e1ba57f4e90de4142d56ae2c48b5ec26f` |
| Second grades (8) | `ebbac7460989914b5dc20f335e3e926f01e258e2869a125d8a858d9e64d40a28` |
| Counts of the limit test | `5b9e113028941c9eecb4ad5a810dbb94883c8b0fdca7e14dedcfbbe7e57af344` |
| Counts of the stored runs | `4dde6d5181551b8b0bedd5fa0e40b372b0c5348eae2885d4e33c67fb7a530272` |

No candidate, control, tag or stored row of the calibration changed.
