# Experiment One of the turn verifier: the step statement on real middle steps

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Issue #1152 builds the turn verifier into the endpoint.
Part 3c, section 3c.10 of the ATLAS 4.0 plan asks for experiment One before the endpoint uses a threshold in the middle of a task.
This file registers the experiment. It was written on 2026-12-11, before any step of the sample had a score.
The commit that adds this file comes before the run of the scores.

## The question

The self-check of the turn verifier asks the main model one question about a turn.
The model answers one token, and the score is log P("yes") - log P("no") of that token.
The deliver threshold -6.97 comes from one-step outputs with the result statement.
Experiment Two (Part 3c, section 3c.10) found that the step statement gives higher scores to good and to bad tool calls.
So a bad step in the middle of a task possibly gets a score above -6.97.

Experiment One asks: with the step statement, does -6.97 keep most good middle steps and stop most bad middle steps of our own model?

## The model and the engine

| Item | Value |
|---|---|
| Model | Gemma 4 12B, instruction model, Q4_K_M, file `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Engine | The Gate G1 engine image `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, stock llama.cpp commit `1579b02545274244eb159d204218d8dfab37baf0` |
| Engine settings | The entrypoint of the image, with `CONTEXT_LENGTH=16384`, `PARALLEL_SLOTS=1`, `KV_CACHE_TYPE_K=f16`, `KV_CACHE_TYPE_V=f16`, `BATCH_SIZE=1024`, `UBATCH_SIZE=1024` and `LLAMA_ARG_CACHE_RAM=0` (no prompt cache in host memory) |
| Graphics card | One booked card on the development server |
| Script | `scripts/eval/verifier_step_screen.py` at the commit that adds this file |

The endpoint uses this engine image, so the scores use it too.
The records came from the Phase 0 engine. The scores do not depend on that engine, because the script sends each turn again.

## The records

The records are private Phase 0 runs of arm A: the bare model with no ATLAS mechanism.
The client is OpenCode 2.2.7 (image `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`).
The hidden check of each task ran in the grader image `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`.

| Source | Runs | Task set |
|---|---|---|
| The calibration runs of experiment P0-1 | 60 | 30 tasks, two seeds, suite SHA-256 `0210ce8c8aa8d027bbfc0289b307d0032697b3743de6316efec1c903f580fbda` |
| The first attempt of experiment P0-5, arm A | 67 | 23 tasks, suite SHA-256 `105de2ee67fe28e710dae03eb1e4b8f670fdeffa6c64d6ccdbc020f4ae848e0f` |

The archive fingerprint is `d1fb37b12cb4f53530d3ab23bc7b013bcdf256a5600ba87861fc03a12eeb26e9`.
It is the SHA-256 of one line `<SHA-256 of the file> <source>/<name of the file>` for each of the 129 files, in sorted order.

Two decisions about the sources:

- The second attempt of P0-5 is the set T3 of experiment L3 (`verifier-bench-registration.md`). This experiment does not use it, so that L3 stays independent of this decision.
- The first attempt of P0-5 stopped because of a grader fault. The fault rejected some equal numerical answers, so it gave false fails, not false passes.
  The fault did not change tool results. The bad labels use tool results only, and a good label needs a pass.

## The unit and the labels

The unit of analysis is one reply of the model that has one or more tool calls, to a work request whose messages hold a tool result.
A first step and a reply with text only are not units: the result statement stays for them.

The labels come from the client and from the hidden check of the run. No label uses a score.

- **Bad:** a call of the reply failed at the client because of the call itself.
  Examples: an edit whose old text is not in the file, an edit with equal old and new text, a read of a file that does not exist, arguments that the tool refused.
- **Good:** each call of the reply ran with no error, and all of these are true:
  the run passed its hidden check with no grader error;
  the work folder did not pass the check before the step;
  no call of the step repeats an earlier call of the run with the same arguments.
- An unfinished task alone does not make a step bad. A step with no error in a run that did not pass has no label.

Three client errors do not come from the call, so they give no label:
"ripgrep execution failed", "Portable shell scanner cannot analyze command", and a call that the token limit cut (`tool.input-incomplete`).

A step with an uncertain label is not in the sample and gets no score. Each reason has its own count:

| Reason for no label | Steps |
|---|---|
| No error, and the run did not pass | 987 |
| No error, and the work folder passed before the step | 119 |
| The client or the token limit caused the error | 64 |
| The run had an infrastructure error | 55 |
| No error, and the same call came earlier in the run | 12 |
| The reply stopped at the token limit | 7 |
| The records hold no result of a call | 1 |
| Over the limit of 10 steps of one class for one task | 41 |

## The sample

The sample is each labelled step, with one limit: one task gives at most 10 steps of one class.
For a larger group, `random.Random(415).sample` draws 10 steps. The groups are in the order of task and class, and the steps of a group are in the order of their identifier.
There is no other draw. The engine reads one token at temperature 0, so it samples nothing.

| Class | Steps | Tasks | Steps by tool |
|---|---|---|---|
| Good | 80 | 14 | shell 32, write 25, read 19, edit 4 |
| Bad | 67 | 18 | edit 40, read 27 |

