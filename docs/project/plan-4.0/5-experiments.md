# Part 5: The experiments

Read [README.md](README.md) first. It defines the terms and the evidence labels.

This part has three kinds of content:

- the tests that the author ran outside ATLAS (sections 5.2 and 5.3);
- the experiments of Phase 0, which decide if the product is built (sections 5.4 and 5.5);
- the experiments for the research items and the engine (sections 5.6 and 5.7).

---

## 5.1 The rules for each experiment

1. Each experiment has a question, and a decision that depends on the answer.
2. The decision rule is written before the run. This part holds the rules.
3. Each experiment has a baseline that costs nothing, measured in the same run.
4. Each experiment has a stop rule. No experiment has a tuning loop without an end.
5. A failed run is an observation, not a cause. A person or agent reads the record of each failed run and puts it in one of three groups:
   - a confirmed defect of the system (protocol, parsing, timeout, prototype);
   - a wrong model output with the correct facts in the prompt;
   - not decidable from the record.
6. No report gives "the model is too small" as a cause without an experiment that separates it from the system defects.
7. Each use of the GPU of the ATLAS dev server has a booking.
8. Each result is a file in the repository, with the raw records and the script that makes the tables.
9. The run harness and the grader are product code: reviewed, merged and with a self-test (Part 8, work item 0.0). A defect in them makes each result wrong.
   The prototype endpoint is throwaway code. The plan checks it with the acceptance check of P0-5.

## 5.2 Tests that the author ran

All tests ran on a Mac with OpenCode 2.2.7 and a separate client configuration. The owner's own OpenCode configuration was not used and not changed.
The scripts are throwaway code. They are not in this plan folder.

### E1: the request of a real client

**Question.** What does OpenCode send to a custom endpoint?

**Method.** A recording endpoint with a scripted model answer. One OpenCode run on a small task.

**Result.** [MEASURED] Part 1, section 1.3 has the table: Chat Completions with a stream, a session header on each request, a title side call, 23,239 characters of system prompt and 14,042 characters of tool definitions.

**Limits.** One client version. The system prompt size depends on the user: 15,251 of the characters are the list of this user's installed skills.

### E1b: the patience of a real client

**Question.** Does OpenCode stop a turn that takes 10 minutes?

**Method.** The endpoint sent the response headers at once and then waited 600 seconds before the first content. Three variants: no data, a comment line each 15 seconds, a `reasoning_content` chunk each 15 seconds.

**Result.** [MEASURED] In each variant OpenCode completed normally after 603 seconds, with no repeat of the request.

**Limits.** One client. The source code of Crush and Qwen Code shows stricter rules (Part 1, section 1.4). No tier-2 client ran.

### E2: the self-check of the prototype

**Question.** Do the three mechanism ideas work as code against the recorded request?

**Method.** A prototype endpoint of 335 lines with three switches: the short tool view, the plain-text body channel, and the compiled prompt. A self-check with assertions on its pure functions.

**Result.** [MEASURED] The self-check passes. The short tool view makes 1,698 characters from the 14,042 characters of the client's tool definitions.

**Limits.** A self-check shows that the code does what its author meant. It does not show an effect on a model.

### E3: two tasks in one session

**Question.** Can ATLAS find the start of each task in the transcript that the client sends?

**Method.** OpenCode 2.2.7 against the mock endpoint, on a CPU. One `opencode run` with the message "Say hello.". Then one more run with `--continue` and a second message. The endpoint recorded each request.

**Result.** [MEASURED] Three requests came. Request 1 was the title call, with no tools. Request 2 had 12 tools and the rows `system` and `user`.
Request 3 had 12 tools and the rows `system`, `user` (message 1), `assistant` (the reply), `user` (message 2). No second title call came.
The header `x-opencode-session` had the same value in the three requests.
So each typed message is one `user` row, and the client sends the complete session again. ATLAS can derive the task boundary by rule (Part 3b, section 3b.4).

**Limits.** One session, two tasks, text only, no tool call, the `run` mode and not the full-screen mode.
The test saw no `user` row that the client wrote itself. P0-1 records such rows.

### E4: the API key of a client

**Question.** Does a client send an API key to the endpoint, and what does the user see when the key is wrong?
Part 2a needs the answer: the command `atlas serve` prints a key, and the endpoint checks it on each request.

**Method.** OpenCode 2.2.7 against the mock endpoint, on a CPU, on 2026-11-17. The mock endpoint got an optional necessary key.
Five runs of `opencode run` with the message "Say hello.", each with its own configuration: the correct key as text, as `{env:NAME}` and as `{file:<path>}`, a wrong key, no key.
The error text of the mock endpoint is a text of our own, not the usual text of another service.

**Result.** [MEASURED]

| Configuration | Header `Authorization` on each POST request | Result for the user |
|---|---|---|
| The correct key as text | `Bearer` and the key | The reply. |
| The correct key as `{env:NAME}` | `Bearer` and the key | The reply. |
| The correct key as `{file:<path>}` | `Bearer` and the key | The reply. |
| A wrong key | A header that is not the correct one | "Error: The API key is missing or wrong. Run `atlas key` to see the key." after about 1 second. Exit code 1. |
| No key | No header | The same error, after about 1 second. Exit code 1. |

- The title call has the key also.
- With the status 401, the client shows the message text of the endpoint, and it does not try again.
- The first run in a new data directory had 13 tools. Each other run had 12. The added tool was `experimental_image_generate`. The cause is not established.
  So the tool list of one client version is not constant.

