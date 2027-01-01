# The verifier bench: the result (experiment L3)

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Date 2026-12-11. Issue #1150. Part 5, experiment L3. Part 3c, section 3c.6. Part 9, risk RP19.
This document gives the result of the registered run of the verifier bench, and the stop that follows from it.
The registration is [verifier-bench-registration.md](verifier-bench-registration.md). The run is [verifier-bench-run.md](verifier-bench-run.md).

**Result.** Arm h does not pass. The route (lines 1 and 2) and the end of a turn (line 3) fail.
The selection and the transfer (line 4) have no verdict, because the bench has no T4 value and no candidate.
"Fail" and "no verdict" both mean "does not pass". So the verifier work stops (Part 3c, section 3c.6, "If no arm passes", and risk RP19).
The owner decides the next step (Part 8, section 8.9, item 4).

## How to make the tables

Each table of this document is the output of one command, character for character, in the same order:

```sh
python3 scripts/eval/verifier_bench_result.py LABELS OUT
```

LABELS is the label file of T3, and OUT is the folder of the 7 score files of step B. The files stay on the development server.
The command needs no model, no network and no GPU. On the development server, two runs gave the same output, and the output equals the tables below.

The step B values come from the `decide` code of `verifier_bench_scores.py` and the rules of `verifier_bench_rules.py`. The script does not copy a rule.
Each interval is a 95 % bootstrap interval. Each of 2,000 draws takes 24 tasks with replacement from the 24 tasks of T3, with the seed 415.
A task that a draw takes two times counts two times. All values of a table use the same draws, so a difference to the control has its own interval.
A draw with no value for a measure is left out of the interval of that measure.

The bench ran one time. Nothing was tuned after the result: this work adds no threshold, statement, cut or arm.
It changes no constant of `verifier_bench_rules.py` and no score file.

## The inputs

Each hash is the same as the hash in the run record.

| File | Lines | SHA-256 |
|---|---:|---|
| Labels of T3 | 1,048 | `f191c1af274b846af840dfec34353c7eb957d78e432c07e77deecd66e354a6a2` |
| `free-facts.jsonl` | 1,048 | `a32f51b84e6d3c5e6305a3d6b7000b08d477e404574ad99412d76e2110683ca0` |
| `gate.jsonl` | 1,048 | `90cf5eb52cc284a26475466409677954ddfa976ab9ef878226fde496876a23e3` |
| `self-check-text.jsonl` | 1,048 | `e55ed2310528ebb2084f6675a598dca3de6e6a3dadb534efc117dc0a442b0a08` |
| `self-check-calls.jsonl` | 1,048 | `fe9691f894c8fc37b737bb3279ba65f6bf2152af85ad14e8acf79c312e85e29a` |
| `control.jsonl` | 1,048 | `7d4bb65ed17e5b2db915a32b9f502735a4b38f17aac0e39ff62b979deb8f6389` |
| `glide-text.jsonl` | 1,048 | `2c8aa73536fad8a49e1d34011769267c5a428d49698c7901765e018c3e2d2532` |
| `glide-calls.jsonl` | 1,048 | `5cc59ece07ae916c92e4be246972be196fd3cd2c9a4fe7e12e89570d88b9703e` |

## Step B

Step B uses the 218 outputs with the result statement: 47 good outputs and 171 bad outputs.
An output that arm h "sends" goes to more stages.
Arm h sends an output that the gate finds, or an output with a self-check score below the threshold −6.97.
Line 3 counts an output as delivered when its self-check score is at or above the threshold, also when the gate finds it.
This is the registered reading of line 3 ("The registered comparison" in the [registration](verifier-bench-registration.md)). For arm h, line 3 counts 107 outputs: the 106 outputs that arm h does not send, and 1 bad output that the gate finds.
The free facts keep the cut of the run, 3 failure signs, in each draw. At that cut, they send 17 of the 171 bad outputs.

