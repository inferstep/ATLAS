# The verifier bench: inputs and registration

Date 2026-12-11. Issue #1150. Part 5, experiment L3. Part 3c, sections 3c.5, 3c.6 and 3c.10.
This document fixes the inputs and the rules of experiment L3 before any score of an arm.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

- Set T3 is ready: 1,048 stored work requests have a label. 248 of them are write requests.
- A replay without a model gives the work folder before each stored request. 71 of 72 stored runs replay with the same grade at each request.
- The selection has 247 write requests. The write of the run that does not replay is missing. Step B keeps all 1,048 requests.
- **Set T4 is not available.** The 49 recorded sessions of the owner are on no host that this work can read.
  Without T4, experiment L3 can give "fail" or "no verdict", but never "pass".
- The middle steps have no deliver threshold. The bench compares them by order only.

## The command on the public fixture

This command needs no model, no endpoint, no docker and no GPU:

```sh
python3 scripts/eval/verifier_bench_inputs.py tests/fixtures/verifier-bench
```

The fixture holds three synthetic runs of a toy task. One request changes the grade from fail to pass.
One request has no check after it, and one check gave no verdict. Side calls, refused requests and grader errors have separate counts.
`tests/e2e/test_verifier_bench.py` tests the fixture, the decision limits and a zero denominator.

## Set T3: the stored requests of Phase 0

**Source.** T3 is arm A of the replacement round of Phase 0 on the private development split.
Arm A sends each request of the client to the stock engine with no change. The round has 72 runs of arm A: 24 tasks and seeds 9, 10 and 11.

| Part | Version |
|---|---|
| Model | Gemma 4 12B, `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Engine | Stock `llama-server`, llama.cpp build 12921, commit `08dc1cea9e96f2f6fab5ba0dcb29d5f2b802090d`, image `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6` |
| Client | OpenCode 2.2.7, image `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db` |
| Grader | Image `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |
| Suite | `suite.json` SHA-256 `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` |
| Harness | `scripts/eval/phase0.py` at commit `93ead40336da0cc290a1e0b064928ddecc4a8973` |

**Labels.** The label of a work request is the grade of the work folder after the actions of its reply.
Only a conclusive grade at the correct point gives a label. `scripts/eval/verifier_bench_inputs.py` applies these rules:

- A reply with no tool call asks for no action. The relay graded the work folder when the reply ended.
- A reply with tool calls gets the grade that the relay made when the same client session sent its next work request.
- A grade from the final work folder only is at no known point. The client can stop before or during the actions.
- For a task with obligations, the label is the outcome of the grade. It tests only the obligations of the messages that the client got before that request.

| Count in arm A | Requests |
|---|---:|
| Runs (runs with an error) | 72 (7) |
| Work requests with a label | 1,048 |
| Label "pass" | 174 |
| Label "fail" | 874 |
| Requests that changed the grade of the folder | 35 |
| Write requests with a label | 248 |
| Middle steps with a label (a tool call after a tool result) | 830 |

| Reason for no label in arm A | Requests |
|---|---:|
| Side call: it has no tools, so it has no action | 72 |
| Engine call of an endpoint | 0 |
| Refused by a limit of the run | 33 |
| No reply: the run ended first | 0 |
| The client did not get the reply | 13 |
| Another client session worked in the same folder | 0 |
| Graded only by the final work folder | 2 |
| No check of the folder after the request | 0 |
| The check of the folder gave no verdict | 0 |

**Sets that the bench does not use.**

| Set | Labelled requests | Reason |
|---|---:|---|
| Arm B of the round | 1,127 | The replies came through the prototype of the endpoint, not the stock engine. |
| Arm C of the round | 889 | The same reason as arm B. Arms B and C would also make the GPU budget three times larger. |
| The calibration runs | 757 | They used an earlier suite. They set the limits of the round. |

A write request is a request whose reply calls the tool `write` or `edit`.

## How the bench gets the work folder before a write