**Limits.** One client, the `run` mode, a mock endpoint. The key file had no line end. The author saw the time of about 1 second, and the script does not record it.
The mock endpoint checks the key only on a POST request. The experiment has a question and no pass rule. `research/scripts/client-harness/e4_api_key.sh` runs the test, and `proxy.py` in that folder is the mock endpoint.
The first run had four configurations and the usual error text of another service. The second run, after a review, gave the same results and the two new facts.

## 5.3 The pilot with the real model

**Question.** Does the full chain work with the real default model: OpenCode, an endpoint between, stock `llama-server`, Gemma 4 12B? What do the first requests cost?

**Method.** OpenCode 2.2.7 with a separate configuration. The prototype of E2 between the client and the engine. `llama-server` build 8680 (commit `15f786e65`) on a Mac with Metal.
The model file `gemma-4-12b-it-Q4_K_M.gguf`, a window of 32,768 tokens, one slot. The plan was 16 runs: 4 small tasks in 4 conditions (bare, short tool view, body channel, compiled prompt).

**What ran.** One run of 16: the bare condition on the task `sort`. It made 4 requests in 252 seconds. Then the Mac ran short of memory, and the pilot stopped.
The other 15 runs need the reference GPU. Each use of that GPU needs a booking, and the author had none. Since 2026-11-12 the author can make the bookings. The owner ordered them on 2026-11-11, with one booking on the dev server. The same booking holds the first step of P0-6. They did not run yet.

**Result.** Each line is [MEASURED], from one run.

| Observation | Value | What the plan does with it |
|---|---|---|
| The stock engine parsed the tool calls of Gemma 4 | 2 of 2 calls valid | The default image can try stock llama.cpp (Part 4, section 4.4). The pin of ATLAS is a different commit and was not checked. |
| Prompt tokens of the first work request | 8,680 | The system prompt and the tool definitions of the client take about a quarter of a window before the task starts. |
| The title side call | 515 prompt tokens, 866 generated tokens, 91 seconds | A side call is not small on a slow machine. It gets its own slot. |
| Cache after the title call, with one slot | 0 of 8,680 tokens reused | Two slots are the default (section 5.4 and Part 3, section 3.15). P0-6 measures this on the reference GPU. |
| Cache on later requests | 8,683 of 9,037 and 9,040 of 9,087 tokens reused | The cache works when the start of the prompt does not change. |
| The client sent `reasoning_content` back, with the status lines of the endpoint in it | Seen in each later request | The endpoint removes its own status lines from the history (Part 3, section 3.12, rule 8). |
| The text of a write result | `Created file successfully: <path>` | A first sample for P0-1. |
| Speed on the Mac | 5 to 11 tokens for each second | Not the reference hardware. No time number of this run enters the plan. |

**The failed check.** The run did not pass its hidden check. The file was correct, but the client wrote it into the folder of the scripts, not into the task folder.
This is a defect of the pilot harness, not an output of the model. Hypothesis, not tested: the harness did not set `PWD` for the client. Work item 0.0 has a self-test for this case.

**Limits.** One run, one task, one condition. The pilot gives no data about the short tool view, the body channel or the compiled prompt with a real model.
It gives no delivery rate. It shows only that the chain works and what the first requests cost.

**More observations of the real chain, from the pilot test of the verifier (2026-11-14).** Part 3c, section 3c.7 has that test.
The chain was OpenCode 2.2.7, a recording endpoint, `llama-server` with 4 slots on the dev server (with a booking) and Gemma 4 12B. Each line is [MEASURED].

| Observation | Value | What the plan does with it |
|---|---|---|
| The thinking text of the model and the output limit of the client (4,096 tokens) | 2 of the first 3 answers of one session were thinking text only. Each one was cut at the limit. | The pilot turned the thinking text off. OPEN: the default for the thinking text of this model. |
| The client's own compaction | One request had 18,474 tokens. The client then asked the model for a summary, and it replaced the old steps with the summary. | This agrees with Part 3, section 3.4: the endpoint keeps the request and the steps itself. P0-7 measures the limit that starts the compaction. |
| The order of the arguments in a `write` call | The model wrote "content" before "path". The limit cut 2 calls, and call 3 had no path. | A first sample for P0-3. |
| Turns with no answer of the model | 22 of 84 turns: 20 at the time limit of 900 seconds, and 2 with an error of the client. | The three lines below describe these turns. |
| Answers cut at the output limit | 15 of the 22 turns with no answer had one or more: 24 cut answers. 2 of the 62 turns with an answer had one. | The entry rule of the body channel names this defect (P0-3). |
| Tool errors | 18 of the 22 turns with no answer had one or more: 51 errors. 14 of the 62 turns with an answer had one or more: 21 errors. | P0-1 and P0-3. |
| Generated tokens in one turn | A median of 11,044 in the turns with no answer. A median of 1,254 in the turns with an answer. | A turn with no answer generates about 9 times as much. |
| The time of one self-check, with 4 reads at the same time | 1.3 seconds at 500 tokens. About 3 seconds at 2,000 tokens. | Part 3c, section 3c.2. |

The owner's reading (2026-11-15): these turns failed because of the speed and the limits of the pilot. Larger limits give fewer of them.
The counts agree with this reading. The configuration of the pilot set the output limit (4,096 tokens) and the window (32,768 tokens).
One cut answer is up to 4,096 tokens. That is about 5 minutes at the speed of this run.
No test of this point is planned. The next run uses larger limits.