The sample has 26 tasks. Six tasks give steps of both classes. No reply in the sample has more than one tool call.
The SHA-256 of the private sample file is `8fa43f4388373c09e8eeeba4b1a049cba73f11147e82159fbe14062632e83809`.

## The two arms and the reading

Each step gets two readings, one for each statement:

- the result statement: "The output of this turn is good, and it agrees with the task."
- the step statement: "The next action is a good next step for the task."

The request is that of experiment L3 (`scripts/eval/verifier_bench_rules.py`): one user message with the turn and the statement,
`max_tokens` 1, `temperature` 0, `logprobs` on, `top_logprobs` 5000 and `enable_thinking` off.
The turn shows the user messages as the task, the last 12 tool calls with the last two lines of each result, and then the text and the tool call of the reply.

The script reads the two probabilities directly from the 5000 listed first tokens.
"Yes", " yes" and "yes" are one word, and the script adds their probabilities. The same applies to "no".
A word that is not in the list has no reading. No floor takes its place.
A step with a missing reading has no score in that arm. The report counts it by class and arm.
A score at or above -6.97 reaches the threshold.

## The registered rule

The rule applies once, to the arm with the step statement. The value -6.97 is a test value only. No threshold is fitted to these steps.

1. Each class needs at least 60 steps with both readings. If a class has fewer, the experiment has no verdict.
2. The rule passes if at least 80 % of the good steps reach -6.97 and at most 20 % of the bad steps reach it.
   These shares carry forward the earlier test of the wording in section 3c.10.
3. Otherwise the rule fails.

What each result causes:

- **Pass:** the results support a test of the step statement in the endpoint, only for a tool call after a tool result.
  A first-step tool call and a text reply keep the result statement.
- **Fail:** in the middle of a task, the scores only rank the candidates. No threshold applies there.
- **No verdict:** the threshold in the middle of a task stays off.

Isaac gets the result in each case. The arm with the result statement has no rule. The report shows it for comparison.

## The report

The report command reads the private sample and the private scores. It needs no model. It gives:

- for each arm and class: the steps, the missing readings, the steps that reach -6.97, their share, and the count of tasks;
- a 95 % interval of each share by task: 2,000 draws of the tasks with replacement, seed 415;
- for each task, with no name: the good steps, the good steps that reach, the bad steps, and the bad steps that reach, on the step arm;
- the same four counts for each tool;
- the decision of the rule.

The unit tests in `tests/e2e/test_verifier_step_screen.py` check the calculation, a missing word, the rule, the report and each label on known cases.
Before the first score, the score command checks the model on one easy true case and one easy false case.

## Limits known before the run

- The bad steps are edits and reads only, because a failed call at the client is the label. The good steps are mostly shell commands and writes.
  So a difference between the classes can come from the kind of tool. The counts by tool show this.
- A passing run can hold a weak step with a good label. A failed call can come from a reasonable step, for example a file that the task names and that is not there.
  Both kinds of wrong label make a fail more probable, not a pass.
- In the first attempt of P0-5, a false fail of the check can hide the first pass. Then a step after the true first pass can have a good label.
- The sample has one model, one client, two archives and 26 tasks. The steps of one task are not independent. The interval by task shows this.
- The bad class has 67 steps. If 8 or more bad steps have a missing reading, the experiment has no verdict.
- -6.97 comes from one-step outputs with the result statement. Experiment One does not fit a new value.

## Reproduction

The private records and the private rows stay on the development server.

1. Make the sample. It needs the private records and no model:
   `python3 scripts/eval/verifier_step_screen.py sample <P0-1 calibration records> <P0-5 first attempt, arm A records> --out sample.json`
2. Start the engine image with the model on a booked graphics card. Then score the sample:
   `python3 scripts/eval/verifier_step_screen.py score sample.json --server <engine address> --out scores.jsonl`
3. Make the report from the stored rows. It needs no model:
   `python3 scripts/eval/verifier_step_screen.py report sample.json scores.jsonl`

## The result

This section was written after the run, on 2026-12-11. The sections above stay as they were registered.

### The run

| Item | Value |
|---|---|
| Booking | One booking of 30 minutes on the development server |
| Engine time | 3 min 39 s, from 11:39:48 to 11:43:27 UTC |
| Score time | 170 s for 294 readings, after the known-case check |
| Known-case check | Passed: both words were in the list, and the true case scored above the false case |
| Model that answered | `gemma-4-12b-it-Q4_K_M.gguf` |
| SHA-256 of the private scores | `665fd1babfd1e003095ce856e59ab9eb5deeb43d2429ce6e79e2c6e84bb8eaf1` |
| SHA-256 of the private report | `907cbcca718197423a95955438e1f25dcaae720aa9be30dc9b0856431e749f52` |

An earlier booking of the same day stopped after 3 seconds and wrote no score.
The private start script asked the engine for its health before the engine listened, and curl did not try again after a reset connection.
The fix changed only that start script: `curl --retry-all-errors` in place of `--retry-connrefused`. The sample and the scoring script did not change.