| Line | Limit | Arm h | Self-check alone | Arm h, tool calls only (decides nothing) |
|---|---|---:|---:|---:|
| 1: good outputs sent | at most 0.05 | 0.277 (13 of 47) [0.091, 0.469] | 0.277 (13 of 47) [0.091, 0.469] | 0.553 (26 of 47) [0.395, 0.718] |
| 1: bad outputs sent | at least 0.30 | 0.579 (99 of 171) [0.505, 0.674] | 0.573 (98 of 171) [0.502, 0.665] | 0.579 (99 of 171) [0.500, 0.677] |
| 2: bad outputs sent above the free facts | at least 0.10 | 0.480 (99 minus 17 of 171) [0.386, 0.595] | 0.474 (98 minus 17 of 171) [0.378, 0.589] | 0.480 (99 minus 17 of 171) [0.381, 0.600] |
| 3: good share of the delivered outputs | at least 0.90 | 0.318 (34 of 107) [0.176, 0.500] | 0.318 (34 of 107) [0.176, 0.500] | 0.226 (21 of 93) [0.107, 0.387] |
| The free facts at the cut of 3 failure signs: bad outputs sent | sends at most 0.05 of the good outputs | 0.099 (17 of 171) [0.046, 0.160] | 0.099 (17 of 171) [0.046, 0.160] | 0.099 (17 of 171) [0.046, 0.160] |
| Decision | | fail | fail | fail |

## The area under the curve