**Limits of these observations.** 4 sessions ran at the same time on one card. A turn got about 12 generated tokens for each second.
So the number of turns with no answer is not a number for one user. One model. Small puzzle tasks in Python.

## 5.4 The experiments of Phase 0

**The setup for all of them.**

- A throwaway prototype endpoint with a switch for each mechanism. It is never merged. The run harness and the grader are merged (rule 9 of section 5.1).
- OpenCode at one pinned version, with a separate configuration.
- The default model on the reference GPU, with stock `llama-server` and the release flags. The steering vector is off.
- The development split: about 24 tasks in three strata (Part 7, sections 7.4 and 7.5).
- Each run in a new container with a new workspace and no network. Hidden tests grade each run.

**The slots and the window.** Each arm runs the engine with two slots and a window of 32,768 tokens for each slot.
The work requests use one slot. The side calls of the client, such as the title call, use the other slot.
[MEASURED] With one slot, a title call made the next work request evaluate all 8,680 prompt tokens again (section 5.3).
The registration of the proof run uses the same two numbers (Part 7, section 7.3).

**The three arms** (from `research/01-context-management.md`):

| Arm | What stands between the client and the engine |
|---|---|
| A | Nothing. The client uses its own compaction. |
| B | Masking of old tool output, the form gate and the repair. This is Level 1. |
| C | Arm B, and the ledger with the compiled prompt: the "Layer 1" form of experiment C1, with the work state. The model sees the client's own tool definitions. |

Arm C is the primary arm. This plan registers it here, before any run.
Arm C keeps the last 3 steps complete (K = 3) and holds the prompt below 16,384 tokens, which is half of the slot window. P0-4 tests other values later.
In this part, "K" has this one meaning: the number of recent steps that stay complete.

An earlier draft had an arm D (arm C without the plan element) and put the short tool view into arm C.
The gap review showed that arm C then changed three things at one time, and that arm D was too small to show a result (`research/07-gap-review.md`, findings 1 and 5).
The short tool view is now only in P0-2. The plan element is now a mechanism test of Phase 3 (Part 8).

### P0-1: the result formats of the client

**Question.** How does OpenCode write the result of a read, an edit and a shell command? Can a rule get the path, the success and the error form from it?
Can a rule tell which shell command is a test run? Can a rule tell from the transcript if an edit will apply?

**Method.** Take the tool results from the calibration runs of arm A. Write the parsers of the client profile. Label 150 results by hand. Compare.
After the first runs of P0-5, label 50 results of arm B in the same way. Arm B changes calls by repair, so its results can differ.
For each edit call in the sample, the rule predicts "applies" or "does not apply" before it reads the client's result. Compare the prediction with the result.

**Decision rule.**

- The parsers must be correct on 98 % or more of the 200 results for the path and for success or failure.
  If not, the ledger fields that need the failed parser leave the design, and the gates that read them stay at Level 1.
- The rule for test commands must be correct on 95 % or more of the shell results. If not, the completion note does not name tests.
- The rule for the outcome of a test run (pass or fail, from the result text) must be correct on 95 % or more of the test runs. If not, the work state gives the result text of a command with no "passed" and no "failed" (Part 3a, section 3a.5).
- P0-1 also counts the replies that hold more than one tool call. The count sets the priority of rule 7 of Part 3a, section 3a.4.
- P0-1 also records each `user` row that the user did not type, for the task boundary rule (Part 3b, section 3b.4).
- P0-1 also records if an edit result holds errors of the language server. Such errors are a check that the client starts with each edit (Part 3a, section 3a.5).
- The prediction for edits must agree with the client's result in 98 % or more of the edit calls. If not, the apply gate is not built.
  In each case the apply gate never blocks a call. It only gives the model the reason before the repair (Part 3, section 3.10).

**Needs.** No GPU time of its own.

### P0-2: the short tool view

**Question.** Does a short tool view do harm? Can a tool be hidden without harm?

**Method.** Three variants on 12 tasks with 2 seeds: the client's own tool definitions; the short view of all tools; the short view with the tools hidden that no task of the split needs.

**Measures.** Invalid tool calls, calls to a tool that does not exist, delivered runs, prompt tokens, wall time.

**Decision rule.** This experiment is a harm screen. Keep the short view if the invalid calls do not increase and the delivered runs do not decrease by 3 or more runs of 24.
[INFERENCE] A difference of 1 or 2 runs of 24 is inside the noise between seeds. The value that this experiment can show is the decrease in prompt tokens. It cannot show a gain in delivered runs.
Keep the hiding only if no run fails because a tool was missing. A hidden tool that the model asks for by name counts as such a failure.

**Needs.** About 14 GPU hours.

### P0-3: the plain-text body channel

**Question.** Does the default model damage file content when it writes the content as a JSON string?

**Method, step 1 (no new runs).** In the arm A records, count the write and edit calls with one of these defects: invalid JSON, a reply cut by the length limit, or content with wrong escapes.

**Decision rule, step 1.** If fewer than 2 % of the write and edit calls have a defect, the channel is not built. The experiment ends.

**Method, step 2.** Run the channel as one more variant on the tasks where the defects occurred.

**Decision rule, step 2.** Keep the channel if the defect rate decreases by half or more and no new failure kind appears.
[MEASURED] The prototype has one known defect of this kind: its fence does not adapt when the file content has a fence of its own. The product version must use a fence that the content cannot contain.

