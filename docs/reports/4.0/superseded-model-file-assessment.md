# The results of the superseded model file: assessment

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-14. Work item GF-1060, a part of GF-1058 (#1549). Part 8, sections 8.2 and 8.9.
This report assesses each published result that used the superseded model file.
It names the mechanisms and the registered tests that must be validated again with the selected file.
This work used no graphics card, started no model and read no private row.
It read the reports and the code at commit `71871862ddebfc489d7dec2620fe0cedcc1b07cd` of the `dev` branch.

## Terms

- **Superseded file.** The model file `gemma-4-12b-it-Q4_K_M.gguf` of the repository `unsloth/gemma-4-12b-it-GGUF` at revision `9330eeb1288166a2113c65d3890de58804ec6c89`, uploaded on 2026-06-03.
  Its SHA-256 is `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`.
  It was the default model of the development server, and all earlier 4.0 reports used it ([model-file-selection.md](model-file-selection.md)).
- **Replacement file.** The file of the same name at revision `df47e33492b5a7385349287c7b54341faaab8e0c`, uploaded on 2026-06-04.
  Its SHA-256 is `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626`.
- **Selected file.** The file of the same name at revision `fc034cfff751157913579611efad8462ac1be606`, uploaded on 2026-07-17.
  Its SHA-256 is `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
  [model-file-selection.md](model-file-selection.md) selected it for the next registered tests.
- **Python write.** A tool call that writes a file with the suffix `.py`. A Python write "does not parse" when the Python parser refuses its text.
- **GPU hours.** The hours of one booked graphics card.
- **Bare engine.** The engine with no endpoint between it and the client. **Level 1** is the endpoint in front of the same engine.
- **Gate G2.** The gate at the end of Phase 2 (Part 8, section 8.2). It has five lines.
  Line 1: the tier-1 client completes the conformance tasks against the endpoint with the real model.
  Line 5: on the development split, Level 1 is not below the bare engine.
  Phase 3 adds each gated mechanism alone and measures it. Phase 3 starts only after Gate G2 passes.
- **H1 and H2.** Two hypotheses about a correct model file. The section [Hypotheses](#hypotheses) gives them.
- **The verdicts.**
  - **V:** the result stays valid without a new test. The row gives the reason.
  - **R:** a registered or planned test that runs anyway checks the result again. The row names the test.
  - **D:** the result is deferred to Phase 3 planning, because Gate G2 must pass first. The row gives the GPU hours of a repeat.
- **NI-1, NI-2 and NI-3.** The three new board items of GF-1058.
  - NI-1 is GF-1071: "Count the form errors and the output-limit ends of the three model files in the stored replay replies, at 0 GPU hours".
  - NI-2 is the item "Recount the scratch-check rule on records of the selected model file". It waits for GF-895. Its board number was not visible to this work.
  - NI-3 is GF-1073: "Move the nightly test on the development server to the selected model file, and keep that file in a lasting folder".
- **Phase 0 experiments.** The experiments of Phase 0, which Part 5 defines.
  P0-2 is the short tool view screen, P0-3 the write defect replay and P0-4 the test of K and the token budget.
  P0-5 is the first round, which gave the result of Gate G0. P0-6 is the prompt cache replay.
- **Gate G0 and Gate G1.** The gates at the end of Phase 0 and at the end of Phase 1 (Part 8, section 8.2).
- **L3.** The bench experiment of the turn verifier ([verifier-bench-registration.md](verifier-bench-registration.md)). Its step B failed on 2026-12-11.
- **C1.** The experiment of the context method. Step 1 applies text operations to recorded sessions. Step 2 gives the packets to a model.
- **The five registered tests.**
  - GF-895: the Level 1 check, [level-1-check.md](level-1-check.md). It supplies line 5 of Gate G2.
  - GF-1022: the live gain of the reasoning loop check, [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md).
  - GF-1044: the check of silent replies. It has no registration yet.
  - GF-893: the claim test of the turn verifier, [verifier-claim-test.md](verifier-claim-test.md).
  - GF-912: the reader test of the turn verifier, [verifier-reader-test.md](verifier-reader-test.md).

## Summary

- 41 published results used the superseded file. The verdicts are 19 V, 17 R and 5 D.
- The model fault adds 0 GPU hours before Gate G2. The tests that check the R rows run anyway.
- If Phase 3 planning reopens a decision, the repeats have a budget of 36.72 GPU hours.
  This budget is an estimate. A repeat that uses all its budget stops, and its result is then inconclusive.
- This change amends two registrations: [verifier-claim-test.md](verifier-claim-test.md) and [verifier-reader-test.md](verifier-reader-test.md).
- No row of this report decides an endpoint switch.

## The three files

| Files | Equal | Different | Source |
| --- | --- | --- | --- |
| Selected and replacement | The tensor data: 667 tensors, 7,106,037,248 bytes, data hash prefix `4eea3e34`. The tokenizer and the sampling defaults. | The chat template and the value of `gemma4.context_length`. Selected file: 18,924 bytes and 262,144. Replacement file: 17,466 bytes and 131,072. | [model-file-selection.md](model-file-selection.md) |
| Superseded and replacement | The metadata part, the first 15,822,752 bytes. It holds the tokenizer, the chat template, the sampling defaults and the description of each tensor. | The weight values. | [python-write-replay.md](python-write-replay.md) |

Thus the tokenizer is equal in all three files.
The superseded and the replacement file have the same chat template, with the SHA-256 prefix `36e3a42e`. The selected file has the template `845f1ee4`.
The superseded and the replacement file have the same tensor shapes, because the metadata part holds them.
The selected and the replacement file have the same tensor data.

The model file does not set the context of the engine. The compose file sets it.
`docker-compose.yml`, line 83, sets `CONTEXT_LENGTH`, and `services/inference/entrypoint-v3.1.sh`, line 227, gives it to the engine with `-c`.
Thus the different value of `gemma4.context_length` does not change the engine context.

## Observations

- The development server kept the superseded file. The publisher replaced it after about 8 hours ([python-write-replay.md](python-write-replay.md)).
  That report calls this a confirmed defect of the test setup.
- In the Phase 0 records, 438 of 706 Python writes do not parse. 328 of them have an unmatched closing bracket ([python-write-replay.md](python-write-replay.md)).
- In the first replay, the control with the superseded file reproduced the fault: 34 of 66 Python writes do not parse.
- With the selected file, 202 replies gave 0 engine errors and 24 replies at the output limit. 0 of 129 Python writes do not parse.
  The engine image was `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` ([model-file-selection.md](model-file-selection.md)).
- With the replacement file, 202 replies gave 0 engine errors and 20 replies at the output limit.

## Established causes

[python-write-replay-repeat.md](python-write-replay-repeat.md) gives one established cause.
The superseded file is an established cause of the Python writes that do not parse.

- With the superseded file, 54 of 129 Python writes do not parse.
- With the replacement file, 0 of 120 do not parse. With the selected file, 0 of 129 do not parse ([model-file-selection.md](model-file-selection.md)).
- The difference of the superseded file against the replacement file is +0.4186, with the interval [+0.3246, +0.5211]. The outcome is EXPLAINS MOST.

This report gives no other cause as established. The rows give their own established causes only where their reports give them.

## Hypotheses

- **H1.** A correct file leaves less basic error for ATLAS to repair, for example invalid tool calls and Python writes that do not parse.
  NI-1 is the controlled test across the three files, at 0 GPU hours. GF-895 gives the repair counts of the selected file only.
- **H2.** A correct file makes the turn verifier and the candidate step more useful.
  No registered test compares files. GF-893 and GF-912 measure the verifier with the selected file only.
  The candidate step has no test before Phase 3.
- **Less error can also mean less gain.** With less basic error, ATLAS has less to repair.
  Thus the gain of ATLAS against the model alone can also become smaller. No measurement gives the direction of that gain.
- **The bare delivery of the development split.** The fault possibly lowered the delivery of the bare engine (18 of 48).
  438 of 706 recorded Python writes do not parse. No delivery count with the selected file exists. GF-895 gives one.
- **Other outputs.** The fault possibly changed other outputs than Python writes. No count shows it. NI-1 counts the form errors of the three files.

## Method

The set of results is the union of three sources:

1. Each report in the "Named in" cell of the row of the superseded file in [registered-artifacts.md](registered-artifacts.md). The cell named 23 files at the checked commit. A later change removed the cell.
2. Each Phase 0 report that `tests/contracts/docs/test_registered_artifacts.py` reads. The four reports are also in source 1.
3. Each 4.0 report whose runs or records came from the default model of the development server.
   This work read the method part of each of the 44 files in `docs/reports/4.0`.

The set has 41 results: 4 Phase 0 reports and 37 reports of `docs/reports/4.0`.
18 results come from source 1. Source 3 adds 23 results. The other 7 files of `docs/reports/4.0` are not results.

The command `grep -rl -e b755a8cd -e gemma-4-12b-it-Q4_K_M docs/reports` gave 25 files at the checked commit.
Each one is in the tables below or in [Files that are not results](#files-that-are-not-results).
After this change, the command also gives this report.

Each row answers four questions:

- (a) Is the purpose still relevant with a correct file?
- (b) Did the faulty weights change the measured benefit? The answer is up, down, none or unknown, with the reason.
- (c) Is the evidence still sufficient?
- (d) What is the smallest additional test, and how many GPU hours does it need?

The column "GPU h spent" gives the hours that the report states. When a report gives the booked hours and the run hours, the column gives the booked hours. "Not given" means that the report states no total.

## Results that stay valid (V)

| Result | Method and count | GPU h spent | (a) | (b) | (c) | (d), GPU h | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [confirmation-split.md](../confirmation-split.md) | The candidate pool, parts 1 to 6. The model file was a tokenizer on a CPU only. | 0 | Yes | None: the tokenizer is equal in all three files. | Yes | None, 0 | V: tokenizer only. |
| [p0-5-prototype-acceptance.md](../p0-5-prototype-acceptance.md) | Accepted at `c2204f0b`. 20 calibration sessions through arm C with no generation. 341 of 341 token counts equal. | Not given | Yes | None for the prototype and its code checks. Unknown for the token counts: they used the chat template of the superseded file, and the selected file has a different template. The largest prompt had 16,380 tokens, four below the cap. | Yes, for the prototype and its code checks. The 341 counts apply to the old template only. | None now, 0. If a later choice needs these counts, first compare the prompts of the two templates on a CPU, with no generation: 0. | V: the accepted prototype and its code checks. |
| [reasoning-loop-check-port.md](reasoning-loop-check-port.md) | The Go port against the frozen Python rule on stored replies. Fires on healthy replies: 24 of 2,748 in both. | 0 | Yes | None: the two checks read the same fixed text. They are not equal: the first fire is different on 38 of 5,605 rows. | Yes, for the port | None, 0. GF-1022 measures the live gain. | V: the Go check passed the registered limits on the fixed text. |
| [client-compaction.md](client-compaction.md) | A scripted endpoint took the place of the model. 20 of 20 forced cases. 5 of 5 error cases recover. | 0 | Yes | None: no model wrote text in the measured path. | Yes | None, 0 | V: scripted endpoint, no model. |
| [installed-live-check.md](installed-live-check.md) | `atlas chat`, `atlas doctor --live` and the record step passed, one booking for each run. | Not given | Yes | None for its finding: before the correction, `atlas doctor --live` and `atlas record` read the saved turns in the home folder and not in the volume of the endpoint container. That folder does not depend on the model file. | Yes, for the command path. Not for the three model steps of `atlas doctor --live` with the selected file: `live_reply`, `live_tool_calls` and `live_tool_results`. These steps ask the model for a write and a read through the chat template, and the selected file has a different template. | None, 0. No test runs `atlas doctor --live` with the real model. The nightly on the selected file (NI-3) sends tool calls through its template: see note 1. | V: command path. (c) gives the limit. |
| [context-replay-test.md](context-replay-test.md) | Step 1 of experiment C1. Text operations on recorded sessions, no model. Method 1,629 of 1,645 (99.0 %), packets 532 of 532. | 0 | Yes | None: text operations on fixed records. | Yes, for step 1 | None, 0. Step 2 is D. | V: text operations. |
| [context-replay-session-supply.md](context-replay-session-supply.md) | Recorded sessions for step 1 of C1. | 0.7333 (13 + 31 minutes) | Yes | None: step 1 applies text operations to any recorded session. | Yes | None, 0 | V: text operations. |
| [transcript-fact-paper-check.md](transcript-fact-paper-check.md) | 12 of 15 rows hold. The transcript gates stay candidates for 4.1. Causes: client compaction 27, shell 7, cut read 1, no listing 4. | 0 | Yes, for 4.1 | None for the 28 facts that the client removed or cut. Unknown for the other 11: the model selects a shell command for a change, or asks for no listing. | Yes, for the decision on the recorded sessions. The rate of 12 of 15 is not measured on the selected file. | None, 0 | V: the 4.1 decision on the recorded sessions. |
| [client-result-replay.md](client-result-replay.md) | The path rule and the success rule hold on 200 results. | 0 | Yes | None: the rules read client text. | Yes | None, 0 | V: the rules read client text. |
| [client-fact-rules.md](client-fact-rules.md) | Fact 1 holds. Facts 2 and 3 are dropped. | 0 | Yes | Unknown: the rules also read text of the model. Facts 1 and 2 use the command and the history. Fact 3 uses the edit and the finish reason of the reply. | Yes, for the decisions on the frozen sample. The agreement is not measured on the selected file. | None, 0 | V: the decisions on the frozen sample. |
| [agent-slot-choice.md](agent-slot-choice.md) | The switch `AgentSlot` is on. Established cause: the engine put the agent call on the title slot, and the title waited about 25 s. | Not given (bookings of 60, 90 and at most 45 minutes) | Yes | None for the slot and for the cause of the wait: the engine schedules the calls. Unknown for the times: the length of a reply can depend on the weights. | Yes, for the slot and the cause. The times are measurements of the superseded file. With two sessions, the time was 8.2 % longer, and the limit is 10 %. | None, 0 | V: the slot and the cause of the wait. |
| [python-write-replay.md](python-write-replay.md) | The first replay. The control reproduced the fault: 34 of 66. | 3.9 | Yes | None: it measures the fault. | Yes | None, 0 | V: the diagnosis. |
| [python-write-replay-repeat.md](python-write-replay-repeat.md) | 54 of 129 against 0 of 120. EXPLAINS MOST. | 4.86 | Yes | None: it measures the fault. | Yes | None, 0 | V: the diagnosis. |
| [model-file-selection.md](model-file-selection.md) | The selected file: 202 replies, 0 engine errors, 0 of 129 Python writes that do not parse. | 2.59 | Yes | None: it selects the file. | Yes | None, 0 | V: the diagnosis. |

## Decisions not to act (V)

These five results adopted nothing. Thus no harm can follow from them.
A gain can be missed. A new proposal needs recordings of the selected file.
This also applies to the fresh records of GF-973, which are Phase 0 records of the superseded file.

| Result | Method and count | GPU h spent | (a) | (b) | (c) | (d), GPU h | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [checked-run-replay.md](checked-run-replay.md) | A passed client check of each changed file against the hidden check: 137 of 275 (0.498). Nothing adopted. | 0 | Yes | Unknown: the records are of the superseded file. | Yes, for no action | None now, 0. A new proposal needs recordings of the selected file. | V: decision not to act. A gain can be missed. |
| [verifier-step-screen.md](verifier-step-screen.md) | Experiment One: the rule fails. 32 of 67 bad steps (47.8 %) reach −6.97. The threshold stays off. | 0.0617, a lower bound (219 s of engine time and a failed start of 3 s) | Yes | Unknown: the steps are Phase 0 steps of the superseded file. | Yes, for no action | None now, 0. As above. | V: decision not to act. A gain can be missed. |
| [drift-event-replay.md](drift-event-replay.md) | Experiment R1 on the P0-5 records. The drift event stays a count. | 0 | Yes | Unknown: the records are of the superseded file. | Yes, for no action | None now, 0. As above. | V: decision not to act. A gain can be missed. |
| [loop-text-check-replay.md](loop-text-check-replay.md) | The text check on the 2,145 recorded streams of the development server. The report names no model file. | 0 | Yes | Unknown | Yes, for no action | None now, 0. As above. | V: decision not to act. A gain can be missed. |
| [loop-gate-replay.md](loop-gate-replay.md) | The loop switch fails its rule and stays off. Fresh comparison on 4,382 Phase 0 streams: 23 of 29 loops stopped. | Not given | Yes | Unknown: the streams are of the superseded file. | Yes, for no action | None now, 0. As above. | V: decision not to act. A gain can be missed. |

## Results that a test checks again (R)

The tests of this table run anyway. Thus the model fault adds 0 GPU hours to them. The column (d) gives the cap of each test.

| Result | Method and count | GPU h spent | (a) | (b) | (c) | (d), GPU h | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [p0-5-first-round.md](../p0-5-first-round.md) | Gate G0: NO DIFFERENCE. Delivered A 29, B 23, C 27 of 72. 137 undelivered runs: 0 confirmed defects, 77 wrong output with the correct facts, 60 not decidable. | 35.13, a lower bound (19.72 + at least 15.41 of the abandoned attempt) | Yes | Unknown: the fault possibly lowered all three arms. The difference can move in each direction. | For the decision that it made. Not for the size of a difference. | GF-895: Level 1 against the bare engine on the selected file. Cap 29. | R by GF-895. |
| [phase0-development-split.md](../phase0-development-split.md) | Bare OpenCode delivered 18 of 48 (37.5 %). Target 10 to 28. | 10.1422 | Yes: it is the split of line 5 of Gate G2. | Down, a hypothesis: 438 of 706 recorded Python writes do not parse. No delivery count with the selected file exists. | For the selection. The split is not selected again. | GF-895 gives the bare delivery share. Read it against the band 20 to 60 % (Part 7, section 7.4). Cap 29. | R by GF-895. |
| [product-masking-replay-results.md](product-masking-replay-results.md) | NO HARM: −0.0433 [−0.0833, −0.0082]. The switch `Masking` is on. | 8.88 | Yes | Unknown: the replay selected the requests whose engine input changed with masking. It counted the invalid first replies of the superseded file as the outcome. | For no harm on that file only | GF-895, for the whole configuration only. Cap 29. Masking alone is D. | R by GF-895. |
| [product-masking-results.md](product-masking-results.md) | The screen: 22 against 20 invalid first replies, do not accept. Delivered: 7 of 24 in each position. | 6.16 | Yes, for the delivery. The paired replay replaced only the comparison of the invalid first replies. Its acceptance still uses the 7 of 24 in each position. | Unknown: the fault possibly lowered the delivery in the two positions. | For the delivery on that file only | GF-895, for the whole configuration only. Cap 29. Masking alone is D. | R by GF-895. |
| [client-live-run.md](client-live-run.md) | OpenCode 2.2.7 and Crush 1.0.0 passed the live runs and the nightly step. | Not given | Yes | None for the path. | Yes, for the path | The nightly on the selected file, after NI-3. 0. Read its status `server/clients`. The status `server/nightly` alone does not give the result of the clients. | R by the nightly (NI-3). |
| [engine-conformance.md](engine-conformance.md) | Six engine cases with eight context checkpoints. The stock image passed all six. | 0.0611, a lower bound (168 + 40 + 12 s). More bookings have no stated duration. | Yes | Unknown: two of the six cases send tool calls through the chat template of the file. The selected file has a different template. See note 1. | Not for the selected file | The nightly on the selected file, after NI-3. 0 | R by the nightly (NI-3). |
| [experiment-e1-llama-pin.md](experiment-e1-llama-pin.md) | The move of the engine to llama.cpp v1.1.1, commit `1579b025`. | 3.7258 | Yes | Unknown. Result 1 of its decision rule compared the replies with a valid tool call to 200 recorded requests: 164 for the old pin and 175 for v1.1.1. Both arms used the superseded file. The selected file has other weights and a different chat template, so this comparison is not measured on the selected file. Its model tests also include the two cases with tool calls. See note 1. | Not for the selected file | The nightly on the selected file, after NI-3. 0. The nightly does not repeat the 200-request comparison. A later change of the engine version needs a new comparison by the decision rule of the report. | R by the nightly (NI-3). |
| [gate-g1.md](gate-g1.md) | Gate G1 passed on `a5c8f298` on 2026-12-10. | Not given | Yes | None for the process lines: merges, required checks and written results. Unknown for the engine line: see note 1. | For the process lines: yes. For the engine line: not for the selected file. | The nightly on the selected file, after NI-3. 0 | R for the engine line, by the nightly (NI-3). The process lines stay valid. |
| [verifier-bench-registration.md](verifier-bench-registration.md) | The registration of experiment L3. Budget about 25 GPU hours. | 0 | Yes, as the history of L3 | Unknown | The established causes of the L3 failure are bench design. | GF-893 (trial 3 to 5, cap 40) and GF-912 (cap 6) with the selected file. No L3 run again. | R by GF-893 and GF-912. |
| [verifier-bench-run.md](verifier-bench-run.md) | The run of L3. | 0.47 | Yes, as history | Unknown | As above | As above | R by GF-893 and GF-912. |
| [verifier-bench-result.md](verifier-bench-result.md) | Arm h does not pass. | 0 | Yes, as history | Unknown | As above | As above | R by GF-893 and GF-912. |
| [verifier-failure-report.md](verifier-failure-report.md) | 27 of 1,048 replies are completion claims. 81 of 86 wrong decisions are not about such a reply. No mixed task. | 0 | Yes | Unknown | As above | As above | R by GF-893 and GF-912. |
| [verifier-research-assessment.md](verifier-research-assessment.md) | An assessment of research. No graphics card. | 0 | Yes | Unknown | As above | As above | R by GF-893 and GF-912. |
| [reasoning-loop-count.md](reasoning-loop-count.md) | Waste of visible and read loops by arm: 4.00 %, 7.44 % and 4.06 %, on the P0-5 records. | 0 | Yes | Unknown: loops in the reasoning text can depend on the weights. | Not on the selected file | GF-1022, the live gain with the selected file. Cap 24. | R by GF-1022. |
| [reasoning-loop-check-fit.md](reasoning-loop-check-fit.md) | Pass. Fires on 0.87 % of healthy replies, saves 60.22 % of the waste. 4 of 24 fires look like loops. | 0 | Yes | Unknown: the fit used records of the superseded file. | Not on the selected file | GF-1022. Cap 24. | R by GF-1022. |
| [silent-reply-replay.md](silent-reply-replay.md) | First replay, with the seeds 1 to 5: 0 of 10 silent replies. The second replay replaced this result. With the recorded seed and cleared slots, each of the two requests was silent in 3 of 3 repeats. Established cause of these two: the engine made thinking parts with no text, and the stream has no event for them. | 0.5083 (7.3 + 12.4 + 10.8 minutes), a lower bound. Three more bookings have no stated duration. | Yes | Unknown: the cause of the thinking parts with no text is not established. | For these two requests. Not for the selected file. | GF-1044 registers with the selected file. The plan estimates 2 to 8. | R by GF-1044. |
| [scratch-sandbox-review.md](scratch-sandbox-review.md) | 14 of 277 parsing files have a real fault (5.1 %). 448 of 725 files do not parse. 4 to 16 false refusals. The rule fails in the favorable and in the unfavorable reading: see [The scratch sandbox](#the-scratch-sandbox). | 0 | The owner decision stays. | Unknown: with fewer files that do not parse, the share can move in each direction. | For the owner decision. The count needs records of the selected file. | NI-2, a recount on records of the selected file, after GF-895. 0 | R by NI-2. |

**Note 1.** The engine starts with `--jinja` ([engine-conformance.md](engine-conformance.md)). Thus it renders the chat template of the model file.
Two of the six cases, `test_chat_tool_call` and `test_streamed_chat_tool_call`, send chat requests with tools through that template.
The selected file has a different chat template (section [The three files](#the-three-files)).
The selection ran 202 requests in each arm with 0 engine errors, but it did not test the tool-call format ([model-file-selection.md](model-file-selection.md)).
The nightly runs `tests/infrastructure/test_engine_conformance.py` and `tests/infrastructure/test_llm.py` with its own model file (`scripts/tests_counted.py`, the group "model").
NI-3 moves the nightly to the selected file. Its first passing run checks these rows again, with 0 additional GPU hours.
The compose file sets the engine context, so the value `gemma4.context_length` does not change it.

## Results deferred to Phase 3 planning (D)

| Result | Method and count | GPU h spent | (a) | (b) | (c) | (d), GPU h | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [k-and-token-budget.md](k-and-token-budget.md) | P0-4. Cell 2 (K 5, budget 16,384) gives the start values. 3 to 6 of 32 delivered in each cell. | 25.32, a lower bound | Yes, for the candidate step | Unknown: the fault possibly lowered the delivery in each cell. | For start values only | Only if Phase 3 planning reopens the choice. The rule of the report compares each cell with cell 6 and takes the first cell that passes, in the order 1, 4, 2, 5, 3, 6. Thus cells 1 and 4 decide the choice also when cell 2 passes. The repeat runs cells 6 and 1 first, 64 of 192 runs: about 8.44. Then it adds one cell at a time in that order, about 4.22 each, and stops at the first cell that passes. That cell is the choice. At most 25.32 in total | D: Gate G2 first. |
| [short-tool-view-screen.md](short-tool-view-screen.md) | P0-2. Do not keep: 33 against 30 invalid calls. Most invalid calls are empty replies: 29, 33 and 32 for variants 1, 2 and 3. | 7.79, a lower bound | Yes, if Phase 3 takes the short view back | Unknown: empty replies can come from the fault. | For no action now | A repeat, only if Phase 3 takes the short view back. Its registration fixes two stages and keeps the paired tasks and seeds. Stage 1 runs variants 1 and 2: 48 runs, about 5.19. If the short view fails, the repeat stops. Stage 2 runs variant 3: 24 runs, about 2.60. It runs only if the short view passes and Phase 3 also takes the hiding of tools back. Budget for all 72 runs: 7.79 | D: Gate G2 first. |
| [next-step-replay.md](next-step-replay.md) | 150 of 222 hints correct (67.57 %). Hints on 28.21 % of the steps, so the entry rule fails. | 0 | Yes | Unknown: the steps are of the superseded file. | For no action now | A recount on records of the selected file: 0 | D: Gate G2 first. |
| [write-defect-replay.md](write-defect-replay.md) | P0-3. 3 of 219 (1.37 %), below 2 %, so P0-3 ends at step 1. | 0 | Yes | Unknown: the writes are of the superseded file. | For no action now | A recount on records of the selected file: 0 | D: Gate G2 first. |
| [prompt-cache-replay.md](prompt-cache-replay.md) | P0-6. Forced recorded prompts. The probes generate one token. The main replay forces the recorded output lengths. | 12.267, in 11 bookings | Yes | Unknown: the driver rendered each request with the chat template of the superseded file, and the selected file has a different template. The shared prefix and the lost reuse depend on that rendering. The direction of a change is unknown. | Not for the selected file | Only if Phase 3 planning reopens a decision of P0-6. First a CPU render of the recorded P0-6 requests with both templates, tokenizer and template only: 0. Equal token sequences show equal inputs only. They do not show equal reuse or equal times, because the main replay also generates tokens and keeps them in the slot. Then, only if the decision needs the reuse or the times of the selected file, a repeat of the run with eight checkpoints, the setting of the product (`services/inference/entrypoint-v3.1.sh`, line 240): 3.61 | D: Gate G2 first. |

Two more points are D. They are parts of results in the tables above.

- **Step 2 of experiment C1.** It measures what a model does with a packet. Part 8, section 8.2 puts the context method in Phase 3.
  Its run needs the selected file. Its own plan gives its hours.
- **The Phase 3 points of Gate G0** ([p0-5-first-round.md](../p0-5-first-round.md)). F4 moved to Phase 3.
  The report recommends four mechanisms: masking, the reply check with repairs, the ledger and the compiled prompt.
  Each one stays gated to its own Phase 3 measurement, with the selected file. Masking alone is the first mechanism of Phase 3.

## Files that are not results

| File | Reason |
| --- | --- |
| [level-1-check.md](level-1-check.md) | A registration of GF-895. No run yet. |
| [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md) | A registration of GF-1022. No run yet. |
| [verifier-claim-test.md](verifier-claim-test.md) | A registration of GF-893. No run yet. This change amends it. |
| [verifier-reader-test.md](verifier-reader-test.md) | A registration of GF-912. No run yet. This change amends it. |
| [product-masking-screen.md](product-masking-screen.md) | The registration of 2026-12-10. Its results are in [product-masking-results.md](product-masking-results.md). |
| [product-masking-replay.md](product-masking-replay.md) | The registration of 2026-12-11. Its results are in [product-masking-replay-results.md](product-masking-replay-results.md). |
| [registered-artifacts.md](registered-artifacts.md) | A list of artifacts. |
| This report | An assessment with no run. |

The file `docs/reports/2026-12-02-linked-issues.md` is not a grep hit and holds no model result.

## The mechanisms

The values are those of `services/proxy/cmd/atlas-endpoint/main.go`, lines 62 to 75, at the checked commit.
The turn verifier and the scratch sandbox are not switches of that file. No row decides a switch.

| Mechanism | Value | (a) | (b) | (c) | (d), GPU h | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `FormChecks` | On (#1141) | Yes | The check: none, because it is a fixed rule on the text of the call. The repair: unknown, because the model writes it. The gain: it can fall, because a correct file can make fewer form errors (H1). | For the check: yes. For the repairs and the gain: no count on the selected file. | NI-1 counts the form errors of the three files: 0. GF-895 counts the repairs and compares the delivery of the whole configuration, with masking also on. No test measures the delivery gain of the repairs alone. | V for the check. R for the counts, by NI-1 and GF-895, and for the delivery of the whole configuration, by GF-895. |
| `LoopChecks` | Off (#1142, the check failed its frozen rule) | Yes | Unknown | Yes, for off. A gain can be missed. | None now, 0. A new proposal needs recordings of the selected file. | V: decision not to act. |
| `ReasoningLoops` | Off (the gain is not measured) | Yes | Unknown: the fit used records of the superseded file. | No | GF-1022. Cap 24. | R by GF-1022. |
| `SilentChecks` | Off (no measured gain) | Yes | Unknown | No | GF-1044. The plan estimates 2 to 8. | R by GF-1044. |
| `Masking` | On (#1140, NO HARM) | Yes | Unknown: the replay and the delivery count of the screen used the superseded file. | For no harm on that file only | GF-895, for the whole configuration. Cap 29. Masking alone is D. | R by GF-895. |
| `OutputTokens` | 4,096 | Yes | None for the value and its arithmetic. Masking subtracts the output allowance from the slot size. It uses this value only when a request gives no positive limit. | For the value and its arithmetic: yes. For the requests of the selected file: not measured. The replays sent their requests directly to the engine, so their 24 and 20 replies at the output limit did not use this value. | None, 0. NI-1 counts the output-limit ends of the engine only. | V: the value and its arithmetic. |
| `Candidates` | Off (#1151, off until its gain is measured) | Yes, for Phase 3 | Unknown (H2) | No test | No test before Phase 3 | D: Gate G2 first. |
| `AgentSlot` | On (GF-762) | Yes | None for the slot and for the cause of the wait. Unknown for the times. | Yes, for the slot and the cause. The times and the 8.2 % against the 10 % limit are measurements of the superseded file. | None, 0 | V: the slot and the cause of the wait. |
| The turn verifier | Stopped after L3 (step B failed on 2026-12-11) | Yes | Unknown (H2) | No | GF-893 (trial 3 to 5, cap 40) and GF-912 (cap 6), with the selected file | R by GF-893 and GF-912. |
| The scratch sandbox | Removed by the owner decision of 2026-12-12 | The decision stays. | Unknown | See [The scratch sandbox](#the-scratch-sandbox). | NI-2: 0 | R by NI-2. |

## The scratch sandbox

- The owner decision of 2026-12-12 stays: ATLAS 4.0 ships without the scratch sandbox.
- Its evidence came from records of the superseded file. 14 of 277 parsing files had a real fault. 448 of 725 files did not parse ([scratch-sandbox-review.md](scratch-sandbox-review.md)).
- NI-2 recounts the rule at 0 GPU hours on records of the selected file. It starts after GF-895.
- The rule has two conditions, and the two must be true. Real faults are in 10 % or more of the files that parse. The real faults are more than the false refusals.
- The report applies the rule two times. The favorable reading uses the upper limit of the real faults and the lower limit of the false refusals.
  The unfavorable reading uses the lower limit of the real faults and the upper limit of the false refusals.
- Only a pass in the unfavorable reading goes back to Isaac. A pass in the favorable reading only is inconclusive.
- Step 6 of the migration is not held.

### Recount on the selected file, 2026-12-16

The recount ran once on 2026-12-16, from about 23:32 to 23:34 UTC. It used the scored records of arms A and B of the round [level-1-check-results.md](level-1-check-results.md), 72 runs for each arm, on the selected file.

A GPU booking for the owner's personal model was active from 21:29 to 23:45 UTC. This departs from the conduct rule in [scratch-sandbox-review.md](scratch-sandbox-review.md). That rule allows the replay only when no booking and no registered run is active. No experiment booking and no registered run was active.

The counts show no effect of the booking. The replay uses the CPU only. No run ended with the reason time limit. The longest run took 172 ms, against a limit of 15 s per run. The replay did not stop early, and it needed no retry.

Provenance:

- Replay commit: `df90e0c5439843217f79bfc77d0a41c11953c49c`. The replay script and its sibling script are equal to this commit.
- Sandbox image: `ghcr.io/inferstep/atlas-sandbox:sha-d6be513`, digest `sha256:01188b86bb84c39348da5f456d1dd2ae12fd659a0efbb215d6e2daa50ce109a1`. Its eight Python files are equal to `services/sandbox` at this commit.
- Model: the selected file, SHA-256 `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
- Round records: manifest SHA-256 `33c2115037c9e7c1bf6bfab91bbd06937904e9c140e799b51ca3332ee27a14da`. All files passed the check.
- Input digests: arm A `85b546c5ed7b4036380d3fc14a6384224ff01de897923c58ba7a83d15c46c679`, arm B `4d218f133f52c9bcc62efe69c9cda9a165af4ae61e226f675917d199d18dee68`.
- Private result digest: `99fca7f6293d6da23a6116e170a0a8070c7b584ddf72f18dda97689b91a57bc7`. The result file stays private.

Counts. Each count agrees with the stored tables.

| Arm | Files | Do not parse | Parse | With files: accepted / refused | Alone: accepted / refused |
|---|---|---|---|---|---|
| A | 125 | 6 | 119 | 116 / 3 | 73 / 46 |
| B | 117 | 2 | 115 | 108 / 7 | 82 / 33 |
| Both | 242 | 8 | 234 | 224 / 10 | 155 / 79 |

The 242 files hold 242 Python writes and no JavaScript write. The other writes are 9 in arm A and 3 in arm B. One eligible write has no next grade, and it counts as registered.

Bounds (lower to upper):

| Arm | Real faults, with files | False refusals, with files | Real faults, alone | False refusals, alone |
|---|---|---|---|---|
| A | 0 to 1 | 0 to 3 | 0 to 1 | 7 to 46 |
| B | 0 to 0 | 0 to 7 | 0 to 0 | 3 to 33 |
| Both | 0 to 1 | 0 to 10 | 0 to 1 | 10 to 79 |

No run contributes a lower-bound real fault. The stored table counts 0 runs.

The rule for both arms together, with N = 234 parsing writes:

- Favorable reading: 10 × 1 = 10, which is less than 234. The first condition fails. The second condition holds: 1 real fault is more than 0 false refusals.
- Unfavorable reading: 10 × 0 = 0, which is less than 234. The first condition fails. The second condition also fails: 0 real faults is not more than 10 false refusals.

The favorable reading fails. This confirms the existing recommendation for these records: alternative B with a parse check that runs no code. The unfavorable reading does not pass, so no decision goes to Isaac.

Comparison with the earlier result:

- Real faults: the earlier result had 14 of 277 (5.1 %). The new upper bound is 1 of 234 (0.4 %), and the lower bound is 0.
- Nonparsing writes: the earlier result had 448 of 725 (61.8 %). The new count is 8 of 242 (3.3 %).
- False refusals with files: the earlier result had 4 to 16. The new bounds are 0 to 10.
- JavaScript writes: the earlier pool had 19. The new pool has none.

The observed rates changed. The records differ in more than the model file. These counts cannot separate the causes, so the change cannot be credited to the model alone. This recount does not show a gain in delivered tasks.

Reproduction, with placeholders for private locations:

```bash
# 1. Start the container with the docker run command of "Run it again" in scratch-sandbox-review.md.
#    Use the image by digest: sha256:01188b86bb84c39348da5f456d1dd2ae12fd659a0efbb215d6e2daa50ce109a1

# 2. Replay from the checkout root at the replay commit.
python3 scripts/research/scratch_check_replay.py --container <container> --results <new private result file> \
  A=<round folder>/a B=<round folder>/b

# 3. Print the counts and bounds from the private result file.
python3 scripts/research/scratch_check_replay.py --tables <new private result file>

# 4. Remove the container.
docker rm -f <container>
```

## GPU hours

### The tests of (d)

| Test | Rows that it checks | Hours that the model fault adds | Hours of the test itself |
| --- | --- | --- | --- |
| NI-1 (GF-1071) | The form errors of `FormChecks`, the output-limit ends of the engine, H1 | 0 | 0 |
| NI-2 | scratch-sandbox-review | 0 | 0 |
| NI-3 (GF-1073) | client-live-run, engine-conformance, experiment-e1-llama-pin, the engine line of gate-g1 | 0 | 0 (the nightly) |
| GF-895 | p0-5-first-round, phase0-development-split, product-masking-results, product-masking-replay-results, `FormChecks`, `Masking` | 0 | Cap 29 |
| GF-893 | The five L3 reports, the turn verifier | 0 | Trial 3 to 5, cap 40 |
| GF-912 | The five L3 reports, the turn verifier | 0 | Cap 6 |
| GF-1022 | reasoning-loop-count, reasoning-loop-check-fit, `ReasoningLoops` | 0 | Cap 24 |
| GF-1044 | silent-reply-replay, `SilentChecks` | 0 | 2 to 8, the estimate of the plan |
| Repeat of P0-4 in Phase 3 | k-and-token-budget | At most 25.32, only if Phase 3 planning reopens the choice | About 8.44 for cells 6 and 1, then about 4.22 for each next cell, at most 25.32 |
| Repeat of P0-2 in Phase 3 | short-tool-view-screen | At most 7.79, only if Phase 3 takes the short view back | About 5.19 for variants 1 and 2, then about 2.60 for variant 3, at most 7.79 |
| Repeat of P0-6 in Phase 3 | prompt-cache-replay | At most 3.61, only if Phase 3 planning reopens a decision that needs the reuse or the times | 0 for the render, 3.61 for the repeat |
| Recounts in Phase 3 planning | next-step-replay, write-defect-replay | 0 | 0 |

The hours of the three Phase 3 repeats are budgets and not measured needs.
The 25.32 and the 7.79 are lower bounds of the first runs. The 3.61 is the measured time of one earlier run.
The hours of one cell or one stage are shares of these values by the number of runs.
A repeat stops when it has used its budget. Its result is then inconclusive.

### The total that the model fault causes

| Part | GPU h |
| --- | ---: |
| The diagnosis, already spent: 3.9 + 4.86 + 2.59 | 11.35 |
| New hours before Gate G2 | 0 |
| Phase 3 repeats, only if Phase 3 planning reopens a decision: 25.32 + 7.79 + 3.61 | At most 36.72 |

### The hours that the 41 results spent

- 16 results state hours above 0. Their sum is 122.60 GPU hours.
  This sum includes the 11.35 hours of the diagnosis and at least 15.41 booked hours of the abandoned first attempt of P0-5.
  Without that attempt, the sum is 107.19 GPU hours.
- The sum is a lower bound. Six results state partial values: engine-conformance, k-and-token-budget, p0-5-first-round, short-tool-view-screen, silent-reply-replay and verifier-step-screen.
  The sum has the stated durations of their bookings. It does not have the time limits of the bookings that state no duration.
- 19 results state 0 GPU hours.
- 6 results state no total: p0-5-prototype-acceptance, gate-g1, installed-live-check, agent-slot-choice, client-live-run and loop-gate-replay.

## The amendments of the five registered tests

| Test | Registration | Amendment | Who makes it |
| --- | --- | --- | --- |
| GF-895 | [level-1-check.md](level-1-check.md) | Needed: the Model row names the superseded file. | The build of GF-895. This change does not edit the file. |
| GF-1022 | [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md) | Needed: the Model row names the superseded file. | The build of GF-1022. This change does not edit the file. |
| GF-1044 | None | None: no registration exists. Its build registers with the selected file. The registration must state that its 113 silent requests come from sessions of the superseded file. | The build of GF-1044 |
| GF-893 | [verifier-claim-test.md](verifier-claim-test.md) | Needed: the model file bullet fell back to the superseded file. | This change |
| GF-912 | [verifier-reader-test.md](verifier-reader-test.md) | Needed: the product model paragraph named the replacement file. | This change |

The amendment of GF-893:

- The result of GF-938 named no file. [model-file-selection.md](model-file-selection.md) selected the selected file.
  It also says that no registered test starts a scored run with the superseded file. Thus the fallback is removed.
- The selected chat template has not run on llama.cpp build 12921, the engine of L3.
  If the runs fail, few trial exercises are mixed. Then the trial rule stops the test before any score.
- No other rule changes.

The amendment of GF-912: the product model paragraph names the selected file in place of the replacement file. The rule "one product file only" stays.

## The order to Gate G2

1. The independent review approves this change, and it merges.
2. NI-3 moves the nightly to the selected file. It can run at any time before line 1 of Gate G2 is read, so that this line uses the real model.
   Its first passing run also checks the engine rows of note 1.
3. GF-895 gets the graphics card first. It is the only test with the card on the path to Gate G2.
4. NI-1 runs at any time. NI-2 runs after GF-895.
5. GF-912, GF-1022 and GF-1044 run in the order of their age on the board. GF-893 runs after GF-895, by a recorded wait.
6. The Phase 3 repeats wait for Gate G2.

Decisions by Part 8, section 8.9:

- This change writes the amendments of GF-893 and GF-912, because their plans fall back to the superseded file or name the replacement file.
- GF-895 and GF-1022 correct their own Model rows, as their plans say.
- GF-893 waits for GF-895. GF-893 is older and would get the card first, but GF-895 is the only card test on the path to Gate G2.

## Limits

- This report reads the published reports only. It does not check a count against the private records.
- The GPU hours are those that the reports state. Six results state no total, and six state partial values.
- The verdicts V of the five decisions not to act do not show that each decision is correct with the selected file. They show only that no adopted mechanism depends on them.
- The board number of NI-2 was not visible to this work.