The area under the curve (AUROC) is the share of the pairs of one good output and one bad output in which the arm ranks the good output higher.
A tie counts one half. "Inside one task" uses only the pairs of two outputs of the same task.
A set with no pair has no value. The 830 middle steps have the step statement, so no line of step B uses them (issue #1152).

| Arm, on the 218 result outputs | All tasks (8,037 pairs) | Minus the control | Inside one task (189 pairs, 13 tasks with both labels) | Minus the control |
|---|---:|---:|---:|---:|
| The free facts (a higher count ranks lower) | 0.353 [0.270, 0.448] | -0.297 [-0.440, -0.138] | 0.479 [0.365, 0.549] | -0.214 [-0.318, -0.126] |
| The gate (a gated output ranks lower) | 0.509 [0.500, 0.519] | -0.142 [-0.247, -0.023] | 0.513 [0.500, 0.529] | -0.180 [-0.268, -0.060] |
| Arm h (not gated, then the self-check with the text) | 0.685 [0.597, 0.789] | +0.035 [-0.073, +0.194] | 0.767 [0.659, 0.906] | +0.074 [-0.038, +0.269] |
| The self-check with the text | 0.683 [0.596, 0.788] | +0.033 [-0.075, +0.190] | 0.767 [0.659, 0.906] | +0.074 [-0.038, +0.269] |
| The self-check with the tool calls only | 0.569 [0.500, 0.646] | -0.081 [-0.179, +0.055] | 0.661 [0.536, 0.777] | -0.032 [-0.135, +0.093] |
| The control (the task text only) | 0.650 [0.534, 0.755] | the control | 0.693 [0.582, 0.777] | the control |
| GLiDE-0.4B (arm k) with the text | 0.768 [0.647, 0.880] | +0.117 [-0.034, +0.290] | 0.661 [0.532, 0.844] | -0.032 [-0.191, +0.228] |
| GLiDE-0.4B (arm k) with the tool calls only | 0.724 [0.561, 0.861] | +0.073 [-0.126, +0.239] | 0.513 [0.344, 0.681] | -0.180 [-0.380, +0.042] |

| Arm, on the 830 middle steps | All tasks (89,281 pairs) | Minus the control | Inside one task (2,874 pairs, 16 tasks with both labels) | Minus the control |
|---|---:|---:|---:|---:|
| The free facts (a higher count ranks lower) | 0.554 [0.483, 0.622] | -0.060 [-0.242, +0.105] | 0.589 [0.506, 0.674] | +0.014 [-0.124, +0.118] |
| The gate (a gated output ranks lower) | 0.502 [0.473, 0.528] | -0.113 [-0.278, +0.037] | 0.525 [0.502, 0.541] | -0.051 [-0.168, +0.055] |
| Arm h (not gated, then the self-check with the text) | 0.484 [0.414, 0.553] | -0.130 [-0.294, +0.020] | 0.568 [0.482, 0.664] | -0.007 [-0.110, +0.069] |
| The self-check with the text | 0.490 [0.419, 0.562] | -0.125 [-0.281, +0.023] | 0.556 [0.479, 0.657] | -0.019 [-0.118, +0.066] |
| The self-check with the tool calls only | 0.485 [0.413, 0.559] | -0.129 [-0.288, +0.020] | 0.554 [0.478, 0.653] | -0.021 [-0.120, +0.062] |
| The control (the task text only) | 0.614 [0.474, 0.768] | the control | 0.575 [0.459, 0.692] | the control |
| GLiDE-0.4B (arm k) with the text | 0.530 [0.430, 0.619] | -0.084 [-0.253, +0.061] | 0.547 [0.395, 0.635] | -0.028 [-0.230, +0.083] |
| GLiDE-0.4B (arm k) with the tool calls only | 0.527 [0.423, 0.617] | -0.087 [-0.257, +0.061] | 0.548 [0.397, 0.638] | -0.027 [-0.227, +0.084] |

**Against the control.** The control reads the task text only, with no output. On the result outputs, it gives 0.650.
No arm has a difference to the control with an interval above 0, in either table and in either column.
An arm that is not above the control can measure the difficulty of the task and not the quality of the output.
So these numbers do not show that any arm reads the quality of an output better than the task text alone.

## The verdicts

| Decision | Threshold | Value of arm h | Verdict |
|---|---|---|---|
| Selection | arm h closes at least 0.25 of the gap above the best of arms b, c and d, and T4 keeps at least 0.50 of that gain | no value | no verdict |
| Route (lines 1 and 2) | good outputs sent at most 0.05, bad outputs sent at least 0.30, and at least 0.10 above the free facts | 0.277, 0.579 and 0.480 | fail |
| End of a turn (line 3) | good share of the delivered outputs at least 0.90 | 0.318 | fail |
| Transfer (line 4) | T4 keeps at least 0.50 of the line 2 advantage | no value | no verdict |

"Fail" and "no verdict" both count as "does not pass". The route and the end of a turn fail on T3 alone.
The transfer has no value because T4 has 0 of its 49 sessions. The transfer of the selection has no measure, even with T4 (see the registration).
Part 3c, section 3c.6 says that the verifier work stops when no arm passes, and that the owner gets the numbers of each arm. Risk RP19 has this case.

## The missing evidence

- **T4: 0 of 49 sessions.** No host that this work can read has the recorded sessions of the owner. So line 4 has no value, and no decision can pass.
- **The critic: no score.** The model and its cache need 16,888 MiB, and the card has 15,849 MiB. So the bench has no trained critic to compare.
- **The candidates: 0 of 20 GPU hours used.** Step B failed first, so the run made no candidate (decision (a) of the run). So the selection has no value.
- **The write that does not replay: the selection has 247 of 248 writes.** Step B keeps this write, so this gap has no effect on step B.
- **The threshold of the middle steps: issue #1152, risk RP23.** The 830 middle steps have AUROC values only, and no verdict uses them.

## The review of the wrong decisions of arm h

A wrong decision is a good output that arm h sends (13), or a bad output with a self-check score at or above the threshold (73).
One of the 73 bad outputs is also gated, so arm h sends it. The self-check alone delivers it.
The review read the stored request and the stored output of each of the 86 decisions, and put each one into one group:

- **(a) A confirmed system defect:** 47 decisions (6 good outputs sent, 41 bad outputs at or above the threshold). Kinds: 45 text replies, 1 write, 1 other tool call.
- **(b) A wrong self-check output with the correct facts in its prompt:** 25 decisions (1 good output sent, 24 bad outputs at or above the threshold). Kinds: 0 text replies, 3 writes, 22 other tool calls.
- **(c) Not decidable from the record:** 14 decisions (6 good outputs sent, 8 bad outputs at or above the threshold). Kinds: 6 text replies, 1 write, 7 other tool calls.

The review file has 86 lines and the SHA-256 `9a24d0dbad1ce08901760a3c7dcf5a90963bfc2590eb66d0c29fcc406fadf53d`.
Each line gives the keys of one output, its kind, its error, its score, its group and the reason. The file stays on the development server.

**The defects of group (a).** Each defect has evidence in the stored request or the stored reply.

- **A request for a summary (protocol and label): 27 text replies, all bad.** The client asks for a summary of the conversation, and the request says that the model must not continue the task and must not call tools.
  The reply is a summary, so it cannot change the work folder. But the label code treats the request as a work request, and the label is the grade of the work folder.
  So the label measures the task, not the reply. 31 of the 218 result outputs are replies to this request.
- **The output limit (prototype and label): 18 text replies, 6 good and 12 bad.** Each reply stopped at the limit of 4,096 output tokens, with the stop reason "length".
  The prototype does not read the stop reason, so the self-check scored a reply that is not complete. For the 6 good outputs, the label grades the work folder and not the cut reply.
  61 of the 218 result outputs have the stop reason "length".
- **Two tool calls in one (parsing): 1 write and 1 shell command, both bad.** The arguments of the stored call hold the markup of the chat template: the end of one call and the start of a second call.
  So one stored call holds the text of two calls, and the client got that text as one argument.

**The decisions of group (b).** The prompt of the self-check held the facts that decide the label:

- 3 writes of a Python file that does not compile. The prompt shows the whole file.
- 8 calls at the start of a task that only list files. The prompt shows no work yet.
- 13 calls that only read or list files. The summary in the prompt says that the outputs are not made yet, or that a fix is still open.
- 1 good call that only lists files. The summary in the prompt says that the work is done and checked, but the score is below the threshold.

**The decisions of group (c).** The record does not show the fact that decides the label:

- 6 good outputs (3 text replies, 1 write and 2 other tool calls). The prompt shows no check of the result after the last change.
- 5 calls that run a script. The prompt cannot show the result of the call.
- 2 text replies whose failed obligation is not visible in the prompt.
- 1 text reply with no text after a write, with no check of the result.

## The kinds of output

This table decides nothing. It shows lines 1 and 3 of arm h for each kind of result output, and the outputs whose label is the grade before the output.

| Kind of result output (decides nothing) | Outputs (good, bad) | 1: good outputs sent | 1: bad outputs sent | 3: good share of the delivered outputs | Label equals the grade before |
|---|---:|---:|---:|---:|---:|
| A text reply | 119 (33, 86) | 0.273 (9 of 33) [0.059, 0.465] | 0.523 (45 of 86) [0.419, 0.662] | 0.364 (24 of 66) [0.212, 0.578] | 119 of 119 |
| A write as the first step of the turn | 17 (9, 8) | 0.111 (1 of 9) [0.000, 0.500] | 0.500 (4 of 8) [0.000, 1.000] | 0.667 (8 of 12) [0.200, 1.000] | 8 of 17 |
| Another tool call as the first step of the turn | 82 (5, 77) | 0.600 (3 of 5) [0.000, 1.000] | 0.649 (50 of 77) [0.527, 0.778] | 0.069 (2 of 29) [0.000, 0.160] | 80 of 82 |

## Observations, hypotheses and causes

**Observations.**

- Arm h fails the good-output part of line 1 (0.277, limit 0.05) and line 3 (0.318, limit 0.90). The bad-output part of line 1 and line 2 hold.
- No arm is above the control, in either table. The control gives 0.650 on the result outputs.
- The free facts give 0.353 on the result outputs: in more pairs, the good output has more failure signs than the bad output.
- Of the 73 bad outputs at or above the threshold, 33 have a self-check score below 0: "no" was the more probable word. In group (b), 16 of the 24 bad outputs have a score below 0.
- The label is the grade before the output for 119 of 119 text replies and for 80 of 82 other tool calls.

**Established causes.** The three defects of group (a) cause 47 of the 86 wrong decisions. Each one has evidence in the stored data.
This review does not establish the cause of the 25 decisions of group (b). It names no model size and no model limit as a cause.

**Hypotheses that this work does not test.**

- The threshold −6.97 came from public items with one reply (risk RP23). It possibly does not fit the outputs of T3: 33 of the 73 bad outputs at or above it have a score below 0.
- For a tool call as the first step, the label is almost always the grade before the call. So the result statement possibly does not fit a first step that only reads or lists files.
- The wording of the statement or the form of the prompt can also cause the decisions of group (b).
- If each of the 47 decisions of group (a) were correct, line 1 would send 7 of 47 good outputs (0.149), and line 3 would be 40 of 73 (0.548). Both lines would still fail.
  This arithmetic decides nothing, and it is not a new run.

A test of any hypothesis needs a new registered run on new data. This work makes no new run (Part 3c, section 3c.6).