**Needs.** Step 2 needs about 6 GPU hours.

### P0-4: K and the token budget

**Question.** How many recent steps must stay complete (K), and how large must the prompt budget be?

**Method.** Six cells, registered before the run: K of 3, 5 and 10, each with a budget of 16,384 and of 24,576 tokens. The tasks are the medium and long strata, with 2 seeds.

**Measures.** Repeated reads of one file, repeated identical calls, delivered runs, wall time.

**Decision rule.** Take the smallest K and the smallest budget for which the repeated reads for each task are not higher than in the largest cell.
The six cells are the full search. A seventh cell needs a written reason.

**Needs.** About 20 GPU hours. This experiment runs only if the product builds the ledger after Gate G0.

### P0-5: the three arms

**Question.** Does the managed context help, and which part of it?

**Method.** Arms A, B and C on the 24 tasks of the development split, with 3 seeds: 216 runs.
Arm A runs again here with new seeds. The calibration runs of arm A selected the tasks, so they cannot also be the comparison.

**The acceptance check of the prototype.** P0-5 starts only after this check.

1. Replay 20 recorded sessions of the calibration through the code of arm C, without the model.
2. For each session, a person compares the ledger at three turns with the transcript. The check passes with no wrong fact and no missing fact of the registered field list.
3. A second reviewer reads the parser of the ledger.

**Measures for each run.** Delivered or not, the share of hidden checks that pass, turns, repeated identical tool calls, repeated file reads, regressions (a check that passed and then failed), prompt tokens for each turn, wall time, false completion.
False completion is graded on the reply of the model before ATLAS adds a note. The report also gives the false-alarm rate of the completion note: the share of delivered runs where the note said "not verified".

**The falsifiers.** Each one is a result that changes the design. "By task" means: calculate the measure for each task over its seeds, then compare the arms on the same tasks.

| # | Result | Consequence |
|---|---|---|
| F1 | On the 16 medium and long tasks, arm C does not deliver more runs than arm B. | Release 4.0 ships Level 1. The ledger and the compiled prompt are not built in 4.0. They can come back one time, as a mechanism test of Phase 3. |
| F2 | On the 8 short tasks, arm C delivers 3 or more runs fewer than arm A (of 24). | The compiled prompt starts only above a length threshold. |
| F3 | By task, the sum of repeated reads, repeated failed actions and regressions is higher in arm C than in arm A (the test of section 5.5, level 0.10). | The ledger loses facts. Find the missing field, repair it one time, and run the repair round. If F3 still holds, F1's consequence applies. |
| F4 | Moved to Phase 3: the ledger with and without the plan element. | The plan element leaves the ledger if it shows no gain. |
| F5 | Two persons label each failed run of the long stratum. They do not see the arm. In each arm, 60 % or more of these runs have the label "failed at the same kind of step, with the correct facts in the prompt" from both persons. | The context is not the active limit. Test the tool protocol, the parsing and the verification next. Make no capability statement before those tests. |
| F6 | The median wall time for each turn is higher in arm C than in arm A. | Repair the layout of the compiled prompt (the stable part first) in the repair round. P0-6 has the rule for a second failure. |

**Needs.** About 43 GPU hours.

### P0-6: the prompt cache, the slots and the attention flag

**Question.** What does one turn cost in time, with the growing transcript, with the masked transcript and with the compiled prompt?

**Method.** Replay ten recorded sessions against the engine in the three forms: as the client sent them (arm A), with masking (arm B), and as the compiled prompt (arm C).
The compiled form writes old tool calls as Part 3, section 3.8 defines them.
Read the prompt-evaluation time, the generation time and the cached tokens for each turn.
Check that each side call goes to the second slot. Repeat with one slot. Repeat with `--swa-full`.
Read the free memory of the card with two slots of 32,768 tokens. Load a model of 0.8B and a model of 2B beside the main model, and read it again.
The numbers tell if a small decision model fits (Part 4, section 4.1, contender b).
Added on 2026-11-17: send one self-check (one token, with log-probabilities) between two requests of a session.
Read the evaluation time of the next request, with one slot and with two slots. This closes item 11 of Part 3c, section 3c.8.

**Decision rule.** At the median, the total time for each turn of the masked form and of the compiled form must not be higher than that of the growing transcript.
If a form fails, its layout changes: the stable text comes first and the changing text comes last. Then the replay runs one more time.
If the form fails again, the product uses it only above the transcript size at which it is faster. If the ten sessions show no such size, the form is not built in 4.0.

**The first step, in the calibration booking.** It needs about 20 minutes and no client. It sends the recorded first request of the example client to the engine.

1. The cold start: the time to the first token, and the prompt tokens for each second.
2. A warm turn: the same request with a changed end.
3. The title call with one slot and with two slots.
4. A saved slot state: the size of the file, and the read time against the evaluation time.
5. The layouts of Part 3b, section 3b.7: the recorded packets of one session in each layout, with the time for each turn.

The decision rule above applies to each layout. The layout with the best recall that passes the rule is the default.

**Needs.** About 3 GPU hours. No client and no tasks.

### P0-7: the client's own compaction

**Question.** Which context limit must the client configuration name, so that the client's compaction and ATLAS's context work do not fight?
What does the client do when the endpoint returns the engine's error for a prompt that is too long?

