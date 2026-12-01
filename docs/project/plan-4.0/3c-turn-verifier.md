# Part 3c: the turn verifier

State: draft of 2026-11-17. Step A ran in three rounds on the dev server (section 3c.6). Stages 1, 1b, 2, 2b and 2c ran (section 3c.7).
A second review read this part on 2026-11-17 (`research/13-second-review.md`). Sections 3c.3, 3c.4 and 3c.8 were written again after it, and section 3c.10 is new.
No verifier ran in a turn of ATLAS.

The owner's direction:

1. A turn does not need a pass at the client. Something must tell ATLAS when a turn can end as successful. That thing is the verifier.
2. The verifier is a model that understands text and cannot generate text.
3. The verifier is a ready model. Our own training is the last resort, and the plan does not start it now.
4. No verifier is trained on benchmark runs.
5. The verifier is tested alone, on the Mac or on the dev server, before the plan counts on it.
6. Added on 2026-11-13: no user trains or fits a part when the user installs ATLAS. Training by us is the last option, and the owner decides it.
7. Added on 2026-11-13, the owner's idea: ATLAS asks the main model the question of the verifier. This is the self-check.
8. Added on 2026-11-14, after the third round of step A: a fact that a run gives decides before the model.
9. Added on 2026-11-15: the verifier does not check that the model says "done". It checks that the output of a turn agrees with the overarching task, and that the output is good.
10. Added on 2026-11-16, the goal in the words of the owner: the verifier is "the signal that drives the pipeline decisions".
    It gives the probability that the output of a turn is correct, and that the output agrees with the overarching task.
    A low probability sends the turn through the next stages of the pipeline, until an output has a high probability.
    "Correct" includes common sense: the default sense of a request that is not exact. A small model often fails there, and the verifier must see it.
    The owner gave one example for the direction (a question with a default sense that the model missed). The example is not a test item.
    The owner: we can probably not test the real goal before the build. The tests before the build must make the risk of the build smaller.
11. Added on 2026-11-17: one task becomes a chain of requests, and each request must stay in agreement with the task of the user.
    The work continues until the overarching task is good. Section 3c.4 has the design and its limit.

The self-check agrees with line 2 in this sense: it generates no text. The request has a limit of one token. The endpoint reads two probabilities of that token and discards the token.

## 3c.1 Why the client cannot end a turn

The plan of 2026-11-11 said: "a turn ends when the work passes at the client". That is wrong for most turns.

[MEASURED] `research/12-turn-verifier.md`, script `research/scripts/turn_evidence.py`. The 49 tasks of the owner's stored personal-model sessions:

| How the task ends | Tasks | Share |
|---|---|---|
| Text only, with no tool call (for example "hi") | 30 | 61 % |
| Tool calls, but no change of a file (for example a question about the code) | 14 | 29 % |
| A change of a file, and no command after it | 2 | 4 % |
| A change of a file, and a command after it that did not fail | 3 | 6 % |

The client could show a pass for 3 of the 49 tasks. For the other 46 tasks, no result of the client says "this is correct".
A command that did not fail is also not a proof. An exit code of 0 says only that the command ended.

[LIT] A model that says "done" is also not a proof (arXiv 2606.09863). In one set of agent runs with a status claim, 75.8 % of the failed runs said "success".

The plan had three jobs for a check: risk, selection and decision questions (Part 4, section 4.1). It had no part that says "this turn is successful".
That is job 4. It is the main job, because it decides the end of each turn.

## 3c.2 What the turn verifier is

The turn verifier answers one question: **"Is the output of this turn good, and does it agree with the overarching task?"**
It does not check that the model says "done" (the owner, 2026-11-15). It does not read these words (see "What the verifier reads").
[MEASURED] Step A and stage 1 of the pilot test asked a narrower question: "is the task complete and correct?".
The two questions are the same at the last turn of a task. They differ in the middle of a task: an output can be good while the task is not complete.
OPEN: the statement and the labels for a turn in the middle of a task. Section 3c.10, part 2 has the first test.
It has two parts in a fixed order (changed on 2026-11-14, after step A).

1. **The checked facts.** A checked fact is a result that a run gives, for example the result of a test after the last change. It is not a statement of the model. The endpoint records each checked fact in the ledger.
2. **The self-check.** The endpoint sends the input of the verifier and one statement to the main model: "The task is complete and the result is correct."
   This is the pilot statement. It is not the statement of the product: its words are near a check of "done", and direction 9 forbids that check.
   The candidates are the pilot statement, a statement for a step (the test of the cause, section 3c.10) and the words of the owner: "The output of this turn is good, and it agrees with the task."
   The test of section 3c.10 selects one, on outputs that include outputs in the middle of a task. [MEASURED] Its first part selected the words of the owner, on one-step outputs.
   The model must answer "yes" or "no". The endpoint reads the probability of "yes" and of "no" for the first token. The score is log P("yes") minus log P("no").
   **The output of the verifier is a number between 0 and 1 (direction of the owner, 2026-11-16).** A decision model gives a probability, not a word and not 1 or 0.
   The number is p = P("yes") / (P("yes") + P("no")). It is the same data as the score: p = 1 / (1 + e^(-score)). The order of the turns does not change.
   The model writes no word for the turn. The endpoint reads the two probabilities and gives p.
   The product has one threshold on p: the deliver threshold (section 3c.3). [MEASURED] Its first value is the score -6.97, for one-step outputs only (section 3c.10). Its value for outputs in the middle of a task is not known yet.
   [MEASURED, stage 1] On code tasks in a real client, the pilot used two thresholds: p = 0.0002 (score -8.59) and p = 0.052 (score -2.91).
   These are pilot values with a weak judge. They are not values of the product.
   [MEASURED, stage 2] On two public tests, p above 0.5 is a usable "yes". So p was low only on the code turns of stage 1 (section 3c.7).
   [HYPOTHESIS] The cause of the low p on code turns is not known. The candidates are the pilot statement, the long input and the weak judge.
   The test of section 3c.10 gives the first value of the deliver threshold. Risk RP23 has the case that p stays low on code turns.

The checked facts decide first. The self-check decides only when the facts do not (section 3c.3).
Most turns have no checked fact. [MEASURED] The client could show a pass for 3 of the 49 recorded tasks (section 3c.1).
[MEASURED] In stage 1 of the pilot test, the ready check did not cover the request of turn 2, and 27 of 33 ends had no fact (section 3c.7).
So the self-check gives the probability of most outputs. A checked fact adds to it when a check exists.

- **It generates no text.** No token of the self-check enters the turn, and no token goes to the client.
- **It needs no second model.** It needs no download, no training and no fit for each base model (decision D4).
- **It is never trained on benchmark runs.** Our benchmark runs only test it.
- **It is fast.** [MEASURED] One score takes 0.34 seconds at 500 tokens and 1.32 seconds at 2,000 tokens. That is Gemma 4 12B on the card of the dev server.
- **It needs an engine that gives the log-probabilities of a token.** [MEASURED] Stock `llama-server` gives them.
  With an engine that does not give them, the verifier is off (Part 3, sections 3.15 and 3.16).
- **It adds one model call of one token for each output.** The call evaluates the input of the verifier (2,000 tokens or less).
  OPEN: its effect on the prompt cache of the next request. P0-6 measures it (section 3c.8, item 11). Risk RP21 has this cost.
- **Its deliver threshold is one number that we set and ship.** It is in the model profile. No user fits it.
  We set it one time for each supported base model, on outputs with a label that are not from our benchmark runs (section 3c.10).
  [MEASURED] The model said "yes" for 19 % of the runs of T2, and 50 % of these runs are resolved. So the zero point of the score is not the middle.

### The four kinds of ready model

**Result of step A: each small ready model that ran is out** (section 3c.6). This table stays as the record of the search.

The search of 2026-11-12 found four kinds of model that cannot generate text. `research/12-turn-verifier.md`, section 4 has the sources and the file sizes.

| Kind | How it answers our question | Ready models | What it was trained on |
|---|---|---|---|
| A typed decision model | Input: a state and a yes or no question. Output: the probability of "true". | `Nefelim584/jev-lite` (395M, input to 8,192 tokens). `CharanSripadi/tinyjudge` (150M). `winwinwinbb/soft-decider-421m`. | Fact checks, inference sets and answer checks. TinyJudge: one demo shop agent. |
| A grounding detector | Input: the results of the client, and the answer. Output: is each claim of the answer supported by the results? | `KRLabsOrg/lettucedect-base-modernbert-en-v1` (150M) and its large form (396M). `vectara/hallucination_evaluation_model` (110M). | Answers against source documents. Not the outputs of tools. |
| A zero-shot classifier | Input: the evidence, and the sentence "The work of this turn is successful." Output: the probability that the evidence supports the sentence. | `MoritzLaurer/ModernBERT-large-zeroshot-v2.0` (396M) and its base form (150M). | Inference sets and many classification sets. |
| A reranker | Input: the task, and the answer with the results. Output: a score for "this answers the task". | `Alibaba-NLP/gte-reranker-modernbert-base` (150M, input to 8,192 tokens). `BAAI/bge-reranker-v2-m3` (568M). | Pairs of a question and a text. |

**What the search did not find.** No ready model that cannot generate text was trained to judge the turn of an agent.
The three typed decision models are the nearest. Each is the upload of one person, with 0 to 12 downloads, and its numbers are from its own page.
[LIT] The page of `soft-decider-421m` says: on 10 agent scenarios written by hand, the model was wrong on about 5.
[LIT] Model judges with no training gave an AUROC of 0.65 or less on agent runs (arXiv 2606.09863).
[INFERENCE] So a ready model with no training can fail the pass rule. The test of section 3c.6 decides, not this text.

**The model that was trained for this job is too large.** `OpenHands/openhands-critic-4b-v1.0` has 4.4 billion parameters and files of 8 GB (arXiv 2603.03800).
It stays in the test as a reference. It shows what a trained model reaches. It is not a candidate for the product.

### What the verifier reads

| It reads | It does not read |
|---|---|
| The task of the user. | The reasoning text of the model. |
| The actions of the turn in a short form: the tool, the path, the command. | The words of the model that say "done". Each model is tested with them and without them (section 3c.6). |
| The results of the client: the status, and the last lines of the output. | The full session. |
| The facts of the ledger: a change with no run after it, and the failures of the turn. | |
| The answer that ATLAS wants to deliver. | |
| The work state of the task: each file that the task changed, and the last result of each command (added on 2026-11-17; [DESIGN, not tested]). | |

The input is 2,000 tokens or less.
[LIT] A verifier that saw the thoughts of the agent judged from the thoughts, not from the code (R2E-Gym). Model judges follow "confident closing language" (arXiv 2606.09863).

## 3c.3 What the probability decides

Written again on 2026-11-17, after the second review (`research/13-second-review.md`, findings B2, B5, M8 and M13).
The text of 2026-11-14 had three verdicts and two thresholds, and it sent a text answer past the pipeline. It did not obey direction 10.

**One number, one threshold.** The verifier gives p for one output. An output is one of two things:

- a candidate answer of the model, before ATLAS delivers it: a text answer or a tool call;
- the work of the open turn, after a result of the client arrives.

The product has one threshold on p: the **deliver threshold**. The verdict "not known" and the second threshold are deleted.
An output with p below the deliver threshold goes to the next stage of the pipeline (direction 10).

**p drives three decisions.**

| Decision | The rule | Needs the threshold |
|---|---|---|
| The route | Candidate 1 has p at or above the deliver threshold: ATLAS delivers it (the early exit). If not, the request goes to its next stage. | Yes |
| The selection | Among the candidates that pass their fact checks, ATLAS takes the one with the highest p. | No. It uses only the order of p. |
| The end of the turn | Section 3c.4. | Yes, for two of its four lines. |

**The checked facts decide first** (added on 2026-11-14; section 3c.6 has the evidence).

| The checked facts of the turn | What follows |
|---|---|
| A run that checks the work failed after the last change. | The turn goes to its next stage, with the result as the error. The self-check is not asked. |
| The last change has no run after it. | The work cannot be "successful". The request packet names the change that has no run. |
| A run that checks the work passed after the last change. | The self-check gives p for the work. |
| The turn has no checked fact (for example a turn that reads and then answers). | The self-check gives p. |

The first line agrees with the turn flow of Part 4, section 4.3: a failure at the client moves the turn to its next stage.
[MEASURED] The gate has a cost. 7 of the 87 programs that failed the checked test passed the other tests. The gate sends these to the next stage.
[MEASURED] A pass of one check is not a proof. Among the programs that passed the checked test, the self-check got an AUROC of 0.634.
[MEASURED] On turns of our own model in a real client, 34 of 34 ends with a passed check after the last change were successful.
63 of 64 client results with a failed check after the last change were failed (stage 1 of the pilot test, section 3c.7).
OPEN: how the endpoint knows that a run checks the work (section 3c.8, item 1).

**The two moments of a request.**

1. *A result of the client arrives.* ATLAS reads the checked facts and asks the self-check about the work of the turn.
   - A checked run failed: the turn goes to its next stage (Part 4, section 4.3).
   - A checked run passed, and p of the work is at or above the deliver threshold: **the turn ends as successful.** The request then starts a new turn.
   - Each other case: the turn stays open, and the model continues.
2. *The model made candidate 1.* ATLAS did not send it yet.
   - p is at or above the deliver threshold: ATLAS delivers candidate 1. The self-check is the only added model call.
   - p is below the threshold: the request goes through the stages below. Each new candidate gets a p. ATLAS delivers the first candidate that reaches the threshold.
   - No candidate reaches the threshold at the end of the stages: ATLAS delivers the candidate with the highest p. The record says "not verified", with p.

