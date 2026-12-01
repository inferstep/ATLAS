# Part 4: The research items

Read [README.md](README.md) first. It defines the terms and the evidence labels.

This part covers the three research ideas of ATLAS 3.x (the Geometric Lens, the steering vector, the V3 pipeline) and the engine.
For each one it tells what the idea was, what the records show, what release 4.0 does, and which experiment decides the future.

The owner asked that failed research is improved and re-scoped, not only removed. The method for this is the same for each item:

1. Name the defects that the records confirm.
2. Name the hypotheses that the records cannot decide.
3. Find the cheapest experiment that separates them.
4. Write the decision rule before the run.
5. Give the item a new role only if the experiment supports the role.

---

## 4.1 The Geometric Lens

### What it is

[RECORD] The lens scores a piece of generated code from the hidden states of the model. It has two parts.

- **C(x)** is a small neural network (about 2.16 million parameters) on the mean of the last-layer hidden states.
- **G(x)** is a tree model (XGBoost) on the same vector after a reduction to 128 dimensions.

[RECORD] ATLAS 3.x uses the scores in five places: a corrective message in the agent loop, the number of candidates, a veto, the selection of the winner, and service availability.
ADR 0011 makes the lens required: when it is down, ATLAS answers HTTP 503.

### What the records show

[RECORD] `research/04-lens-and-v3-audit.md` has the sources.

**No valid measurement shows a gain.** The A/B of #281 gave 20 of 28 with the lens and 23 of 28 with a neutral lens (p = 0.53). Each earlier gain was withdrawn or was null.

**Confirmed defects in how the lens was trained and tested.**

| # | Defect | Effect |
|---|---|---|
| 1 | The split is by sample, not by task. One task gives several samples. | The score can learn "this task is hard" in place of "this code is wrong". |
| 2 | The checkpoint of C(x) and its reported AUC use the same split. | The reported number is too high. |
| 3 | The reduction for G(x) is fitted on all samples before the folds. Early stopping uses the scored fold. | The reported number is too high. |
| 4 | The training set is small: 287 and 314 samples for the default model. | High variance. |
| 5 | Raw C(x) rises with length: 1.84 at 20 tokens, 13.91 at 305 tokens. | The score can be a measure of length. |
| 6 | The models were fitted on vectors of whole files. ATLAS applies them to single tokens and to edit fragments. | The input in use is not the input in training. |
| 7 | Older labels came from grading with printed examples only. | 14 of 90 "pass" labels were wrong. |
| 8 | On release 3.1.6, the shipped files did not match the model: each input got 0.6142. | The lens gave no signal in that release. |

**Costs of "required".**

- A model without lens files cannot run at all (HTTP 503).
- The scoring input has a limit of 2,048 tokens. The generation budgets are 4,096 to 12,288 tokens.
- Each candidate costs 3 to 7 seconds.
- The engine must run with `--embeddings --pooling none`.

### What the records do not show

[INFERENCE] The records do not show that the hidden states hold no signal for correctness. Each test so far had at least one of the defects above.
[LIT] Published probes for code correctness reach an AUROC of about 0.8 in distribution, with 0 to 5 points of selection gain on models of 7 to 8B.
So a real but modest signal is possible. A large gain is not probable.

### The first look of 2026-11-11

[MEASURED] The author ran one test on stored data, on a CPU. The script is `research/scripts/lens_first_look.py`.

**Data.** Run `gemma_lens` of 2026-06-05 on the dev server: 314 LiveCodeBench tasks, one candidate of the default model for each task, 200 pass and 114 fail.
Each candidate has its stored hidden-state vector (3,840 numbers). The stored lens score is 0.0 for each candidate, so the shipped C(x) could not be tested.
The test fitted a new linear probe on the stored vectors. Each fit used only the training folds.

**Question.** Which score tells a passing candidate from a failing candidate? The measure is the AUROC: 0.5 is chance, 1.0 is perfect.
The "free baseline" is a fit on two numbers that cost nothing: the code length and the difficulty label of the task.

| Score | AUROC | 95 % interval of "score minus free baseline" |
|---|---|---|
| Code length (shorter code passes more often) | 0.707 | −0.018 to +0.030 |
| Free baseline (length and difficulty) | 0.701 | |
| Probe on the hidden-state vector (the lens idea) | 0.733 | −0.032 to +0.100 |
| A model of 0.8B with no training, probability of "yes" (Qwen3.5-0.8B) | 0.543 | −0.246 to −0.067 |

**Reading, by the rule written before the run.**

- The hidden states separate pass from fail (0.73). This agrees with the earlier lens tests.
- The code length alone gives 0.71. The interval of the difference holds zero and is wide. The test cannot show a signal of the probe above the length, and it cannot exclude one.
- The small model with no training is worse than the free baseline. In this form it is not a verifier.

**Limits.** One candidate for each task, so the test cannot show which of several candidates is the best one. One prompt for the small model, and no training.
22 programs were cut at 12,000 characters. The labels are from the old run.

