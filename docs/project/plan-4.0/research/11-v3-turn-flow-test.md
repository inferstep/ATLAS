# 11. The flow test of a write turn through the V3 pipeline

Date: 2026-11-11. The reason: the owner decided that the V3 pipeline stays in release 4.0, with a turn of the client as its input and a tool call of the client as its output.
The owner asked for a test that shows a working flow of V3 with the scope change.

## 1. What ran

- The real V3 code: `services/v3-service` of `inferstep/ATLAS`, branch `dev`, commit `fca6942`. The test calls `V3PipelineService.run`.
- A scripted model in place of the engine. It returns the file bodies of the test case, in order.
- A local sandbox in place of the sandbox service. It runs a Python candidate in a child process, with no project files.
- A neutral score in place of the lens.
- The input: a transcript in which the model read `a.py`, and the first reply of the model (an `edit` call or a `write` call).
- Scripts: `scripts/flow.py` (the known file text and the response gates), `scripts/flow_check.py` (9 cases for the gates), `scripts/v3_turn.py` (the turn through V3).
- Run: `ATLAS_CHECKOUT=<checkout> python3 v3_turn.py`. It needs no GPU, no network and no package outside the standard library. One run takes less than 2 seconds.

## 2. The connection that the test uses

1. `flow.known_files` reads the transcript and gives the text of each file that the client showed completely.
2. `turn_to_v3` makes the V3 input from the turn: the task, the file path, the file of today, the known files and the file text after the call of the model.
3. `V3PipelineService.run` runs the stages.
4. `v3_to_reply` makes one tool call of the client from the selected file body: `write`, or `edit` with the smallest block of changed lines that occurs one time.
5. `flow.check_reply` checks the call: the tool name, the required arguments, the old text of an edit, the Python syntax.

## 3. The cases and the results

| Case | Result of V3 | Stages that ran | Model calls in V3 | Delivered |
|---|---|---|---|---|
| 1. The file exists. The first reply is correct. | passed | probe, self-tests, score, sandbox, selection | 2 | The reply of the model |
| 2. The file exists. The first reply crashes. | "passed", with the old file | The same. No PlanSearch, no repair. | 2 | The reply of the model |
| 3. Case 2 with a budget of 1 millisecond | The same | The same | 2 | The reply of the model |
| 4. A new file. The first reply crashes. 3 candidates, the last 2 are correct. | passed | probe, self-tests, PlanSearch, DivSampling, sandbox, selection | 6 | A `write` call with the correct body |
| 5. A new file. Each candidate crashes. 3 candidates. | failed | The same, then PR-CoT; the Refinement Loop was skipped; fallback | 15 | The reply of the model |
| 6. A reply that reads a file | V3 not used | — | 0 | The reply of the model |

One more check: a file body that differs from the known file in one line became the call `edit` with that line as the old text, and the call passed each gate.
Without the neutral score, `V3PipelineService.run` raised `LensUnavailable: lens_unreachable` at the first score.

## 4. What the results mean

- [MEASURED] The data of a turn go through the real V3 stages and come out as a valid tool call. The scope change is a connection, not a new pipeline.
- [MEASURED] Seven defects are in the way (Part 4, section 4.3 lists each with its change): no input for the first reply, no early exit, no candidates without the lens, "passed" with the old file, the model calls of a failed run, the budget check, the chat markers in each prompt.
- [INFERENCE] 15 model calls for one failed write are more than the request deadline of 240 seconds on the reference GPU. The deadline check before each model call is thus a condition of the connection.

## 5. Limits

- The model is scripted. The test shows the path of the data. It does not show a gain, and it does not show the quality of a candidate.
- The sandbox runs Python only, with no project files. The test did not run the import comparison of V3.
- The test has one transcript and two small files. It did not test a reply with several write calls: such a reply does not go through V3 in this prototype.
- The time of a stage was not measured: no engine ran.
- The test did not use the HTTP route `/v3/generate`. It calls the Python class.
- The test has one request. It did not test a turn with several requests (a failed result of the client, then the next stage). V3 has no input for a start stage yet.

## 6. The next test

In a GPU booking on the dev server: one write turn of each pilot task goes through V3 with the real model. The record gives the stages, the model calls and the seconds of each turn.