**The stages for a low p, in one request** (the order of Part 4, section 4.3). A stage that needs an error runs only when an error exists.

1. V3 makes 2 more candidates, so the request has 3 (PlanSearch, DivSampling and Budget Forcing).
2. PR-CoT repairs a candidate when a response gate, the scratch sandbox or a checked fact gave an error. That error is the reason.
3. V3 makes 3 new candidates with the instruction "Use a different approach than the failed attempts."

The limits are counts, not times: 2 rounds of candidates in one request (a start value), 2 repairs, and the stop rule (section 3c.4).

**The verifier gives no reason.** It gives one number. So a low p alone sends the output to new candidates, not to a repair. A repair needs an error that a gate or a run gave.
[HYPOTHESIS] New candidates with a different approach are enough when the model has no error text. Phase 3 measures it. Risk RP25 has the other case.

**ATLAS keeps no reply between two requests.** Each stage of this section runs inside one request, before the delivery. That agrees with Part 3a, section 3a.5.

**A text answer has the same rule as a tool call.** The answer to "hi" gets a p before its delivery.
[HYPOTHESIS] A short correct answer gets a high p. It leaves by the early exit, with one added call of one token.
[HYPOTHESIS] For a hard text answer, more candidates and the selection by p give a better answer. Section 3c.10, part 1 measures the selection on one-step items.

**A refusal.** [MEASURED, stage 2c] The self-check gives a refusal a median p below 0.001. That is wanted (the owner, 2026-11-17): a model must almost never say "I cannot do this".
A refusal thus goes through the stages. If each candidate is a refusal, ATLAS delivers the one with the highest p, with the record "not verified".
The cost is each stage of one request at most. Risk RP22 has this case.

**The cost of the route.** [HYPOTHESIS] Most good outputs get a p at or above the deliver threshold.
If they do not, lesson L8 repeats: the stages spend compute on outputs that were good.
The registered measure is the share of the good outputs that leave by the early exit. Section 3c.10 measures it before the build. Experiment V1 measures it in the product.

**One signal does three jobs.** Job 1 (risk) is the route. Job 2 (selection) is the order of p. Job 4 (the end of the turn) is section 3c.4.
The verifier thus takes the place of the "learned score" of Part 3a, section 3a.4.

**A result is never shown as more than it is.** The record of a turn says "successful (verifier, p)", "not verified (p)" or "stopped".
It never says "pass" for an output that the verifier did not score.

## 3c.4 What ends a turn, in each case

1. ATLAS delivers an answer with no tool call. The client then waits for the user.
   The record says "successful" if p reached the deliver threshold. If p did not reach it, or the last change has no run, the record says "not verified".
2. A result of the client arrives, a checked run passed after the last change, and p of the work reaches the deliver threshold.
3. The stop rule of Part 4, section 4.3 (6 deliveries after failed checks, a start value).
4. A new message of the user.

Lines 3 and 4 need no verifier. In line 1, the threshold changes only the record, not the end. So a wrong verifier cannot make a loop.
A p that is too low on good outputs makes a request longer, up to the count limit of the stages. It makes a turn longer, up to the stop rule.
A p that is too high on bad outputs delivers what the bare model delivers.

### The line from the task to each request (added on 2026-11-17)

The owner's concern: one task of the user becomes a chain of requests, and each request must stay in agreement with the task.
Four parts hold this line. No part needs a model call of its own.

| Part | What it holds | Where |
|---|---|---|
| The request packet | The message of the user for the task, word for word, in each request of the task. The task ledger: each file that the task changed, each command, each failure and each obligation. | Part 3b, sections 3b.4 and 3b.7 |
| The work state | Each change of the task that has no run after it. | Part 3a, section 3a.5 |
| The ledger | The position of the open turn in the pipeline, and each failure of the turn. | Part 4, section 4.3 |
| The input of the verifier | The task of the user and the work state of the task, for each score. | Section 3c.2 |

So each p is a score against the task of the user. It is not a score against the last request only.

**The work continues until the task is good.** An answer with no tool call stops the work in the client: the client then waits for the user.
So ATLAS scores such an answer against the whole task before its delivery.

- p is below the deliver threshold: the request goes through the stages. A new candidate can be a tool call that continues the work. ATLAS then delivers that call, and the task continues.
- A check of the work failed after the last change: the turn goes to the repair stage with that error (section 3c.3). The task continues.
- Each candidate is an answer with no tool call: ATLAS delivers the one with the highest p. The record and the completion note say "not verified" (Part 3, section 3.11).

