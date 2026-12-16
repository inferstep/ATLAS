# Client evidence in the runs of the selected model file

Date 2026-12-16. Issues #329 and #1152. Part 3a, section 3a.4. Part 3c, section 3c.8.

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