**Method.** A recording endpoint with a scripted model reports chosen `usage` numbers. Observe when OpenCode sends its summary request, and what the next request holds.
Then the endpoint returns the context error of the engine in the OpenAI form, five times in different sessions. Observe if OpenCode compacts and sends the request again.

**Decision rule.** The endpoint must recognize the summary request and the request after it in 20 of 20 forced cases.
If it cannot, a session that the client compacts runs at Level 1 from that turn on.
Level 0 returns the context error without a change (Part 3, section 3.7). If OpenCode does not recover in 5 of 5 cases, the user guide states this limit of Level 0.

**Needs.** No GPU. This experiment can run on any machine.

## 5.5 The gate of Phase 0 (Gate G0)

**Order of the runs, and the GPU time.**

| Step | Content | GPU hours (estimate) |
|---|---|---|
| 1 | Calibration: arm A on about 30 candidate tasks, 2 seeds. Gives the development split, the data for P0-1 and step 1 of P0-3. P0-6 runs in the same booking. | 13 |
| 2 | P0-5, the three arms. | 43 |
| 3 | P0-2 and P0-4, only after Gate G0 gives GO or NO DIFFERENCE. P0-3 step 2, only if step 1 shows the need. | 0 to 40 |
| 4 | One repair round (see below). | 0 or 43 |
| | **Total** | **about 55 to 140** |

[INFERENCE] The estimate uses a median of 12 minutes for a run. The calibration gives the real number.
[RECORD] The ATLAS booking windows of today are one to two hours each night. Phase 0 thus needs more card time than those windows give. Decision D3 (Part 7, section 7.8) covers the GPU time of the full plan.

**The repair round.** After step 2, each failed run of each arm is put in one of the three groups of section 5.1.
If a failed run shows a confirmed defect of the prototype, the defect is repaired. Then all three arms run one more time, with new seeds.
The gate then uses only the runs of the repair round. There is no second repair round.
An earlier draft ran only the ATLAS arms again. That gave the ATLAS arms one more chance than arm A (`research/07-gap-review.md`, finding 1).

**The test.** For each task, calculate the share of delivered runs of an arm over its 3 seeds. For each task, subtract the share of arm A.
The test is a paired permutation test on these 24 differences: it changes the sign of each difference at random. It is one-sided, at level 0.10.
"Above arm A" and "below arm A" in the gate rule mean a result of this test.

**The gate rule.**

| Result | Condition |
|---|---|
| **GO** | Arm C is above arm A. |
| **STOP** | Arm B and arm C are both below arm A. |
| **NO DIFFERENCE** | All other results. |

The strata and the turn measures do not change the gate result. An earlier draft let them do so.
The gap review showed that a stratum of 16 runs is inside the noise, and that two turn measures improve by construction, because a gate removes the counted event.
The report gives three turn measures by task, which no gate changes by construction: repeated identical calls, repeated file reads and regressions.

**How often this rule is wrong.** [MEASURED] A simulation of this rule gave the rates below (4,000 simulated experiments for each line; arm A delivers about 40 %; the tasks differ in difficulty).
The script is `research/scripts/g0sim2.py`.

| True effect of arm C | GO | STOP | NO DIFFERENCE |
|---|---|---|---|
| None | 0.08 | 0.02 | 0.90 |
| A gain of 10 points | 0.37 | 0.00 | 0.63 |
| A gain of 20 points | 0.79 | 0.00 | 0.21 |
| A loss of 10 points (both ATLAS arms) | 0.00 | 0.21 | 0.79 |

What this means:

- Phase 0 is a screen. It is not a proof. The proof run of Part 7 is the proof.
- Phase 0 finds a gain of 20 points in about 4 of 5 cases. It finds a gain of 10 points in about 4 of 10 cases.
- A GO is wrong in about 1 of 12 cases when the endpoint has no effect. With a repair round there are two looks, so this rate can be near 1 of 7. [INFERENCE]
- NO DIFFERENCE is the most probable result for a true gain of 10 points. Thus NO DIFFERENCE does not show that the endpoint has no effect.
  Part 8, section 8.3 tells what the factory does in that case. It does not wait for the owner.
- With 36 tasks and 3 seeds (324 runs, about 65 GPU hours), the rule finds a gain of 10 points in about 1 of 2 cases and a gain of 20 points in 9 of 10. The owner can choose this size with decision D3.

**What the Phase 0 report holds.**

1. The table of the three arms with each measure, for all tasks and for each stratum. The strata are description only.
2. Each falsifier, with "holds" or "does not hold" and the numbers.
3. For each mechanism: build, do not build, or build with a condition.
4. Each failed run with its group.
5. The gate result, with the differences for each task and the result of the test. With STOP, the recommendation among the owner's options of Part 8, section 8.3, with the evidence.

## 5.6 The experiments of the verifier track

Part 4, section 4.1 has the reasons and the rule of the verifier track. The lens left the bench on 2026-11-11. The Geometric Lens is removed. It has no return path. `research/04-lens-and-v3-audit.md` has the eight defects of the old evaluation.

### L1: is the current lens better than a length baseline?

**Data.** The stored candidate vectors with their pass or fail labels and their task ids. [RECORD] The audit gives two counts for the default model: 287 samples for one lens part and 314 for the other (`research/04-lens-and-v3-audit.md`).
The first look of 2026-11-11 confirmed that the vectors are stored with task ids (see the result below).

**Method.** A split by task in five folds. Each fitted step (the projection, the classifier, the early stop) uses only the training folds. Bootstrap the AUC by task.
Baselines in the same folds: a random score, and a logistic regression on the length only.