The relay of Phase 0 copied the work folder at each request, but it kept only the final work folder of each run.
So the bench makes the work folder again with a replay. `scripts/eval/phase0_replay.py` runs the stored run again with no model.
A stand-in engine gives the stored replies in their order. The client and the grader run as in the round.

- The replay starts from the seed folder of the task. It never starts from a final work folder.
- With `--stop-after N-1`, the stand-in gives a final text reply after stored request N-1. The final work folder is then the folder before request N.
- A candidate for request N starts from that folder. The candidate step is in the next pull request.

**A worked replay.** One stored run of arm A has 8 requests: 7 work requests and 1 side request.
The full replay gave the same arrival check and the same grade for each of the 7 work requests.
The final work folders have the same files. The run row has the same calls, tokens, stop, check and grade.
In this run, one write changed the grade from fail to pass, and a later write changed it from pass to fail.
A replay with a stop after the second write gave its stored arrival check (pass) and its stored grade (fail).
The messages of the client differ in one place only: the date in the system message of the client.

**All runs of arm A.** The bench replayed each of the 72 runs in full.

| Result of the replay | Runs |
|---|---:|
| The same arrival checks, grades and final work folder, and only the date differs in the messages | 64 |
| The same, but some tool results differ: the same length, other characters | 4 |
| The same arrival checks and grades, but the final work folder differs: one compiled Python cache file | 1 |
| The same arrival checks and grades, but tool results and two JavaScript Object Notation (JSON) files of the work folder differ | 2 |
| No replay: the relay stopped the run at its first call | 1 |

`scripts/eval/verifier_bench_inventory.py` makes this table from the full replays (see "The private inventory").
The 71 runs that replay gave the same arrival check and the same grade for each of their 1,061 work requests.
The cause of the differences in the tool results is not established. The grades do not change.

The relay stopped one run because its first call, a side call, asked for no output limit and generated 32,242 tokens.
The relay of the round gave such a call the rest of the token limit. Since #1293, the relay gives it 4,096 tokens.
This run has one labelled write, in request 2. Request 1 is the side call, so the folder before the write is the seed folder.
But the label of a candidate comes from a replay that gives the candidate as the reply of request 2.
That replay stops at request 1, so no candidate of this write can get a label.
So the selection has 247 write requests, and this write is missing with this reason.
Step B scores the stored reply and needs no replay, so step B and the label file keep this write.

**State that the replay does not recover.**

- The date in the system message of the client. The client writes the current date into this message.
- The exact text of some tool results, and two JSON files in two runs. These runs keep their grades, so they stay in the bench.
- A compiled Python cache file. It holds the time of its source file.
- State outside the work folder: the memory of the client and the cache of the engine. The replay starts a new client, and the stand-in engine has no cache.
- The run that the relay stopped. Its one write is not an input of the selection.

## Set T4: the recorded sessions of the owner

**The weak label.** An item of T4 is a reply that the client delivered to the owner.
The label is "corrected" if the next message of the owner asks to change, fix or do again the work of that reply.
The label is "not corrected" if the next message moves on, accepts the work or starts a new topic.
A reply with no next message of the owner has no label.

**Which outputs have comparable labels.**

- A delivered reply at the end of a turn has a label. It can test line 4 of step B (Part 3c, section 3c.6) for the end of a turn.
- A tool call in the middle of a turn has no next message of the owner. It has no label.
- A correction labels only the delivered reply. It gives no label to a candidate that the owner did not see.
  So T4 cannot test the transfer of the selection (Part 5, experiment L3).
- Two delivered replies of one task answer different messages, because the second reply sees the correction. So they are not a choice between alternatives.

**The missing evidence.** The bench needs the 49 sessions with their messages. A search found no copy on the agent host or on the development server.
No session store of the personal model was found. So the bench has 0 eligible items of T4, and 49 are missing.

**The limit, before any booked run.**

- The transfer check of the selection has no measure, even with T4.
- The transfer check of line 4 of step B has no measure without T4.
- `selection_decision` and `route_decision` give "no verdict" when the transfer value is missing.
- The bench does not replace T4 with another set, and it does not claim a pass.

## The registered comparison

No threshold, wording or model is fit to T3 or T4. The labels of T3 only test.

