# Research 12: the turn verifier

Date: 2026-11-12, with additions to 2026-11-14. This note has the evidence for [Part 3c](../3c-turn-verifier.md).

## 1. The count on the stored sessions (measured)

Script: `scripts/turn_evidence.py`. Read only. Data: the owner's stored OpenCode sessions of the personal model, 49 tasks.
A task is one user message with the outputs of the model that follow it.

| How the task ends | Tasks | Share |
|---|---|---|
| Text only, with no tool call | 30 | 61 % |
| Tool calls, but no change of a file | 14 | 29 % |
| A change of a file, and no command after it | 2 | 4 % |
| A change of a file, and the last command after it failed | 0 | 0 % |
| A change of a file, and the last command after it did not fail | 3 | 6 % |

**Limits.** One user, one model, 49 tasks. "Did not fail" means only: the status was not an error, and the exit code was 0 or absent.
The count does not show that a task was successful.

## 2. Sources

Each number below is from the abstract or from the page of the source. No full paper was read.

| Source | What it shows |
|---|---|
| [Generative Verifiers, arXiv 2408.15240](https://arxiv.org/abs/2408.15240) | A language model is trained to answer "is the answer correct, yes or no". The score is the probability of "yes". It solved 16 % to 40 % more problems in best-of-N than plain classifiers and model judges. Tasks: algorithms and math, not agent runs. |
| [A Rubric-Supervised Critic, arXiv 2603.03800](https://arxiv.org/abs/2603.03800) and the [OpenHands page](https://openhands.dev/blog/20260305-learning-to-verify-ai-generated-code) | A small critic reads the run of a coding agent. Best of 8 runs: 73.8 % against 57.9 % for a random pick. Early stop: +17.7 points with 1.35 attempts as a mean. It answers in about 1 second. A critic that was trained only on benchmark runs gave an AUC of 0.45 to 0.48 on real sessions. With real sessions in the training: 0.58 to 0.69. The weights are public: `OpenHands/openhands-critic-4b-v1.0`. The page does not give its size; the name says 4B. |
| [From Confident Closing to Silent Failure, arXiv 2606.09863](https://arxiv.org/abs/2606.09863) | False success: the agent says "done", and the state shows a failure. 75.8 % of the failures of coding-agent runs with a status claim (AppWorld). Model judges with no training: AUROC 0.65 or less, and 0.54 on AppWorld. Word-count detectors: 0.83 and 0.95 on tasks that they did not see, 3,300 times faster. The judges follow the closing words, not the state. |
| [SWE-Gym, arXiv 2412.21139](https://arxiv.org/abs/2412.21139) | A verifier is trained on agent runs, with the test results as labels. It selects one of several runs. |
| [R2E-Gym, arXiv 2504.07164](https://arxiv.org/abs/2504.07164) | A verifier with no run of the code judged from the thoughts of the agent, not from the patch. |
| [nebius/SWE-agent-trajectories](https://huggingface.co/datasets/nebius/SWE-agent-trajectories) | 80,036 agent runs, license CC BY 4.0. The patches were tested. OPEN: the name of the label field. |

## 3. What this means for the design

1. A trained "yes or no" model is a known and working form. The owner's idea agrees with it.
2. A model judge with no training is weak for this job. [MEASURED] Our 0.8B model gave 0.543 on code with no run.
3. Plain word counts are a strong contender. The verifier must be better than them, or the product takes them.
4. Training on benchmark runs only does not transfer. The test needs other tasks, another base model and real sessions.
5. The verifier must not read the thoughts or the closing words of the model, or the bench must show that they do no harm.

**Changed on 2026-11-12, second reply of the owner.** The verifier cannot generate text. It is a ready model. It is not trained on benchmark runs.
Points 1 and 4 above now apply only to the last resort (Part 3c, section 3c.9).

## 4. The second search: ready models that cannot generate text

Date: 2026-11-12. The sizes are from the public file lists of Hugging Face. The other numbers are from the page of each model. No model ran.

| Model | Kind | Parameters | File, full precision | File, 8-bit | Notes from its page |
|---|---|---|---|---|---|
| `Nefelim584/jev-lite` | Typed decision model | 395M | 1,579 MB | none | "It does not generate text." Input to 8,192 tokens, trained to 1,024. HaluBench AUROC 0.889. FaithBench 0.681. Held-out RAGBench 0.643. 35 ms to 512 tokens and 1.1 s for 6,000 to 8,000 tokens, on a T4 card. Its threshold moves with the domain. It needs a package of its author. 0 downloads. |
| `winwinwinbb/soft-decider-421m` | Typed decision model | 421M | 843 MB | none | "A non-generative System-1 decision model." Accuracy 0.774 on its test split. Wrong on about 5 of 10 agent scenarios written by hand. 0 downloads. |
| `CharanSripadi/tinyjudge` | Typed decision model | 150M | 598 MB | none | Three questions; one is "is every fact in the reply supported by its tool results?": 83.5 % on 85 examples. One demo domain. Trained to 512 tokens. 12 downloads. |
| `KRLabsOrg/lettucedect-base-modernbert-en-v1` | Grounding detector | 150M | 598 MB | none | The large form (396M, 1,583 MB): F1 of 79.22 % on RAGTruth (arXiv 2502.17125). It marks the unsupported words of an answer. |
| `vectara/hallucination_evaluation_model` | Grounding detector | 110M | 439 MB | none | It needs code of its publisher to load. |
| `MoritzLaurer/ModernBERT-large-zeroshot-v2.0` | Zero-shot classifier | 396M | 792 MB | 398 MB | Stock loader. |
| `MoritzLaurer/ModernBERT-base-zeroshot-v2.0` | Zero-shot classifier | 150M | 299 MB | 151 MB | Stock loader. |
| `Alibaba-NLP/gte-reranker-modernbert-base` | Reranker | 150M | 598 MB | 151 MB | Stock loader. 1.36 million downloads. |
| `BAAI/bge-reranker-v2-m3` | Reranker | 568M | 2,271 MB | none | Stock loader. 14.7 million downloads. |
| `OpenHands/openhands-critic-4b-v1.0` | Trained critic for agent runs (reference) | 4,411M | 8,045 MB | none | Too large for the owner's rule. |

**Not found:** a ready model that cannot generate text and that was trained to judge the turn of an agent as successful.

[LIT] A benchmark of zero-shot classification (BTZSC, arXiv 2603.11991) compared these kinds. Rerankers were the best group, but the best ones are large models that generate text. Embedding models gave the best ratio of accuracy to time. The classifiers of the inference kind were behind.

## 5. The verification methods of the past year

Each line is from an abstract or from a search summary. No full paper was read.

| Source | What it shows | Effect on the design |
|---|---|---|
| [Weaver, arXiv 2506.18203](https://arxiv.org/abs/2506.18203) | Many weak verifiers are combined. The weight of each one is estimated with no labels. The result was distilled into a 400M encoder with 98.7 % of the accuracy and 0.03 % of the compute. Tasks: math and science questions. | A last-resort path that needs no labels from benchmark runs. The end form is a model that cannot generate text. |
| [False success, arXiv 2606.09863](https://arxiv.org/abs/2606.09863) | Model judges with no training: AUROC 0.65 or less. Small trained detectors: 0.83 and 0.95. | A ready model with no training can fail. The entry rule of step A uses 0.65. |
| [A Rubric-Supervised Critic, arXiv 2603.03800](https://arxiv.org/abs/2603.03800) | Training on benchmark runs only did not transfer to real sessions. | It agrees with the owner's rule. |
| Cheap reward hacking detection, arXiv 2606.08893 | A small encoder with a linear probe gave an AUC of 0.9467, near a model judge. It leaned on the reasoning text of the agent. | A small encoder can do such a job after training. Our verifier does not read the reasoning text. |
| [EarlyEval, arXiv 2609.02783](https://arxiv.org/abs/2609.02783) | Two small tree classifiers on facts of the run stop a run early. | The free facts arm is a known form. |
| Step-level checks, arXiv 2604.27151 | A 150M encoder was trained on 300 agent runs with labels from a large model. | A label source that is not a benchmark run (last resort). |
| [Dockerless, arXiv 2606.28436](https://arxiv.org/abs/2606.28436) | An agent reads the repository and asks check questions. 14.3 AUC points above the best open verifier. | Too heavy. It is a model that generates text, with many calls. |
| SWE-RM (a 30B model with a yes or no score) | A large reward model for full agent runs. | Too large. |

**Result.** The past year gave no better ready model for our rule. It gave three facts for the design: ready judges are weak on agent runs, benchmark-only training does not transfer, and a small encoder is a sufficient end form.

## 6. Training cost, quantization and 1 bit (the last resort)

| Source | What it shows |
|---|---|
| The page of `CharanSripadi/tinyjudge` | A 150M encoder, 2,806 rule-made examples, 3 epochs, about 4 minutes on one free T4 card. |
| The page of `winwinwinbb/soft-decider-421m` | A 421M encoder, about 17 minutes on one RTX 3090. |
| The page of `Nefelim584/jev-lite` | A 395M encoder, 148,000 examples, 2 epochs, 7 hours 27 minutes on two T4 cards. |
| [SetFit, arXiv 2209.11055](https://arxiv.org/abs/2209.11055) | A few-shot method with a logistic regression head. Its claim is 8 examples for each class. |
| The 8-bit build `stellars/mmBERT-base-openvino-int8` | A correlation of 0.9789 with full precision. The encoder family has large activation values, so the 8-bit form needs care. |
| [BitNet Distillation, arXiv 2510.13998](https://arxiv.org/abs/2510.13998) | A ready model of 0.6B to 4B is trained again to 1.58 bits for one task. "Comparable" accuracy, up to 10 times less memory, 2.65 times faster on a CPU. Three training stages. |
| [BiLLM, arXiv 2402.04291](https://arxiv.org/abs/2402.04291) and [ARB-LLM](https://github.com/1dache/ARB-LLM) | 1-bit quantization after training. On a 66B model: perplexity 10.30 against 9.34 at full precision. An earlier method gave about 800 at 1.7 bits. |
| `microsoft/bitnet-b1.58-2B-4T-gguf` | A ready 1.58-bit model with a file of 1,188 MB. It generates text. |

## 7. Step A: how it ran (2026-11-12 to 2026-11-14)

[Part 3c](../3c-turn-verifier.md), section 3c.6 has the rules and the result tables. This section has the method.

**The place.** The dev server, folder `~/verifier-test`, with a private Python environment. The scripts are a copy of `scripts/`.
The downloaded files are data only. They are in their own folders, and no code of a download ran.

| Script | What it does |
|---|---|
| `scripts/verifier_inputs.py` | It builds T1 and T2 in the short form (2,000 tokens or less) and in the long form. It pairs the runs of T2 inside each task. |
| `scripts/verifier_score.py`, `scripts/verifier_report.py` | Round 1: the scores of the small ready models on the CPU, and the report against the entry rule. |
| `scripts/verifier_selfcheck.py` | The self-check: 3 wordings, one token, the probability of "yes" and of "no". |
| `scripts/verifier_arms.py`, `scripts/verifier_compare.py` | Round 2: the other reads of the main model, and the report against the self-check. |
| `scripts/verifier_public_tests.py`, `scripts/verifier_facts.py` | Round 3: the run of each stored program on its public tests, and the report of the checked fact. |

**The model of the self-check.** `gemma-4-12b-it-Q4_K_M.gguf` on the `llama-server` of ATLAS. A request needs `enable_thinking: false`. Without it, the first token opens the reasoning text.

**The bookings.** Each use of the card had a booking that the lead session made: `gpu-C23GSZ`, `gpu-ZHJHP2`, `gpu-US9KHV` and `gpu-85JGWE`. The session cancelled the rest of each booking after the run.

**A defect of the engine.** [MEASURED] `llama-server` answers with HTTP 500 when its one generated token is only a part of a character.
The likelihood reads met this defect. A logit bias makes the server generate a plain word. The probabilities come from before the sampler, so they do not change (checked).
A likelihood read needs one request for each token on this engine: 17 to 20 seconds for one score.

**The check of round 3.** [MEASURED] 200 of the 200 programs with the stored flag "passed" pass each public test in the container. 18 of the 114 programs with the flag "failed" do.

**The result files** are on the dev server, in `~/verifier-test/out`: `compare.log` (round 2) and `facts.log` (round 3), and one score file for each run.

**An exploratory look after round 1** (not under a rule). The 3 wordings agree: Spearman 0.89 to 0.95. Their mean gave 0.699.
The mean of ranks of the self-check and the free facts gave 0.647. So the general free facts make the score worse as an input.

## 8. The third search: methods with no training (2026-11-13)

The owner asked for it after the corrected rule: no user trains or fits a part on install.
Three search agents made 64 searches. `12-turn-verifier-searches.md` has the exact text of each search. The author opened each page below and read its abstract.

| Source | What the abstract says | Use in the plan |
|---|---|---|
| [arXiv 2608.27768](https://arxiv.org/abs/2608.27768) | 33 of 512 runs had an unsupported claim. New evidence repaired 33 of 33. No evidence repaired 0 of 33. | A verdict needs new evidence, not a better reader. Measurement d of the pilot test. |
| [arXiv 2607.24604](https://arxiv.org/abs/2607.24604) | Old traces harmed 34 of 135 correct starts, against 4 of 135 with current evidence. | Only checked facts of the session go into the input. |
| [arXiv 2609.28564](https://arxiv.org/abs/2609.28564) | Video agents. A verifier with a "success" trace accepted wrong work in 78 to 90 % of the cases, against 7 to 19 %. | The verifier does not read the words of the model. |
| [arXiv 2606.09577](https://arxiv.org/abs/2606.09577) | A mix of three kinds of signal gave 0.776 against 0.696. The token entropy of one pass was more than 3 times cheaper. | The confidence of the acting model during generation. Not tested: it needs our own runs. |
| [arXiv 2609.17764](https://arxiv.org/abs/2609.17764) | A null input gives the zero point of a score with no labels. | Tested in round 2 as the null read. It made the order worse. |
| [arXiv 2608.17994](https://arxiv.org/abs/2608.17994) | Thresholds with a Clopper-Pearson limit. The abstract has no numbers. | A method for the two thresholds. |
| [arXiv 2609.27954](https://arxiv.org/abs/2609.27954) | A calibration that was fitted on another source harmed in 34 % of the cases. 16 labels of the target: 9 %. | The thresholds can need a small set for each base model. OPEN in Part 3c. |
| [arXiv 2607.00895](https://arxiv.org/abs/2607.00895) | A fine-tuned 2B detector: span-F1 0.60 on code-agent data. LettuceDetect-large: 0.17. Model judges: 0.22 or less. | The ready detectors fail on agent data. Round 1 agrees. |
| [arXiv 2609.09133](https://arxiv.org/abs/2609.09133) | Tests that an untrained agent writes made the result worse: 61.2 to 57.3 %. | A run that the model writes for itself is not a checked fact by default. |
| [arXiv 2607.17641](https://arxiv.org/abs/2607.17641) | A stop by a verdict gave 0.72 repair rounds, against a fixed 5 rounds. A math set. | A verdict can save deliveries. Not a coding result. |

The sources of the reads of round 2 are arXiv 2607.05391 (graded and criteria reads), 2610.07948 (criteria), 2610.03894 (likelihood reads) and 2606.09863 (the words of the turn).

**What the search did not find.**

- A paper that mixes a yes or no read with the facts of a trace.
- Token probabilities that predict the success of a turn of a coding agent.
- A fix with no labels for the "no" bias of one model.
- A rule-only check of completion that was tested on real SWE-bench runs.
- Work on turns that read and then answer.
- A study of the end gain against the AUROC of the verifier.

## 9. Not done

- No verifier ran in a turn of ATLAS. Each test of step A is on stored runs.
- The first runs of our own model with a label after each request (T3) are the 42 sessions of stage 1 (section 10). Turns with no ready check have no run yet.
- The session part of the design has one test, and it did not decide: turn 2 of stage 1 had 3 failed ends (section 10).
- The confidence of the acting model during generation has no test.
- The three typed decision models did not run. They are uploads of one person each, and their numbers are claims.
- The 216 unused paired runs of the downloaded file were not scored.

## 10. The pilot test of the verifier, stage 1: how it ran (2026-11-14)

Part 3c, section 3c.7 has the design, the rules and the result. This section has what a second run needs.

- The model server: `llama-server` with Gemma 4 12B Q4_K_M, 4 slots, on the dev server. Two bookings: `gpu-HQN6GF` (180 minutes) and `gpu-7F7DDX` (75 minutes, cancelled after the last read).
- The client: OpenCode 2.2.7 on the Mac, with a configuration of its own. A recording endpoint on the Mac sent each request to the model server.
  The commands of the model ran in a sandbox: no network but the endpoint, and no write outside the work folder.
- The harness and the recorded sessions were in a temporary folder on the machine of the author, folder `exp`. They are not in the plan folder.
  A copy of the recorded sessions is on the dev server: `~/verifier-test/pilot/verifier-sessions.tar.gz`.
- The scripts in `research/scripts`: `verifier_pilot_inputs.py` makes the examples. `verifier_selfcheck.py` reads the scores, with its new argument for one wording.
  `verifier_pilot_report.py` prints the three rules.
- The result files on the dev server, in `~/verifier-test/pilot`: `verifier-examples.json`, `verifier-scores-ends.json` and `verifier-scores-results4-0.json` to `-3.json`.
- The numbers "after the result" of section 3c.7 and the counts of Part 5, section 5.3 came from one-time commands. No script in the plan folder prints them.
- The change of the booking stopped the model server for about 4 minutes. A second run needs one booking that is long enough: 48 sessions used about 3 hours.
- The examples: 62 ends (median 920 tokens, largest 1,553), 29 ends of turn 2 with the line of turn 1, and 584 client results (median 1,178 tokens, largest 1,779).
  The change rule missed 0 changes of the program: each change of the file had a step that the rule calls a change.

## 11. The pilot test of the verifier, stage 1b: how it ran (2026-11-15)

Part 3c, section 3c.7 has the design, the rules and the result. This section has what a second run needs.

- The model server: the same as in stage 1, with one booking: `gpu-RGNKJ5` (300 minutes, cancelled after the last read).
- The client: OpenCode 2.2.7 on the Mac, with an output limit of 8,192 tokens. One session is one turn with a limit of 1,800 s. 2 sessions ran at the same time.
- The link from the Mac to the model server was an ssh tunnel. It stopped 4 times. A watch script started it again, but it cannot help when the Mac is offline.
  The next run must have its client on a host that stays on the network.
- 36 valid sessions used about 4.5 hours of the booking, with the stops. A turn with an end took 215 s as a median and 1,601 s at most.
- The examples: 31 ends (median 962 tokens, largest 1,679) and 334 client results (median 1,113 tokens, largest 1,805).
- The self-check reads: 365 examples with wording 3 and wording 4. They ran in 7 parts, because the link stopped 2 times during the reads.
- The scripts in `research/scripts` are those of stage 1. `verifier_selfcheck.py` has wording 4. `verifier_pilot_report.py` has part d and part e.
- The task draw, the session script and the recorded sessions were in a temporary folder on the machine of the author, folder `exp`. They are not in the plan folder.
  A copy is on the dev server: `~/verifier-test/pilot/verifier-sessions-1b.tar.gz`. It also has the sessions that a link stop ended.
- The result files on the dev server, in `~/verifier-test/pilot`: `verifier-examples-1b.json`, `verifier-scores-1b-part*.json` and `report-1b.txt`.
- The count of "the model ran its program" came from a one-time command. No script in the plan folder prints it.
- The Mac started again on 2026-11-16, and that temporary folder is empty now. The copies on the dev server are the only copies of the sessions.
  The copy of stage 1b has the task draw and the session script. No copy has the recording endpoint `proxy.py`, the client configuration or the task draw of stage 1.
  On 2026-11-16, these files were made again from the record of the lead session. They are on the dev server in `~/verifier-test/harness/`.
  [MEASURED] The task draw of stage 1, run again, gives the 24 tasks of the stored sessions.
  The endpoint `proxy.py` did not run again after this. A run that uses it starts with one check session.
  The record of the lead session has their text. A second run must make these files again, on a host that stays on the network.

## 12. The Decision Index of Artificial Analysis (2026-11-16)

The owner named this index as the test suite for the verifier. This section has what the pages say. Read on 2026-11-16.

- The pages: https://artificialanalysis.ai/methodology/decision-index (version 2.1), https://artificialanalysis.ai/articles/decision-index-v2 (2026-11-08),
  https://artificialanalysis.ai/articles/artificial-analysis-decision-index (version 1.0, 2026-10-13).
- A decision model: it "answer[s] structured decisions in a single call with a probability for each option".
  An item is a state (text) and one or more questions. A question is a choice between options, a score on a scale, or yes or no.
- A language model takes the test with a fixed system prompt. It writes one JSON object with the probabilities.
- The tests and their weights in version 2.1:

  | Test | Weight | What it measures | Items | Public |
  |---|---|---|---|---|
  | AA-Paperclip | 30 % | Decisions and facts from documents (resumes, receipts, research papers). | 1,500 documents | No |
  | EvalSafe-O*NET-AA | 15 % | Judgements about workplace documents. The reference is the mean of two models. It has no ground truth. | 6,582 questions | Yes: `typesafeAI/evalsafe-onet` |
  | When2Call | 10 % | The next step of an agent with tools: answer, call a tool, ask, or say that it cannot. | 3,423 tasks | Yes: `nvidia/When2Call` |
  | AA-Omniscience-Decision | 15 % | Knowledge, with an option to decline. | 500 questions | No |
  | HLE-MultiChoice | 15 % | Reasoning, with an option to decline. | 509 questions | Yes: `cais/hle` |
  | AA-Symmetry | 15 % | Does the answer stay the same when the wording or the order changes? | 120 questions in 460 forms | Not stated |

- The Decision Score of one question: 50 x (1 + c - (p - c)^2). For one test: 50 x (1 + accuracy - Brier score).
- The Symmetry Score of one question: 0 if the most probable option changes between the forms. If not, 1 minus the range of its probability.
- The pages name no test in which a model judges code, a step of an agent after it occurred, or the completion of a task.
- The pages give no program and no service with which a third party runs the index. They give an address to ask for the addition of a model.
- The article of version 2 says that a decision is used when its confidence is above a threshold. If not, a person or a larger model gets it.
  This is the same idea as our verdict "not known".
- The public files on Hugging Face (from its file list, 2026-11-16):
  `nvidia/When2Call`: `test/when2call_test_mcq.jsonl`, 20,424,385 bytes. Not gated. No loading script.
  `typesafeAI/evalsafe-onet`: `data/questions.parquet` 3,235,540 bytes, `data/cases.parquet` 455,239 bytes, `data/run_results.parquet` 27,707,224 bytes. Not gated.
  [MEASURED, 2026-11-16] The account `typesafeAI` is an organization: the organization address of Hugging Face answers 200, the user address answers 404.
  `cais/hle`: `data/test-00000-of-00001.parquet`, 274,276,147 bytes. Gated: a download needs a login that accepts the terms.
- Decision models with open weights, from other sites, not verified on the model cards:
  Liquid AI d1-3B and d1-omni-600M (2026-10-07); Fastino GLiDE 0.4B, 0.8B, 2B, 9B and 27B (2026-11-05); Mammoth 27B.
  Sites: https://www.liquid.ai/blog/d1-open , https://fastino.ai/blog/glide-decision-model-family , https://github.com/andyrewlee/awesome-system-one
- Not done: no file of the index is on the dev server. No model card was read. The scores on other sites do not agree with each other.

### 12.1 The two smallest open decision models (model cards read on 2026-11-16)

[SOURCED, Hugging Face model cards and file lists] Both accounts are organizations. No file is downloaded yet.

- `fastino/GLiDE-0.4B`: an encoder of 0.40 thousand million parameters (architecture `ModernBertForMaskedLM`) with a decision readout.
  The card says: "Nothing is generated." It answers yes-or-no, choice and score questions with a probability for each option.
  Context: 7,999 tokens for one question. Weights: `model-00001-of-00001.safetensors`, 789,581,344 bytes, and `readout.safetensors`, 522,320 bytes.
  It runs with the package `glide` of the same repository. That is code of the vendor.
  Tested on 2026-11-16 and 2026-11-17 (Part 3c, section 3c.7, stages 2b and 2c): worse than the self-check on EvalSafe-O\*NET.
  On When2Call with one probability for one output: worse with our statements, almost equal with a question that fits the test.
  Better in a choice between 4 replies that it reads together. It depends much more on the wording than the self-check.
- `LiquidAI/d1-omni-600M`: 587 million parameters on an encoder base. The card says: "It is not a chat model and does not write text."
  Context: 16,384 tokens. Weights: `model.safetensors`, 2,348,774,500 bytes. The card says to load it with `trust_remote_code=True`: code of the vendor.
  A GGUF form exists (`LiquidAI/d1-omni-600M-GGUF`, `d1-omni-600M-Q8_0.gguf`, 407,207,584 bytes). Its card is not read yet.
- Each model needs code of its vendor. Our rule until now: no code of an author, and no `trust_remote_code`. Thus a test needs a decision of the owner.
- Limit for our use: the input of the verifier for a long turn can be larger than 7,999 tokens.