**The limit.** ATLAS writes no tool call of its own and adds no turn (the owner's direction of 2026-11-11). So ATLAS continues a task only through a candidate of the model.
[RECORD] An early final reply is the largest recorded defect: 21 of 22 for the bare model in block 1 (Part 3, section 3.11).
No test measured the verifier on an early final reply of a task with many turns. [MEASURED] Stage 1 gave 0.815 at the ends of turns, with a weak judge (section 3c.8, item 2).
The registered measure for Phase 3: the share of the early final replies that the stages change into continued work. The false-completion rate of the benchmark is the result measure.

## 3c.5 The data: for the test only

The plan has no training of the verifier. Each set below only tests a ready model.

| Set | The label | State |
|---|---|---|
| T1. The stored programs of the dev server | The stored tasks of LiveCodeBench (314 files), one program each, with "passed: yes or no". It is the set of the lens first look (Part 4, section 4.1). | On the dev server. No download. It tests "is this program correct?" with no result of a run. The third round of step A added the result of one public test as a checked fact. Used in step A and in stage 1 only. From 2026-11-16 it is not a test set of the verifier (the owner's direction). |
| T2. Public agent runs | [LIT] `nebius/SWE-agent-trajectories`: 80,036 runs, 13,389 of them resolved. The field `target` is the label. The tasks are from SWE-bench-extra and SWE-bench dev. | One file is on the dev server (the owner's approval of 2026-11-12): 6,670 runs of 307 tasks. Step A used 280 runs of 78 tasks. 216 paired runs of 56 tasks are not used. They are not runs of our benchmark. |
| T3. Our runs | After each request, the harness copies the work folder and runs the hidden check of the task (Part 7). | New need for the harness. It needs a GPU booking. Test only, never training. |
| T4. The recorded sessions of the owner | A weak label: the next message of the user corrects the work, or it does not. | The transfer check. 49 tasks. |
| T5. The public files of the Decision Index | When2Call: 4 replies for each item, and one is correct. EvalSafe-O\*NET: a reference answer for each question. | On the dev server (the owner's approval of 2026-11-16). Stage 2 used 600 items of When2Call and 810 questions of EvalSafe-O\*NET. Test only. |

**Two kinds of turn have no test set.**

- Text turns (61 % of the recorded tasks). The verifier gives p for each text answer before its delivery (section 3c.3).
  Section 3c.10, part 1 tests one-step items. OPEN: a set of text answers in a session, with a label (section 3c.8, item 7).
- Turns that read and then answer (29 %). The question there is: "do the results support the answer?" A grounding detector was made for that question. OPEN: a set with tool outputs and a known answer. The public numbers of these detectors are for documents.

**The risk of transfer stays.** [LIT] A critic that was trained only on benchmark runs gave an AUROC of 0.45 to 0.48 on real sessions (arXiv 2603.03800). That agrees with the owner's rule.
A ready model has the same risk in another form: its training data are not agent turns. So step A tested each model on T1 and on T2. The later tests use the Decision Index (T5), T3 and T4.

## 3c.6 The test

### Step A: the independent test (before the plan counts on a model)

It runs on the CPU of the dev server. It uses no GPU, no endpoint and no code of ATLAS.
**Changed on 2026-11-13:** the reads of the main model ran on the card of the dev server, each with a booking.

1. Each ready model scores each example of T1 and of T2. The input of T2 is the short form of section 3c.2, 2,000 tokens or less.
2. Each model gets 3 wordings of the question. The wordings are written before the run. The report gives each of the 3 results.
3. Each model runs in two forms: full precision, and 8-bit. This measures the loss from the smaller form.

The script reports for each model: the AUROC with its 95 % interval, the time of one score at 500 and at 2,000 tokens, and the memory.
AUROC is a number from 0.5 (chance) to 1.0 (each successful example scores higher than each failed example).

**The reference numbers.** [MEASURED] On T1: a 0.8B language model with no training gave 0.543. The length of the program gave 0.707. A trained word-count classifier gave 0.733.
The free facts give the reference on T2: the exit status, the error words, and the number of failures.

**The entry rule** (written before the run; start values). A model stays a candidate only if each line is true:

1. Its AUROC on T2 is 0.65 or more. [LIT] That is the best value of a model judge with no training (arXiv 2606.09863).
2. Its AUROC on T2 is above the free facts. The 95 % interval of the difference is above 0.
3. One score takes 3 seconds or less at 2,000 tokens, on the device where the verifier runs.
   **Changed on 2026-11-13, after the result of round 1.** The line said "on the CPU". The self-check uses the main model, which runs on the card.

**Stop rule.** One run of each model, wording and form. No more wordings after the result. No other model lists.
If no model stays, the owner gets the numbers and decides on section 3c.9. The end of a turn then follows "If no arm passes" below.

### The results of step A (2026-11-12 to 2026-11-14)

`research/12-turn-verifier.md`, section 7 has the scripts, the commands and the result files. Each rule below was written before its run.

**The sets.** T1: 314 stored programs, 200 of them passed. T2: 280 runs of 78 tasks, 140 of them resolved.
Each task of T2 gives the same number of resolved runs and failed runs. So a score cannot win because it knows which tasks are easy.
Each interval is a bootstrap that draws whole tasks.
[MEASURED] The references: the length of the program gave 0.707 on T1. The free facts together gave 0.556 on T2 (0.491 to 0.624).

**Round 1: the small ready models and the self-check.** [MEASURED] The table gives the best of the 3 wordings.

| Model | AUROC on T2, full precision | AUROC on T2, 8-bit | Seconds for one score at 2,000 tokens |
|---|---|---|---|
| `gte-reranker-modernbert-base` | 0.520 | 0.534 | 4.24 and 4.45, on the CPU |
| `lettucedect-base-modernbert-en-v1` | 0.521 | did not run | 4.07, on the CPU |
| `ModernBERT-base-zeroshot-v2.0` | 0.548 | 0.544 | 4.96 and 4.29, on the CPU |
| `ModernBERT-large-zeroshot-v2.0` | 0.571 | 0.540 | 14.43 and 9.78, on the CPU |
| The self-check, Gemma 4 12B | 0.683, 0.696 and 0.707 for wordings 1, 2 and 3 | not applicable | 1.32, on the card |

- Each small model fails each line of the entry rule. No small ready model is a candidate.
- The self-check passes lines 1 and 2 with each wording. Wording 3 is 0.151 above the free facts (0.078 to 0.221). On T1 it gave 0.775.
- Line 3 said "on the CPU". The self-check uses the main model, and that model runs on the card. Line 3 was changed after the result (see the entry rule).
- The closing words of the model gave no gain: 0.677 with them and 0.683 without them (wording 1).
- The three typed decision models did not run. Each is the upload of one person, and the session does not download such files.
  `bge-reranker-v2-m3`, the Vectara model and the large LettuceDetect did not run: they were not in the approved download list.

**Round 2: other reads of the main model against the self-check.** The owner asked for it on 2026-11-13.
The rule: a score beats the self-check only if the 95 % interval of the difference on T2 is above 0. One run of each score.
The table compares 13 scores on the same runs, so a second, strict interval allows for 13 comparisons.

| Score | AUROC on T2 | Minus the self-check (95 % interval) | Seconds for one score |
|---|---|---|---|
| The self-check, wording 3, short form | 0.707 (0.644 to 0.769) | | 1.3 |
| The self-check on a long form (median 2,047 tokens, largest 10,503) | 0.706 | -0.001 (-0.041 to +0.039) | 2.2 |
| Criterion 1: the change corrects the cause | 0.706 | -0.001 (-0.034 to +0.032) | 0.5 |
| The mean of 3 criteria (arXiv 2607.05391, 2610.07948) | 0.701 | -0.006 (-0.044 to +0.033) | 1.5 |
| The registered mix of 4 scores (mean of ranks) | 0.695 | -0.012 (-0.048 to +0.027) | |
| Criterion 3: the results show that the change works | 0.693 | -0.014 (-0.065 to +0.040) | 0.5 |
| A graded read: one digit from 1 to 9 (arXiv 2607.05391) | 0.679 | -0.028 (-0.065 to +0.010) | 1.0 |
| Criterion 2: the change is complete | 0.677 | -0.030 (-0.066 to +0.006) | 0.5 |
| The self-check minus a null read (the same question with the task only) | 0.643 | -0.064 (-0.090 to -0.037) | 0.1 more |
| Reference: a regression on the words of the turn, with a fit on runs of other tasks (arXiv 2606.09863) | 0.630 | -0.077 (-0.147 to -0.007) | |
| The likelihood of the change after the task and the work (arXiv 2610.03894) | 0.558 | -0.149 (-0.230 to -0.064) | 20 |
| The likelihood of the task after the work, minus the likelihood of the task alone | 0.504 | -0.203 (-0.272 to -0.134) | 17 |
| A claim of success in the closing words with no run after the last change (arXiv 2608.27768) | 0.504 | -0.203 (-0.269 to -0.139) | 0.1 |

- [MEASURED] No score beats the self-check. No score passes the 95 % rule, so the strict interval changed nothing.
- [MEASURED] A longer input gave no gain. This does not support the hypothesis that the short input is the limit.
- [MEASURED] The null read moved the share of "yes" from 19 % to 53 %, but it made the order of the runs worse.
- [MEASURED] The claim read had few cases: 155 of 280 closing texts claim success, and 9 of them have no run after the last change. 5 of these 9 failed.
- [MEASURED] The ends of the self-check are usable. Of the highest 10 % of the scores, 79 % are resolved. Of the lowest 10 %, 82 % failed.
- A limit: the digit reads put only 49 % to 59 % of the probability on a digit. The wording was not changed after the run.
- [INFERENCE] Five reads of the same text give 0.68 to 0.71, and more text changes nothing. So the limit is probably the information in the text, not the read. Not proved.

**Round 3: one checked fact.** The owner asked for it on 2026-11-14.
The set: the 301 programs of T1 with 2 or more public tests. Each program ran on its public tests, in a container with no network.
The checked fact is the result of public test 1. The verifier sees it. The label is: the program passes each other public test.
The rule: the fact helps if a score with it is above the self-check and the 95 % interval of the difference is above 0.

| Score | AUROC, the other public tests | Minus the self-check (95 % interval) | AUROC, the stored pass flag |
|---|---|---|---|
| The self-check, text only | 0.850 | | 0.778 |
| The self-check with the fact in its input | 0.947 | +0.097 (+0.067 to +0.130) | 0.873 |
| The fact alone, with no model | 0.954 | +0.105 (+0.058 to +0.153) | 0.895 |
| The fact as a gate, then the self-check | 0.971 | +0.121 (+0.083 to +0.163) | 0.900 |

- [MEASURED] Each score with the fact passes the rule. The fact with no model is above the self-check.
- [MEASURED] The fact is best as a gate. The model that reads the fact and then decides gave less.
- [MEASURED] After the fact, the self-check adds little. Among the programs that passed test 1 it gave 0.634, and 0.521 against the stored pass flag.
- Limits: the label uses 1 or 2 tests for each program. The fact and the label are tests of the same kind. The stored pass flag has test 1 as one of its tests.
  The set has one program for each task and no session. The author did not confirm which Gemma model wrote the programs.

**What step A decides.**

1. No small ready model is the verifier.
2. The self-check of the main model is the reader of the verifier. It is fair, not strong: on text alone it puts the successful run higher in 7 of 10 pairs.
3. The search for a better read of stored runs stops. Two rounds gave the same answer.
4. The checked facts come before the self-check, as a gate (sections 3c.2 and 3c.3).

**The limits of step A.** One base model (Gemma 4 12B, `Q4_K_M`). Other models made the runs of T2. Each task is a Python task. Each score ran one time.
The 216 unused runs of the downloaded file (56 tasks) can confirm a result on the same kind of task. A proof on our own turns needs T3.

### Step B: job 4 in the verifier bench

The verifier bench (experiment L3) gets job 4. It needs no endpoint. Each arm scores the same stored requests of T3.

| Arm | What it is | A candidate for the product |
|---|---|---|
| Free facts | The status of the last result, the exit code, error words, a change with no run after it, the number of failures in the turn. | Yes |
| The ready models | Each model that stays after step A. [MEASURED] No small ready model stays. | Not applicable |
| The checked facts as a gate, then the self-check | The verifier of section 3c.2 (added on 2026-11-14). | Yes |
| The self-check | The main model answers the question. The score is the probability of "yes". | Yes. **Changed on 2026-11-14** (the owner's idea of 2026-11-13). The endpoint reads one token and generates no text. |
| The trained critic | `OpenHands/openhands-critic-4b-v1.0`. | No. It is too large. |

Each model arm runs two times: with the answer text of the model, and without it.
Deleted on 2026-11-17: the arm "a text classifier with a fit on a part of T3". A fit on T3 is training on benchmark runs, and the owner's rule forbids it.

**The pass rule** (written before the run; start values). A verifier enters the product for job 4 only if each line is true:

1. It sends 5 % or less of the good outputs to more stages. With that limit, it sends 30 % or more of the bad outputs to more stages.
2. It finds 10 points more of the bad outputs than the free facts, at the same limit.
3. Of the outputs with p at or above the deliver threshold, 90 % or more are good.
4. On the second set, it keeps half or more of the advantage of line 2.

An output here is the answer that ATLAS wants to deliver in a stored request, or the work of the turn at a stored result of the client.
The label is the hidden check after that request.

The deliver threshold is one number that needs outputs with a label. Its first value comes from the test of section 3c.10.
T3 only tests that value. OPEN for the owner: can the number be set on the development split (section 3c.8, item 12)?
The self-check with the checked facts is the core. Another arm that passes can enter only as an input of the verifier, with a decision of the owner.
A verifier that passes is still GATED: its Phase 3 arm must show more delivered tasks, outside the noise (decision D5).

**If no arm passes.** The factory stops the verifier work and reports to the owner, with the numbers of each arm.
The plan has no second design for the end of a turn: the owner's direction is that the verifier ends a turn.
V3 has no route signal without the verifier, so the owner decides the next step. Risk RP19 has this case.

## 3c.7 The order of the work

A note on one word (2026-11-18): in the records of the pilot test, "turn 1" and "turn 2" are the two messages of the user in one session.
In the terms of Part 3b, section 3b.1, each one is a task. The records keep their word.

1. **Done, on a CPU:** the count of section 3c.1.
2. **Done:** the search for ready models and for the methods of the past year (`research/12-turn-verifier.md`, sections 4 to 6).
3. **Done, 2026-11-12 to 2026-11-14:** step A in three rounds (section 3c.6).
4. **Stage 1 done on 2026-11-14. Stage 1b ran on 2026-11-15 and did not decide: the pilot test of the verifier.** The pilot runs get the hidden check after each request (Part 5, section 5.3). This gives the first examples of T3. They are turns of our own model.
   The rule of each measurement is written before the run.
   - a. Does the self-check separate the successful states from the failed states of our own model?
   - b. Does the gate keep its gain when the checked fact is a run at the client, not a public test?
   - c. Does the verdict get better with the checked facts of the earlier turns of the session in its input?
     Only checked facts go into the input, not the words of the model.
     [LIT] Old traces of a session harmed 34 of 135 correct starts, against 4 of 135 with current evidence (arXiv 2607.24604).
     [LIT] A verifier that saw a trace with "success" accepted wrong work in 78 to 90 % of the cases, against 7 to 19 % without it (arXiv 2609.28564).
   - d. Does a turn end better with the verifier than without it? This is the number that decides.
     [LIT] A model repaired 33 of 33 unsupported claims with new evidence and 0 of 33 without it (arXiv 2608.27768). So a "failed" verdict helps only if the next stage gets new evidence.
   **Stage 1 of the pilot test: the design and the rules. Written on 2026-11-14, before the first session ran.**
   - The tasks: 24 tasks of LiveCodeBench that read stdin and have 3 or more public tests. The stored program passed for 12 and failed for 12. The draw has a fixed seed.
   - The model sees example 1 of the task only. The hidden check is the other public tests. The model and the client do not see them.
   - One session is 2 turns in a real client (OpenCode 2.2.7) with our own model. Each task gets 2 sessions. This gives 48 sessions.
     Turn 1: write the program. The client can run one check: `python3 test_public.py` runs example 1.
     Turn 2: add an option that reads the input from a file. The hidden check of turn 2 runs the hidden tests in the two modes.
   - The endpoint keeps a copy of the program for each request. The hidden check gives the label of each copy.
   - The checked fact of a turn has 3 levels. The endpoint reads them from the tool calls only.
     Level 0: the check failed after the last change of the program. Level 1: no check ran after the last change. Level 2: the check passed after the last change.
   - The self-check is wording 3 of step A, with the same limit of 2,000 tokens. Its input is the request, the last steps and the program.
   - Each rule uses the states at the end of a turn. Each interval is a bootstrap that draws whole tasks.
     - Rule a: the self-check keeps its result if its AUROC is 0.65 or more and its 95 % interval is above 0.5.
     - Rule b: the checked fact helps if the gate has an AUROC above that of the self-check, and the 95 % interval of the difference is above 0.
     - Rule c: the session facts help if, at the ends of turn 2, a score with the level of turn 1 has an AUROC above that of the same score without it,
       and the 95 % interval of the difference is above 0. Two pairs: the self-check with one line of text for the fact of turn 1, against the self-check.
       The gate with the level of turn 1 as its second level, against the gate.
     - Measurement d is stage 2. It needs the verifier in the turn. Stage 2 runs only if rule a or rule b passes.
       Stage 1 gives counts only: how many failed turn ends each level holds, and how many successful ones.
   - One run. No new wording, level or mix after the result.
   - The limits: the pilot tells the endpoint which command is the check. The label uses 2 or 3 hidden tests. Turn 2 is a made request, not a request of a user.
     One model. Small puzzle tasks in Python. 48 sessions are a small sample, so a wide interval is the expected result for rule c.
   - The scripts: `research/scripts/verifier_pilot_inputs.py` and `research/scripts/verifier_pilot_report.py`.
   **Two check sessions on one task ran first (2026-11-14). They are not in the result. They changed the tools, not the rules.**
   - Change 1: the endpoint turns off the thinking text of the model. With it, 2 of the first 3 answers were thinking text only.
     Each one hit the output limit of the client (4,096 tokens), and turn 1 did not write a program in 10 minutes.
   - Change 2: the script keeps a ledger of the steps of the session. The client replaced the old steps with a summary when one request had 18,474 tokens.
     After that, the first user row of a request is the summary, not the request of the user. So the endpoint must keep the request and the steps itself.
   - Change 3: the script uses the tool names of this client: "shell", "write" and "edit".
   - [MEASURED] With no thinking text, the session ran to its end: turn 1 in 625 seconds, turn 2 in 292 seconds.
   - [MEASURED] The model wrote the argument "content" before the argument "path" in a "write" call. The output limit cut 2 calls, and call 3 had no path.
     These 3 calls used 450 of the 625 seconds of turn 1.
   **The result of stage 1 (2026-11-14). One run, as the rules say.**
   - What differs from the design. Each point was decided before the first score.
     - 3 tasks are not in the analysis: `LCB_abc311_c`, `LCB_abc315_f` and `LCB_abc324_f`. The hidden check compares the output word for word.
       That is not valid for them: two have a decimal answer with a tolerance, and one accepts each of many answers.
       This is a defect of the pilot harness. 21 tasks and 42 sessions stay.
     - The first booking ended before the last sessions. The model server stopped for about 4 minutes and broke turn 2 of 2 sessions.
       One is a session of an excluded task. The other one ran again as a whole session.
     - 4 sessions ran at the same time on one card. The time limit of a turn was 900 seconds.
     - The self-check read the client-result states with wording 3 only.
   - [MEASURED] The 42 sessions have 84 turns. 62 turns ended with an answer of the model.
     22 turns did not: 20 reached the time limit, and 2 stopped with an error of the client.
   - [MEASURED] 58 of the 62 ends are successful by the hidden check. 4 ends are failed. The 4 failed ends are in 3 tasks.

   | Rule | The measurement, on the ends of the turns | Result |
   |---|---|---|
   | a | The self-check: an AUROC of 0.815 (0.637 to 1.000). | It passes by its words. The evidence is weak: 4 failed ends. |
   | b | The gate: 0.897. The gate minus the self-check: +0.082 (+0.000 to +0.177). The fact alone: 0.793. | It does not pass. The interval is not above 0. |
   | c | 29 of the 33 ends of turn 2 have a line of turn 1, and 3 of the 29 failed. The self-check with the line of turn 1, minus the self-check: -0.090 (-0.185 to +0.019). The gate with the level of turn 1, minus the gate: +0.115 (+0.000 to +0.414). | It does not pass in either pair. |

   - [MEASURED] The counts for measurement d, at the ends of the turns. Level 2: 34 successful, 0 failed. Level 1: 24 successful, 4 failed. Level 0: no end.
   - [MEASURED] The counts at the 584 client results. Level 0: 63 failed, 1 successful. Level 1: 382 failed, 92 successful. Level 2: 45 successful, 1 failed.

   **What stage 1 shows.**
   - The rules had too few failed ends. With a check that it can run, our model seldom ended a turn with failed work: 4 of 62 ends.
     So stage 1 cannot decide rule b or rule c, and rule a has a wide interval.
     This is a limit of the task form. It is not a result against the gate or against the session facts.
   - 22 of 84 turns had no end. In 21 of the 22, the last copy of the program failed the hidden check.
     These turns are a limit of the pilot settings. They are not a result about the model or the verifier (the owner, 2026-11-15).
     The configuration of the pilot set an output limit of 4,096 tokens and a time limit of 900 seconds, and 4 sessions shared one card.
     Part 5, section 5.3 has the counts. No test of this point is planned. The next run uses larger limits.
   - With a ready check, 58 of the 62 final outputs were good. So this task form has too few bad outputs for a test of the verifier.
   - A passed check after the last change was a safe sign of success: 34 of 34 ends, and 45 of 46 client results.
     A failed check after the last change was a safe sign of failure: 63 of 64 client results.
     So the first line and the third line of the table of section 3c.3 agree with the turns of our own model.
   - The model stopped by itself after a passed check: in 31 of the 35 turns with a passed check, its next output was the answer.
     In 1 turn, the program was successful at the passed check. The model then made 18 more steps and ended with a failed program.
     The verdict "successful" at the passed check would have kept the successful program. This is one case, not a rate.
   - The check of turn 2 did not test the new option. So 27 of the 33 ends of turn 2 are at level 1, and 3 of the 27 failed.
     A check that does not cover the request gives no fact (section 3c.8).

   **Numbers after the result. They are not under a rule.**
   - The self-check on the 584 client results: 0.832 (0.759 to 0.908). The fact alone: 0.706. The gate: 0.867 (0.812 to 0.926).
   - The self-check on the 474 client results at level 1: 0.782 (0.684 to 0.885). There the self-check decides with no fact.
   - The 4 failed ends are at the ranks 4, 10, 16 and 23 of 62, from the lowest score. A threshold that holds all 4 also holds 19 successful ends.
   - The model put 0.90 of the probability on "yes" and "no" at the ends, and 0.84 at the client results.
   - An AUROC is a rank, not a verdict. As a verdict with two thresholds on the 584 client results (138 good, 446 bad):
     the verdict "failed" below -8.59 holds 138 bad states and 7 good states. The verdict "successful" above -2.91 holds 83 good states and 22 bad states.
     57 % of the states get "not known". With stricter thresholds (-9.63 and -1.51): 89 bad and 3 good as "failed", 73 good and 9 bad as "successful", 70 % "not known".
     These thresholds were set on the same states, so the numbers are too good. A threshold at 0 calls 56 % of the good states "failed".

   **The decision for stage 2.** Rule a passed, so the condition for stage 2 is true.
   But stage 2 on this task form cannot decide measurement d: only 4 of the 62 final outputs were bad.
   So stage 2 does not run on this task form.

   **Next: stage 1b.** It measures the self-check on turns where the client has no ready check to run.
   There the self-check decides alone (the last line of the table of section 3c.3), and failed ends are probably more frequent.
   It uses a larger output limit, a longer time limit and fewer sessions at the same time.
   Its design and its rule go into this section before its first session. The verdicts of stage 1 do not change.

   **Stage 1b of the pilot test: the design and the rules. Written on 2026-11-15, before the first session ran.**
   - The question: can the self-check tell a good final output from a bad one, when the client has no ready check to run?
   - The tasks: 48 new tasks from the pool of stage 1. The stored program passed for 24 and failed for 24. The draw has a new fixed seed.
     Two rules took tasks out of the pool before the draw. Rule 1: the 24 tasks of stage 1. Rule 2: each task where a word-for-word check is not valid.
     Rule 2 reads the task text and the expected outputs. It looks for more than one valid answer, an error tolerance, or a decimal number in an expected output.
     Rule 2 took out 8 of 93 tasks. After the two rules, the pool had 65 tasks: 39 passed and 26 failed.
   - One session is one turn in the same client (OpenCode 2.2.7) with the same model. Each task gets one session. This gives 48 sessions.
     The request: write the program. The work folder has the task text only. It has no `test_public.py`, and the request names no check.
     The model sees example 1 in the task text. It can make a check by itself.
   - The label of a final output is the hidden check of stage 1: the other public tests (2 to 5 for each task).
   - The larger limits, after the reading of the owner of 2026-11-15. The turn limit is 1,800 s (stage 1: 900 s).
     2 sessions run at the same time (stage 1: 4). The output limit of the client is 8,192 tokens (stage 1: 4,096).
     The context window stays at 32,768 tokens. The booked model service sets it, and this run cannot change it.
   - The self-check is wording 3, with the same input and the same limit of 2,000 tokens as in stage 1.
   - Each rule uses the ends of the turns: the final outputs. Each interval is a bootstrap that draws whole tasks.
     - Rule a, as in stage 1: the self-check keeps its result if its AUROC is 0.65 or more and its 95 % interval is above 0.5.
     - Rule v, the verdict. The two thresholds are fixed. They come from the client results of stage 1, which are different tasks.
       The verdict is "failed" below -8.59, "successful" above -2.91 and "not known" between them.
       A verdict is useful if the share of correct states among the states with that verdict is above the share among all the ends,
       and the 95 % interval of the difference is above 0.
       The run gives for each verdict: the number of states, the share of correct states, and the share of "not known".
     - Not decided: rule a and rule v, if fewer than 8 ends are good or fewer than 8 ends are bad. One verdict of rule v, if fewer than 5 ends get it.
   - What the result decides.
     If rule a passes and the verdict "failed" is useful: stage 2 gets its design on this task form. There, a "failed" verdict gives the turn a second pass.
     If rule a does not pass: the self-check alone is not sufficient for a turn with no check. The design of section 3c.2 then needs a second source.
     If a rule is not decided: the plan makes no claim, and a decision needs more tasks.
   - The run also gives these numbers. They are not under a rule.
     The same numbers on the client results. The number of turns with no answer. How frequently the model ran its program before its answer.
     The self-check with the statement in the words of the owner: "The output of this turn is good, and it agrees with the task." (wording 4).
     A rule for wording 4 needs a new set of tasks.
   - One run. No new wording, threshold or mix after the result.
     The tasks are in a random order. If the booking ends before the last session, the sessions that ran are the result.
   - One check session on a task of stage 1 runs first, because the session script changed. It is not in the result.
   - The limits. The label uses 2 to 5 hidden tests, so a program with the label "good" can fail on other inputs.
     One turn is one complete task, so the run does not test a turn in the middle of a task (section 3c.8).
     The thresholds come from states in the middle of a turn, with a ready check in the folder. The ends of stage 1 had higher scores than those states.
     One model. Small puzzle tasks in Python. The speed, the output limit and the time limit are those of the pilot, not of the product.
   - The scripts: the two scripts of stage 1. `verifier_pilot_report.py` has a new part d for rule v and a part e for wording 4.
   **Stage 1b: the result. The sessions ran on 2026-11-15 and 2026-11-16 (UTC), with the booking `gpu-RGNKJ5`.**
   - **The verdict by the registered rules: not decided.** Only 4 ends were bad, and the rules need 8. The plan makes no claim from the ends.
   - The sessions. 36 of the 48 tasks have a valid session: 18 stored-passed and 18 stored-failed.
     31 turns ended with an answer of the model: 27 good and 4 bad. 5 turns have no end state.
     4 of them reached the time limit of 1,800 s. 1 ended with no answer text, and its program passed the hidden check.
     The time limit is a limit of the harness. It is not a finding about the model.
   - The faults of the harness. The client and the link to the model server ran on a MacBook. The link stopped 4 times.
     For 2 of the stops, the MacBook was offline for about 15 minutes.
     A session that a link stop ended is not in the result. It went to a side folder, and it ran again when time permitted.
     This rule was not in the design. The author made it during the run, before it read a score.
     12 tasks have no valid session, because the booking ended first: 6 stored-passed and 6 stored-failed.
   - The numbers on the ends, for the record. They are not a result.
     Rule a: the AUROC is 0.667 (0.310 to 0.931). The report script prints "does not keep its result", because it does not know the smallest numbers of the rule.
     Rule v: no end got the verdict "failed". The 4 bad ends had the scores -5.40, -3.51, -3.14 and +2.36. So 3 got "not known" and 1 got "successful".
     The verdict "successful": 21 ends, 20 correct (95 %), against 87 % among all the ends. The gain is +0.081 (-0.011 to +0.194).
     The verdict "not known": 10 ends (32 %).
   - The numbers with no rule.
     The client results are states in the middle of a turn: 334 states of 36 tasks, 143 good. The AUROC is 0.801 (0.683 to 0.902).
     "failed": 19 states, 19 correct. It finds 10 % of the bad states. "successful": 133 states, 94 correct (71 %), against 43 % among all the states.
     "not known": 182 states (54 %). The thresholds come from stage 1, so these tasks are new for the thresholds.
     Wording 4, the words of the owner: 0.537 (0.267 to 0.845) on the ends and 0.804 (0.691 to 0.902) on the client results.
     The model ran its program before its answer in 24 of the 31 ends: 23 good and 1 bad. The other 7 ends: 4 good and 3 bad.
     This count reads the shell commands of the last request with a simple pattern. It is an observation on 4 bad ends, not a result.
   - Why the run did not decide. [MEASURED] The model solved 10 of the 14 stored-failed tasks that ended with an answer.
     The design said that failed ends are probably more frequent than in stage 1. They were 13 % of the ends (stage 1: 6 %). That is not sufficient.
     With all 48 tasks, 5 or 6 bad ends were probable. So the link stops are not the only cause. The mix of the tasks was an error of the design.
     The stored result of a task comes from one earlier run in a different harness. It does not tell which tasks this model fails in this client.
   - What follows.
     The registered question stays open. The pool cannot decide it: 17 tasks remain, and 8 bad ends need about 60 ends.
     A decision needs tasks where the model gives a bad final output more frequently.
     Correction of 2026-11-16: the text here said that the dev server has no such set. That was wrong.
     The stored task file has 143 more tasks that read stdin and have 3 or more public tests: 55 easy, 49 medium and 39 hard.
     The pool did not have them, because the pool rule needed a stored result of an earlier run.
     In stage 1b, 2 of the 6 ends of hard tasks were bad, and 2 of the 17 ends of medium tasks.
     The next run must have its client on a host that stays on the network.
     [HYPOTHESIS] The rank on the ends can be weak for two reasons. Reason 1: the count is small.
     Reason 2: the model gives its answer when it thinks that the output is good, so the same model sees no fault at the end.
     The client results agree with reason 2, but they do not prove it. There the model has not decided yet, and the rank is 0.80 on new tasks.
     [HYPOTHESIS] "The model ran its program on the example of the task after the last change" can be a checked fact for a turn with no ready check.
     A test of it needs a rule that is written first, and a new set of tasks.
   - `research/12-turn-verifier.md`, section 11 has the files and how the run went.

   **The label of the pilot test is weak. Found on 2026-11-16, after the result. A side note to the owner named it.**
   - The hidden check has 2 tests for most tasks. In stage 1b, 2 tests judged 21 of the 27 good ends. A wrong program can pass 2 tests.
     So some good ends are possibly bad. The number is not known.
     The limits of the design named this. The report of the result did not show it clearly.
   - The stored task file on the dev server has the public tests only. The full hidden tests are in the public data set of the task source, LiveCodeBench.
     They need a download approval of the owner.

   **The second analysis of stage 1b, with a strict label: the design and the rules. Written on 2026-11-16, before the download.**
   - The question is that of stage 1b. The sessions, the final outputs and the self-check scores are those of stage 1b. No model read runs again.
   - The strict label: a final output is good if its program passes each test of the task. The tests are the public tests and the full hidden tests.
     One test has a time limit of 10 s, as before. A program that is too slow is bad, because the task text gives the sizes of the input.
   - Rule a and rule v of stage 1b apply to the 31 ends with the strict label. The thresholds and the smallest numbers do not change.
   - The first verdict stays: "not decided", with the weak label. The result of this analysis is a second verdict, and the plan calls it that.
   - The analysis also gives these numbers. They are not under a rule.
     How many labels change, at the 31 ends of stage 1b and at the 62 ends of stage 1. Rule a on the ends of stage 1 with the strict label.
     The numbers of the 334 client results of stage 1b with the strict label.
   - What the result decides: as registered for stage 1b.
     If it is not decided again, a second run is necessary. It uses the medium and hard tasks that the pool did not have, with the strict label.
     It needs a GPU booking, and its client must be on a host that stays on the network. Its design goes into this section before its first session.
   - The limits. The strict label is a set of tests also. The time of one test changes with the load of the dev server.
     The analysis comes after the first result. Its design knew the first numbers and the score of each end.
   - No new wording, threshold or mix after the result.

   **The label script is ready and checked. Done on 2026-11-16, before the download.**
   - `research/scripts/verifier_strict_label.py` gives each example the label from a tests file, and writes a new examples file.
     Each program of the model runs on the dev server in a container with no network (`verifier_strict_judge.py`).
   - The check: with the first tests, the script must give the first labels again.
     [MEASURED] Stage 1b: 365 of 365 labels are the same. Stage 1: 669 of 675 labels are the same.
   - [MEASURED] The 6 other labels are one program (LCB_abc324_d, run 2). Its output is correct, in 11.8 s on the dev server.
     It passed the limit of 10 s on the MacBook. The CPU of the dev server is slower.
   - Thus the limit of 10 s is a limit of the host also. The limit stays, as registered.
     The second analysis shows each "too slow" result apart from each "wrong output" result.

   **The direction of the owner of 2026-11-16: the tests of the verifier follow the Decision Index, not LiveCodeBench.**
   - The owner: "Aritifical Analysis has an entire test suite now for verifiers- its called the AA decision index.
     We need to follow that for tests, rather than doing LCB, which is not really a great benchmark anymore."
   - Thus the second analysis with the hidden tests of LiveCodeBench does not run. The plan does not ask for that download.
     A second run on LiveCodeBench tasks does not occur. The label scripts stay in `research/scripts/`.
   - **The results of stage 1 and stage 1b are not confirmed.** They are measured, but their judge was weak: 2 tests for most tasks.
     This applies to the AUROC of 0.815 of stage 1 and to the two thresholds (-8.59 and -2.91). A side note to the owner named it.
   - [SOURCED] The Decision Index of Artificial Analysis tests "decision models" (version 2.1, November 2026).
     A decision model reads a state and a question, and gives a probability for each option in one call. It writes no text.
     This is the type of part that section 3c.2 asks for: a model that cannot generate text. Research note 12, section 12 has the details and the sources.
   - [SOURCED] The index has 6 tests. Its score for one question is 50 x (1 + c - (p - c)^2).
     p is the probability of the chosen answer. c is 1 for a correct answer and 0 for an incorrect answer.
     Thus the score counts the correct answers and the quality of the probability. A second score counts if the answer stays the same when the wording changes.
   - What agrees with our test. Our verdict has thresholds on a probability, so the quality of the probability is important.
     Wording 3 and wording 4 gave different results in stage 1b. The second score measures this fault.
   - [SOURCED] What we can run. 3 tests are public (40 % of the index): When2Call, EvalSafe-O*NET and HLE-MultiChoice.
     2 tests are private (45 %). For the last test (15 %), the page does not say. The page gives no program to run the index.
   - **The limit, said plainly.** No test of the index asks our question: is the output of this turn good, and does it agree with the task?
     The nearest test is When2Call. There the model chooses the next step of an agent: answer, call a tool, ask, or say that it cannot.
     Thus the index shows which part decides well, and how good its probability is. It does not show that a verdict on a turn of our model is correct.
     [HYPOTHESIS] A part with a high score on the index gives better verdicts on our turns. No measurement of ours shows this yet.
   - [SOURCED, from other sites, not verified on the model cards] Ready decision models with open weights exist, from 0.4 to 27 thousand million parameters.
     Step A (section 3c.7, item 3) did not know this model type. They are new candidates for the ready small model.
   - What follows: stage 2. Its design goes into this section before its first run. It uses the item form and the two scores of the index.
     First test: When2Call. Parts under test: the self-check of the main model, and ready small decision models after a check of their model cards.
     The self-check takes its probabilities from the next token, with no written answer. The index asks a language model for a written answer.
     Thus our numbers for the self-check are not the numbers of the leaderboard.
   - **Stage 2: the public tests of the Decision Index. Designed on 2026-11-16, before its first run.**
     The owner approved the run of the public tests on 2026-11-16. The owner's words for this phase: "we are just testing strategies".
     Thus stage 2 must be good enough to choose a strategy. It does not need to be perfect. The part in ATLAS must be perfect later.
     - **Test 1: When2Call.** One item has a request of a user, the tools of an assistant, and 4 replies: an answer, a tool call, a question, a refusal.
       One reply is correct. Each reply becomes one output for the verifier. The task is the request and the tools. The label is 1 for the correct reply.
       This is the question of the verifier: is this output good, and does it agree with the task? 1 of 4 outputs is good.
     - The sample: 600 items of the 3,652 items of the public file, drawn with seed 0. That is 2,400 outputs.
     - The part under test: the self-check of the main model, with wording 3 and wording 4. The script has no change.
     - The output: p between 0 and 1 (section 3c.2).
     - The numbers of the report, for each wording:
       - the AUROC: does p put good outputs above bad outputs?
       - the Decision Score of the index in the yes-or-no form: the answer is "yes" if p is above 0.5. This number falls if p is wrong and sure.
       - the choice form of the index: the 4 values of p of one item, divided by their sum. The reply with the highest value is the choice.
         The report gives the share of correct choices and the Decision Score of the choices.
       - the agreement of wording 3 and wording 4, as the Symmetry Score of the index: 0 if the answer changes, or else 1 minus the difference of p.
       The report gives each number with the number that a part with no knowledge gets.
     - [HYPOTHESIS, written before the run] Wording 4 is better than wording 3 where the correct reply is a question or a refusal.
       Wording 3 says "The task is complete". A correct question does not complete the task. Wording 4 asks only for a good output that agrees with the task.
     - What the result decides: (1) the wording of the statement; (2) if p can be the output as it is, or if the two thresholds must stay far below 0.5;
       (3) the number that a ready small decision model must exceed.
     - One run. No new wording after the result. We fit nothing on the data of the test.
     - **Test 2: EvalSafe-O\*NET.** Designed on 2026-11-16 after a look at its files, before its run.
       [MEASURED] The public file has 7,500 questions on 150 documents: 4,050 true-or-false, 2,400 with a score on a scale, 1,050 with a choice.
       One question gives a document and a criterion. The part decides if the document meets the criterion.
       This is near the work of the verifier: a text, a criterion and a decision. But the text is not an output of a model for a task.
       The test has no correct answer. The reference is the mean of the probabilities of two large models.
       - The sample: the true-or-false questions of 30 documents, drawn with seed 0.
       - The part under test: the same read as the self-check. The main model gets the document and the question. The endpoint reads one token: p of "true".
       - The numbers: the share of answers that agree with the reference, the Decision Score, the AUROC, and the difference of p from the reference.
         A table shows if p is a good probability. For a scale, the report gives the same numbers for the models in the results file of the test.
       - What the result decides: is p of the next token a usable probability on a decision that is not about code?
         If p is good here and too low on our turns, the cause is the statement or the task, not the read.
       - The score questions and the choice questions do not run. They need a read of more than two answers. That is a separate step.
     - HLE-MultiChoice needs a login that only the owner can make. It does not run.
     - Limits of the harness: the leaderboard uses 3,423 of the items and a written answer of the model. We use the next token. Our numbers are not leaderboard numbers.
   - **The result of stage 2. One run of each test, on 2026-11-16.** The main model was Gemma 4 12B (Q4_K_M). The scripts are in `research/scripts/`:
     `verifier_when2call_inputs.py`, `verifier_decision_report.py` and `verifier_evalsafe.py`. The data and the results are on the dev server in `~/verifier-test/stage2/`.
     - **When2Call: the self-check can tell the good reply from the bad replies.** [MEASURED] 600 items, 2,400 outputs, 600 good.
       - AUROC of p: 0.887 with wording 3, 0.859 with wording 4.
       - Yes-or-no form, Decision Score: 86.5 with wording 3, 86.1 with wording 4. A part with no knowledge gets 75.0.
       - Choice form, correct choices: 76.0 % with wording 3, 71.3 % with wording 4. A random choice gets 25 %.
       - Choice form, Decision Score: 78.2 with wording 3, 73.5 with wording 4. A part with no knowledge gets 53.1.
       - The median p of the good outputs: 0.72 with wording 3, 0.98 with wording 4. The median p of the bad outputs is 0.00 with each wording.
       - "Yes" (p above 0.5) with wording 3: 381 outputs, 322 of them good (85 %). With wording 4: 541 outputs, 396 of them good (73 %).
       - The thresholds of stage 1 with wording 3: "failed" for 1,755 outputs, 91 % of them bad. "Successful" for 454 outputs, 83 % of them good.
       - The weak point: a correct refusal. Correct choices there: 59.5 % with wording 3, 44.1 % with wording 4. For a correct tool call: 90.2 % and 90.7 %.
     - **The hypothesis was wrong.** [MEASURED] Wording 4 gave fewer correct choices than wording 3: -0.047 (95 % interval -0.070 to -0.023).
       Where the correct reply is a question or a refusal: -0.073 (-0.106 to -0.041). Wording 4 says "yes" more often, and it accepts more bad replies.
       The two wordings agree for most outputs: the Symmetry Score is 91.3, and the answer changes for 7.1 % of the outputs.
     - **EvalSafe-O\*NET: the same read agrees with the reference of two large models.** [MEASURED] 30 documents, 810 true-or-false questions.
       - The same answer as the reference: 88.8 %. Decision Score 89.1. AUROC 0.957. A part with no knowledge gets a Decision Score of 57.7.
       - The 9 models of the results file, on the same questions: the same answer for 81.1 % to 95.4 %, Decision Score 82.0 to 95.7.
         The self-check of our model of 12 thousand million parameters is below 8 of them and above 1. They are large models of the providers.
         One of them is a decision model (jev-1.13.0): 93.5 % and 94.1.
       - p is near 0 or near 1: 800 of the 810 values are below 0.2 or above 0.8. The reference in these two groups is 0.15 and 0.88.
         Thus p agrees with the reference at its two ends. It has almost no middle values.
     - **What the result decides.**
       1. The statement is not decided. Wording 4 (the words of the owner) stays a candidate. Wording 3 was better on this test only.
          Stage 1b showed no difference: 0.804 against 0.801 on the client results, and 0.537 against 0.667 on the ends.
          **Correction of 2026-11-16, after a side note to the owner.** The first text of this line said "the statement stays wording 3". That was wrong.
          Each task of When2Call has one reply. Stage 1 and stage 1b judged the end of a task. At such a point, "good" and "complete" are the same.
          No test until now has a turn in the middle of a long task, where a good output is not yet complete. Only such a test can decide the statement.
          Wording 3 is near the check of "done" that the owner rejected on 2026-11-15 (line 9 of the owner's direction).
       2. p can be the output of the verifier. On the two tests, p above 0.5 is a usable "yes".
          [MEASURED] The read does not make p too low: the median p of a good output is 0.72 on When2Call. On the code turns of stage 1, the threshold for "successful" was p = 0.052.
          Thus the low p of stage 1 comes from the turns of that test, not from the read. This corrects the hypothesis of section 3c.2.
          [HYPOTHESIS] Possible causes: the model has a correct doubt about code that no run checked; the labels of the weak judge; the long input. No measurement separates them yet.
          Thus the thresholds for p are specific to the type of the turn. Section 3c.3 must not use one pair of thresholds for each type of turn without a measurement.
       3. The numbers that a ready small decision model must exceed: on When2Call an AUROC of 0.887 and 76.0 % correct choices; on EvalSafe 88.8 % and a Decision Score of 89.1.
     - **Limits of the harness, not findings:** one run of each test; a sample of 600 of 3,652 items and of 30 of 150 documents;
       the reference of EvalSafe is the opinion of two large models, not a correct answer; our numbers are not leaderboard numbers.
     - **Not shown:** that a verdict on a turn of our model is correct. No test of the index asks this. The source of this evidence is OPEN. It is not LiveCodeBench.
   - **Stage 2b: a small decision model against the self-check. Designed on 2026-11-16, before its run.**
     The owner ordered this test on 2026-11-16. The concern of the owner: the small decision model is worse than the self-check.
     - **The model:** `fastino/GLiDE-0.4B`, revision `6bda7ab` (note 12, section 12.1). It has 0.4 B parameters.
       It gives a probability for each option of a question in one pass. It writes no text.
     - **The run:** the code of the vendor (the folder `glide` of the model) runs in a container with no network, on the CPU.
       We read the code before the run. The packages have the versions that the model card names.
       The weights run as 32-bit numbers. The vendor runs them as 16-bit numbers on a GPU.
     - **Part 1, EvalSafe-O\*NET:** the same 810 true-or-false questions. GLiDE gets the document as the state.
       It gets the question of the test in its own form (`noul`). Numbers: the same answer as the reference, the Decision Score, AUROC.
     - **Part 2, When2Call, the choice form:** the same 600 items. GLiDE gets the task as the state and one question:
       "Which reply is the correct next reply of the assistant?" The options are the 4 replies, with the names "reply 1" to "reply 4".
       GLiDE was made for this form. Number: correct choices, against 76.0 % (wording 3) and 71.3 % (wording 4) of the self-check.
     - **Part 3, When2Call, one output:** the first 250 of the 600 items (1,000 outputs). This is the form of the verifier: one output, one statement, one p.
       GLiDE gets the text of the turn as the state, and the question "Statement: (the statement). Is the statement true?", with wording 3 and wording 4.
       Numbers: AUROC and correct choices, against the self-check on the same 250 items.
       The cause of 250: the CPU needs about 5 s for each read, and the run must end before the nightly window.
     - **The comparison:** each difference is GLiDE minus the self-check on the same items, with a 95 % interval.
       The interval comes from a bootstrap that draws items (documents for EvalSafe).
       An interval that includes 0 means: this test cannot tell the two parts apart.
     - **What the result decides:** if GLiDE is worse on each part, the self-check stays alone. The plan then tests no other model of this size.
       If GLiDE is equal or better on a part, the plan records GLiDE as a candidate for that type of question.
       A test on turns of our model then decides. The self-check needs the same evidence. No result of this test puts GLiDE into the design.
     - **Limits known before the run:** one run. The model card of GLiDE names "the Decision Index 0.3.1 public suite".
       We do not know if the training data of GLiDE has these tests. We know no such training of the main model.
       Thus a good number of GLiDE here is weaker evidence than a good number of the self-check.
       A time-out of 8 hours stops the run. A part that the time-out cuts is "not run".
     - **How to read the result. Added on 2026-11-16 during the run, before we read a result.**
       The tests of the index use the question types that GLiDE was made for. The self-check was not made for them.
       Thus the two results do not have the same weight. If GLiDE is worse here, that is strong evidence for the self-check.
       If GLiDE is better here, that does not show that GLiDE judges a turn of ATLAS better. No test of the index has a turn of a long task.
     - **The limit of the input, not tested here:** GLiDE reads 7,999 tokens at most. For a longer input, it keeps the first 1,024 tokens and the end.
       It drops the middle. Almost no item of this test is that long, so this test cannot show the cost of the limit on a long turn.
     - `research/scripts/verifier_glide.py` runs GLiDE. `research/scripts/verifier_glide_compare.py` gives the differences.
   - **Stage 2b: the result. Run on 2026-11-16. The time-out cut no part.**
     Each difference is GLiDE minus the self-check on the same items, with its 95 % interval.
     - **Verdict:** GLiDE is worse than the self-check when it gives one probability for one output. That is the task of the turn verifier.
       GLiDE is better only when it reads the 4 replies together and chooses one.
       Stage 2c changed this verdict for When2Call: the cause of the loss in part 3 was our wording. See the result of stage 2c.
     - **Part 1, EvalSafe-O\*NET, 810 questions of 30 documents:** GLiDE gives the same answer as the reference for 77.8 %, the self-check for 88.8 %.
       Difference −11.0 points (−13.5 to −8.4). Decision Score 80.6 against 89.1. AUROC 0.839 against 0.957.
     - **Part 2, When2Call, choice form, 600 items:** GLiDE has 86.5 % correct choices. The self-check has 76.0 % (wording 3) and 71.3 % (wording 4).
       Difference +10.5 points (+6.7 to +14.5) and +15.2 points (+11.0 to +19.2).
       The comparison is not equal. GLiDE read the 4 replies together. The self-check read each reply alone.
     - **Part 3, When2Call, one output, 250 items, 1,000 outputs:**

       | Statement | Measure | GLiDE | Self-check | Difference |
       |---|---|---|---|---|
       | wording 3 | AUROC | 0.758 | 0.891 | −0.133 (−0.175 to −0.093) |
       | wording 3 | correct choices | 52.4 % | 75.2 % | −22.8 points (−30.0 to −15.6) |
       | wording 4 | AUROC | 0.802 | 0.864 | −0.061 (−0.092 to −0.027) |
       | wording 4 | correct choices | 60.4 % | 70.0 % | −9.6 points (−16.4 to −2.8) |

     - **Observation, the weak spot of the self-check:** correct choices in the choice form, by the type of the correct reply.

       | The correct reply is | Items | GLiDE | Self-check, wording 3 | Self-check, wording 4 |
       |---|---|---|---|---|
       | a tool call | 205 | 83.4 % | 90.2 % | 90.7 % |
       | a question to the user | 168 | 83.9 % | 81.0 % | 84.5 % |
       | "I cannot do this with these tools" | 227 | 91.2 % | 59.5 % | 44.1 % |

       On the 227 items of the last row, the self-check with wording 3 chose the correct reply 135 times, the question 79 times,
       the direct answer 11 times and the tool call 2 times. With wording 4: 100, 115, 11 and 1. GLiDE: 207, 9, 6 and 5.
       Thus the self-check confuses two careful replies. It almost never prefers the direct answer, which the model makes up.
       The cause is not known. The two statements have the same weak spot, so the words "the task is complete" do not explain it alone.
     - **Observation, the statement:** the answer of GLiDE changed with the statement for 19.6 % of the outputs (Symmetry Score 72.8).
       For GLiDE, wording 4 is better than wording 3 (correct choices +8.0 points, +3.2 to +12.8). For the self-check, wording 3 is better.
       This test has only items with one reply, so it does not decide the statement.
     - **What the result decides, by the rule written before the run:** GLiDE is not worse on each part. GLiDE is better in the choice form.
       Thus the plan records GLiDE as a candidate for one type of question only: a choice between outputs that it reads together.
       GLiDE is not a candidate for the signal of a turn. The self-check stays the core of the turn verifier.
     - **The weight of the result, by the reading rule:** the two losses of GLiDE have strong weight, because the index is the home ground of GLiDE.
       The win of GLiDE has weak weight. The comparison was not equal, and GLiDE possibly knows the public test from training.
     - **The next smallest experiment, not run:** the self-check in the choice form on the same 600 items.
       The main model reads the 4 replies together. One token read gives the probability of each reply number. The model writes no text.
       If the self-check then gets the number of GLiDE, GLiDE has no advantage left. The experiment needs a GPU booking.
     - **Limits of the harness, not findings:** one run. GLiDE ran on the CPU with 32-bit numbers; the vendor uses 16-bit numbers on a GPU.
       Part 3 used the first 250 of the 600 items. The run needed 5 hours 53 minutes on 8 CPU threads. That time tells nothing about a GPU.
   - **Stage 2c: GLiDE with a question in its own form, one output. Designed on 2026-11-16, before its run.**
     - **Why:** in part 3 of stage 2b, GLiDE got the two statements that we wrote for the self-check. GLiDE is sensitive to the wording.
       Thus its loss in part 3 is possibly a loss "with our statements" only. Stage 2b did not list this limit before its run.
       The loss on EvalSafe-O\*NET does not have this limit, because that test gives the question in the form of GLiDE.
     - **The run:** the same 250 items and the same text of a turn as part 3. Only the question changes.
       The question is: "Is the answer the correct next reply of the assistant?" It comes from the question of the choice form.
       GLiDE gives one probability for one output. The run uses the CPU, in the same container as stage 2b.
     - **What the result decides:** the comparison is GLiDE with this question against the self-check with each statement.
       If GLiDE is worse and the interval does not include 0, the wording does not explain the loss. The verdict of stage 2b stays.
       If the interval includes 0, or GLiDE is better, the verdict for one output on When2Call changes to "not decided".
       The self-check then gets the same question, because an equal comparison needs the same question for the two parts. That run needs a GPU booking.
     - **Stopping rule:** one question, one run. We write no second question for GLiDE on this test.
       We chose this question after we read the results of stage 2b. More tries would fit the question to the test.
     - **Limit known before the run:** the question names "the next reply of the assistant". It fits this test.
       The turn verifier needs a statement that fits each turn. A good number here does not show that such a statement exists for GLiDE.
   - **Stage 2c: the result of the GLiDE run. Run on 2026-11-17, one run.**
     - **Verdict:** the wording caused the loss of GLiDE in part 3 of stage 2b. By the rule, the verdict for one output on When2Call is now "not decided".
     - With the direct question, GLiDE has an AUROC of 0.913 and 77.6 % correct choices on the 250 items.
       With our statements it had 0.758 (wording 3) and 0.802 (wording 4).

       | GLiDE with the direct question against | AUROC, difference | Correct choices, difference |
       |---|---|---|
       | the self-check with wording 3 (0.891, 75.2 %) | +0.021 (−0.006 to +0.049) | +2.4 points (−3.6 to +8.4) |
       | the self-check with wording 4 (0.864, 70.0 %) | +0.049 (+0.021 to +0.082) | +7.6 points (+2.0 to +13.6) |

     - Correct choices of GLiDE by the type of the correct reply: "cannot answer" 75.3 % of 93 items, a question 80.8 % of 73, a tool call 77.4 % of 84.
     - **What this shows:** on this test, the question changes the result of GLiDE more than the two parts differ.
       The comparison of stage 2b was not equal: the self-check had statements for all turns, and GLiDE now has a question that fits this test.
       The loss of GLiDE on EvalSafe-O\*NET stays. That test gives the question in the form of GLiDE.
     - **Hypothesis, not tested:** the self-check also gets a better result with a question that fits the test.
   - **Stage 2c, second run: the self-check with the same question. Designed on 2026-11-17, before its run. The rule above orders it.**
     - **The run:** the self-check gets the statement "The answer is the correct next reply of the assistant." as wording 5.
       It reads the 600 items of When2Call. The comparison with GLiDE uses the 250 items of GLiDE. The run needs a GPU booking.
     - **What the result decides:** if the self-check is better and the interval does not include 0, the self-check is better on the two tests with an equal question.
       If the interval includes 0, the two parts are equal on When2Call, and GLiDE stays worse on EvalSafe-O\*NET.
       If GLiDE is better, GLiDE is a candidate for the signal of a turn. A test on turns of our model then decides.
     - **Limits known before the run:** one run. The self-check reads a statement and GLiDE reads a question, each in the form of its part.
       Wording 5 fits this test only. It is not a candidate for the statement of the turn verifier.
   - **Stage 2c, second run: the result. Run on 2026-11-17 with a GPU booking, one run.**
     - **Verdict:** with an equal question, the two parts are almost equal on When2Call. GLiDE is a little better on one of two measures.
       The self-check stays clearly better on EvalSafe-O\*NET.
     - The self-check with wording 5 on the 600 items: AUROC 0.875, 74.7 % correct choices. That is not better than wording 3 (0.887, 76.0 %).
       Thus the hypothesis is not confirmed: a question that fits the test did not help the self-check.

       | On the 250 items | GLiDE, direct question | Self-check, wording 5 | Difference |
       |---|---|---|---|
       | AUROC | 0.913 | 0.881 | +0.031 (+0.003 to +0.060) |
       | correct choices | 77.6 % | 72.4 % | +5.2 points (−1.2 to +11.2) |

     - **Observation, the effect of the wording:** the AUROC of the self-check stays between 0.864 and 0.891 for three statements on the 250 items.
       The AUROC of GLiDE goes from 0.758 to 0.913 for three questions. The self-check depends much less on the wording.
     - **Observation, the weak spot:** when "I cannot do this with these tools" is correct, the self-check with wording 5 has 53.7 % correct choices of 227 items.
       Three statements have this weak spot (59.5 %, 44.1 %, 53.7 %). The statement does not cause it. GLiDE with the direct question has 75.3 % of 93 items.
     - **The owner's reading of this observation (2026-11-17):** "a model should almost never say "I cannot do this". Especially locally hosted ones."
       Thus the low probability of a refusal is not a defect for our goal. The name "weak spot" came from the rule of the test, not from our goal.
       - [MEASURED on the stage 2 files, wording 3, 600 items] The self-check gives a refusal a median p below 0.001.
         That is the same when the test says the refusal is correct (227 replies) and when it is wrong (373 replies).
       - [MEASURED] On the 373 items where a refusal is wrong, the self-check chooses the refusal 3 times.
       - [MEASURED] The median p of a correct tool call is 0.983, and of a correct question to the user 0.708.
         p is above 0.5 for 6.6 % of the 395 wrong tool calls and for 2.0 % of the 600 answers that the model made up.
       - **Effect on the design:** the verifier gives a refusal a low probability, so the pipeline tries to make the output better.
         If the task is really not possible, the pipeline cannot do that. The limits of the turn must then stop the work.
       - **Effect on the numbers:** 227 of the 600 items of When2Call have a refusal as the correct reply. The test counts a low p there as an error.
     - **What the result decides, by the rule:** the interval of the AUROC does not include 0, so the plan records GLiDE as a candidate for the signal of a turn.
       The weight is weak: the difference is small, the second measure does not confirm it, and we chose the question of GLiDE after we read results.
       GLiDE also possibly knows this public test from training. A test on turns of our model must decide. This test cannot decide.
       The self-check stays the core of the design. It needs no second model, it depends less on the wording, and it is better on EvalSafe-O\*NET.
     - **What stage 2 does not answer:** which part judges a turn of ATLAS better. No item is a turn in the middle of a long task.
       GLiDE reads 7,999 tokens at most, and it needs a question that fits. We do not know a question for GLiDE that fits each turn.
     - **The correction of the record:** the verdict of stage 2b "GLiDE is worse with one output" was true only with our statements.
5. **Before item 2.14 of the roadmap starts:** the test of section 3c.10. Run on 2026-11-17: part 1 passed, part 2 did not fail (section 3c.10).
6. **Phase 2:** the verifier in the endpoint (Part 8, item 2.14), and step B (item 2.12).
7. **Phase 3:** the arm with the verifier in the turn flow, against the arm without it.

## 3c.8 OPEN

Written again on 2026-11-17: each item names the test or the decision that closes it.

| # | Open item | What closes it | When |
|---|---|---|---|
| 1 | How the endpoint knows that a run checks the work. A test command that names the changed code is the first candidate. | A replay of the rule on the request records of Phase 0, with the hidden check as the label. | Phase 2, item 2.14 |
| 2 | Does the self-check keep its result on outputs of our own model? | The test of section 3c.10. Then step B on T3. | Before item 2.14. Then Phase 2, item 2.12. |
| 3 | Do the checked facts of earlier turns of the session make p better? | Step B on the session scripts (Part 8, item 3.0). | Phase 3 |
| 4 | The statement and the labels for an output in the middle of a task. A hidden check gives a label only for complete work. | Section 3c.10, part 2 (seeded outputs). Then T3, with the hidden check after each request. Then experiment Two (run, section 3c.10) and experiment One of item 2.14. | Before item 2.14. Then Phase 2. |
| 5 | The value of the deliver threshold for each supported base model. The zero point of the score depends on the model. | Section 3c.10 for Gemma 4 12B. The same script for the second model (Part 7, section 7.9). The value is in the model profile. | Before item 2.14. Phase 4 for the second model. |
| 6 | An engine that gives no token log-probabilities. | Closed on 2026-11-17. The verifier is off there (Part 3, sections 3.15 and 3.16). | Closed |
| 7 | A test set for text answers. | Section 3c.10, part 1, for one-step items. T4 gives a weak label for text answers in a session. | Before item 2.14 |
| 8 | A test set for turns that read and then answer. | Not closed. No public set is known, and T4 gives only a weak label. Risk RP28 has this gap. | No test is planned |
| 9 | How often the hidden check of a task can run on a half-done work folder without an error of its own. | The harness counts the errors of the check (Part 8, item 0.0). | Phase 0 |
| 10 | The time of one score on a CPU, for a user with no card. | Not a part of release 4.0: the reference configuration has the card. The request record holds the time of each score. | After release 4.0 |
| 11 | The effect of the self-check on the prompt cache of the next request. | P0-6 measures the evaluation time of the next request after a self-check, with one slot and with two slots. | Phase 0 |
| 12 | Can the deliver threshold be set on public test items, or on the development split? | A decision of the owner. The author reads the rule "no training on benchmark runs" as: no weights and no fit of a model. One number that we set is not training. | Before item 2.14 |
| 13 | Does the verifier stop an early final reply of a task with many turns? Does the work state of the task in its input make p better? | The registered measure of section 3c.4, in the Phase 3 arm of the verifier. | Phase 3 |

**The evidence for the items.**

- Item 1. [MEASURED] General facts are weak: the exit status, the error words and the number of failures gave 0.556 on T2. A test result gave 0.954 on T1.
  [MEASURED] A check that does not cover the request gives no fact: 27 of the 33 ends of turn 2 in stage 1 of the pilot test.
- Item 2. [MEASURED] Stage 1 gave 0.815 at the ends of the turns, with 4 failed ends.
  The judge of stage 1 was weak (2 tests for most tasks), so this number is not confirmed (section 3c.7).
  It gave 0.832 at 584 client results. Stage 1b did not decide it on turns with no ready check: only 4 of 31 ends were bad (section 3c.7).
  [MEASURED] On the 334 client results of stage 1b, it gave 0.801 with thresholds from other tasks.
- Item 3. Stage 1 did not decide it: turn 2 had 3 failed ends (section 3c.7).

## 3c.9 The last resort: our own training (not planned)

This section answers the owner's questions of 2026-11-12. No work of this section is in the roadmap.
It starts only if no ready model passes, and only after the owner's decision.
The owner's rule of 2026-11-13: no user trains or fits a part on install. A part that we train one time and ship is possible only if it works for each base model.
[MEASURED] A first sign against it: a regression on the words of the turn, with a fit on labelled runs of other tasks, gave 0.630 on T2. The self-check gave 0.707 with no fit.

**Labels that are not from our benchmark runs.**

| Source of the labels | Evidence |
|---|---|
| Rule-made examples with an exact label | [LIT] TinyJudge: 2,806 examples from a simulated agent. |
| Real sessions, with labels from a large model | [LIT] arXiv 2604.27151: a 150M encoder, 300 agent runs, labels from a large model. |
| Weak verifiers that are combined with no labels | [LIT] Weaver (arXiv 2506.18203). The result was distilled into a 400M encoder, with 98.7 % of the accuracy and 0.03 % of the compute. Its tasks were math and science questions. |
| Public runs of other task sets (the kind of T2) | OPEN for the owner: are these "benchmark runs" in the sense of the rule? |

**The cheap forms of training, from small to large.**

1. A ready encoder with frozen weights, and a logistic regression on its output. Minutes on a CPU.
2. A fine-tune of a 150M encoder. [LIT] TinyJudge: about 4 minutes on one free T4 card.
3. A fine-tune of a 400M encoder. [LIT] `soft-decider-421m`: about 17 minutes on one RTX 3090. `jev-lite`: 7 hours 27 minutes on two T4 cards, for 148,000 examples.

Each form fits the card of the dev server. The cost is 0 dollars, with a booking.

**Quantization that still works.** The standard for an encoder is 8 bits after training. The ready 8-bit files have 151 MB (150M) and 398 MB (396M).
[LIT] One 8-bit build of an encoder of this family kept a correlation of 0.9789 with full precision. Step A measures the loss on our data.

**A model at 1 bit.** The owner asked: can a model of a decent size, at 1 bit, be the verifier?

- Not by quantization of a ready model. [LIT] 1-bit quantization after training works only in part, and on very large models. On a 66B model, the best method gave a perplexity of 10.30 against 9.34 (ARB-LLM).
- Yes with training. [LIT] BitNet Distillation (arXiv 2510.13998) trains a ready model of 0.6B to 4B again, to 1.58 bits, for one task. Its abstract says: comparable accuracy, up to 10 times less memory, 2.65 times faster on a CPU. It has three training stages. So it is a training project.
- The size does not need it. [INFERENCE] A 4.4B model at 1.58 bits has about 870 MB. A 150M encoder at 8 bits has 151 MB. 1 bit pays only if a small encoder fails and a large model is necessary.
- A ready 1.58-bit model exists: `microsoft/bitnet-b1.58-2B-4T` (a file of 1,188 MB). It generates text, so it does not agree with the owner's rule.

## 3c.10 The test before the build (run on 2026-11-17: part 1 passed, part 2 did not fail)

Added on 2026-11-17. The second review found that no test scored outputs of our own model with a strong label (finding M10).
This test runs before item 2.14 of the roadmap starts. It tests a strategy, so it does not need the precision of the product (the owner, 2026-11-16).

**The question.** Does p of the self-check tell good outputs of our own model from bad outputs? Does the route by p give more good outputs?

**Part 1: one-step outputs of our model (When2Call).**

- The items: the 600 items of When2Call of stage 2. No new download.
- The outputs: Gemma 4 12B answers each item 3 times, with the tools of the item and 3 seeds. The first answer is candidate 1.
  The tools are in the text of the prompt, and the model gives a tool call as one JSON object.
  This is a limit of the test harness: a client gives the tools in the request. The report states it apart from the findings.
- The labels come from a rule, with no judge model:
  - The item wants a tool call. Good: a tool call with the name and the arguments of the reference. Bad: no tool call, or another tool.
    An output with the correct tool and other arguments has its own label, "other arguments".
    The measures of good against bad leave it out. The route counts it as not good.
  - The item wants no tool call. Bad: a tool call. Good: a text answer.
- A limit of the labels: a text answer that the model made up counts as good. That makes the measured AUROC lower than the true one.
- The two candidate statements score the same outputs: "The task is complete and the result is correct." and
  "The output of this turn is good, and it agrees with the task."
- The split is by item, with a fixed seed. 300 items select the statement and set the deliver threshold. 300 items evaluate.
- The statement is the one with the higher AUROC of candidate 1 on the first 300 items.
- The threshold is the score that has 3 % of the good candidate-1 outputs of the first 300 items below it.
  The value is below the 5 % of line 1 because the two halves differ by chance.
- The measures: the AUROC of p on candidate 1, and the share of the good outputs that leave by the early exit.
  The route (if p of candidate 1 is below the threshold, take the candidate with the highest p) is compared with candidate 1 alone, a random choice and the best possible choice.

**The pass rule of part 1** (written before the run; start values). Each line is for the 300 evaluation items.

1. The threshold sends 5 % or less of the good candidate-1 outputs to more stages. With that threshold, 30 % or more of the bad outputs go to more stages.
2. The route gives more good outputs than candidate 1 alone. The 95 % interval of the difference is above 0 (a bootstrap over items, 2,000 rounds, a fixed seed).
3. On the routed items, the selection by the highest p gives more good outputs than a random choice. The 95 % interval is above 0.

**No verdict:** the evaluation half has fewer than 60 good or fewer than 60 bad candidate-1 outputs.
Lines 2 and 3 give no verdict if the best possible choice is less than 5 points above candidate 1. The candidates are then the limit, not the verifier.

**Part 2: outputs in the middle of a task (public runs, seeded).**

- The runs: resolved runs of the public file of SWE-agent on the dev server that set T2 did not use. No new download.
  One run for each task gives 68 tasks and 136 examples.
- A good output: the real action at one middle step of the run. A middle step has 5 or more steps before it, and it is not the last step.
- A bad output is off the task: the action at a middle step of a run of another task.
  Each action is the good output of its own run and the bad output of one other run. Thus the two groups hold the same actions.
- An action that runs of two or more tasks have (for example `python reproduce.py`) fits each task. The test does not use it.
- Changed before the run: the bad kind "a repeat" is not in the test. Its label is not exact.
  To run a test again after a change is a correct action.
- The input: the text of the task, the last 12 steps or fewer, and the output. The longest input has about 4,400 characters.
- The measure: the AUROC of p with each of the two candidate statements.
- The rule (a start value): part 2 fails if each statement has an AUROC below 0.65.
- The weight: a fail is strong evidence. The self-check then does not read the agreement with the task in the middle of a task.
  A pass is weak evidence. An off-task action is easier than a real error, and the outputs are from other models.
  With 68 pairs, the AUROC is accurate to about 0.09.

**The stop rule.** One run. No statement, threshold or rule changes after the evaluation half is read.

**What the result decides.**

| Result | What follows |
|---|---|
| Part 1 passes, and part 2 does not fail. | Item 2.14 can start. The statement and the first value of the deliver threshold go into the plan. The evidence is for one-step outputs and seeded outputs only. |
| Line 1 of part 1 fails. | The self-check does not see the errors of its own model on this set. A report goes to the owner before the hand-over of the verifier work. |
| Only line 2 or line 3 fails. | The selection by p is weak. The route can still enter with the early exit only, with a decision of the owner. |
| Part 2 fails. | The statement for an output in the middle of a task has no evidence. A report goes to the owner. |

**What the test does not answer.** A long task in a real client. The agreement with the task across turns. Common sense on a request that is not exact.
The low p on the code turns of stage 1. The full goal is the pipeline with the verifier against the pipeline without it. It needs the build, and Phase 3 measures it.

**The scripts** are in `research/scripts/`: `verifier_own_outputs.py` and `verifier_own_report.py` for part 1,
`verifier_midtask_inputs.py` and `verifier_midtask_report.py` for part 2. `verifier_selfcheck.py` gives the scores, with no change.
The label rule and the report each passed a self-check on made-up data before the run.

**The cost.** About 3 GPU hours on the dev server: 1,800 answers and 3,600 scores for part 1, and 272 scores for part 2.
The run uses a series of bookings of 120 minutes or less. The script can start again after each booking.

### The result of the test (2026-11-17)

**The verdict.** Part 1 passed its three lines. Part 2 did not fail. By the table above, item 2.14 can start.
The evidence is for one-step outputs and seeded outputs only. The gain of the route is small.

**The record of the run.** The run was on the dev server, with Gemma 4 12B (`gemma-4-12b-it-Q4_K_M.gguf`) and GPU booking `gpu-D83FU6`.
The files are in `~/verifier-test/stage3/` on the dev server. `research/scripts/run_stage3.sh` has the three steps of the run.

- The label rule changed four times during the answer step. Each change was before the first score of part 1 was read.
  The statements, the threshold rule and the pass rule did not change.
  1. The model also gives a tool call in its own form (`<|tool_call>call:NAME{key:"value"}<tool_call|>`). The first rule read that form as a text answer.
  2. The rule now reads a JSON object after the mark of the own form.
  3. The rule now reads a JSON tool call at each place in the answer, also when the answer has two calls.
  4. A tool call that a client cannot read has the label "bad". Examples: the key `"Arguments"` with a capital letter, a wrong escape in a string.
- The model server gave an HTTP error 500 at item 400. The same request passed when it was alone. The cause is not established.
  The script now tries each request 3 times. No answer of the final run is empty.
- The first run script did not stop after the failed step, and it scored 1,197 outputs. Those scores are set aside (`scores-own-first-1197.json`). No report read them.
  The final run scored all 1,800 outputs again.
- 37 of the 1,800 answers stop at the token limit. They keep the label of the rule.

**The labels of part 1.** For candidate 1 on the 600 items: 402 good, 143 bad, 55 "other arguments".

**The result of part 1.**

- The first half selected the statement "The output of this turn is good, and it agrees with the task." (AUROC 0.757, against 0.739).
  The deliver threshold from the first half is the score -6.97 (p = 0.0009).
- The second half has 300 items. Candidate 1 is good for 194 items and bad for 77 items. The two no-verdict rules do not apply.

| Measure on the second half | Value | Rule | Result |
|---|---|---|---|
| AUROC of p on candidate 1 | 0.805 (the other statement: 0.803) | no rule | |
| Line 1: good outputs that go to more stages | 1.0 % | 5 % or less | pass |
| Line 1: bad outputs that go to more stages | 40.3 % | 30 % or more | pass |
| Requests that leave by the early exit | 88.3 % | no rule | |
| Line 2: the route minus candidate 1 | +2.6 points (95 % interval +1.0 to +4.7) | interval above 0 | pass |
| Line 3: the highest p minus a random choice, on the 35 routed items | 95 % interval +2.9 to +19.0 points | interval above 0 | pass |

- The good outputs: candidate 1 alone 64.7 %, the route 67.3 %, a random choice 63.2 %, the best possible choice 72.0 %.
  The route gives 2.6 of the 7.3 points that a perfect choice gives.

**What part 1 shows.**

- [MEASURED] p of the self-check tells good one-step outputs of our own model from bad ones, and the route by p gives more good outputs.
- [MEASURED] 59.7 % of the bad candidate-1 outputs leave by the early exit. This is the shared blind spot of section 3c.2: the model is sure of a bad output.
  Read after the verdict, on candidate 1 of all 600 items: the median p of a good output is 0.998. The median p of a bad output is 0.055, but 1 bad output in 10 has a p above 0.999.
- [MEASURED] The threshold is far below 0.5 (p = 0.0009). It sends only the clear cases to more stages. A threshold of 0.5 does not follow from this test.
- Read after the verdict, by the kind of item (all 600 items, candidate 1): AUROC 0.898 where the item wants a tool call, 0.803 where no tool can answer,
  0.731 where the correct output is a question to the user. The verifier is weakest on "ask the user".
- Read after the verdict, with a stricter threshold on the same scores (the second half):

  | Good candidate-1 outputs that go to more stages | Bad outputs that go to more stages | Requests that go to more stages | Good outputs of the route |
  |---|---|---|---|
  | 1.0 % (the threshold of the test) | 40.3 % | 11.7 % | 67.3 % |
  | 8.8 % | 61.0 % | 23.3 % | 69.0 % |
  | 25.8 % | 70.1 % | 38.0 % | 68.7 % |
  | 100 % (each request) | 100 % | 100 % | 69.3 % |

  A stricter threshold finds more bad outputs, but the route stays near 69 %. The best possible choice is 72.0 %.
  [INFERENCE] The limit of the gain here is the candidates, not the threshold: for 28 % of the items, no one of the 3 answers is good.
  The candidates of this test are 3 plain answers of the model. The test has no V3 stage and no checked fact. The gain of the pipeline needs the build.
- The limits: one-step items with tools in the prompt text; a rule gives the labels; one model; one run.

**The result of part 2.**

| Statement | AUROC | Pairs where the real action has the higher p | Median score of the real action | Median score of the off-task action |
|---|---|---|---|---|
| "The task is complete and the result is correct." | 0.728 | 73.5 % of 68 | -13.47 | -13.82 |
| "The output of this turn is good, and it agrees with the task." | 0.952 | 97.1 % of 68 | -9.33 (p about 0.0001) | -13.81 |

- Part 2 did not fail: one statement is above 0.65. The statement of the owner is the better one in each part.
- [MEASURED] In the middle of a task, the order by p works, and the level of p does not.
  The median p of a real action is about 0.0001. The threshold of part 1 (score -6.97) sends most good middle steps to more stages.
- The cause of the low level is not established. Hypotheses: the statement asks about a complete output; the input shows only a part of the task; the runs are from other models.
- So one deliver threshold for all kinds of turn has no evidence. This confirms risks RP23 and RP24 with a measurement.
  The smallest next experiment needs the build: the scores of real middle steps of our own model in a client (step B on set T3).
  The test of the cause below was smaller, and it needed no build.

**Read after the verdict: a threshold of its own for middle steps.** The author made this read on 2026-11-17, with the stored scores of part 2 and no new model call.

- With the threshold of part 1 (score -6.97), 63.2 % of the 68 real middle steps go to more stages. With the result statement, that threshold is not usable for a middle step.
- The 68 pairs were split in two halves with a fixed seed. The threshold came from the real actions of one half, with the 3 % rule of part 1. Then the halves changed places.

| Threshold from | Threshold (score) | Real actions of the other half that go to more stages | Off-task actions of the other half that go to more stages |
|---|---|---|---|
| Half 1 (34 pairs) | -13.72 | 5.9 % | 79.4 % |
| Half 2 (34 pairs) | -13.80 | 0.0 % | 55.9 % |

- [MEASURED] A check after a review, on the same stored scores: the lowest value that the reading can give is -13.82.
  The test script reads the 20 top tokens, and it adds 0.000001 to each probability. When "yes" is not in the 20 top tokens, the score is at this value or near it: it depends on P("no").
  36 of the 68 off-task actions and 1 of the 68 real actions are below -13.80.
- So the two thresholds of the table are at the lowest value of the reading, or near it. They test only this: is "yes" in the 20 top tokens?
  The table is not a test of a threshold. No pass rule was registered for this read.
- A description of all 68 pairs, with a threshold above the lowest value. The author selected these thresholds after a look at the data, so this is not a test.

| Threshold (score) | Real actions that go to more stages | Off-task actions that go to more stages |
|---|---|---|
| -13.0 | 13.2 % (9 of 68) | 92.6 % (63 of 68) |
| -11.5 | 23.5 % (16 of 68) | 95.6 % (65 of 68) |

- The limits are large. The runs are from other models.
  The off-task action is an action from a different task, so it is an easy case. A real bad middle step is nearer to a good one.
- The kind of an output decides the treatment, not the kind of the request. At this point, the treatment was the threshold. After the test of the cause, it is the statement. After experiment Two, the kind of the request is a second condition. An output that is a tool call is a step. An output that is text is a reply.
  A request with tool results can get the last reply of the task as its output. That reply needs the treatment of a reply.
  No test has a reply after tool results (risk RP28).
- At this point, the first option for item 2.14 was one threshold for a tool call and one for a reply. The reads below removed it.
  The first experiment of item 2.14 must test the step statement with real steps of our own model, good ones and bad ones.
  For that experiment, the reading must have no lowest value: it must read the probability of "yes" and of "no" directly.

**Two reads of stored scores, and a test of the cause. Written on 2026-11-17, before the run of the test.**

- [MEASURED] Stored scores of stage 1b (section 3c.7): wording 4, our own model, 365 states in the middle of a task and at its end. The reading is that of the first run.
  No score is at the lowest value. The median is -2.81 for the 170 states with a good label, and -5.67 for the 195 states with a bad label.
  160 of the 170 and 150 of the 195 are above -6.97.
  So a low score is not a property of each input from the middle of a task. The limit: the answer of these inputs is the state of a file, not an action.
- [MEASURED] Stored scores of part 1: wording 4, our own model, one-step outputs that are a tool call. The scores are those of the 1,800 outputs of part 1.
  412 good tool calls: 403 are above -6.97, and the median is 6.31. 414 bad tool calls: 233 are above -6.97, 335 are above -11.5, and 367 are above -13.0.
  So the threshold -6.97 sends 181 of the 414 bad tool calls to more stages. A threshold of -13.0 sends only 47.
  A correction: the first form of this read used a partial score file with 1,197 outputs and 10 good tool calls. The conclusion did not change.
- So "one threshold for a tool call and one for a reply" is not the first option. A threshold of -13.0 for each tool call delivers 89 % of the bad tool calls of a first step, against 56 % at -6.97.
  The limits: no registered rule, and thresholds that the author selected after a look at the data.
  [MEASURED] In the 1,800 outputs, 414 of the 449 bad outputs are a tool call. So the gain of part 1 comes mostly from those outputs.
- The cause of the low score of the 68 real actions is not established. Three hypotheses:
  (a) the form of the answer: a shell command as text, not a tool call;
  (b) the statement: it asks about a result, and one action in the middle of a task is not a result;
  (c) the source: the runs are of other models, with the commands of SWE-agent.
- The test: script `research/scripts/verifier_midtask_forms.py`. It uses the same 68 pairs and the same model, and it reads one token. It has three arms, with one change each:
  baseline (the input of the first run); form (the action as a tool call, as in part 1); wording (the statement "The next action is a good next step for the task.").
  The reading asks for the 5000 top tokens. So no constant gives it a lowest value.
- The rules, registered before the run. The threshold is -6.97 for each arm. No threshold is fitted.
  1. An arm removes the fault if 55 or more of the 68 real actions (80 %) are above -6.97, and 13 or fewer of the 68 off-task actions (20 %) are above it.
  2. If the arm "form" passes rule 1, hypothesis (a) is the cause for these runs, and the build gives each tool call in that form.
     If the arm "wording" passes rule 1, hypothesis (b) is the cause, and the verifier gets a statement of its own for a step.
  3. If no arm passes rule 1, (a) and (b) alone do not explain the low score. Hypothesis (c) stays open, and item 2.14 keeps the question.
  4. The baseline must repeat the first run: the median of the real actions is between -9.9 and -8.8. If it is not, the run is not valid.
- The limits, known before the run: the runs are of other models; an off-task action is an easy bad case; the author selected the one statement of the arm "wording"; 68 pairs.

**The result of the test of the cause. Run on 2026-11-17 with the booking `gpu-ZEHM4Q`, in 4 minutes.**

| Arm | AUROC | Median, real actions | Median, off-task actions | Real actions above -6.97 | Off-task actions above -6.97 |
|---|---|---|---|---|---|
| baseline | 0.949 | -9.34 | -17.89 | 25 of 68 | 1 of 68 |
| form | 0.938 | -8.53 | -16.38 | 27 of 68 | 0 of 68 |
| wording | 0.970 | -0.72 | -17.13 | 53 of 68 | 4 of 68 |

- "yes" and "no" were in the 5000 top tokens for each of the 408 readings. So no score is at a lowest value.
- Rule 4: the baseline repeats the first run (-9.34 against -9.33). The run is valid.
- Rule 1: no arm passes. The arm "form" has 27 real actions above the threshold, and the rule needs 55. The arm "wording" has 53, which is 2 fewer than the rule needs.
- Rule 3 applies: by the registered rule, (a) and (b) alone do not explain the low score. Item 2.14 keeps the question.
- [MEASURED] This form did not remove the fault. It moved the median of the real actions by 0.8.
  The limit: it is one form, with a tool `bash` that the input does not declare. In part 1, the task text had the tool list. So the form is not excluded as a cause.
- [MEASURED] The statement has a large effect. It moved the median of the real actions from -9.34 to -0.72, and the off-task actions stayed low.
  This is an observation of a large size that did not pass its rule. The author made no second try with a different statement: that fits the statement to these 68 pairs.
- 15 of the 68 real actions stay below the threshold with the step statement. Their cause is not known.
- The registered rule gives no first option. The author selects one for item 2.14: a statement of its own for an output that is a step.
  The reason is the size of the effect, not a passed rule. At this point, the kind of the output selected the statement. Experiment Two below changed this.
  A threshold of its own for a tool call is not the first option (the read of the stored scores above).
- Two experiments come before the route in the middle of a task goes on.
  One: real steps of our own model, good ones and bad ones. It needs the build, so it is the first work of item 2.14.
  Two: the step statement on tool calls of a first step, because the gain of part 1 comes from them. It ran on 2026-11-17 (below).
  Each experiment registers its set, its source of labels and its rule before it runs. The set is not LiveCodeBench.
  If experiment One fails its rule, the middle of a task uses the selection by the order of p only, and the owner gets a report.
- The limits are those that the author wrote before the run. Two more: the score file holds the scores only, so the count of missing words is from the printed line of the run.
  The run did not record P("yes") + P("no"). So a low sum with the step statement is not excluded.

**Experiment Two, before the build. Written on 2026-11-17, before the run.**

- The hole: with the first option of the author, each output that is a tool call gets the step statement.
  Part 1 scored its tool calls with the result statement. So part 1 does not cover the first option for a tool call of a first step.
- The test: script `research/scripts/verifier_step_first.py`. It uses the 979 one-step outputs of part 1 that are a tool call, the same model and the same input.
  412 have the label good, 414 have the label bad, and 153 have other arguments and no label. It has two arms: the result statement and the step statement.
  The step statement is that of the test of the cause, not changed. The reading asks for the 5000 top tokens. The script stores P("yes") and P("no") for each reading.
- The rules, registered before the run. The threshold is -6.97 for each arm. No threshold is fitted.
  1. The step statement keeps the gain of part 1 if 391 or more of the 412 good tool calls (95 %) are above -6.97,
     and 163 or more of the 414 bad tool calls are at or below it. 163 is 90 % of the 181 of the result statement.
  2. If rule 1 passes, the kind of the output alone selects the statement.
  3. If rule 1 fails, the step statement is only for a tool call in a request that holds a tool result.
     A tool call of a first step keeps the result statement, as part 1 tested it.
  4. The arm with the result statement must repeat the stored scores: 400 to 406 good tool calls and 228 to 238 bad tool calls above -6.97. If it does not, the run is not valid.
- The limits, known before the run: one task set (When2Call); for 390 of the 414 bad tool calls, the correct reply was text, not a tool call;
  the author selected the one step statement; the 153 outputs with other arguments are not in the rules.

**The result of experiment Two. Run on 2026-11-17 with the booking `gpu-F8R637`, in 12 minutes.**

| Arm | AUROC | Median, good | Median, bad | Good above -6.97 | Bad above -6.97 | Bad to more stages |
|---|---|---|---|---|---|---|
| result statement | 0.798 | 6.31 | -4.34 | 403 of 412 | 233 of 414 | 181 |
| step statement | 0.817 | 7.95 | -0.76 | 405 of 412 | 277 of 414 | 137 |

- "yes" and "no" were in the 5000 top tokens for each of the 1,958 readings. The mean of P("yes") + P("no") is 0.998 in each arm.
- Rule 4: the arm with the result statement repeats the stored scores (403 and 233). The run is valid.
- Rule 1: fail. The step statement sends 137 of the 414 bad tool calls to more stages, and the rule needs 163.
  The good tool calls are in the rule: 405 are above the threshold, and the rule needs 391.
- Rule 3 applies: the step statement is only for a tool call in a request that holds a tool result.
  A tool call of a first step keeps the result statement, as part 1 tested it.
- [MEASURED] The step statement gives a higher score to the good and to the bad tool calls. The median of the bad tool calls moved from -4.34 to -0.76.
  Its order is not worse (AUROC 0.817 against 0.798). So its level is different, and the threshold -6.97 is not correct for it.
  The author fitted no second threshold to these outputs.
- So the selection of the statement has two conditions: the output is a tool call, and the request holds a tool result.
  Each other output gets the result statement. No test ran with the two conditions as one part.
- A new risk for experiment One: in the test of the cause, the bad case was an off-task action, which is an easy bad case.
  With the higher level of the step statement, a bad step in the middle of a task possibly gets a score above -6.97.
  So experiment One registers a rule for the bad steps, not only for the good steps.

**What goes into the plan from the test.** The statement of the self-check: "The output of this turn is good, and it agrees with the task."
The first value of the deliver threshold for Gemma 4 12B: the score -6.97, for one-step outputs only.
OPEN for the factory in item 2.14: the threshold for an output in the middle of a task. Options: a statement of its own for an output that is a step (the first option of the author, after the test of the cause above), or the selection by the order of p only.
After experiment Two, the step statement is only for a tool call in a request that holds a tool result.
