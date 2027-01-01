# Phase 0 development split

**Evaluation class:** [Class 1, internal development benchmark](README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

The bare OpenCode client delivered 18 of 48 runs (37.5%) on the frozen development split. The target was 10 through 28 deliveries.
The split contains eight short, eight medium, and eight long tasks. Four long tasks use three messages in one client session.
Both seeds produced valid records for every selected task. No selected task was a quick pass. The median run took 3.79 minutes.
On 2026-12-16, 12 tasks with a starting test joined these 24 tasks. [Twelve new tasks with a starting test](#twelve-new-tasks-with-a-starting-test) gives their numbers.

| Selected tasks | Runs | Valid | Delivered | Share of valid runs |
| --- | ---: | ---: | ---: | ---: |
| Short | 16 | 16 | 12 | 75.0% |
| Medium | 16 | 16 | 4 | 25.0% |
| Long | 16 | 16 | 2 | 12.5% |
| All | 48 | 48 | 18 | 37.5% |
| Session scripts (part of long) | 8 | 8 | 0 | 0.0% |

## Candidate pool

| Size group | Candidates | Session scripts | Model calls per run | Total tokens per run |
| --- | ---: | ---: | ---: | ---: |
| Short | 10 | 0 | 9 | 75,000 |
| Medium | 10 | 0 | 16 | 155,000 |
| Long | 10 | 5 | 30 | 340,000 |

The limits cover all messages and side calls in each run. A token is one unit of text that the model processes.

The bare arm uses the OpenCode client with a stock model server. Part 5, section 5.5 specifies this calibration.
Seeds 1 and 2 each run once per candidate. A delivered run satisfies every obligation within both limits.
A quick pass requires two deliveries. Each seed must use at most one quarter of both limits.
The server uses two independent slots of 32,768 tokens each. It enables slot saving and uses no steering vector.
The project specification defines the size groups, controls, and selection rules. [Task specification](../project/task-specification-4.0.md)

## Frozen inputs

SHA-256 is the file fingerprint used in this report.

| Input | Identifier |
| --- | --- |
| Initial private candidate commit | `91e2a272fa50a0a6761953abf169f080c6bbb267` |
| Initial candidate suite SHA-256 | `7222fb561d549db7db9553db746f4129f1d7df99b97cb496b2da3e724f8dd45e` |
| Revised private candidate commit | `eadc08cdaa7a2b6dec8f75b9c9cfada987edda9c` |
| Revised candidate suite SHA-256 | `4109fd0a0a35eeb9c14971549fb246ac858c4c59ce69e19496733ec5330cd9a4` |
| Selected private commit | `b9c7078fed99842bd5502820007ae1cbdefbbfcb` |
| Selected suite SHA-256 | `105de2ee67fe28e710dae03eb1e4b8f670fdeffa6c64d6ccdbc020f4ae848e0f` |
| Final candidate commit on the private branch | `2a0087b0baac45ea2ede0aa10133db241dc258da` |
| Final candidate suite SHA-256 | `0210ce8c8aa8d027bbfc0289b307d0032697b3743de6316efec1c903f580fbda` |
| Corrected selected private commit | `9f3909650952c2444dab0735cdc30e59cf4d6619` |
| Corrected selected suite SHA-256 | `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Gemma 4 12B model and tokenizer file SHA-256 | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Stock llama.cpp engine | Build 12921, commit `08dc1cea9e96f2f6fab5ba0dcb29d5f2b802090d` |
| Stock engine image manifest for Linux x86-64 | `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6` |
| Engine runtime image | `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb` |
| Grading sandbox image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Client image, OpenCode 2.2.7 | `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Initial evaluation harness commit | `5ccf8ef9373b865f491c6e83a3c7034b7a5515b3` |
| Corrected evaluation harness commit | `e991d4b2df74c1d68bac9018304215433f26b194` |

## Checks before calibration

The engine tokenizer counted each required starting file once, with the automatic start token disabled. Each candidate met its size rule.
The grading sandbox accepted all 30 reference solutions. It rejected all 30 wrong answers and all 30 untouched workspaces.
The independent control audit checked the first verdict and every obligation line in all 90 results.

The initial private candidate commit has no parent. GitHub confirmed that the private development branch and the confirmation branch have no common ancestor.
The evaluation session fetched neither the contents nor the history of the confirmation branch.

## First smoke test

The first two trials gave one valid run and one unverified run.
A large file read caused a client summary request to exceed the slot window.
The model server refused the request and supplied no usage total. The harness recorded the missing measurement.

The author divided each table above 4,096 input tokens into files of at most 160 data rows.
This rule changed the layout of 10 medium and 10 long candidates. The author verified all rows and their order.
The same 90 controls passed the audit after the new token count.

## Harness correction

The repeated smoke test produced two valid records and one delivery.
The first calibration attempt then stopped after 15 records. Fourteen were valid, one was unverified, and no check broke.

OpenCode exited after the relay replaced a summary reply at the token limit. The server had reported usage for every admitted call.
The harness treated the client exit as an infrastructure error. A regression test reproduced this result with a passing workspace and a measured overrun.
The correction recognizes the pinned client's summary error only when the last work request received a refusal at a run limit.
The row keeps the client exit code. The harness still checks for missing usage, server errors, and broken checks.

In a later run, the client stopped after two attempts to continue a truncated reply.
The server reported usage for every call, and the run was within both limits.
The harness kept the run unverified. A separate booking repeated the inspection because the client added color codes to the error message.

## First revision

The corrected harness recorded both seeds for all 30 candidates. It measured 53 of the 60 runs and confirmed 20 deliveries.
Seven runs were unverified. No grading check broke. No candidate with two measured runs met the quick-pass rule.

Eight short tasks, nine medium tasks, and four long single requests had two measured runs.
Only three long session scripts had two measured runs. The selection rule filled 23 places.
Those 23 tasks produced 17 deliveries in 46 valid runs.

Five client replies still ended early after two continuations. One summary reached the output limit. Another exceeded the context window.
The records identify these stopping conditions. The contribution of individual starting inputs remains unknown.

The final candidate revision gives all ten long tasks the same functions for reading large tables and writing results.
It also provides a bounded preview. The tokenizer counted the new starting file at 211 tokens.
The change affects the starting support for data handling. The grading controls test the same obligations.
The evaluation session checked all 90 controls and their obligation lines before freezing the final candidate pool.

## Final measurements

The final pool produced 21 deliveries in 54 valid runs. Six runs ended with truncated replies after two continuations.
Five candidates therefore lacked a measured pair. None of the other 25 candidates was a quick pass.
The frozen order selected eight short tasks, eight medium tasks, four long single requests, and four long session scripts.

The selected suite contains the original task files from the final candidate commit.
All 24 reference solutions passed. Each wrong answer and each untouched starting workspace failed.
A separate audit verified the first verdict and every obligation line in all 72 control results.
The 48 selected records retain the candidate suite fingerprint and the original request recordings.
The private tag `phase0-development-split-v1` points to the selected commit.
The second change round met the delivery target. The experiment used 10.1422 graphics processing unit (GPU) hours against a 26-hour limit.

The selected rows come from the final calibration. The other groups below are separate attempts.
Across all attempts, 15 records were unverified. No grading check broke.

| Run group | Runs | Valid | Delivered | Unverified | Broken checks | Median minutes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial smoke | 2 | 1 | 1 | 1 | 0 | 0.82 |
| First revision, original harness, smoke | 2 | 2 | 1 | 0 | 0 | 2.47 |
| First revision, original harness, retired calibration | 15 | 14 | 9 | 1 | 0 | 2.56 |
| First revision, corrected harness, smoke | 2 | 2 | 1 | 0 | 0 | 4.47 |
| First revision, corrected harness, calibration | 60 | 53 | 20 | 7 | 0 | 3.95 |
| Final revision, smoke | 2 | 2 | 1 | 0 | 0 | 4.26 |
| Final revision, calibration | 60 | 54 | 21 | 6 | 0 | 4.28 |
| Selected tasks, calibration | 48 | 48 | 18 | 0 | 0 | 3.79 |

## Correction of the number comparison

The 24 checks compared each answer with the reference as JSON text.
A whole number with a decimal point (5.0) then failed against the same number without it (5).
The first comparison round of the three designs found the fault. Its run R007 failed with 166 correct values.

Each check now uses one comparison function, with the same text in all 24 files.
Two numbers are equal when they have the same exact value. The function uses no tolerance.
True and false, text, null, lists and objects stay different types. A true or false value never equals a number.
The author read the request and each later message of all 24 tasks before the change.
No task (0 of 24) gives a rule for the decimal form of a result.

The corrected private commit is `9f3909650952c2444dab0735cdc30e59cf4d6619`. Its parent is the selected private commit.
The private tag `phase0-development-split-v2` points to it. The tag `phase0-development-split-v1` still points to the selected commit.
The corrected suite SHA-256 is `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde`.
The commit changes the 24 check files, the suite manifest and the private calibration note.
No request text, starting workspace, control, expected value or limit changed.
The grading sandbox image is the same as in the table of frozen inputs.
The controls ran with evaluation harness commit `93ead40336da0cc290a1e0b064928ddecc4a8973`, which the comparison round uses. No harness file changed.

All controls ran in the grading sandbox. All expected numbers are whole numbers, and 21 tasks have a number in their expected data.
A negative control applies only when the expected data of a task has a place for the change.

| Control | Required result | Applied | Result as required | No place in the expected data |
| --- | --- | ---: | ---: | ---: |
| Reference solution | Pass | 24 | 24 | 0 |
| Wrong answer | Fail | 24 | 24 | 0 |
| Untouched starting workspace | Fail | 24 | 24 | 0 |
| Each whole number of the reference written with a decimal point | Pass | 21 | 21 | 0 |
| One number changed by one | Fail | 21 | 21 | 0 |
| One number written as text | Fail | 21 | 21 | 0 |
| One number 1 or 0 replaced by true or false | Fail | 12 | 12 | 9 |
| Two list items in another order | Fail | 9 | 9 | 12 |
| One object with a missing key | Fail | 16 | 16 | 5 |

The first line of each wrong-answer result still names the obligation that it misses.
The output lines of the first three controls are the same with both tags in all 72 results.
One task has whole numbers that a floating-point number cannot hold exactly. Its positive control left those numbers unchanged.

The saved workspace of R007 fails with the tag v1 and passes with the tag v2.
The same workspace with one value changed by one fails with the tag v2. Each check ran on a copy.

The corrected checks scored the saved workspaces of the calibration again. No new model run was necessary.
The six candidates outside the selection used the corrected check text with their own data. Nothing is committed for them.
The limits of calls and tokens applied as before. The six unverified candidate runs stay unverified.

| Run group | Runs | Changed results | Delivered before | Delivered after |
| --- | ---: | ---: | ---: | ---: |
| Final revision, calibration | 60 | 0 | 21 | 21 |
| Selected tasks, calibration | 48 | 0 | 18 | 18 |

The frozen selection rule gave the same 24 tasks: no quick pass, and a measured pair for each selected task.
The selected runs keep 18 deliveries of 48: 12 short, four medium and two long. The target of 10 through 28 still holds.
The 48 selected records keep their original suite fingerprint. Later runs use the corrected suite SHA-256.
The first comparison round keeps its original scores. That round starts again with new seeds on the corrected suite.

## Resource use

Each booking measures elapsed time from the experiment command's start through cleanup.
The first booking ended before that command started because the server had insufficient free disk space.
The total excludes queue time. It sums seconds before rounding to hours.
The second booking checked the engine setup. It ended before a smoke run because the startup log omitted the expected message.
Later bookings verified the engine process on the card and checked the size of both slots.

| Booking | Seconds | GPU hours |
| --- | ---: | ---: |
| `gpu-PY9PZD` | 0 | 0.0000 |
| `gpu-E48J8F` | 67 | 0.0186 |
| `gpu-B5FK5C` | 111 | 0.0308 |
| `gpu-A4KBWN` | 2,742 | 0.7617 |
| `gpu-XMH9D8` | 4,858 | 1.3494 |
| `gpu-VW2TEA` | 5 | 0.0014 |
| `gpu-KKD98K` | 486 | 0.1350 |
| `gpu-WHXJR2` | 1,168 | 0.3244 |
| `gpu-RSJ8WR` | 5,868 | 1.6300 |
| `gpu-K9A9QQ` | 3,336 | 0.9267 |
| `gpu-5K4GBX` | 5,576 | 1.5489 |
| `gpu-94QDYY` | 5,624 | 1.5622 |
| `gpu-HXWXBX` | 5,597 | 1.5547 |
| `gpu-UM8MQ9` | 1,074 | 0.2983 |
| **Total** | **36,512** | **10.1422** |

## Twelve new tasks with a starting test

[Issue #1181](https://github.com/inferstep/ATLAS/issues/1181) asks for 12 new development tasks. Each one starts with a test that the model can run.
The [task specification](../project/task-specification-4.0.md#new-development-tasks) gives the reason and the rules.
Isaac started this work before Gate G2, on 2026-12-16. [ADR 0024](../adr/0024-a-mechanism-needs-a-measured-gain.md) describes the gates.

Eight tasks are session scripts of three or four messages in the long group. Four are medium single requests. The limits of each group did not change.
The 24 first tasks did not change, and the tags v1 and v2 did not move.

| Input | Identifier |
| --- | --- |
| Private tag | `phase0-development-split-v3` |
| Private commit | `3f149fde8dfa847a09e1bcf5a24fccbdff56c567` |
| Suite SHA-256, 36 tasks | `daf28a260f3940df016f7cc8766f261c3f6487206f815ed31f3a51ace0465d00` |
| Evaluation harness commit | `4dfa693216bbd71ad069fe9aa81ec1a4f75f09db` |

The images, the engine, the model file and the settings are those of the [V1 registration](4.0/candidate-path-v1.md).
The engine and the model file are not those of the first calibration above, so do not compare the delivered shares of the two groups of tasks.

| Control | Tasks | Required result | Result as required |
| --- | ---: | --- | ---: |
| Reference solution | 36 | Pass | 36 |
| Wrong answer | 36 | Fail | 36 |
| Untouched starting workspace | 36 | Fail | 36 |
| Starting test on the reference solution, in the client image with no network | 12 | Exit status 0 | 12 |
| Each whole number of the reference written with a decimal point | 12 | Pass | 12 |
| One number changed by one | 12 | Fail | 12 |
| One number written as text | 12 | Fail | 12 |

The bare OpenCode client ran each new task with seeds 1 and 2. It delivered 10 of 24 runs (41.7%). The target was 5 through 14 deliveries.
No new task was a quick pass. The median run took 4.79 minutes.

| New tasks | Runs | Valid | Delivered | Share of valid runs |
| --- | ---: | ---: | ---: | ---: |
| Medium | 8 | 8 | 3 | 37.5% |
| Long, all session scripts | 16 | 16 | 7 | 43.8% |
| All | 24 | 24 | 10 | 41.7% |

The first round ran 24 runs, and 23 were valid. In the other run, three replies in a row reached the output limit, and the client ended with an error.
The rule for missing measurements applied: no second try of the seed. A new medium task replaced that task, and the second round ran its two runs.
The table counts the 12 tasks of the tag. The records of the 11 other tasks keep the suite fingerprint of the first round,
`9c518b661f7cd5c771161d9d5e79c6fb6aa19c7a645c09ed199135fdf78bd7fa`. The files of these tasks did not change.
No task was selected or changed because of its number of failed client checks.

| Booking | Seconds | GPU hours |
| --- | ---: | ---: |
| `gpu-3K2FMT` | 6,388 | 1.7744 |
| `gpu-8XV22F` | 1,092 | 0.3033 |
| `gpu-DUY2V2` | 674 | 0.1872 |
| **Total** | **8,154** | **2.2650** |

The cap for this work was 6 GPU hours. The total under [Resource use](#resource-use) does not include these bookings.

## Names of hidden checks that a session saw

This section records an event of 17 December 2026 and its consequences. The description of the event is the statement of the session that did it, the lead session.

- The lead session investigated stored runs of the [Level 1 check](4.0/level-1-check-results.md) (both arms) and of the [count on the 12 new tasks](4.0/candidate-path-v1.md#result-of-the-count).
- One of its scripts printed the record fields `grade_reason` and `check_reason`. These fields hold the name of the hidden check that failed.
- The script printed no test text and no task text.
- All these tasks are in the development split. The lead session read no task of the confirmation split.
- The lead session wrote the research items that follow the investigation after it saw the names. The items name no check and no task.

**What the fields hold.** A second session counted the form of the fields with a program that prints counts only. The 180 runs have 360 texts.

| Count | Result |
| --- | ---: |
| Tasks with the name of a check in a text | 20 of 36 |
| These tasks among the 24 first tasks | 13 |
| These tasks among the 12 new tasks | 7 |
| Longest text with a name | 20 characters |
| Texts that hold more than one name | 0 |
| Texts that hold an expected value | 0 |

Each other text is only the result, or a message of the test program about a limit or the client.

**Decisions:**

- A session that designs a mechanism, a selector or a stop rule does not read `check_reason`, `grade_reason` or `grade_output` of a run. It also does not read `reason` or `output` of a request state.
- The lead session designs no mechanism, no selector and no stop rule. It fixes no threshold of a registered count.
- Each later registration page that follows this investigation says if its session read one of these fields.
- A session that reads one of these fields by accident adds a line with the date to this section.
- All 36 tasks stay usable for a registered count on new seeds, because the session saw only names. No text holds more than a name, so no task is excluded.
- A result on the development split is never a release claim.

The [second count of the Level 1 findings](4.0/level-1-findings-reproduction.md) tells which results of the investigation a later item can use.

## Twenty-four new tasks for split v4

On 2026-12-21, 24 new tasks joined the 36 tasks of `phase0-development-split-v3`. Each new task starts with a test that fails on the untouched starting workspace.
[Registration of calibration for development split v4](4.0/development-split-v4-calibration.md) gives the rules, the controls and the full result.
The 36 earlier tasks did not change, and the tags v1, v2 and v3 did not move.

The new tasks have 9 medium and 15 long tasks, and no short task. They cover five forms:

| Task form | Medium | Long | Total |
| --- | ---: | ---: | ---: |
| Debugging of a defect | 3 | 2 | 5 |
| Change in several files | 2 | 3 | 5 |
| Incomplete implementation to finish | 2 | 2 | 4 |
| Regression prevention while new work is added | 2 | 2 | 4 |
| Session script of 4 or 5 messages | 0 | 6 | 6 |
| **Total** | **9** | **15** | **24** |

| Input | Identifier |
| --- | --- |
| Private tag | `phase0-development-split-v4` |
| Private commit | `c2df0bdff106745223c5bd7aebc41f9c524dce22` |
| Suite SHA-256, 60 tasks | `20a4ab57ddb9f518786761fe58864b2b909ec0f6758d4fc1ea31e65a4d1dfcbc` |
| Evaluation harness commit | `1baaa20763f8e8b30ca40f94c28f907e6f3a81ca` |

The bare OpenCode client ran each new task with seeds 1 and 2, in client image 17. It delivered 22 of 48 runs (45.8 %). The target was 10 through 28 deliveries.
No new task was a quick pass, and each run was valid. The median run took 3.87 minutes.

| New tasks | Runs | Valid | Delivered | Share of valid runs |
| --- | ---: | ---: | ---: | ---: |
| Medium (9 tasks) | 18 | 18 | 13 | 72.2 % |
| Long (15 tasks) | 30 | 30 | 9 | 30.0 % |
| **All (24 tasks)** | **48** | **48** | **22** | **45.8 %** |

The first revision round changed the prompts of the five debugging tasks and replaced four tasks.
The second revision round added a log of data corrections to the 15 tasks of the three forms with the most deliveries, and one more obligation to four long tasks.
The registration page gives the reasons.
The bookings took 24,078 seconds, or 6.6883 GPU hours, of the cap of 12 GPU hours. The total under [Resource use](#resource-use) does not include these bookings.

## Correction of the requests for split v5

On 2026-12-25, 12 of the 60 requests of `phase0-development-split-v4` got a correction. The new private tag is `phase0-development-split-v5`.

**The reason.** Some requests did not state the form of a value that the hidden check compares. Examples of a form are one number, a list, or an object with named keys.
A run could then read the request correctly, write correct values in another form, and fail.
The [cause search of the evidence chain round](4.0/evidence-chain-loss-classes.md) found the first four of these requests.
The [integrated round of the evidence chain](4.0/integrated-round-evidence-chain.md) shows the effect. A program converted only the form of each final result file and compared it with the check again.

| Arm of the integrated round | Runs that fail only because of the form |
| --- | ---: |
| Bare client | 9 |
| Level 1 | 8 |
| Evidence chain | 8 |
| **Sum** | **25** |

This count has a limit. The program knows only the conversions that its author wrote, and it reads only final result files. It cannot tell how a run continues after a clear request.
Of the 25 runs, 13 are runs of one task. The numbers of the three arms are almost equal, so the count gives no reason to change the result of that round.

**The rule.** The [Task specification](../project/task-specification-4.0.md) now says in section 2: the request, or a document that it names, states the form of each value that the check compares.
The author read the request, each later message, each named document and the hidden check of all 60 tasks. A private table has one row for each task with the decision and its reason.

| Decision | Tasks |
| --- | ---: |
| Read | 60 |
| Corrected | 12 |
| Kept, because the request, a named document or a named module states the form | 48 |

The rule decides, and not the recorded runs. The 25 runs belong to five tasks. The seven other corrected tasks have no run in this count.
Each correction states only the container, the kind of value or its meaning, for example "the number of" or "as an object". It gives no method, no edge case and no expected value.

| Input | Identifier |
| --- | --- |
| Private tag | `phase0-development-split-v5` |
| Private commit | `2cf86b26136662dddefbd9fbf7ac9e27fd6b050e` |
| Suite SHA-256, main set, 59 tasks | `c449acd379655740c1479ac087413096014efb9b51936faebcb57fffd32c0a67` |
| Suite SHA-256, regression group, 1 task | `e434c833a1350f2c433b4569754dfb94fb7365166f22ddaa9ae19b652e922525` |
| Suite SHA-256 in the calibration records, all 60 tasks | `b5bc50c8cd5ab577e938889f2e62c4443cf54a976e9425f9dadf20e2d7ee6893` |
| Evaluation harness commit | `1baaa20763f8e8b30ca40f94c28f907e6f3a81ca` |

No hidden check, expected value, control answer or limit changed. The 48 other tasks keep every byte. The tags v1, v2, v3 and v4 did not move.
Three of the corrected texts are in documents that the token count includes. The model tokenizer counted them again. Each grew by 15 to 23 tokens, and no task changed its size group.

The offline controls ran on all 60 tasks in the pinned grader and client images, without a model.

| Control | Required result | Tasks | Result as required |
| --- | --- | ---: | ---: |
| Reference solution | Pass | 60 | 60 |
| Wrong answer | Fail | 60 | 60 |
| Untouched starting workspace | Fail | 60 | 60 |
| Whole numbers of the reference written with a decimal point | Pass | 24 | 24 |
| One number changed by one | Fail | 24 | 24 |
| One number written as text | Fail | 24 | 24 |
| Starting tests on the untouched starting workspace | Fail | 24 | 24 |
| Starting tests on the reference solution | Pass | 24 | 24 |

The last five controls belong to the 24 tasks of split v4. Three of the 12 corrected tasks are among them.

**The calibration.** The bare client ran each corrected task with seeds 1 and 2. The rules were in the private note before the first run.
The harness, the images, the model file and the options are those of the calibration of split v4. The 24 runs used 8,729 seconds (2.4 hours) of the graphics card in two bookings. The median run took 4.33 minutes.

| Size | Corrected tasks | Valid runs | Delivered runs |
| --- | ---: | ---: | ---: |
| Medium | 6 | 12 of 12 | 9 |
| Long | 6 | 12 of 12 | 5 |
| **Sum** | **12** | **24 of 24** | **14** |

Six tasks delivered with both seeds, two with one seed and four with no seed.
In all 24 runs, each result file that the run wrote has the kinds of value that the hidden check needs. Three runs wrote no result file. The 10 failed runs failed on a wrong value or on a missing file.
This is a check of the corrections. It is not a measurement of a gain, because no run on split v4 is its pair.

One long task is a quick pass: both seeds delivered, and each run used at most a quarter of both limits. By section 6 of the task specification, it moves from the main set to a regression group.
No task replaces it. So the main set of split v5 has 59 tasks, and the regression group has one task. The files of this task did not change after its calibration.

**What stays on split v4.** Each published result and each registered round stays on split v4, with its numbers and its suite SHA-256. No report pools results of split v4 and split v5.
A new registration names the split that it uses.

**Sessions that read hidden checks.** Four sessions read hidden checks for this correction: the session that found the first four tasks, the session that planned this work, the session that made the correction, and the session that reviews it.
These sessions do not tune a mechanism, a selector or a stop rule on these tasks.
No session read, listed or fetched the confirmation split for this work.

## Correction of the requests for split v6

On 2026-12-26, six session scripts of `phase0-development-split-v5` got one more sentence. The new private tag is `phase0-development-split-v6`.

**The reason.** The request of these scripts asked for less work than the hidden check tests.
The manual of each script has a rule for the input rows of the report. The starting report program does not apply this rule.
The request names other functions to repair and asks to run the report program. It did not say that the report program needs work.
In the [integrated round of the context method](4.0/integrated-round-context-method-results.md), 0 of 54 runs of these scripts delivered.
In the stored records of the [integrated round of the evidence chain](4.0/integrated-round-evidence-chain.md), each script has one requirement that almost all of its 15 runs missed: 89 of 90 runs for the six scripts.
A script that no arm delivers shows no difference between arms.

That the narrow request causes this loss is a hypothesis. It is not established.

**How the gap started.** During the calibration of split v4, a change added the rule for the input rows to the manual of 15 tasks. It also changed their reference solutions.
The change edited a few words in the requests of two of these tasks. Neither is a session script. It left the requests of all six session scripts unchanged.
The requests of the nine other tasks asked for the work after this change. The requests of the six session scripts did not.

**The rule.** The [Task specification](../project/task-specification-4.0.md) now says in section 2: the request asks for the work of each obligation.
If a file of the starting workspace needs a change that a document states, the request asks for that change, or asks that the result follows all rules of that document.
A private table has one row for each of the 15 tasks. It names the starting files that the reference solution changes, the words of the request that cover them, and the decision.

| Decision | Tasks |
| --- | ---: |
| Read against the new rule | 15 |
| Corrected | 6 |
| Kept, because the request asks for the work | 9 |
| Not read against the new rule | 45 |

Each correction is one sentence with the same words. It says that the report must follow all rules of the manual.
It does not name the rule for the input rows, a method, an edge case or an expected value.
It is in the first message that asks to run the report program. No later message restates an early fact because of it.

| Input | Identifier |
| --- | --- |
| Private tag | `phase0-development-split-v6` |
| Private commit | `31704280f08e76cb7bb1efb027b9b1fc450792cf` |
| Suite SHA-256, main set, 59 tasks | `a3053a3d3b90414a7d45a5c90acba67e9de0f0c0b4cc002be355363d4b6cc046` |
| Suite SHA-256, regression group, 1 task | `e434c833a1350f2c433b4569754dfb94fb7365166f22ddaa9ae19b652e922525` |
| Evaluation harness commit | `1baaa20763f8e8b30ca40f94c28f907e6f3a81ca` |

No hidden check, expected value, control answer, limit, manual or starting file changed. The 54 other tasks keep every byte. The tags v1 to v5 did not move.

The offline controls ran on all 60 tasks in the pinned grader and client images, without a model.

| Control | Required result | Tasks | Result as required |
| --- | --- | ---: | ---: |
| Reference solution | Pass | 60 | 60 |
| Wrong answer | Fail | 60 | 60 |
| Untouched starting workspace | Fail | 60 | 60 |
| Whole numbers of the reference written with a decimal point | Pass | 24 | 24 |
| One number changed by one | Fail | 24 | 24 |
| One number written as text | Fail | 24 | 24 |
| Starting tests on the untouched starting workspace | Fail | 24 | 24 |
| Starting tests on the reference solution | Pass | 24 | 24 |

The last five controls belong to the 24 tasks of split v4. The six corrected scripts are among them.

**The calibration.** A changed task is calibrated again, so the bare engine ran the six corrected scripts with the seeds 1 and 2.
The rules for these runs were in a private commit before the first run.

| Measure | Count |
| --- | ---: |
| Valid runs | 12 of 12 |
| Delivered runs | 4 of 12 |
| Scripts with a delivered run | 3 of 6 |
| Runs that ended at a limit | 0 of 12 |
| Quick passes by section 6 of the task specification | 0 |

There is no quick pass, so the main set and the regression group keep their tasks. No text changed after a result.
The runs used one booking of 1.14 GPU hours. The limit was 3 GPU hours.

**The calibration is no measurement of a gain.** It has no paired run on the old text and only two seeds.
It does not prove that the narrow request caused the earlier losses.

**What stays on its split.** Each published result and each registered round stays on its split, with its numbers and its suite SHA-256. No report pools results of two split versions.
A new registration names the split that it uses.

**Sessions that read private text.** These sessions read private material for this correction.
The session that found the missing step read hidden checks and expected values of the six scripts.
The session that planned this work compared the starting files with the reference report programs. It opened no hidden check.
The session that made the correction read the requests and manuals, one reference report program, the names of the obligations of the check and the grades of recorded runs. It opened no hidden check.
The review session read the six changed requests, the private table, the control results and the calibration records.
It also read the names of the requirements of the six scripts.
None of these sessions tunes a mechanism, a selector or a stop rule on these tasks.
The work for this correction did not read, list or fetch the confirmation split.

## Correction of a request for split v7

On 2026-12-26, one session script of `phase0-development-split-v6` got one more sentence. The new private tag is `phase0-development-split-v7`.
It is session script 15 of the [loss classes of the context method](4.0/context-method-loss-classes.md#the-scripts-13-to-18).

**The reason.** One sentence in the third message of this script permitted two readings. The hidden check accepts only one of them.
It is established that both readings follow the old request and its documents.
It is also established that 5 programs of the context method round used the other reading. A correction of the input rows alone did not repair these programs.
With the corrected input rows, the two readings give different values in 3 of the 4 groups of the expected result file. So a run with the other reading fails, also when all its other work is right.
Such a loss says nothing about the difference between two arms. Split v6 did not change this sentence.

**The rule.** The [Task specification](../project/task-specification-4.0.md) now says in section 2: the request, or a document that it names, permits one reading of each value that the check compares.
When two correct readings give different values, the request says which one holds.
Only this script was read against the new rule. The other 59 tasks were not.

The new sentence says which reading holds. The reading is the one of the reference solution.
The sentence names no edge case, no expected value and no code. It does not repeat the early fact of the task.

**A limit of the check.** The direct cases of the hidden check do not separate the two readings. Only the result file does. The check stays as it is.

| Input | Identifier |
| --- | --- |
| Private tag | `phase0-development-split-v7` |
| Private commit | `1d2886a061b8e1713af2d82f5320b1b33e2d48e0` |
| Suite SHA-256, main set, 59 tasks | `36e9c791653960e9e96989895d046cedde9f7777727591f494ece2dea2eeb3d5` |
| Suite SHA-256, regression group, 1 task | `e434c833a1350f2c433b4569754dfb94fb7365166f22ddaa9ae19b652e922525` |
| Evaluation harness commit | `1baaa20763f8e8b30ca40f94c28f907e6f3a81ca` |

No hidden check, expected value, control answer, limit, manual or starting file changed. The 59 other tasks keep every byte. The tags v1 to v6 did not move.

The offline controls ran on all 60 tasks in the pinned grader and client images, without a model.

| Control | Required result | Tasks | Result as required |
| --- | --- | ---: | ---: |
| Reference solution | Pass | 60 | 60 |
| Wrong answer | Fail | 60 | 60 |
| Untouched starting workspace | Fail | 60 | 60 |
| Whole numbers of the reference written with a decimal point | Pass | 24 | 24 |
| One number changed by one | Fail | 24 | 24 |
| One number written as text | Fail | 24 | 24 |
| Starting tests on the untouched starting workspace | Fail | 24 | 24 |
| Starting tests on the reference solution | Pass | 24 | 24 |

The last five controls belong to the 24 tasks of split v4. The corrected script is among them.

**The calibration.** A changed task is calibrated again, so the bare engine ran the corrected script with the seeds 1 and 2.
The rules for these runs were in a private commit before the first run.

| Measure | Count |
| --- | ---: |
| Valid runs | 2 of 2 |
| Delivered runs | 0 of 2 |
| Runs with a program that uses the reading of the reference solution | 2 of 2 |
| Runs that ended at a limit | 0 of 2 |
| Quick passes by section 6 of the task specification | 0 |

Both runs met each requirement except the result file. Their result files have the values of the input rows without the corrections. This is the missing step that the section on split v6 describes.
There is no quick pass, so the main set and the regression group keep their tasks. No text changed after a result.
The runs used one booking of 0.26 GPU hours. The limit was 1 GPU hour.

**The calibration is no measurement of a gain.** It has no paired run on the old text and only two seeds.
It does not prove that the new sentence caused the reading in these two runs.

**What stays on its split.** Each published result and each registered round stays on its split, with its numbers and its suite SHA-256. No report pools results of two split versions.
A new registration names the split that it uses.

**Sessions that read private text.** Three sessions read private material for this correction.
The session that planned this work read the request, the hidden cases, the expected values and the reference solution of this script.
The session that made the correction read the requests, the manual, the reference solution, the expected values, the names of the requirements and the grades of recorded runs. It read a part of the hidden cases.
The review session reads the changed message and the private note on both readings, and compares the counts with the records.
None of these sessions tunes a mechanism, a selector or a stop rule on this task.
The work for this correction did not read, list or fetch the confirmation split.

## Scope

Calibration covers one bare client, one model, two seeds, and the development split.
The ATLAS arms, confirmation split, and release benchmark remain untested here.

## Decisions

- **Limits.** The options were one limit for the pool or a limit for each size group. Longer tasks require more reads and checks. The table fixes the group limits before the first run.
- **Selection.** The options were to rank eligible tasks by their results or use the order in the frozen suite. The frozen order fixes selection before calibration. It preserves four places each for single requests and session scripts among the long tasks.
- **Input counts.** The options were to estimate token counts or measure them with the model tokenizer. Direct measurement checks the boundaries in the task specification.
- **Engine installation.** The options were to install the full stock image or extract its verified engine files. The full image put the server below its disk reserve. The extracted files use the same stock engine build.
- **Client installation.** The options were a fresh client build or an existing client with the current relay file. The existing client freed the required disk space. Its executable matched the fresh build by SHA-256. Its relay file matched the harness commit. The grader uses the same base image as the client.
- **File layout.** The options were a larger slot, a different candidate, or smaller files. Smaller files test the observed cause across the pool. They preserve the slot size, eligibility rule, and candidate order.
- **Calibration after the correction.** The options were to combine records from two harness versions or to restart. A restart gives every scored run the same harness commit. The evaluation side keeps the first attempt for audit.
- **Missing measurements.** The options were to rerun the affected seed or keep the original record. The original record preserves the sampling rule. Selection requires two measured runs per task.
- **Second change round.** The options were to change the client settings or reduce the data handling work in the long tasks. The second option preserves the bare client and applies one difficulty change across a whole group.
- **Number comparison.** The options were to compare numbers with a tolerance or by exact value. All expected numbers are whole numbers. Exact value keeps each wrong number detectable.
- **Corrected suite.** The options were to move the first tag or to add a second tag. A second tag keeps the old records reproducible with the checks that scored them.
