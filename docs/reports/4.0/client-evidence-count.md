# Client evidence in the runs of the selected model file

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes) and [class 2, internal confirmation study](../README.md#evaluation-classes). The class 1 result is not a comparison result and supports no external performance claim. The class 2 result is not a comparison result and is not a result of a confirmation study.

Date 2026-12-16. Issues #329 and #1152. Part 3a, section 3a.4. Part 3c, section 3c.8.

**Does ATLAS get client evidence that it can use? Only a little.**
The client reports the result of each command, but only 35 of the 717 shell commands (4.9 %) were tests.
ATLAS saw a "passed" check often, but that usually meant only that the program ran without an error.
The work was then correct in about half of the cases (281 of 541). After a real test that passed, it was correct in all 21 cases.

**Is that evidence important for delivery? On these tasks, not much.**
The model repaired 11 of the 14 failed checks with no help. No run ended with a failed check as its final state.
Only 3 of the 144 runs (2.1 %) failed with a failed check that was not repaired.
So a repair that starts from a failed check can add at most 3 deliveries here. This is an upper limit, not an estimate.

**These answers hold only for tasks with no test.** None of the 24 starting folders of this round holds a test that the model can run.
In the pool for the final benchmark, 198 of the 200 candidate tasks hold one. So these runs do not show how important the evidence is there.

ATLAS runs no code of the model. The client runs the code and the tests, and ATLAS reads the results.
This page counts that evidence in the 144 runs of the [Level 1 check](level-1-check-results.md).
The count uses records that exist. It uses no graphics processing unit (GPU) and makes no new run.

## Registration

This section was written before any count. It does not change after its commit.
A correction of an error is a separate commit, with its reason in the commit message.

### Questions

1. Does ATLAS get client evidence that it can use?
2. Is that evidence important for delivery?

The earlier counts are in [the checked-run replay](checked-run-replay.md) and in [the reading rules](client-fact-rules.md).
They used records of a model file that is now superseded. This page changes no rule and no threshold of them.

### Inputs

The inputs are the records of the two arms of the [Level 1 check](level-1-check.md): 24 tasks, three seeds and two arms.
Arm A is the bare engine. Arm B is the ATLAS endpoint in front of the same engine. The records are private.

| Input | Value |
| --- | --- |
| Arm A, SHA-256 of `runs.jsonl` | `c0f8f084355e392e77878ee19a7bc64878e9f106e7f08ce137b70a9824569c55` |
| Arm B, SHA-256 of `runs.jsonl` | `592268ac052c1b346e3f544d830d660e44cf3be7aca6f2ac8b6611858529aec7` |
| Model file | `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Commit of the checked-state rule | `4429207ac0101b96a134c2b71954d6c7afec5a37`, the last change of `checked.go` |
| Development split | Tag `phase0-development-split-v2`, SHA-256 of `suite.json` `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Confirmation split | Tag `confirmation-candidates-v1`, commit `6acc056603526a703cfa5bf27f377375c0427d60`, SHA-256 of `suite.json` `de7cac18ade105387072d6d1bfc9ae66120ef00c35b709c8d7d2665ec72b6dbe` |

### What was known before this registration

- The planner knew that 0 of the 24 development workspaces have a file name that looks like a test.
- The planner knew that the 133 runs on disk on 2026-12-16 held 604 shell results, 18 edit results and 17 `execute` results.
- The build session read the [published result](level-1-check-results.md) of the Level 1 check. That page gives the deliveries of each arm.
- The build session read the field names of the records and the number of request records of each kind. It read no state, grade, command or result.
- The development split is also the split of the older records. Thus the tasks are not new to the rules.

### Definitions

The checked-state rule is the rule of [the checked-run replay](checked-run-replay.md#the-rule), with one later change.
Since #1465, a user row that the client writes itself does not start a new turn. This count uses the list of these rows from the client profile, as the endpoint does.
The words "work request", "turn", "firing", "end", "eligible turn" and "covered turn" have the meaning of [that page](checked-run-replay.md#definitions).

- **D1. Final checked state.** The state that the rule gives for the last work request of the run: none, unchecked, passed or failed.
  The client ended the run when the field `stop` of the run is `client_ended`. The page shows each other run apart, because its last client result can be missing.
  A session script is a task with more than one user message. The page shows session scripts apart, because the state covers only the last user message.
- **D2. Delivered.** The status of the run is "ok" and its grade is "pass", as `delivered()` in `scripts/eval/phase0_compare.py`.
- **D3. Failed check.** One client result that `FailedChecks` returns: the first deciding run of a changed file since its last change, with a failed result.
  It is repaired when each file that failed there later has a passed deciding run in the same turn.
  The count reads the last work request of each turn. A client summary replaces the earlier messages, so a repair after a summary does not count.
- **D4. Largest gain.** For each arm: the undelivered runs with one or more failed checks that are not repaired, divided by all runs of the arm.
  This is an upper limit, not an estimate. The page also gives a narrower number: the undelivered runs with the final state "failed".
- **D5. Test share.** The share of the shell rows that the reference labels call a test.
- **D6. Workspace with a test that the model can run.** The count reads the starting workspace and the user messages of each task, and gives two numbers:
  - By name: the workspace has a file that a usual Python, Go or Node test runner finds, or a file in a folder named `test`, `tests` or `__tests__`.
    The names are `test_*.py`, `*_test.py`, `*_test.go`, and for Node `test.*`, `test-*.*`, `*.test.*`, `*-test.*`, `*_test.*` and `*.spec.*` with a JavaScript or TypeScript ending.
  - By reading: the workspace has a program, or a starting file or a message names a command, that compares results with expected results.
    It reports the difference by its exit status. It runs with the runtime of the task and no network.

### Counts

1. The checked-run replay, for each arm and pooled. Runs with more than one client session stay out of this part only, as in the first replay.
2. The final state of each run against its delivery. The rows sum to 72 runs for each arm.
3. The failed checks, the share repaired, and the delivered share of three groups of runs: no failed check, each failed check repaired, and a failed check not repaired.
4. The test share, and the verdict of the three reading rules.
5. The number of `execute` results. The checked state does not read this tool.
6. D6 for the 24 development tasks and for the 200 candidates of the confirmation split.
7. The largest gain of D4.

Each share has its Wilson 95 % interval. Runs of the same task are not independent, so these intervals are too narrow.

### The replay

The test `TestCheckedRunReplayLevel1` in `services/proxy/internal/verifier/replay_test.go` makes counts 1, 2, 3 and 7. It runs one time.
The test stops if a `runs.jsonl` file has a different SHA-256.
A request record of this round can have the field `grader_state`. The test stops if this field does not agree with the recorded verdict.

```sh
cd services/proxy
ATLAS_LEVEL1_ROUND=<folder> go test -count=1 -run 'TestCheckedRunReplayLevel1$' -v ./internal/verifier/
```

### The reading rules

The script `scripts/research/client_fact_rules.py` does not change. Its SHA-256 is `4cd96e01941a188607ae697001ed71da0eb48756fa15e2a4235ca8c1d12e044c`.
Only its list of record folders is set to the two arms, when it starts.

- The rows, the [label rules](client-fact-rules.md#c-label-rules), the [reader procedure](client-fact-rules.md#g-reader-procedure) and the reader instruction are those of that page.
- The thresholds are 95 % for fact 1 (is a shell command a test), 95 % for fact 2 (did the test pass or fail) and 98 % for fact 3 (does an edit apply).
- With fewer than 50 reference test rows, fact 2 is "not decided".
- A commit records the digests of the reader file and of each label file before the comparison. The comparison runs one time.
- The same reading of the records (`folder_rows` of that script) gives the number of `execute` results.

### The count of the starting workspaces

The build session counts the 24 development tasks.
A new agent with no ATLAS work counts the 200 candidates of the confirmation split. It gets only D6, the tag, the commit and the SHA-256 of `suite.json`.
It returns counts by size group only, and deletes its copy. The build session does not read that copy or the work of that agent.

## Labels

This section was committed before the comparison. The label files are private.

The reader file has 736 rows: 717 shell rows and 19 edit rows, in 8 batches. Each batch had two reader agents.
Each reader got only its batch and the registered instruction. The tool calls of the 16 readers name no file of another reader.
No batch was repeated. The two readers gave the same label to all 736 rows, so the third reader had no row.
Thus `r1.jsonl`, `r2.jsonl` and `ref.jsonl` have the same content, and two files are empty.

| File | Content | SHA-256 |
| --- | --- | --- |
| `reader.jsonl` | The rows for the readers | `d7fd9a47437215b586e6e276659e076a837d78781ec8844d1f4782cd1d52242d` |
| `r1.jsonl` | The labels of reader 1 | `aa210dd8d8fb1e7d5be133ad191f8ea402c5292604ef5a4fd5783a59e815bf53` |
| `r2.jsonl` | The labels of reader 2 | `aa210dd8d8fb1e7d5be133ad191f8ea402c5292604ef5a4fd5783a59e815bf53` |
| `dis.jsonl` | The rows with a disagreement: none | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `r3.jsonl` | The labels of the third reader: none | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `ref.jsonl` | The reference labels | `aa210dd8d8fb1e7d5be133ad191f8ea402c5292604ef5a4fd5783a59e815bf53` |

The readers are agents of the same kind with the same instruction. Their agreement does not show that a person agrees.

## Result

The replay ran one time on 2026-12-16, at the commit of the registration. It took 8 seconds. The comparison ran one time, after the commit of the label digests.
No run was out, because each run has one client session. No grade was missing.
The brackets hold the Wilson 95 % interval. Runs of the same task, and firings of the same run, are not independent. Thus each interval is too narrow.

### How reliable each state is

- **Passed.** The hidden check passed at 281 of 541 "passed" states: 0.519 [0.477, 0.561]. This state does not tell that the work is correct.
  - By a test: 21 of 21, 1.000 [0.845, 1.000]. This is a strong sign, but it is rare: 21 of the 541 states.
  - By another run of the file: 260 of 520, 0.500 [0.457, 0.543].
- **Failed.** The hidden check failed at 5 of 14 "failed" states: 0.357 [0.163, 0.612]. With 14 states, this number is weak.
- **Unchecked and none.** These states make no statement about the work. Their relation to delivery is in the table of the final states.

### Count 1: the replay

| Count | Arm A | Arm B | Pooled |
| --- | ---: | ---: | ---: |
| Work requests read | 933 | 991 | 1,924 |
| Client-result requests | 753 | 837 | 1,590 |
| First user message is a client summary | 220 | 223 | 443 |
| Firings: correct | 138 | 143 | 281 |
| Firings: false | 100 | 160 | 260 |
| Firings: missing grade | 0 | 0 | 0 |
| By a test: correct, false, missing | 13, 0, 0 | 8, 0, 0 | 21, 0, 0 |
| By another run: correct, false, missing | 125, 100, 0 | 135, 160, 0 | 260, 260, 0 |
| Turns | 161 | 132 | 293 |
| Ends: correct | 33 | 35 | 68 |
| Ends: false | 26 | 26 | 52 |
| Eligible turns | 54 | 46 | 100 |
| Covered turns | 33 | 35 | 68 |
| "Failed" states: hidden check passed | 4 | 5 | 9 |
| "Failed" states: hidden check failed | 2 | 3 | 5 |

| Share | Arm A | Arm B | Pooled |
| --- | --- | --- | --- |
| Correct of all firings | 0.580 [0.516, 0.641] | 0.472 [0.416, 0.528] | 0.519 [0.477, 0.561] |
| Correct of the firings by a test | 1.000 [0.772, 1.000] | 1.000 [0.676, 1.000] | 1.000 [0.845, 1.000] |
| Correct of the firings by another run | 0.556 [0.490, 0.619] | 0.458 [0.402, 0.515] | 0.500 [0.457, 0.543] |
| Correct of the ends | 0.559 [0.433, 0.678] | 0.574 [0.449, 0.690] | 0.567 [0.477, 0.652] |
| Covered of the eligible turns | 0.611 [0.478, 0.730] | 0.761 [0.621, 0.861] | 0.680 [0.583, 0.763] |

### Count 2: the final state and delivery

Each cell gives the delivered runs and the runs not delivered. The sums agree with the [published result](level-1-check-results.md).

| Final state | Arm A | Arm B | Pooled | Delivered share, pooled |
| --- | ---: | ---: | ---: | --- |
| None | 10, 15 | 2, 13 | 12, 28 | 0.300 [0.181, 0.454] |
| Unchecked | 14, 5 | 13, 5 | 27, 10 | 0.730 [0.570, 0.846] |
| Passed | 20, 8 | 23, 16 | 43, 24 | 0.642 [0.522, 0.746] |
| Failed | 0, 0 | 0, 0 | 0, 0 | No run |
| All | 44, 28 | 38, 34 | 82, 62 | 0.569 [0.488, 0.647] |

The delivered share of the state "passed" (0.642) is not higher than the share of the state "unchecked" (0.730). The two intervals overlap.
A relation between a state and delivery does not show a cause. For example, a run that stops early has no change and no delivery.

The same runs by the two properties of D1. No run has the final state "failed", so the table leaves it out.

| Runs | Final state | Arm A | Arm B | Pooled |
| --- | --- | ---: | ---: | ---: |
| One user message, the client ended the run | None | 10, 4 | 2, 2 | 12, 6 |
| | Unchecked | 12, 0 | 10, 0 | 22, 0 |
| | Passed | 19, 5 | 20, 8 | 39, 13 |
| One user message, the client did not end the run | None | 0, 6 | 0, 7 | 0, 13 |
| | Unchecked | 0, 3 | 2, 3 | 2, 6 |
| | Passed | 1, 0 | 3, 3 | 4, 3 |
| Session script, the client ended the run | None | 0, 1 | 0, 1 | 0, 2 |
| | Unchecked | 2, 2 | 1, 0 | 3, 2 |
| | Passed | 0, 0 | 0, 1 | 0, 1 |
| Session script, the client did not end the run | None | 0, 4 | 0, 3 | 0, 7 |
| | Unchecked | 0, 0 | 0, 2 | 0, 2 |
| | Passed | 0, 3 | 0, 4 | 0, 7 |

### Count 3: failed checks and their repair

| Count | Arm A | Arm B | Pooled |
| --- | --- | --- | --- |
| Failed checks | 6 | 8 | 14 |
| Repaired | 4 of 6, 0.667 [0.300, 0.903] | 7 of 8, 0.875 [0.529, 0.978] | 11 of 14, 0.786 [0.524, 0.924] |
| Delivered runs with no failed check | 42 of 67, 0.627 [0.507, 0.733] | 35 of 67, 0.522 [0.405, 0.637] | 77 of 134, 0.575 [0.490, 0.655] |
| Delivered runs with each failed check repaired | 2 of 3, 0.667 [0.208, 0.939] | 3 of 4, 0.750 [0.301, 0.954] | 5 of 7, 0.714 [0.359, 0.918] |
| Delivered runs with a failed check not repaired | 0 of 2, 0.000 [0.000, 0.658] | 0 of 1, 0.000 [0.000, 0.793] | 0 of 3, 0.000 [0.000, 0.562] |

Only 10 of the 144 runs have a failed check. So the delivered shares of the last two rows are weak numbers.

### Count 4: tests and the three reading rules

| Count | Arm A | Arm B | Pooled |
| --- | --- | --- | --- |
| Shell rows | 324 | 393 | 717 |
| Reference test rows | 15 | 20 | 35 |
| Test share (D5) | 0.046 [0.028, 0.075] | 0.051 [0.033, 0.077] | 0.049 [0.035, 0.067] |
| Reference outcome: pass, fail, unknown | 11, 4, 0 | 13, 6, 1 | 24, 10, 1 |

| Fact | Arm A | Arm B | Pooled | Threshold | Verdict |
| --- | ---: | ---: | --- | ---: | --- |
| 1. Is the shell command a test? | 323 of 324 | 392 of 393 | 715 of 717, 99.7 % [99.0, 99.9] | 95 % | Holds |
| 2. Did the test pass or fail? | 12 of 15 | 17 of 20 | 29 of 35, 82.9 % [67.3, 91.9] | 95 % | Not decided: fewer than 50 test rows |
| 3. Does the edit apply? | 8 of 9 | 10 of 10 | 18 of 19, 94.7 % [75.4, 99.1] | 98 % | Dropped, on 19 edit rows |

- Fact 1: the constant "not a test" agrees on 682 of 717 rows (95.1 %). The rule found 34 of the 35 tests, and 34 of its 35 "test" answers are correct.
- Fact 2: the rule gave "pass" or "fail" on 29 rows, and 28 of them are correct. It gave "unknown" on 6 rows, and the reference is "pass" on 5 of them.
- Fact 3: there are only 19 edit rows, so this verdict is weak. One error is enough for "dropped".

### Count 5: the `execute` tool

The records hold 17 results of the `execute` tool: 13 in arm A and 4 in arm B. The checked state does not read this tool.

### Count 6: starting workspaces with a test

| Set | Size group | Tasks | With a test, by name | With a test, by reading |
| --- | --- | ---: | ---: | ---: |
| Development split | Short | 8 | 0 | 0 |
| | Medium | 8 | 0 | 0 |
| | Long | 8 | 0 | 0 |
| | All | 24 | 0 | 0 |
| Candidates of the confirmation split | Short | 55 | 55 | 55 |
| | Medium | 60 | 58 | 58 |
| | Long | 85 | 85 | 85 |
| | All | 200 | 198 | 198 |

The second set is the candidate pool before its calibration. It is not the final split.
Of the 85 long candidates, 25 are session scripts, and each one holds a test.

A new agent with no ATLAS work made the second count, and it gave counts only. The build session and the review session did not read those tasks.
The tests of 23 short candidates need the package pytest. The agent could not see if the runtime has it.
The build session then found pytest 9.1.1 in the client image and in the grading image. Without it, the number by reading is 175.
The agent read one full test file of each task with a test, and the other test files by pattern only. It ran no test.

The two sets are very different here. A count on the development split does not show the share of tests or of failed checks on the confirmation split.

### Count 7: the largest gain

| Count | Arm A | Arm B | Pooled |
| --- | --- | --- | --- |
| Largest gain (D4) | 2 of 72, 0.028 [0.008, 0.096] | 1 of 72, 0.014 [0.002, 0.075] | 3 of 144, 0.021 [0.007, 0.059] |
| Not delivered, final state "failed" | 0 of 72, 0.000 [0.000, 0.051] | 0 of 72, 0.000 [0.000, 0.051] | 0 of 144, 0.000 [0.000, 0.026] |

The first row is an upper limit, not an estimate. It assumes that each repair of a failed check gives a delivery.
It covers only a repair that starts from a failed check. Of the 62 runs not delivered, 38 ended with the state "none" or "unchecked", and 24 with the state "passed".
This count does not tell what a request to run a check, or a better check, can give for those runs.

### Difference from the first replay

| Count | First replay | This count |
| --- | --- | --- |
| Correct of all "passed" states | 137 of 275, 0.498 | 281 of 541, 0.519 |
| "Passed" states by a test | 5 of 275 | 21 of 541 |
| Hidden check failed at the "failed" states | 175 of 195, 0.897 | 5 of 14, 0.357 |
| Tests in the shell rows | 50 of 2,323, 2.2 % | 35 of 717, 4.9 % |

The model file is not the only difference. The checked-state rule changed after the first replay (#1465), and the arms, the requests and the runs are different.
The shell rows of the older count come from a larger set of records. So this table does not show what the new model file changed.

## Limits

- The records hold one model file, one client and 24 tasks of the development split. The result can be different on tasks that hold tests.
- A client summary replaces the earlier messages, and 443 of the 1,924 work requests start with one. So a final state "none" can come from a summary, and a repair can be lost.
- The final state of a session script covers only its last user message.
- Agents made all labels. No person checked a label.
- The private copies of the records on the host of this session are deleted. The records of the Level 1 check stay.