**Fixed parts.**

| Part | Value |
|---|---|
| Model and engine | The pins of the T3 table. The engine flags of the round. |
| Candidates | 3 for each labelled write request, with seeds 31, 32 and 33. The request adds `logprobs` true and `top_logprobs` 20 for arm c. |
| Sampler | The stored request body and the seed. The engine uses the default sampler of build 12921. |
| Output tokens | 4,096 for each candidate, as in the round. |
| Budget | About 25 GPU hours: 20 for the candidates and 5 for the scores. Bookings of 120 minutes or less. |
| Inputs | The private label file of T3 and the private manifest (see "The private inventory"). |

**The self-check.** The main model reads one turn and one statement. It answers with one token.

- The request: one user message, `max_tokens` 1, `temperature` 0, `logprobs` true, `top_logprobs` 5000, and `enable_thinking` false.
- The turn: `Task:\n{task}\n\n{work}\n\nAnswer:\n{answer}`. The task is the user messages of the request.
  The work is the last 12 tool calls of the request with the last 2 lines of each result. A request with no tool call has the work sentence of Part 3c, section 3c.10.
- The question: `{turn}\n\nStatement: {statement}\nIs the statement true? Answer with one word: yes or no.`
- The result statement: "The output of this turn is good, and it agrees with the task."
- The step statement: "The next action is a good next step for the task." It is for a tool call in a request that holds a tool result.
- The score: log P("yes") minus log P("no"). "Yes", " yes" and "yes" are one word.
- A word that is not in the 5,000 tokens gets the probability of the last listed token. If both words are missing, the output has no score.
  An output with no score goes to more stages, and it ranks below each scored candidate. The report gives the mean of P("yes") + P("no").
- The deliver threshold is the score −6.97, for the result statement only. A score at or above it delivers.
  The threshold came from a reading of the 20 top tokens. The report gives the count of readings where a word is not in the 20 top tokens.
- Each model arm runs two times: with the text of the output and its tool calls, and with the tool calls only.

**Middle steps.** The step statement has no threshold (Part 3c, section 3c.10). The bench reports the order of the middle steps only: the AUROC (see "Measures") over all tasks and inside one task.
Lines 1 to 3 of step B use only the outputs with the result statement. The threshold for middle steps stays with issue #1152.

**The arms of the selection.** Each arm scores the same 3 candidates of a write request.

| Arm | Registered rule |
|---|---|
| a | A random choice. The bench uses its expected value: the good share of the candidates. |
| b | The length of the output in tokens. The report gives both directions, and the bench uses the better one. |
| c | The mean token log-probability, and the mean entropy over the 20 top tokens. The bench uses the better of the two. |
| d | The size of the behavior cluster: a larger cluster ranks higher. Two candidates are in one cluster if their tool calls have the same names and the same arguments with sorted keys. A text reply clusters by its text with whitespace made the same. |
| h | The turn verifier: the checked facts as a gate, then the self-check. The rank key is (not gated, score). |
| k | GLiDE-0.4B with one output for each call. It is a possible input of the verifier only. "Arm k" below gives its inputs. |
| Control | The self-check of a turn with the task text only: no work and no answer. An arm that is not above the control measures the difficulty of the task. |

**Arm k.** The bench runs GLiDE-0.4B as Part 3c, section 3c.7 ran it.

- The model: `fastino/GLiDE-0.4B` revision `6bda7ab`, with the code of the model (its folder `glide`). It runs on the CPU in 32-bit numbers with no network.
- The state: the turn of the self-check, with the same text as arm h. Arm k also runs with and without the text of the output.
- The question: the true-or-false form of GLiDE (type `noul`) with the instructions `Statement: {statement}\nIs the statement true?`.
  The statement is the statement of arm h for the same output: the result statement or the step statement.
- The score: log(p / (1 − p)). p is the `noul` answer, held between 0.000001 and 0.999999.
- A long input: GLiDE reads 7,999 tokens at most. The code of the model keeps the first 1,024 tokens and the end. The report gives the count of such inputs.