**Decision rule.**

| Result | Consequence |
|---|---|
| The interval of "lens minus length baseline" is above zero. | The lens stays a contender. The verifier bench (L3) decides its future. |
| The interval includes zero and is narrow (the upper end is below 0.05). | The current lens is archived. L3 can still test the two probe arms. |
| The interval is wide. | Not decidable with the stored data. The lens stays out of the product. L3 decides. |

**Needs.** CPU only, if the vectors are stored.

**Result of the first look (2026-11-11).** [MEASURED] The vectors are stored, with task ids, for 314 tasks with one candidate each. The stored lens score is 0.0 for each one.
So the test used a new linear probe on the stored vectors, not the shipped C(x). The script is `research/scripts/lens_first_look.py`.
The probe gave an AUROC of 0.733, and the length alone gave 0.707. The interval of "probe minus free baseline" is −0.032 to +0.100.
By the third row of the rule: not decidable with the stored data. Part 4, section 4.1 has the full table.

**Result of the control (2026-11-11).** [MEASURED] The words of the program text gave an AUROC of 0.733 with no hidden state. All free features gave 0.743.
The probe added −0.050 to +0.039 to the free features. The script is `research/scripts/lens_task_control.py`.
By the owner's rule, the lens is sunset from release 4.0 (Part 4, section 4.1). L3 has no lens arm. The Geometric Lens is removed. It has no return path.

### L2: does the veto need the lens?

**Status: does not run.** The lens is sunset (Part 4, section 4.1), so the endpoint uses the text check.

**The replay of the text check** takes the place of L2. **The replay is done** (`research/14-loop-text-check-replay.md`).
Data: the 1,180 recorded streams of #261 were not found. The replay used 2,145 streams of 8 older runs (15 and 16 September 2026), with 66 loops.
The text check (compression ratio and repeated word sequences) was set to a false-alarm rate of 1 % or lower on four runs.
[MEASURED] On the other four runs, the check found 24 of 26 loops, with 7 false alarms in 1,023 streams with no loop (0.68 %).
[MEASURED] It fired a median of 169 tokens after the start of the loop. The detector of that time cut after a median of 667 tokens.
[MEASURED] The test is weak: on the 215 test streams with a text that is not in the fit runs, the rate of false alarms was 2.36 %. The check did not find loops with a long period.
The result is a stated property of the loop detector, not a gate.

**Needs.** CPU only.

### L3: the verifier bench

**Changed on 2026-11-17** (the second review). The bench has one candidate for the product: the turn verifier of Part 3c.
The turn verifier is the checked facts, then the self-check of the main model. The records of the earlier design are in Part 3c, section 3c.7.

**Timing.** Phase 2, after Gate G0 gives GO or NO DIFFERENCE and after the test of Part 3c, section 3c.10. It needs no endpoint. Its result comes before the candidate step of Phase 3.

**Question.** Does p of the turn verifier do its jobs better than signals that cost nothing?
The jobs are the route, the selection and the end of a turn (Part 3c, section 3c.3).