**The control of 2026-11-11** (`research/10-cap-and-controls.md`, section 3). The owner asked for a test on the data of today that shows a reason to keep the lens.
The control asks: do the hidden states hold more than free features of the text? It uses the same 314 tasks and the same folds.
A plain classifier gets 50 numbers from the words of the program text. It sees no hidden state.

| Score | AUROC | 95 % interval |
|---|---|---|
| Length and difficulty | 0.701 | 0.635 to 0.763 |
| Words of the program text | 0.733 | 0.670 to 0.789 |
| All free features | 0.743 | 0.684 to 0.798 |
| Probe on hidden states | 0.733 | 0.671 to 0.790 |
| All free features and the probe | 0.736 | 0.676 to 0.794 |

[MEASURED] The words of the program give the same AUROC as the hidden states. The probe adds −0.050 to +0.039 to the free features.
The lens was built for the selection among candidates of one task. No stored run has more than one program for a task, so no stored data can test that job.

### Why ATLAS wanted the lens

The need was a check of generated code that needs no run of the code. That need is larger in release 4.0, because the endpoint cannot run code at all (Part 3, section 3.1).
The flow of [Part 3a](3a-turn-flow.md) has four jobs for such a check:

1. **Risk.** Before a write turn goes to the client: is this reply probably wrong? The answer decides if ATLAS spends more compute (Part 3a, section 3a.4, the difficulty route).
2. **Selection.** With 3 candidates: which one goes to the client?
3. **Decision questions.** Yes or no questions that 3.x answers with phrase lists, for example "does this reply promise work and then stop?".
4. **The end of a turn** (added on 2026-11-12). Is the work of this turn successful? This is the main job. [Part 3c](3c-turn-verifier.md) has the turn verifier that does it. It is a ready model that cannot generate text, and it is not trained on benchmark runs (the owner's rule of 2026-11-12). **Changed on 2026-11-14:** after step A, the verifier is the checked facts as a gate, and then the self-check of the main model (Part 3c, section 3c.2).

### Decision for release 4.0

**The lens is sunset from release 4.0** (2026-11-11). The owner's rule: if no test on the data of today shows a reason to keep the lens, sunset it.
The control above shows no reason. This is a decision by cost and evidence. It is not a proof that hidden states hold no signal.

- Each measured number puts the lens at the level of free text features. [LIT] arXiv 2611.07876 found the same for probes on other models.
- The lens ties the product to one engine with a research patch, and it needs a new fit for each base model.
- The selection test that could change this decision needs new generation on a GPU. The budget goes to the three other contenders, which need no hidden states.

1. **The lens is not in the request path of the endpoint.** ADR 0011 is superseded by a new decision record.
2. **One rule of ADR 0011 stays:** a check that did not run is visible as "not run", never as a pass. It becomes a rule of the whole endpoint (Part 3, section 3.1).
3. **The lens is deleted from `dev` and `main`:** the service `geometric-lens`, its code, its data and each connection to other code.
   The owner's direction of 2026-11-11: no sunset code stays in the tree. The git history and the 3.1.x tags keep each file.
   Part 6, section 6.11 lists each connection, the gap that the deletion leaves, and what fills it.
4. **The Geometric Lens is removed. It has no return path.** The jobs of a scorer go to the turn verifier of Part 3c (see decision D4).
5. **The loop detector is a plain text check** (compression ratio, repeated word sequences). [RECORD] The working use of G(x) was a veto on degenerate output.
   Experiment L2 does not run, because it compared the text check with the lens. The text check gets its numbers from a replay on the recorded streams of #261 (Part 5, section 5.6).
6. **Release 4.0 needs no hidden states from the engine.** A stock engine is sufficient.

### Decision D4: the verifier track

**State: the owner set the direction on 2026-11-11.** On that date, the owner wanted the lens fixed and tested until it works.
If new tests show no value, the plan finds why ATLAS wanted the lens, and it finds a stronger alternative.
The control of 2026-11-11 is that case. The Geometric Lens is removed. It has no return path. The track continues with the alternatives.
The owner prefers an alternative that needs no new fit for each base model, for example a very small model that works as a verifier.

**What the past tests showed, and what they did not show.** They showed that the lens score separates passing code from failing code. The first look above reproduces this.
They did not show that ATLAS delivers more tasks with the lens. [RECORD] The one valid A/B gave 20 of 28 with the lens and 23 of 28 without it.
[MEASURED] The first look adds one reason: most of the separation is also in the code length.

**The verifier track.** It is a required part of release 4.0. The self-check of the main model is the core of the turn verifier, after the checked facts (Part 3c). No other signal replaces it. Another signal can enter only as an input, with a measured gain on turns of our model and a decision of the owner. GLiDE-0.4B was tested and is a weak candidate only (Part 3c, section 3c.7).
The table below lists the signals that the bench compares. Contender a was the fixed lens. It left the bench on 2026-11-11.

| Contender | What it is | A fit for each base model | Engine | More memory |
|---|---|---|---|---|
| b. A small decision model | A model of 0.8 to 2B, loaded beside the main model. It reads the task and the candidate and answers yes or no. The score is the probability of "yes". Two forms: with no training, and trained one time offline. The trained form does not run (the owner's rule; Part 3c, section 3c.9). **Changed on 2026-11-12:** a verifier model of the product is a ready model that cannot generate text, with no training on benchmark runs (Part 3c, section 3c.2). The trained form is the last resort and is not planned. | No. One model serves each base model. | Stock | [INFERENCE] About 1 to 2 GB |
| c. A self-check of the main model | The main model answers the same yes or no question. The prompt is in its cache, so the cost is small. | No | Stock | None |
| d. Free signals | The length, the token log-probability (the output confidence), the failure counts of the ledger, the agreement between candidates. | No | Stock | None |

[LIT] Jev of TypeSafe is the model that the owner named. It is a hosted decision model: it answers typed questions with a probability, in about 100 ms.
It is a service on the network, so the code of the user would leave the machine. Contender b is the local form of the same idea.
[MEASURED] A model of 0.8B with no training failed the first look.
[MEASURED] GLiDE-0.4B, a ready decision model, was worse than the self-check on most parts of stage 2 (Part 3c, section 3c.7).
So the bench tests GLiDE only as a candidate for an input. No trained form runs.
[LIT] A judge compares two candidates better than it scores one (`research/02-test-time-compute-and-selection.md`). The bench thus tests the pairwise form for the selection job.

**The verifier bench** (experiment L3 of Part 5, section 5.6). Changed on 2026-11-17.
Its data are the stored requests of the Phase 0 runs on the development split (set T3 of Part 3c), with the hidden check after each request.
For each stored write request, the bench adds 3 candidates. Each candidate gets a label from the hidden check.
The bench has no task of LiveCodeBench (the owner, 2026-11-16). The recorded sessions of the owner (set T4) are the transfer check.
Each contender scores the same stored outputs.

**The pass rule** (written before the run). A contender passes the bench only if both lines are true:

1. It closes 25 % or more of the gap between random selection and perfect selection, above the best free signal.
2. It keeps half of that advantage or more on the second set.

This rule is for the selection (job 2). The rule for the route and for the end of a turn is in Part 3c, section 3c.6, step B.

**If a contender other than c passes,** it can enter only as an input, by the rule of the verifier track above.
**If contender c does not pass,** the factory stops the verifier work and reports to the owner (Part 3c, section 3c.6, step B). The plan has no second design.
One run. No tuning loop after the result.

**Timing.** The verifier bench runs in Phase 2 on the dev server. It needs no endpoint. Its result comes before the candidate step of Phase 3.
The turn verifier is still a GATED mechanism after the bench: its Phase 3 arm must show a gain in delivered tasks (Part 8, section 8.2).

**After the decision.** The request for comment for ADR 0014 opens in Phase 1 (Part 8, section 8.7). The record says that the Geometric Lens is removed and has no return path. The self-check of the main model is the core of the turn verifier, after the checked facts (Part 3c). No other signal replaces it. Another signal can enter only as an input, with a measured gain on turns of our model and a decision of the owner. GLiDE-0.4B was tested and is a weak candidate only (Part 3c, section 3c.7).

### Where the lens fits, and where it does not

The owner asked on 2026-11-11: can the lens help the context method, relatedness, or a check of the token sampling? If it cannot, the plan must remove it.

| Possible job | Verdict | Reason |
|---|---|---|
| The context method (Part 3b): find the items that a turn needs | No role | The lens needs one forward pass of the main model for each item, on the one GPU. [LIT] The hidden states of a decoder model are weak for search without training (LLM2Vec, arXiv 2404.05961). [MEASURED] A text match with no model found 99 % of the needed names (`research/09-context-recall-replay.md`). |
| Relatedness (Part 3b, section 3b.8) | No role | Relatedness is a fact: the target is in the working set, or it is not. A score adds nothing to a fact. |
| A check of the token sampling | Not the lens. Contender d does it. | A check for each token needs the hidden state of each token. Only a changed engine gives that. The token log-probability is a signal for each token, and the standard interface of llama.cpp, vLLM and SGLang gives it. |
| Risk of a turn (job 1) | No role | [MEASURED] The control of 2026-11-11: free text features give the same AUROC. |
| Selection between candidates (job 2) | No role. Not tested. | No stored data has several candidates for one task. See the evidence below. |

**New evidence for jobs 1 and 2.** [LIT] arXiv 2611.07876 tested probes for code correctness inside one task and under a change of the data.

- Inside one task, under a change of language, the AUROC is 0.58 to 0.64. Over all tasks it is 0.67 to 0.81. The number over all tasks overstates the selection value.
- A probe that sees only the problem text reaches 0.891 over all tasks. So a large part of the signal is the difficulty of the task, not the quality of the candidate.
- Under a change of benchmark, the trained methods fall to 0.453 to 0.485. The output confidence of the model gives 0.552 there, with no training.
- The output confidence is stable under a change of language (0.759 and 0.755).

[MEASURED] The first look above agrees: the probe gave 0.73, and the code length alone gave 0.71. The control agrees also: the words of the program gave 0.73.

**What this changes.**

1. The verifier bench gives each AUROC two times: over all tasks, and inside one task. A control arm sees only the task text (Part 5, section 5.6).
2. The token log-probability is a named part of contender d. It needs no fit, and each engine with the standard interface gives it.
3. **The engine tie.** The lens needs hidden states, so it needs llama.cpp with the research patch or the embeddings mode. The plan now keeps the design independent of the engine (section 4.4).
   This tie is one reason for the sunset. Contenders b, c and d work with a stock engine.

**The expectation of the third version, and the result.** The author expected that the lens does not pass for the selection job. The risk job was a chance.
The control of 2026-11-11 removed that chance for the stored data. The owner's rule then decided: the lens is sunset ("Decision for release 4.0" above).

**The sunset work.** It is a part of work item 2.8 (Part 8, section 8.8):

1. One series of pull requests deletes the service `geometric-lens`, its code, its data and each connection (Part 6, section 6.11).
2. ADR 0014 records the result and the reason. ADR 0011 gets the state "superseded".
3. The README and the docs no longer name the lens.
4. The job "Name guard" fails for each file that names the lens again (Part 6, section 6.8).
5. The 3.x loop stops without the lens. Decision D2 tells if the loop gets the fills of section 6.11, or leaves in the same series. Decided on 2026-11-17: the loop leaves in the same series.

### The experiments of the verifier track

Part 5, section 5.6 has the method for each.

| # | Question | Needs | Result decides |
|---|---|---|---|
| L1 | On stored data: is a probe on the hidden states above a length baseline? | Done on 2026-11-11, on a CPU (the first look and the control above). | The probe is not above free text features. The lens is sunset. |
| L2 | Does the G(x) veto find loops better than a text check? | Does not run. | The lens is sunset. The endpoint uses the text check. The replay is done on 2,145 older recorded streams, because the streams of #261 were not found (`research/14-loop-text-check-replay.md`). |
| L3 | The verifier bench: does the turn verifier pass the rule above? | About 25 GPU hours on the dev server. Hidden-test labels. | If the turn verifier enters the product, or the factory stops the verifier work and reports to the owner. |

## 4.2 The steering vector

### What it is

[RECORD] A control vector for llama.cpp, built as the mean difference of hidden states over 1,000 pairs of prompts, at 75 % of the model depth.
It pushes the model toward ATLAS's own tool `structural_edit`. It is always on, at scale 0.5, when a marker file matches the model.

### What the records show

- [RECORD] The A/B on the default model showed no measurable effect. The model without the vector already selects `structural_edit` in 95 % of the probes (#239).
- [RECORD] `structural_edit` on a Python method succeeded 0 of 16 times in block 1. The vector pushed toward a tool that failed.
- [RECORD] The bare-model baseline of block 1 also ran with the vector. So no whole-task comparison of "with" against "without" exists.
- [LIT] No end-to-end evidence for activation steering in coding agents exists. Prompting beats steering on Gemma 2 (AxBench).

### Decision for release 4.0

1. **Off in the default image.** A third-party client has no `structural_edit` tool, so the vector has no target.
2. **The method is parked.** The build script stays until experiment S1 gives its result. Then it has a consumer, or it is deleted (Part 6, section 6.10). It uses the stock tool `llama-cvector-generator`, so it does not need the hidden-states patch.
3. **One measurement can close the open question** (experiment S1, Part 5): the same tasks through OpenCode with the vector on and off. It costs one GPU booking. It is optional, and release 4.0 does not wait for it. If the result shows no difference or harm, the vector file leaves the release.
4. **The proof run has the vector off in both arms.**

### What a new role would need

[INFERENCE] A steering vector could, in theory, push toward a behavior in place of a tool name, for example "call a tool, do not describe the call".
This is a new research question with no support in the records. It is not in the 4.0 plan. If someone proposes it, it needs a baseline of prompt text first, because prompt text is cheaper and is the stronger method in the literature.

## 4.3 The V3 pipeline

### What it is

[RECORD] For one write of one file, V3 runs: probe → self-tests → score → early exits → number of candidates → PlanSearch → DivSampling → sandbox, vetoes, selection → PR-CoT repair → Refinement Loop.
It has no flag for each stage. The default budget is 300 seconds. Three candidates cost about 162 seconds. A session has a median of 7 V3 calls.
V3 is the part of ATLAS that spends more compute on one answer of the model, to make that answer better. The number of candidates is its test-time compute scaling.

### Decision for release 4.0 (the owner, 2026-11-11)

**The V3 pipeline stays in release 4.0, with each stage.** The fifth version of this plan took V3 out of the request path. The owner rejected that.
The owner's reason: V3 is the whole pipeline that takes the data of the model and improves them. Only the data that go in and the data that come out change.

1. **The input changes.** In 3.x, the loop of ATLAS calls V3 with a problem text, a file path and the file. In 4.0, the input is one request of a client: the transcript, the tool list and the first reply of the model.
   "The first reply" is the answer that the model makes to this request of the client. ATLAS has not sent it to the client yet. It is candidate 1.
2. **The output changes.** In 3.x, V3 returns one file body to the loop. In 4.0, the result is one assistant message for the client: the answer that is most probable to be correct for the task.
   It is a text answer, or a tool call in the schema of the client.
3. **The stages stay:** the probe, the self-tests, the number of candidates, PlanSearch, DivSampling, Budget Forcing, the sandbox test with selection, PR-CoT repair and the Refinement Loop.
4. **The stages are worked through.** The records show a defect in most stages (the table below). Each defect is a work item of release 4.0. It is not a reason to delete the stage.
5. **No stage leaves the product without an owner decision.** If a repaired stage shows no gain in its test, the author gives the numbers to the owner.
6. **The lens leaves V3** (section 4.1). The two jobs of the lens in V3 get other signals (the table below).

### Each stage: the defect of today and the change for 4.0

"Flow test" is the test of 2026-11-11 below. [LIT] sources are in `research/02-test-time-compute-and-selection.md`.

| Stage | Defect of today | Change for release 4.0 | Test of the signal |
|---|---|---|---|
| Probe (the first candidate) | [MEASURED] V3 makes its own first candidate. It has no input for the reply that the model gave. | The first reply of the model is the probe. | Flow test, case 1: zero more model calls. |
| Early exit | [RECORD] It never fires for Python (#234). [MEASURED] A correct first reply cost 2 more model calls and each later phase. | A reply that passes the response gates and has a p at or above the deliver threshold of the turn verifier leaves V3 immediately (Part 3c, section 3c.3). | Flow test, case 1. The replay number: how often the exit fires on recorded turns. |
| Self-generated tests | [RECORD] As a gate, they were wrong for 21 of 36. [LIT] 37 to 54 % of the tests of an 8B model are wrong. | They do not remove a candidate. A generated input is a crash check: a candidate that crashes on it loses rank. | A seeded test: a correct candidate with a wrong generated test is not removed. |
| Number of candidates (test-time compute scaling) | [RECORD] The lens score gave +0.0 points as the selector. [MEASURED] With no lens score, V3 makes 1 candidate each time. PlanSearch and DivSampling then never run. | The difficulty route, in the same request: p of candidate 1 is below the deliver threshold of the turn verifier, or candidate 1 fails a response gate or the scratch sandbox. A failure at the client goes to the repair stage, not to new candidates. | The replay number of each signal. Experiment V1. |
| PlanSearch | [RECORD] The gain was withdrawn. [LIT] Gains are for many candidates on large models. | Its input is the request packet: the task, the known file text and the real errors of earlier attempts. | Experiment V1: the share of delivered tasks that this stage decided. |
| DivSampling | [RECORD] No isolated evidence. [LIT] Gains at 100 candidates on a large model. | The method does not change. It gets a flag, so that its gain can be measured alone. | Experiment V1, the same number. |
| Budget Forcing | [RECORD] Half implemented. [LIT] Evidence is for mathematics on a 32B model. | The stage is completed: an upper limit and a forced extension of the thinking tokens, as fields of the model profile. | Experiment V1, the same number. |
| Sandbox test and selection | [RECORD] No behavioral check for Python. 9 of 12 candidates read standard input. [MEASURED] A candidate passes when it runs with exit code 0. | The scratch sandbox gets the files that the transcript shows. A candidate that needs an unknown file is "not checked", not "failed". The rank uses the sources of Part 3a, section 3a.4. | A seeded test for each kind of candidate: a crash, a wrong file, a correct file. |
| The file of today as a candidate ("incumbent") | [MEASURED] When the new candidate crashes and the old file runs, V3 returns the old file with "passed". No repair stage runs. | "The old file is the best" is a result of its own. It starts the repair stage. It never becomes a tool call that changes nothing. | Flow test, case 2. |
| PR-CoT repair | [RECORD] It solved 3 of 94, with 6 to 8 calls each. [LIT] Repair with real execution feedback has the best gain for each call. | It gets the exact error. Inside the request, the error is from a response gate or from the scratch sandbox. Across requests, it is the real tool result of the client. | A seeded test: the repair prompt holds the exact error. Experiment V1. |
| Refinement Loop | [RECORD] 453 of 487 entries ran zero iterations. [LIT] Gains stop after 2 to 3 rounds. | It is the stage after PR-CoT. It makes a new hypothesis from each failure of the turn. The ledger holds the position of the turn between requests. | A replay of a recorded session with a failed write. |
| Output | [RECORD] V3 reads fenced code blocks only, and returns one file body. | A candidate is one answer: text, or a call of any tool. A file body from V3 becomes a tool call of the client: `write`, or `edit` with the smallest changed block. The response gates check the call. | [MEASURED] Flow test: the call passed each gate. |
| Prompts | [MEASURED] Each stage prompt starts with the markers of one chat format (ChatML). | Each prompt goes through the chat template of the engine (`modelio`). | The engine conformance suite. |
| Time | [RECORD] 3 candidates cost about 162 seconds. [MEASURED] 3 failed candidates caused 15 model calls. A budget of 1 millisecond did not stop the first 2 calls. | V3 has no time budget (the owner, 2026-11-17). Its limit is a count: the candidates and the repairs of Part 3, section 3.9. V3 checks the count before each model call. The stream sends the thinking of each stage as it comes (Part 3, section 3.12). | A test with a fake engine at two speeds: the number of model calls of one request is the same, and it is never above the stated maximum. |

### The flow of a turn through V3

**One turn is one pipeline run** (the owner's definition of 2026-11-11). A turn starts with a request of the client. It ends when the turn verifier says so, or at the stop rule below. A pass at the client is not needed ([Part 3c](3c-turn-verifier.md)).
A turn can thus have several requests. The tools of the client are the verification inside the pipeline. ATLAS has no tool runner, and it needs none.
The model sees one request packet at a time. The ledger holds the position of the open turn in the pipeline.

**What ATLAS delivers.** For each request, ATLAS delivers the answer that is most probable to be correct for the task of the user.
The answer is a text answer, or a call of any tool. A write of a code file is one case.

The first request of a turn:

1. The client sends a request. The model makes one answer. ATLAS does not send it yet. It is candidate 1 (the probe of V3).
2. The turn verifier gives p for candidate 1 (Part 3c, section 3c.3). This is the difficulty route. An answer with p at or above the deliver threshold leaves by the early exit. Each other answer gets 3 candidates, from PlanSearch and DivSampling.
3. Each candidate gets the checks of its kind: the response gates for each tool call, and the sandbox stage for a write of a code file (`classifyFileTier`).
   For such a write, the endpoint makes the V3 input: the task text of the request packet, the file path, the known text of the file, the other known files, and the file text after the call.
4. V3 selects the candidate with the highest p among those that pass their checks. If no candidate passes its checks, PR-CoT repairs with the error. If the best p is still below the threshold, V3 makes 3 new candidates one time (a start value).
5. The endpoint delivers one answer. For a file body from V3, the endpoint makes the tool call of the client, and the response gates check the call.
6. If the V3 service is down or gives an error, the endpoint delivers the candidate with the highest p. It delivers candidate 1 when no candidate has a p. A failure of V3 never fails a request.

The later requests of the same turn:

7. The client runs the call. Its real result comes with the next request.
8. The turn verifier reads the result (Part 3c, section 3c.3). A passed check of the work and a p at or above the deliver threshold end the turn as successful.
9. A failed check of the work moves the turn to its next stage. It does not start the same stage again. The order of the stages:
   1. the candidates (1 or 3), the selection and the delivery;
   2. PR-CoT repair, with the real error of the client;
   3. the Refinement Loop: a new hypothesis from each failure of the turn;
   4. 3 new candidates, made with each failure of the turn and the line "Use a different approach than the failed attempts";
   5. then stage 2 and stage 3 again.
10. **Stop rule.** The turn ends after the second pass through the stages. That is 6 deliveries that each have a failed check after them (a start value).
    The rule counts the stages of the turn, not each delivery (made exact on 2026-11-18). Only a failed check moves the turn to its next stage (step 9).
    A delivery with no failed check after it, for example a read, moves no stage.
    ATLAS then delivers the plain answer of the model, and records the stop. The stop ends the pipeline run. It does not stop the work of the task in the client.
    A new message of the user also ends an open turn.
11. An answer with no tool call ends the turn, for example the answer to "hi". No result of the client can come after it. Before its delivery, it gets the same route as each answer (step 2).

Example: the user asks the client to compress a PDF file.

1. Request 1 arrives from the client. The model makes one answer: a `write` of `compress.py`. ATLAS does not send it yet. It is candidate 1.
2. The turn verifier gives candidate 1 a p below the deliver threshold. V3 makes 2 more candidates. One of the three is a shell command that compresses the file with no script.
   V3 checks the three. The script has the highest p, and V3 selects it. ATLAS delivers one `write` call. The ledger records: turn open, candidates done.
3. The client writes the file. Request 2 arrives. The model asks for a run of the script. ATLAS delivers that call.
4. The client runs the command, and the command fails. Request 3 arrives with the error.
5. The turn goes to PR-CoT repair, with the exact error. ATLAS delivers the repaired `write`. The client runs the script again.
6. If the run fails again, the turn goes to the Refinement Loop. If that fails also, V3 makes 3 new candidates with each failure so far.
7. The run does not fail. The turn verifier reads the result and says "successful". The turn ends. The model tells the user the result in a text answer.

**OPEN, with the test for each:**

- **The end of a turn.** The turn verifier decides it. Part 3c has its design, its test data, its independent test and its pass rule.
  [MEASURED] The client could show a pass for only 3 of 49 recorded tasks, so a pass at the client cannot be the end signal.
- **The run.** The model writes each tool call. If the model asks for no run after a write, the pipeline gets no result.
  The request packet of an open turn thus says which change has no run (the work state of Part 3a, section 3a.5).
  A replay on the recorded sessions counts how often a run follows a write before the next message of the user.
- **The stop rule.** The 6 deliveries are a start value. Experiment V1 gives the deliveries of each turn that passed.
  OPEN (2026-11-18): the rule counts failed checks. So it does not end a turn that has no failed check, for example a turn of reads only.
  The loop gate of Level 1 stops only a call that repeats with the same result (Part 3, section 3.10). Experiment V1 counts such turns.
- **A hard answer.** Closed on 2026-11-17: the signal is p of the turn verifier (Part 3c, section 3c.3). The test of Part 3c, section 3c.10 measures it before the build.

The result of the client belongs to the open turn. A link from an error to one file is needed only in a turn that wrote several files.

**Where the code is.** The V3 service keeps its code and its stage modules (`services/v3-service`). The endpoint gets the connection: the package `candidates` does step 3 and step 5.
The endpoint calls `POST /v3/generate`, with one new field for the probe.
[INFERENCE] The work is thus a connection and a repair of each stage. It is not a new pipeline and not a port to Go.
[RECORD] The audit lists 8 changes for the unit "one turn that returns a tool call" (`research/04-lens-and-v3-audit.md`, section 2.6). The table and the flow above hold each of them.

### The flow test of 2026-11-11

[MEASURED] `research/11-v3-turn-flow-test.md`, script `research/scripts/v3_turn.py`. The real V3 code of commit `fca6942` ran on a CPU. The model and the sandbox were scripted. The input was one write turn of a client.

1. **The flow works.** The transcript gave the file text. V3 ran the probe, the self-tests, PlanSearch, DivSampling, the sandbox test, the selection, PR-CoT and the fallback. The result became a `write` call or an `edit` call that passed each response gate.
2. **Without the lens, V3 stops.** The first score call ended the run with `lens_unreachable`. A neutral score in its place let the run continue.
3. **With a neutral score, V3 makes 1 candidate each time.** PlanSearch and DivSampling ran only when the test set the number of candidates to 3.
4. **A correct first reply cost 2 more model calls** (the probe of V3 and the test generation), and each later phase ran.
5. **A crash of the new candidate gave "passed" with the old file.** No repair stage ran. The connection must read this result as "no replacement".
6. **3 failed candidates caused 15 model calls in V3.** [INFERENCE] On the reference GPU, that is more than 240 seconds.
7. **A budget of 1 millisecond did not stop the first 2 model calls.**

Each finding is one row of the table above. The test has an assert for each finding. When a change of V3 closes a defect, that assert fails and is changed.
**What the test does not show:** a gain. A scripted model shows the path of the data, not the quality of a candidate. The first run with the real model needs a GPU booking.

### The order of the V3 work

1. A flag and a telemetry event for each stage. The flow test runs in the job "Pipeline connections", with the fake engine (Part 6, section 6.11).
2. The connection: the probe input, the result "no replacement", the package `candidates`, the count check before each model call, a start stage with the failures of the turn.
3. The lens calls leave V3, in the series that deletes the lens. The number of candidates gets the signals of the turn.
4. The early exit, so that a correct first reply costs zero more model calls.
5. The prompts go through the chat template.
6. The repair of each stage of the table, each with its seeded test.
7. Experiment V1 on the GPU (Part 5, section 5.7): delivered tasks at equal wall time, and the share of each stage.

Items 1 and 2 are item 2.13 of the roadmap. Items 3 to 7 are items 2.8 and 3.2c (Part 8).

## 4.4 The engine

### The pin of today

[RECORD] The inference image builds llama.cpp at commit `2e97c5f9` of 2026-05-10 with the patch `expose-hidden-states.patch`.
[RECORD] The patch is not a runtime need of the lens. The default last-layer scoring works on stock `llama-server`. The patch serves an unused per-layer option and the build of the steering vector.

### Decision for release 4.0

1. **The default image uses stock llama.cpp, with no patch.** This step does not depend on a new pin: the patch can leave the image at the pin of today.
2. **The move to a new pin is a bounded step with a decision rule** (experiment E-1, Part 5, section 5.7). It is a refactor step in Phase 1, not capability work.
   The rule: move to the new pin only if the engine conformance suite passes and the prompt-cache reuse is not worse for the default model.
   If the rule fails, the default image stays at the pin of today, and the report names the defect.
3. **The engine contract** is in Part 3, section 3.15. The endpoint needs only Chat Completions with tools and `usage` numbers. All llama.cpp extras are optional.
4. **Research builds are separate.** An experiment that needs hidden states uses its own image with the patch, at the pin of today. That image is not in the release. No experiment of release 4.0 needs it.

### What the upgrade changes

[LIT] All facts are from `research/03-clients-proxies-engines.md`, Part C, read on 2026-11-11.

| Fact | Effect on the plan |
|---|---|
| The newest llama.cpp is 3,182 commits after the pin. The newest release is v0.9.0 of 2026-11-04. | The upgrade is not small. It needs the conformance suite. |
| Removed flags: `--checkpoint-every-n-tokens`, `--mlock`, `--mmap`, `--no-mmap` and others. | The start script changes with the pin. |
| The reply now gives the number of cached prompt tokens. | The endpoint can measure cache reuse for each request. This helps P0-6. |
| A parser for the Gemma 4 tool-call form exists in the new source. | A possible gain for the default model. E-1 measures it. |
| For Gemma 4, the tool grammar does not enforce the argument schema (pull request 31915, open). | The form gate of ATLAS is necessary at each pin. |
| For Qwen3.5, an open defect makes the server process the full prompt again on each turn (issue 24055). | A risk for the second model of the proof run. E-1 measures the cache reuse for each model before a model enters a run. |
| Upstream closed two pull requests for a hidden-states endpoint without a merge. | The research image keeps its patch. The release image does not need it. |
| The engine sends the response headers at the start, and can send comment lines as pings. | No effect. The endpoint talks to the client, and three clients do not count comment lines. |

### Other engines

[INFERENCE] The engine contract lets another engine serve the endpoint without code changes.
The owner's direction of 2026-11-11: the design stays independent of the engine. Release 4.0 builds no second engine and rents no datacenter card (Part 7, section 7.8).

- **llama.cpp stays the product engine.** Each gate and each claim of this plan is measured on it, with the product model file, on a 16 GB card.
- **An engine profile** holds what differs between engines: the chat template, the tool-call parser, the sampling parameters, the cache behavior, and if log-probabilities are available.
  It is one file for each engine, as a client profile is one file for each client (Part 3, section 3.15).
- **No second engine in release 4.0.** The third version of this plan named SGLang for direction runs on a datacenter card.
  The plan now rents no datacenter card (Part 7, section 7.8), so no second profile is built. The engine contract stays, and a second engine can come later.


- [LIT] llama.cpp is the only engine in the review that has grammars, GGUF model files and the four GPU back ends (CUDA, ROCm, Metal, Vulkan) together.
- **NInfer.** [LIT] It builds only for the RTX 5090 and the DGX Spark. It uses its own model file format and supports five large models.
  It cannot run the default model, and it does not run on a GPU of 16 GB. It is not an option for ATLAS.
- **A different engine in general** has value for ATLAS only through two numbers: prompt-evaluation speed and prompt-cache behavior with a changing prompt.
  Experiment P0-6 measures these numbers for llama.cpp. If they are a problem, the plan compares engines then, with those two numbers as the test.

### What earlier proxy projects show

[LIT] `research/03-clients-proxies-engines.md`, Part A.

- No project shows that compute for each turn in a proxy improves task completion under an agent client. All measured results are for single questions.
- optillm changes the conversation to plain text and drops the tool messages. One user stopped its use under the Zed client. The endpoint must not do this. The model gets messages with their roles and their tool results at each level.
- The only pattern with a measured gain is the split of Aider between "decide the change" and "write the change in the strict format": 3 to 5 points with the same model in the two roles. The models were hosted models.
  [INFERENCE] The plain-text body channel (Part 3, section 3.8) and the repair call (section 3.9) use the same idea. P0-3 tests it.
- Small projects repair tool calls against the schema and retry with the error text. None reports a task-completion result.

`research/03-clients-proxies-engines.md` has the notes on engines and on earlier proxy projects.

### Open items for the engine

| Item | Why it matters | Experiment |
|---|---|---|
| Prompt-evaluation time of the compiled prompt on the reference GPU | A compiled prompt that changes near its start loses the cache on each turn. | P0-6 |
| Whether Gemma 4 needs `--swa-full` for cache reuse | Sliding-window attention can limit reuse. | P0-6 |
| Tool-call parsing of the default model on the new llama.cpp release | [LIT] OpenCode users report failed Gemma 4 tool calls through another engine. | E-1 (engine conformance) |
| Slots: one session on one slot, side calls on another | The title call must not empty the cache of the main session. | P0-6 |

## 4.5 The rule for research in the product

A research idea enters the endpoint only through these four steps.

1. An experiment with a decision rule that is written before the run.
2. A baseline that costs nothing, measured in the same run.
3. A switch, and CI in both switch positions.
4. A measured gain on delivered tasks, not on a proxy number such as AUC.

An idea that fails step 4 is archived with its result. The documents then say what was tried and what the result was.