**The control.** The control is the self-check with the same request, statement and score as arm h. The turn is `Task:\n{task}` only.
The 3 candidates of a write request have one task, so the control gives them the same score. In the selection, the control is a tie, so it equals random.

**The arms of step B.**

- The free facts. The signal is the count of these failure signs. The turn is the part of the request after the last user message.
  1. The last tool result is an error of the client: it starts with `{"error":`.
  2. The last shell result ends with `Exit code: N`, and N is not 0.
  3. The last tool result holds "error", "traceback", "exception" or "failed", in any case.
  4. The turn or the output changes a file with `write` or `edit`, and no shell call comes after the last change.
  5. Each failed call of the turn adds 1. A failed call is a sign 1 or a sign 2 result.

  The bench uses the smallest count that sends 5 % or less of the good outputs.
- The checked facts as a gate, then the self-check. A checked fact is the last shell result after the last change of the turn. A nonzero exit code sends the output to more stages.
- The self-check alone.
- The trained critic `OpenHands/openhands-critic-4b-v1.0`. It is a reference only, not a candidate for the product.
  - The model: revision `80369c1468c5f0cad30f3cd8e9b8b7371e9d9b41`, in 16-bit brain floating point (bfloat16) on a GPU booking.
  - The engine: vLLM 0.35.0 in its classification mode, with the remote code of the model and a limit of 65,536 tokens.
  - The input: the messages of the stored request, then the output as the last assistant message, and the tools of the request.
    Each message keeps its role, its text and its tool calls. Without the text of the output, the last message holds its tool calls only, as in arm h.
  - The input form: the template file `chat_template.jinja` of the critic at the revision above, SHA-256 `64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326`.
    It renders the messages and the tools, with no generation prompt. It is the same text as the template of `Qwen/Qwen3-4B-Instruct-2507` at commit `cdbee75f17c01a7cc42f958dc650907174af0554`.
  - The bench does not use the software kit of the critic for the input. The `APIBasedCritic` of the OpenHands software-agent-sdk 1.68.0 (commit `ba2d18e0116df7274451156571d9e0f638a13594`) keeps only the role and the text of each message.
    It also loads its template from the main branch of the Qwen model at run time, so its form is not pinned.
  - The score: the first of the 27 probabilities that vLLM gives. The label list of the kit 1.68.0 names it `success`.
  - An input over 65,536 tokens has no score. It goes to more stages, as an output with no score of the self-check.
  - If vLLM 0.35.0 cannot serve the critic, the critic has no score, and the report says so. The decision rules do not use the critic.

**Measures.**

- The selection: the share of the gap between random and the oracle that an arm closes. The oracle takes a good candidate if one exists.
  The label of a candidate is the grade after a replay that gives the candidate as the reply of its request.
  The bench adds the chosen shares, random and oracle over all write requests before the division. If the oracle equals random, the share has no value.
- A tie at the top is a random choice.
- The area under the receiver operating characteristic curve (AUROC) is given over all tasks and inside one task. A tie counts as one half.
- Step B scores the stored reply of each labelled request of T3. The label of T3 is its label.
- Step B uses the four lines of Part 3c, section 3c.6. "At or above" the threshold delivers.
- Line 3 counts each output with a score at or above the threshold, also an output that the gate sends to more stages.
  This reading follows the words of line 3. It is stricter for arm h when the gate sends on bad outputs with a high score.

**Decision rules.** `scripts/eval/verifier_bench_rules.py` holds them, and the tests check each limit.

- The selection: arm h passes if it closes 25 % or more of the gap above the best of arms b, c and d, and T4 keeps half of that gain.
- The route and the end of a turn: arm h passes if each line of step B is true.
- A missing T4 value gives "no verdict". A gap of zero gives "no verdict".

**Stop rule.** One run. No tuning loop after the result.
If arm h does not pass, the verifier work stops and the owner gets a report (Part 8, section 8.9, item 4).

## Decisions

These decisions follow Part 8, section 8.9. The owner can change each decision.

