# Why the confirmation runs reach the token limit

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