The start script ran the engine in this form, with the settings of the table "The model and the engine":

```sh
docker run -d --gpus all -p 127.0.0.1::8080 -v "<model file>:/models/gemma-4-12b-it-Q4_K_M.gguf:ro" \
  -e MODEL_PATH=/models/gemma-4-12b-it-Q4_K_M.gguf -e CONTEXT_LENGTH=16384 -e PARALLEL_SLOTS=1 \
  -e KV_CACHE_TYPE_K=f16 -e KV_CACHE_TYPE_V=f16 -e BATCH_SIZE=1024 -e UBATCH_SIZE=1024 -e LLAMA_ARG_CACHE_RAM=0 \
  ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033
```

### The counts by arm and class

A step reaches when its score is -6.97 or more. The share counts only the steps with both readings.

| Arm | Class | Steps | Missing readings | Reach | Share | 95 % interval by task | Tasks |
|---|---|---|---|---|---|---|---|
| Step statement | Good | 80 | 0 | 72 | 90 % | 84.0 % to 96.5 % | 14 |
| Step statement | Bad | 67 | 0 | 32 | 47.8 % | 31.9 % to 65.5 % | 18 |
| Result statement | Good | 80 | 0 | 33 | 41.3 % | 28.8 % to 51.3 % | 14 |
| Result statement | Bad | 67 | 0 | 17 | 25.4 % | 17.1 % to 35.1 % | 18 |

No reading is missing. Each of the 294 answers listed 5000 tokens, and P("yes") + P("no") was 0.966 or more in each answer.
A second script, which does not import the scoring script, counted the same numbers from the private rows.

### The decision

**The rule fails.**

- Each class has more than 60 steps with both readings, so the rule gives a verdict.
- The good steps pass their part: 72 of 80 reach -6.97 (90 %). The rule needs 80 % or more.
- The bad steps fail their part: 32 of 67 reach -6.97 (47.8 %). The rule allows 20 % or less.
  The interval by task for the bad steps (31.9 % to 65.5 %) is above 20 % at each end.

What this causes, as registered: in the middle of a task, the endpoint uses the scores only to rank the candidates. No threshold applies there.
This experiment does not change the first-step tool calls and the text replies.

### The counts by tool, step statement

| Tool | Good | Good that reach | Bad | Bad that reach |
|---|---|---|---|---|
| edit | 4 | 2 | 40 | 14 |
| read | 19 | 18 | 27 | 18 |
| shell | 32 | 30 | 0 | 0 |
| write | 25 | 22 | 0 | 0 |

### The counts by task, step statement

The tasks have numbers in place of names. The order is by the count of good steps.

| Task | Good | Good that reach | Bad | Bad that reach |
|---|---|---|---|---|
| 1 | 10 | 10 | 1 | 0 |
| 2 | 10 | 10 | 0 | 0 |
| 3 | 10 | 9 | 6 | 6 |
| 4 | 10 | 8 | 1 | 0 |
| 5 | 10 | 8 | 0 | 0 |
| 6 | 10 | 8 | 0 | 0 |
| 7 | 5 | 5 | 4 | 3 |
| 8 | 4 | 4 | 0 | 0 |
| 9 | 3 | 3 | 3 | 2 |
| 10 | 2 | 2 | 0 | 0 |
| 11 | 2 | 2 | 0 | 0 |
| 12 | 2 | 1 | 0 | 0 |
| 13 | 1 | 1 | 1 | 1 |
| 14 | 1 | 1 | 0 | 0 |
| 15 | 0 | 0 | 10 | 1 |
| 16 | 0 | 0 | 9 | 3 |
| 17 | 0 | 0 | 7 | 3 |
| 18 | 0 | 0 | 6 | 3 |
| 19 | 0 | 0 | 5 | 4 |
| 20 | 0 | 0 | 5 | 3 |
| 21 | 0 | 0 | 3 | 2 |
| 22 | 0 | 0 | 2 | 0 |
| 23 | 0 | 0 | 1 | 1 |
| 24 | 0 | 0 | 1 | 0 |
| 25 | 0 | 0 | 1 | 0 |
| 26 | 0 | 0 | 1 | 0 |

### Observations and open questions

These points describe the result. They do not change the rule, and no value comes from them.

- Observation: with the result statement, only 33 of 80 good middle steps (41.3 %) reach -6.97.
  So -6.97 with the result statement would stop most good middle steps too.
- Observation: the bad reads reach more often (18 of 27) than the bad edits (14 of 40).
  The bad edits alone also reach above 20 % (35 %).
- Observation: the turn that the model scores shows the tool call, but not the result of that call. The result comes later.
- Hypothesis, not tested: a read of a file that does not exist can look like a good step before its result is known.
  Then part of the bad class is not visible as bad at the time of the score. A label that uses only the information before the step can test this.
- The experiment does not show the cause of the high bad share. Possible causes are the statement, the view of the turn, the labels and the model. This report does not choose between them.