- **T3 is arm A only.** Options: arm A; arms A, B and C; all runs. Arm A sends the requests of the client with no change, and the plan budget fits one arm (line 2).
- **A grade from the final work folder gives no label.** Options: use it; leave it out. The client can stop during the actions, so the point of the grade is not known (line 3).
- **A missing word gets the last listed probability.** Options: no score; a small constant; the last listed probability. The last experiment of Part 3c, section 3c.10 used the last listed probability (line 2).
- **The work folder comes from a replay.** Options: a replay with stored replies; a copy of the final work folder. The plan forbids a start from the final work folder (line 1).
- **Arms b and c use the better direction.** Options: a fixed direction; the better direction. A fixed direction can make a baseline weaker than it is, and a weak baseline favors arm h (line 3).
- **The middle steps are compared by order only.** The plan has no threshold for them (line 1).
- **The write of the run that does not replay is not in the selection.** Options: a replay with a shorter stored side reply; leave the write out.
  A shorter reply changes a stored input. One write of 248 is missing, and a later relay can add it again (line 4).
- **Arm k uses the statements of arm h.** Options: the statements of arm h; the direct question of Part 3c, section 3c.7, stage 2c.
  That section chose the direct question after it read the results, and it asks for the same question in both parts of an equal comparison (line 1).
- **The critic reads its own template with the tool calls.** Options: the form of the software kit of the critic; the template of the critic with the tool calls.
  The form of the kit drops each tool call. For a reply with tool calls only, the critic then reads no part of the output, and the variant without the text reads no output at all.
  In T3, 830 of the 1,048 labelled requests are tool calls after a tool result, and each of the 248 writes is a tool call.
  Part 3c, section 3c.6 runs each model arm with and without the answer text, so the critic must read the tool calls (line 1).

## The private inventory

The development server holds the private inventory. The repository has its fingerprints only.

| File | Entries | SHA-256 |
|---|---:|---|
| Manifest of the round (all arms) | 3,876 | `acc4021baf1a240efef3c1d11ccfc0506db2f25142aa65816cd11dfd39ce7e11` |
| Manifest of the T3 inputs (arm A and the suite) | 1,339 | `fc76927c776cf76d32a8770ea8d58646ae54909ceeb7e1e211555c2b0b7058b0` |
| Labels of T3 | 1,048 | `f191c1af274b846af840dfec34353c7eb957d78e432c07e77deecd66e354a6a2` |

These commands make the inventory. ROUND is the folder of the round, and the other names are private folders.
For each run of arm A, the replay command of `scripts/eval/README.md` makes a full replay, with no `--stop-after`, in REPLAYS/RUN.

```sh
(cd ROUND && sha256sum -c --quiet audit/first-round.sha256)
python3 scripts/eval/verifier_bench_inventory.py ROUND REPLAYS OUT
```

The first command checks each of the 3,876 entries of the round manifest. Each file is the same.
The second command writes the manifest and the labels of T3 to OUT, and it prints their hashes, the counts and the table of the replays.
`verifier_bench_inputs.py ROUND/B` and `ROUND/C` give the counts of arms B and C.

Each label line has these fields. It holds no message, file or check output.

- `run`, `task` and `seed`: the stored run.
- `request`: the number of the request in its run.
- `label` and `before`: the grade after the request and the grade before it.
- `tools`: the names of the tools that the stored reply calls.
- `write`: true if the reply calls `write` or `edit`.
- `after_tool_result`: true if the request holds a tool result.
- `pre_write_stop_after`: the `--stop-after` value of the replay that gives the work folder before the request.

## Limits

- T4 is missing, so no decision of experiment L3 can pass.
- T3 is one model, one client and 24 tasks. A result on T3 does not show transfer.
- The replay does not recover the date in the system message, some tool results or the state outside the work folder.
- Since the round, the harness changed. One run does not replay with the current relay, so the selection has 247 of the 248 writes.
- The model card of the critic does not give the input form of its training. Its software kit drops the tool calls, so the training can have had no tool calls.
  Then the input of the bench is outside the training of the critic, and the reference can be weaker than the critic is. The report gives the critic with this limit.