**Data.** Set T3 of Part 3c, section 3c.5: the stored requests of the Phase 0 runs on the development split.
Each request has the label of the hidden check after that request (Part 8, item 0.0). The labels only test. No part is trained on them.
For the selection: the model makes 3 candidates for each stored write request. The harness applies each candidate to a copy of the work folder and runs the hidden check.
Each arm scores the same stored outputs. A new arm thus costs minutes, not a new generation run.
The transfer check uses set T4 (Part 3c, section 3c.5). The bench does not use LiveCodeBench (the owner's direction of 2026-11-16).

**Measures.** For the selection: the share of the gap between random and the oracle that an arm closes.
For the route and the end of a turn: the measures and the pass rule of Part 3c, section 3c.6, step B.
The report gives each AUROC two times: over all tasks, and inside one task. [LIT] The number over all tasks overstates the selection value (arXiv 2611.07876).
A control arm sees only the task text. An arm that is not above this control measures the difficulty of the task, not the output.

**Arms.**

| Arm | Signal |
|---|---|
| a | Random |
| b | Logistic regression on the length only |
| c | Mean token log-probability and entropy |
| d | The size of the behavior cluster of the candidate |
| h | The turn verifier: the checked facts, then the self-check (the candidate of the product) |
| k | GLiDE-0.4B with one output for each call (a possible input of the verifier only) |

Arms e, f and g were the lens arms. They left the bench on 2026-11-11.
Arm i (a small decision model with no training) left on 2026-11-17: step A put each ready model out (Part 3c, section 3c.6).
Arm j (a small decision model, trained on tasks of the split) left on 2026-11-17: no part is trained on benchmark runs (Part 3c, section 3c.9).

**Decision rule.** Arm h passes for the selection if it closes 25 % or more of the gap between random and the oracle above the best of arms b, c and d.
It must keep half of that on set T4. Arm h passes for the route and for the end of a turn by the rule of Part 3c, section 3c.6, step B.
Another arm that passes can enter only as an input of the verifier, with a decision of the owner.
If arm h does not pass, the factory stops the verifier work and reports to the owner. The plan has no second design for the end of a turn.

**Stop rule.** One run. No tuning loop after the result.

**Needs.** [INFERENCE] About 25 GPU hours on the dev server: 20 for the candidates and 5 for the scores. No arm is trained. Each arm works with a stock engine.
Each GPU use needs a booking (Part 7, section 7.8).

## 5.7 The other experiments

### E-1: the engine conformance and the pin decision

**Question.** Can the default image move to a new llama.cpp release?

**Method.** At the pin of today and at the candidate release, with the default model:

1. Replay 200 recorded OpenCode requests. Count the replies with a tool call that parses and matches the schema.
2. Replay five recorded sessions of ten turns or more. Read the cached tokens for each turn.
3. Check the context-window report, the stream form, and the start script with the removed flags.

Repeat steps 1 and 2 for each other model that enters a run.

**Decision rule.** Move the pin if the parse rate is not lower, the cache reuse is not lower, and step 3 passes.

**Stop rule.** If the candidate fails, test one other release. If that fails too, stay at the pin and write the defect down.

**Needs.** About 3 GPU hours. It is the gate of work item 1.8 (Part 8, section 8.8).

### S1: the steering vector under a real client

**Question.** Does the steering vector change the result when the client is OpenCode?

**Method.** Arm A with the vector on and off, on 12 tasks of the development split.

**Decision rule.** The vector returns to the plan only if "on" delivers 3 or more runs above "off" and no stratum is worse.
In each other case the vector and its build code are archived.

**Needs.** About 5 GPU hours. The decision for release 4.0 (off) does not wait for S1.

### V1: more than one candidate on a write turn

**Timing.** Phase 3, as the mechanism test of the candidate step (Part 3a, section 3a.4). It runs after the verifier bench. The turn verifier selects the candidate (Part 3a, section 3a.4, rule 4).

**Question.** How many more tasks does the V3 pipeline deliver than one candidate with repair, at equal wall time? Which stage gives the gain?
V3 makes more candidates when p of candidate 1 is below the deliver threshold. It delivers the candidate with the highest p (Part 3c, section 3c.3).
V1 also measures the share of answers that leave by the early exit, and it records relatedness and agreement as possible inputs.
The record also gives the deliveries of each turn, for the stop rule of Part 4, section 4.3. Each stage has a flag (Part 4, section 4.3).
**Before V1, with no GPU:** the flow test with a scripted model (`research/11-v3-turn-flow-test.md`). It ran on 2026-11-11 and it runs in CI after item 2.13.
**With the first GPU booking after the pilot:** one write turn of each pilot task goes through V3 with the real model.
The product runs no trial of candidate 2 or 3 (Part 3a, section 3a.4, rule 6).

**Method.** The rule for each mechanism of Phase 3 (Part 8, section 8.2): one new arm of 72 runs. The record gives three numbers:
how often the step fired, which source decided the rank, and how often candidate 1 failed its check and candidate 2 or 3 passed.
The record also gives, for each delivered task, the stage that made the delivered candidate, and the model calls and the seconds of each stage.
A stage whose share is not clear from this record gets one more arm with its flag off. Such an arm runs on the dev server.
The third number is an offline number: the benchmark harness applies each stored candidate to a copy of the workspace and runs the check. The product does not do this.

**Decision rule.** Part 4, section 4.3: V3 stays. The numbers set the default position of each stage flag, and the signals of the difficulty route.
A stage with no gain after its repair goes to the owner with the numbers.
The trial by the client is LATER. It gets a plan only if candidate 2 or 3 passed in 1 of 10 cases or more.

### C1: does the request packet hold what the turn needs?

**Question.** Does the context method of Part 3b give each turn the earlier facts that it needs, inside the cap of 8,096 tokens?

**Step 1: a replay on a CPU** (no GPU, no model). The method is in `research/09-context-recall-replay.md`.
A need is a name that the model used in a tool call, and that occurs earlier in the transcript. A need is found if the name is in the packet that ATLAS builds before that output.

- **The first replay is done** (2026-11-11). The data: the stored OpenCode sessions of the owner's personal model, read with the owner's permission.
  [MEASURED] The full method found 99.1 % of 450 names. For 91 of 92 outputs, the packet held each name. The turn scope alone found 74.2 %. The median packet had 6,698 tokens.
- **The capped replay is done** (2026-11-11, `research/10-cap-and-controls.md`). The owner set a cap of 8,096 tokens for the parts of the packet that ATLAS builds.
  [MEASURED] With the cap, the method found 98.0 % of the names, and each of the 92 packets was at or below the cap. Without the cap, 53 of 92 packets were at or below it.
  The author changed the method for the cap: regions of 20 lines, the path prior, and an order for the room. One fix round after that gave no gain. The method is frozen.
- **This result is a fit, not a test.** The author changed four rules after reading the misses. The data are 5 short sessions of one user, and one session gave 359 of the 450 names.
- **The next replay is the test.** It uses new sessions, and the method does not change before the count.
  The sources: new sessions of the owner's personal model from his normal use of OpenCode, the sessions of the Phase 0 runs, and the session scripts.
  The owner's reply of 2026-11-11 excludes the stored Qwen3 14B sessions. The minimum: 10 sessions with 3 or more tasks, and 500 needs.
- The next replay also counts the needs with no name: a rule, an intent, a link by paraphrase. A person labels them in 40 tasks or more.
- The arms: the turn scope; the full method with the text match; that with the typed match; that with the graph step; a reference arm with static embeddings; the control with the rank only.

**Decision rule of step 1** (written before the next replay).

- Pass: the method finds 97 % or more of the names, 95 % or more of the packets are at or below the cap of 8,096 tokens, and no packet holds a region of a superseded item.
- The typed match and the graph step: each one is built only if it adds 1 point or more of found names, or finds 1 of 4 or more of the needs with no name.
- The embeddings arm is a reference only. If it finds 1 of 4 or more of the needs with no name that the method misses, the owner gets a new decision. The owner wants no second model.
- Below 97 %: the misses decide the change.

**Stop rule.** Two rounds of rule changes. Each round is tested on sessions that no earlier round used.
After that, the method keeps its form, and the plan states the measured share as a limit of the product.

**What the replay cannot show.** The model of the stored sessions had the full transcript. The replay does not show what a model does with the packet.
It also cannot test layer 3, because a need is by definition a name that the model wrote. Step 2 measures both.

**Step 2: one run with a model** (Phase 3). 12 session scripts of the development split, 3 seeds, 3 arms of 36 runs each:

| Arm | Earlier turns and tasks in the prompt |
|---|---|
| Off | As Level 1: each user message, and one line for each old tool result. |
| Layer 1 | Session rules, session map, state table and file copies. No rank. |
| Full method | Layer 1, the rank of regions, and recall on a miss. |

The primary measure is the share of delivered tasks inside the scripts.
The record also gives: the misses of each turn, how often a failed call came after a miss, and how often the model read a file again that the packet held.
A fourth arm with the full transcript runs only if "Full method" is not above "Layer 1". It uses the sessions that fit the context window. It tells if more context can help at all.

**Decision rule of step 2.** The Phase 3 rule (Part 8, section 8.2). "Full method" must beat "Layer 1", or the rank is deleted and the index serves layer 3 only.
"Layer 1" must not be below "Off", or the state table and the file copies are deleted and Level 2 keeps masking.

**Needs.** [INFERENCE] About 35 to 70 GPU hours for the 3 arms, if a session script takes 20 to 40 minutes. The fourth arm: 12 to 24 hours more. Step 2 does not start before step 1 passes.
In P0-5, arm C uses the "Layer 1" form, with the work state (Part 3a, section 3a.5). The 4 session scripts of the development split thus give a first look before Gate G0.

### R1: does a drift event predict a failure?

**Question.** Is relatedness (Part 3b, section 3b.8) a useful signal for the direction of the work?

**Method.** A replay on a CPU, on the run records of Phase 0 (P0-5, 216 runs). The replay gives each tool call its class and finds each drift event:
3 turns in sequence with only `new` targets. It compares the delivery of the runs with a drift event against the runs without one. It also counts the drift events in delivered runs (false alarms).

**Decision rule.** The corrective line after a drift event gets a mechanism test in Phase 3 only if two conditions are true:
the runs with a drift event deliver less (the lower bound of the difference is above zero at level 0.10), and 10 % or more of the failed runs have a drift event.
In each other case, the drift event stays a count in the event log, and no code acts on it.

**Limit.** The replay shows a relation, not a cause. A hard task can cause the drift and the failure. So R1 only decides if the Phase 3 test is worth its GPU time.
The use of relatedness as a rank among candidates has no test of its own. The record of V1 tells how often it decided.

**Needs.** No GPU.

## 5.8 All experiments in one table

| Id | Phase | Needs the GPU | Decides |
|---|---|---|---|
| E1, E1b, E2, E3, E4 | Done | No | The client facts of Part 1. E3: the task boundary. E4: the API key (Part 2a). |
| Pilot | 1 of 16 runs done | No (Mac). The other runs: in the calibration booking. | See section 5.3 |
| Calibration | 0 | 13 h | The development split |
| P0-1 | 0 | No | The ledger fields that come from tool results |
| P0-2 | 0 | 14 h, only after GO (the short tool view is a Level 2 mechanism) | The short tool view |
| P0-3 | 0 | 0 or 6 h | The plain-text body channel |
| P0-4 | 0 | 20 h, only after GO | K and the budget |
| P0-5 | 0 | 43 h, and 43 h more with a repair round | Gate G0 |
| P0-6 | 0 | 3 h, in the calibration booking | The layout of the compiled prompt, the flags, the slots |
| P0-7 | 0 | No | The context limit in the client configuration |
| E-1 | 1 | 3 h | The llama.cpp pin |
| L1 | Done (first look and control) | No | The probe is not above free text features. The lens is sunset. |
| L2 | Does not run. The replay of the text check is done (`research/14-loop-text-check-replay.md`). | No | The numbers of the loop detector |
| L3 (the verifier bench) | 2 | 25 h, on the dev server | If the turn verifier enters the product, or the factory stops and reports to the owner |
| S1 | Optional. Not needed for 4.0. | 5 h | The steering vector |
| Level 1 check | 2 | 14 to 29 h | Gate G2, line 5 |
| Mechanism tests | 3 | About 15 h for each mechanism | Which GATED mechanisms stay |
| Proof run | 4 | 160 to 240 h, and 40 h for the second model | The release claim |
| V1 and the work state | 3 | Two of the mechanism tests | The candidate step. The work state (Part 3a, section 3a.5). If the trial by the client gets a plan later. |
| C1, step 1 | First replay and capped replay done. The test replay: 0 to 2. | No | If the context method passes on new sessions. Which rank inputs are built. |
| C1, step 2 | 3 | 35 to 70 h, and 12 to 24 h for a fourth arm | If layer 1 and the rank stay |
| R1 | 1 | No | If the corrective drift line gets a test |

Part 7, section 7.8 has the GPU time of the full plan in one table.
