# Test-time compute for code and candidate selection without ground truth

Literature review for the ATLAS 4.0 architecture plan. Date: 2026-11-11.

## How to read this report

- **Test-time compute (TTC)** is extra model work at inference time: more samples, more thinking, search, or repair.
- **pass@k** is the rate at which at least one of k candidates passes the hidden tests. It is an **oracle** number.
- **Coverage** is the same thing: a correct candidate exists in the pool.
- **Selected pass@1** is the rate after the system picks one candidate without the hidden tests.
- **AUROC** is the area under the receiver operating characteristic curve. 0.5 is chance. 1.0 is perfect.
- **OOD** means out of distribution: test data that differs from the training data.
- **VERIFIED** means I fetched the page on 2026-11-11 and the page states the claim.
  "VERIFIED (abstract)" means I read only the abstract page.
- **UNVERIFIED** means the claim comes from a search snippet or from memory. Do not rely on it without a check.
- Each section separates **Observations** (what sources measured) from **Inferences** (my conclusions).

A limit that applies to the full report: most papers measure function-level or contest problems with public example tests.
ATLAS 4.0 will not have public example tests before delivery. This makes most published gains an upper bound for ATLAS 4.0.

---

## 0. The ATLAS record on its own pipeline (observations)

| Source | Year | What the page states | Status |
|---|---|---|---|
| ATLAS README, https://github.com/inferstep/ATLAS | 2026 | "The lens gives no usable signal (3.1.3 to 3.1.7)." The scores "barely change between inputs". The calibration files "were also fit to a different cost field than the published one". The 74.6% LiveCodeBench figure is withdrawn. ATLAS has no current benchmark result. | VERIFIED |
| ATLAS V3 ablation report, https://github.com/inferstep/ATLAS/blob/main/docs/reports/V3_ABLATION_STUDY.md | 2026 | Qwen3-14B Q4_K_M, RTX 5060 Ti 16 GB, LiveCodeBench v5, 599 tasks, k=3. Phase 2 (Lens selection) gave +0.0 points. C(x) was trained on "only ~60 samples". G(x) is "dormant". Lens selection "only chose among candidates that had already passed". A re-grade found that 14 of 90 published passes fail the hidden tests. All phase gains are withdrawn. | VERIFIED |

Inference: these are confirmed system defects. They explain the Lens failure without a claim about model capability.
They also mean that ATLAS has no valid measurement of any V3 stage. Every keep or drop decision below rests on external literature only.

---

## 1. Test-time compute methods for code and their measured gains

### 1.1 Observations

| Method and source | Year | What was measured | Status |
|---|---|---|---|
| PlanSearch, https://arxiv.org/html/2409.03733v2 | 2024 | Models: GPT-4o-mini, GPT-4o, DeepSeek-Coder-V2, Claude 3.5 Sonnet, o1-mini. No model below 15B. LiveCodeBench pass@200: Claude 3.5 Sonnet 55.6 (repeated sampling) to 77.0 (PlanSearch). GPT-4o-mini 53.3 to 64.9. All headline numbers are oracle pass@200. | VERIFIED |
| PlanSearch cost, same URL | 2024 | About 1,428 tokens for each completion against 244 for repeated sampling. PlanSearch beats repeated sampling at equal compute only above about 10,000 tokens for each problem. "PlanSearch often hurts pass@1 for several models." It does not clearly win until k>=4. | VERIFIED |
| PlanSearch with public-test filter, same URL | 2024 | With a filter on the public tests, pass@20 reaches 77.1% (same as pass@200 without the filter). The filter needs public tests. | VERIFIED |
| AlphaCode, https://arxiv.org/abs/2203.07814 | 2022 | Large-scale sampling, then a filter on program behavior. Average rank in the top 54.3% on Codeforces. Custom model, not a small local model. | VERIFIED (abstract) |
| AlphaCode 2 technical report (secondary sources only) | 2023 | Up to 1 million samples for each problem. The filter removes about 95%. Clustering plus a scoring model picks 10 submissions. 43% of problems solved in 10 attempts. Gemini-based, frontier only. | UNVERIFIED (search snippet; I did not fetch the DeepMind PDF) |
| CodeT, https://arxiv.org/abs/2207.10397 | 2022 | Self-generated tests plus "dual execution agreement". HumanEval pass@1 65.8% with code-davinci-002, +18.8 points absolute. Large model of that time. | VERIFIED (abstract) |
| MBR-exec, https://arxiv.org/abs/2204.11454 | 2022 | Run candidates on a few test inputs. Pick from the largest group with the same behavior. "Consistently improves over all execution-unaware selection methods." No size of effect in the abstract. | VERIFIED (abstract) |
| S*, https://arxiv.org/html/2502.14382v1 | 2025 | The strongest small-model evidence. LiveCodeBench v2, N=16 samples, 2 debug rounds on public tests. See the table in 1.2. | VERIFIED |
| CodeMonkeys, https://arxiv.org/html/2501.14723v1 | 2025 | Claude 3.5 Sonnet. SWE-bench Verified 57.4%. 10 candidates for each issue. Total cost 2,291.90 USD. Edit generation is 59.6% of cost, test generation 19.2%, selection 5.8%. Frontier model only. | VERIFIED |
| Large Language Monkeys, https://arxiv.org/html/2407.21787v2 | 2024 | Coverage grows about log-linearly with samples. Gemma-2B on CodeContests: 0.02% at 1 sample to 7.1% at 10,000 samples. SWE-bench Lite with DeepSeek-Coder-V2: 15.9% at 1 sample to 56% at 250 samples. These are oracle numbers that use the real tests. | VERIFIED |
| Reflexion, https://arxiv.org/abs/2303.11366 | 2023 | HumanEval pass@1 91% against 80% for GPT-4. Frontier model only. | VERIFIED (abstract) |
| Self-Debugging, https://arxiv.org/abs/2304.05128 | 2023 | Up to +12% on TransCoder and MBPP with unit tests. +2-3% on Spider without unit tests. Matches baselines that generate more than 10 times as many candidates. Large models. | VERIFIED (abstract) |
| "Is Self-Repair a Silver Bullet?", https://arxiv.org/html/2306.09896v5 | 2023-2024 | Code Llama-13B, GPT-3.5, GPT-4 on HumanEval and APPS. Gains are "often modest" and "sometimes not present at all". On APPS "only GPT-4 significantly benefits". The limit is the quality of the feedback. Human feedback raised GPT-4 repair success from 33.3% to 52.6%. 10 first samples with 1 repair each beat 2 first samples with 10 repairs each. | VERIFIED |
| Debugging Decay Index, https://arxiv.org/abs/2506.18403 | 2025 | "Most models lose 60-80% of their debugging capability within just 2-3 attempts." The paper recommends a new start after that. Model names are not in the abstract. | VERIFIED (abstract) |
| LATS (tree search), https://arxiv.org/abs/2310.04406 | 2023 | HumanEval pass@1 92.7% with GPT-4. Frontier model only. The abstract gives no cost. | VERIFIED (abstract) |
| SWE-Search (tree search for agents), https://arxiv.org/abs/2410.20285 | 2024 | 23% relative gain on SWE-bench across five models against agents without search. Model names and cost are not in the abstract. | VERIFIED (abstract) |
| s1 budget forcing, https://arxiv.org/abs/2501.19393 | 2025 | Qwen2.5-32B fine-tuned on 1,000 examples. Budget forcing raised AIME24 from 50% to 57%. Math only. No coding benchmark. Model is 32B. | VERIFIED (abstract) |
| "When More Thinking Hurts", https://arxiv.org/abs/2604.10739 | 2026 | The gain from extra reasoning tokens falls at high budgets. Longer reasoning sometimes makes a model drop a correct answer. Models and tasks are not in the abstract. | VERIFIED (abstract) |
| DivSampling, https://arxiv.org/html/2502.11027v4 | 2025 | Main model GPT-4o-mini. Relative gains at k=100 only: 9.5% Pass@100 on MBPP, 4.7% on HumanEval, 7.4% on APPS (Claude 4 Sonnet). The metric is oracle Pass@100. Under majority voting on MATH, "perturbations do not yield consistent improvements". Irrelevant or repeated perturbations "may even degrade" results. | VERIFIED |
| DiffCodeGen, https://arxiv.org/abs/2605.20473 | 2026 | Fuzzing makes test inputs without a model. Candidates are clustered by behavior. The medoid of the largest cluster is the output. The abstract claims "a fraction of time and tokens" against other methods. No numbers in the abstract. | VERIFIED (abstract) |
| CodeRM-8B, https://arxiv.org/abs/2501.01054 | 2025 | More self-generated unit tests give a better selection signal. HumanEval Plus gain: 18.43% for Llama3-8B, 3.42% for GPT-4o-mini. | VERIFIED (abstract) |
| MPSC, https://arxiv.org/abs/2309.17272 | 2023-2024 | Agreement between solutions, specifications and tests. ChatGPT: +15.91% HumanEval, +6.43% MBPP, +9.37% CodeContests. | VERIFIED (abstract) |

### 1.2 Which gains hold below 15B

S* is the only source I found that gives a full size ladder with the same method. All numbers are LiveCodeBench v2 pass@1 (VERIFIED, Table 1 of the S* paper).

| Model | 1 sample | Majority vote | Self-debug | S* (N=16, 2 debug rounds) |
|---|---|---|---|---|
| Qwen2.5-Coder 3B | 18.4 | 25.2 | 27.8 | 42.7 |
| Qwen2.5-Coder 7B | 29.4 | 40.5 | 39.9 | 54.4 |
| Qwen2.5-Coder 14B | 44.8 | 50.8 | 51.5 | 64.6 |
| Qwen2.5-Coder 32B | 47.4 | 55.9 | 59.5 | 70.1 |
| R1-Distill-Qwen 7B (reasoning) | 48.4 | 58.7 | 58.4 | 73.2 |
| R1-Distill-Qwen 14B (reasoning) | 63.2 | 68.1 | 66.2 | 82.8 |

Other small-model observations:

- Hassid et al. (https://arxiv.org/html/2404.00725v2, 2024, VERIFIED): Code Llama 7B and 13B with repeated samples beat 34B and 70B at equal compute. The gap is 5-15% on HumanEval and MBPP. This holds only when unit tests select the output.
- Large Language Monkeys (VERIFIED): coverage scaling holds for Gemma-2B and Llama-3-8B. Coverage is an oracle number.
- CodeRM-8B (VERIFIED, abstract): the gain from more self-generated tests is larger for Llama3-8B than for GPT-4o-mini.
- S* ablation (VERIFIED): debug gains "plateau, typically after 2-3 rounds".
- PlanSearch, DivSampling, Reflexion, LATS, CodeMonkeys, AlphaCode 2: no result below 15B in the pages that I read.
- Budget forcing: I found no measurement on code, and none below 32B.

### 1.3 Cost for each point of gain

Observations:

- PlanSearch: 5.9 times the tokens of plain sampling for each completion (1,428 against 244). Break-even is about 10,000 tokens for each problem. (VERIFIED)
- S*: the paper reports no token counts. It states that it "does not aim for minimizing costs". One experiment with a 32B model "takes one day on 8 H100 GPUs". (VERIFIED)
- CodeMonkeys: 2,291.90 USD for SWE-bench Verified. (VERIFIED)
- Large Language Monkeys: 250 samples for +40 points of coverage on SWE-bench Lite. (VERIFIED)

Inferences (my arithmetic, not from the papers):

- S* on Qwen2.5-Coder-7B: +25.0 points for 16 samples, up to 2 debug calls each, plus selection calls. That is about 16 to 50 model calls. The result is roughly 0.5 to 1.5 points for each extra call.
- Majority vote on the same model: +11.1 points for 16 samples. That is about 0.7 points for each extra sample. The gain needs public tests or comparable outputs.
- Self-debug on the same model: +10.5 points for at most 2 extra calls. That is about 5 points for each extra call. Repair with real execution feedback is the cheapest gain in the table.
- CodeMonkeys: about 4.58 USD for each issue (2,291.90 / 500). Selection moved the result from 45.8% (random) to 57.4% for 5.8% of the cost.
- Coverage is log-linear. Each doubling of samples gives about the same number of points. The first 2 to 4 samples give most of the usable gain.

---

## 2. Selection without ground-truth tests

### 2.1 Observations: the gap between "a correct candidate exists" and "we pick it"

| Source | Year | Setting | Random pick | Selected | Oracle (coverage) | Status |
|---|---|---|---|---|---|---|
| CodeMonkeys, https://arxiv.org/html/2501.14723v1 | 2025 | Claude 3.5 Sonnet, SWE-bench Verified, generated tests plus model selection | 45.8 | 57.4 | 69.8 | VERIFIED |
| CodeMonkeys "Barrel of Monkeys", same URL | 2025 | Pool of top leaderboard submissions | 60.9 | 66.2 | 80.8 | VERIFIED |
| R2E-Gym, https://arxiv.org/html/2504.07164 | 2025 | Fine-tuned Qwen2.5-Coder-32B agent, 26 rollouts, SWE-bench Verified | 34.4 (1 rollout) | 51.0 (hybrid) | 64.4 | VERIFIED |
| S*, CodeContests, https://arxiv.org/html/2502.14382v1 | 2025 | Qwen2.5-Coder-14B, public tests available | 9.7 (1 sample) | 21.8 | 27.9 | VERIFIED |
| S*, CodeContests, same URL | 2025 | Qwen2.5-Coder-7B, public tests available | 1.8 (1 sample) | 10.9 | 12.1 | VERIFIED |
| "Do LLMs Trust the Code They Write?", https://arxiv.org/html/2512.07404v1 | 2025 | Qwen2.5-Coder-7B, HumanEval, 10 samples, no execution | 64.5 | 85.1 (hidden-state direction), 80.2 (log-likelihood) | 95.9 | VERIFIED (the page warns that the table text was hard to align) |
| Same paper | 2025 | Mistral-7B, HumanEval, 10 samples, no execution | 38.0 | 41.3 (hidden-state direction), 33.9 (log-likelihood) | 67.8 | VERIFIED (same warning) |
| Large Language Monkeys, https://arxiv.org/html/2407.21787v2 | 2024 | Llama-3-8B, MATH, majority vote and reward models | n/a | 38.7 to 39.8 | 79.8 at 100 samples, 95.3 at 10,000 | VERIFIED |

Summary of the observations: the best published systems close about half of the gap between a random pick and the oracle.
They use execution of generated tests. Without execution, small models close less, and sometimes nothing.

### 2.2 Observations: each selection signal

**Self-generated tests**

- VALTEST (https://arxiv.org/html/2411.08254v1, 2024, VERIFIED): the share of generated tests that pass on the correct code.
  GPT-4o: 0.83 HumanEval, 0.75 LeetCode, 0.71 MBPP. Llama 3.1 8B: 0.63, 0.46, 0.53.
  So 37% to 54% of the tests from an 8B model are wrong.
- S* Table 3 (VERIFIED): selection with model-generated tests gave no gain over public tests only (53.1 against 53.8 average).
  The paper states: "Generated Tests approach does not yield improvements over the Public Only baseline."
- R2E-Gym (VERIFIED): "for the majority of problems, less than 20% of tests provide discriminative signal". Up to 10% of generated tests are "toxic" (they prefer a wrong patch).
- CodeMonkeys (VERIFIED): generated tests can "always report errors, even after a correct codebase edit".
- "The Limits of Inference Scaling Through Resampling" (https://arxiv.org/abs/2411.17501, 2024-2026, VERIFIED abstract):
  when the verifier has false positives, more samples cannot remove them. The best number of attempts is "often fewer than 10".
  A weaker model cannot match the single-sample accuracy of a sufficiently strong model by resampling.
- B4 (https://arxiv.org/abs/2409.08692, 2024, VERIFIED abstract): a Bayesian rule for selection with unreliable tests.
  Up to 50% relative gain over the strongest heuristic in the hardest cases.
- SWT-Bench (https://arxiv.org/abs/2406.12952, 2024, VERIFIED abstract): generated tests as a filter doubled the precision of SWE-Agent. Rates are not in the abstract.
- A survey figure that GPT-4 produced valid tests for only 15.74% of real bugs: UNVERIFIED (search snippet).

**Execution agreement and clustering**

- MBR-exec, AlphaCode, CodeT, MPSC, DiffCodeGen: see section 1.1. All need to run candidates. None needs expected outputs for the inputs.
- S* adaptive input synthesis (VERIFIED): the model writes inputs that separate two candidates, then judges the outputs.
  Average 57.5 against 55.6 for a model judge and 53.8 for public tests only. Qwen2.5-Coder-7B: 44.5 against 42.3.
- DivSampling (VERIFIED): majority voting converges on the correct answer only if the correct answer is the most likely single output.
- "Are More LLM Calls All You Need?" (https://arxiv.org/abs/2403.02419, 2024, VERIFIED abstract):
  under voting, more calls help easy queries and hurt hard queries. Total accuracy can go up and then down.

**Model as judge and self-evaluation**

- CodeJudgeBench (https://arxiv.org/abs/2507.10535, 2025, VERIFIED abstract): 26 judge models. Thinking models are clearly better.
  Qwen3-8B can beat trained judge models up to 70B. Pairwise comparison beats pointwise scores. The order of the two answers changes the result.
- "Don't Judge Code by Its Cover" (https://arxiv.org/abs/2505.16222, 2025-2026, VERIFIED abstract):
  variable names, comments and formatting move the scores of all tested judges. Test generation before the score did not remove the bias.
- R2E-Gym (VERIFIED): an execution-free verifier (Qwen2.5-Coder-14B) used the agent's thoughts more than the patch. It reached 42.8%. Execution alone reached 43.7%. Both together reached 51.0%.
- S* Table 3 (VERIFIED): model judge 42.3 for Qwen2.5-Coder-7B, the same as public tests only.
- Kadavath et al., P(True) (https://arxiv.org/abs/2207.05221, 2022, VERIFIED abstract):
  larger models are well calibrated on multiple-choice and true/false questions. Calibration is weaker on new tasks. Not measured on code.
- SRC (https://neurips.cc/virtual/2026/poster/152566, 2026, VERIFIED abstract): compare candidates with each other, not one at a time. Pointwise scores are "poorly calibrated". No numbers on the page.

**Log-probability and entropy**

- Hassid et al. (VERIFIED): rank 7B samples by average log-likelihood, with rankers up to 70B.
  The result "falls short" of one greedy output from the larger model.
- Coder-Reviewer (https://arxiv.org/abs/2211.16490, 2022, VERIFIED abstract): likelihood ranking "tends to favor degenerate solutions". Adding p(instruction | program) gives up to +17% absolute.
- "Do LLMs Trust the Code They Write?" (VERIFIED): for Mistral-7B, log-likelihood ranking was below a random pick (33.9 against 38.0).
- Spiess et al. (https://arxiv.org/abs/2402.02047, 2024, VERIFIED abstract): code models are "by and large" not well calibrated out of the box. Platt scaling helps but needs correctness labels.
- HonestCoder (https://arxiv.org/abs/2410.03234, 2024, VERIFIED abstract): agreement between several generated programs as confidence. +27.79% AUROC over the best baseline. DeepSeek-Coder and Code Llama.
- EGSS (https://aclanthology.org/2026.acl-long.1359/, 2026, VERIFIED abstract): uses entropy to decide where to add compute, not which candidate is correct.

**Trained verifier or reranker models**

- CodeRanker (https://arxiv.org/abs/2206.03865, 2022, VERIFIED abstract): a ranker that predicts the error type without execution. "Significantly" higher pass@1 for Codex, GPT-Neo, GPT-J. The abstract has no numbers.
- LEVER (https://arxiv.org/abs/2302.08468, 2023, VERIFIED abstract): a verifier that sees the task, the program and the execution result. +4.6% to +10.9%. Hassid et al. note that LEVER depends on execution.
- EORM (https://arxiv.org/abs/2505.14999, 2025, VERIFIED abstract): a 55M energy-based ranker for math reasoning. Llama 3 8B reaches 90.7% GSM8K. No code tasks.
- Distributional energy-based verifier (https://arxiv.org/abs/2605.18871, 2026, VERIFIED abstract): a 149M verifier over a pool of 7-26B generators beats one Qwen-72B sample on five benchmarks.
  The authors found "a model-identity shortcut on code tasks" and had to retrain the last layer.
- SWE-World (https://arxiv.org/abs/2602.03419, 2026, VERIFIED abstract): a learned model predicts test results. Qwen2.5-Coder-32B: 55.0% to 68.2% with selection among attempts.

### 2.3 Inferences

1. The size of the oracle-to-selected gap depends on the verifier, not on the generator.
   With trustworthy tests, the gap is near zero. With generated tests, about half the gap stays open. Without execution, most of the gap stays open for small models.
2. For a model below 15B, self-generated assertions are the weakest part of a self-generated test. The inputs are more reliable than the expected outputs.
   Methods that need only inputs (behavior clustering, differential tests) do not have this weakness.
3. A pointwise score with no execution (log-probability, self-evaluation, a model judge) gives at best a few points on small models. It can be worse than a random pick.
4. More candidates make selection harder, not easier, when the verifier is weak. The useful range is below 10 candidates.

---

## 3. Hidden-state and embedding probes for correctness

### 3.1 Observations: probes for code and tool calls

| Source | Year | What was measured | Status |
|---|---|---|---|
| "Code Correctness Is Linearly Decodable from LLM Hidden States Before Generation", https://arxiv.org/abs/2606.14530 | 2026 | Qwen3-4B-Instruct, 444 LiveCodeBench tasks, linear probe on the last prompt token, 50 outer splits. AUC 0.881 +/- 0.008. After removal of the linear effect of prompt length: 0.842. Prompt length alone: 0.657. No non-linear model beat the linear probe. One model, one benchmark, one author, preprint. | VERIFIED (abstract, v3). A search snippet gave 0.931 for an earlier version. |
| AutoProbe, https://arxiv.org/html/2510.02934v1 | 2025 | DeepSeek-Coder 1.3B and 6.7B, Code Llama 7B and 13B, Magicoder 7B, CodeGemma 7B. Attention over layers and 4 token positions, then a small network. Function-level correctness accuracy 0.63-0.71. An external judge (o4-mini) reached 0.91-0.97 on the same task. Repository-level accuracy 0.76-0.87 against 0.70-0.79 for the judge. | VERIFIED |
| AutoProbe transfer, same URL | 2025 | Cross-model F1 fell from 0.77 to 0.52 for Code Llama. Cross-language average F1 0.80. The paper does not test candidate selection. It has no log-probability baseline. | VERIFIED |
| Openia, https://arxiv.org/abs/2501.12934 | 2025 | DeepSeek-Coder, Code Llama, Magicoder. Up to 2 times better than baselines on standalone code, +46% on repository code. No absolute numbers in the abstract. | VERIFIED (abstract) |
| "Do LLMs Trust the Code They Write?", https://arxiv.org/html/2512.07404v1 | 2025 | Four 7-8B models. One direction from 15 to 46 pairs of correct and incorrect code. Selection results are in section 2.1. "Representations captured from one LLM cannot be applied to another's hidden states." | VERIFIED |
| "Latent Programming Horizons in Coding Agents", https://www.alphaxiv.org/abs/2607.05188 | 2026 | Logistic probes on the residual stream of two agent models (one about 35B). AUC up to 0.83 for "passes the test suite". Best in middle layers. Transfers from SWE-bench Verified to SWE-bench Pro with a small drop. Not used for selection. | VERIFIED (abstract page) |
| Tool-call error probes, https://arxiv.org/html/2608.27750 | 2026 | 18 models from 1B to 70B on the Berkeley Function Calling Leaderboard. Logistic probe at the last token of the call. 750 examples for each model. Most models reach AUROC above 0.80. At 8B the false-positive rate at 90% recall is 50-60%. At 70B it is about 34%. Best in middle to late layers. No log-probability baseline. No second dataset. | VERIFIED |
| PRISMS, https://www.alphaxiv.org/abs/2608.00218 | 2026 | Six Qwen3, Llama and Gemma models. A detector on 1 to 128 neurons. ROC-AUC 0.90-1.00 for a missing or unnecessary tool call, 0.86-0.90 for invalid arguments. | VERIFIED (abstract page) |
| "Tool Calling is Linearly Readable and Steerable", https://arxiv.org/abs/2605.07990 | 2026 | Eight models from 4B to 27B. A geometric error signal reached AUROC 0.61-0.78 on four models. | VERIFIED (abstract) |

### 3.2 Observations: probes for truthfulness in general

| Source | Year | What was measured | Status |
|---|---|---|---|
| SAPLMA, https://arxiv.org/abs/2304.13734 | 2023 | A classifier on hidden activations. 71% to 83% accuracy on balanced true/false sets. Token probability depends on sentence length and word frequency. | VERIFIED (abstract) |
| "Still No Lie Detector", https://arxiv.org/abs/2307.00175 | 2023 | The probes of SAPLMA and of Burns et al. "fail to generalize in very basic ways". | VERIFIED (abstract) |
| "LLMs Know More Than They Show", https://arxiv.org/abs/2410.02707 | 2024-2025 | Truth information sits in specific tokens. Error detectors "fail to generalize across datasets". A model can encode the correct answer and still output a wrong one. | VERIFIED (abstract) |
| Semantic Entropy Probes, https://arxiv.org/html/2406.15927v1 | 2024 | Llama-2-7B, Mistral-7B, Phi-3 Mini, Llama-2-70B. Logistic regression on about 2,000 examples. Best layers: the last 4-5 layers for short answers, middle layers for long answers. AUROC about 0.70-0.95. On held-out tasks these probes beat correctness probes by 7.7 to 10.5 AUROC points on the small models. They are still below sampling-based methods. | VERIFIED |
| "On the Universal Truthfulness Hyperplane", https://arxiv.org/abs/2407.08582 | 2024 | Training on more than 40 datasets. More variety of datasets helps generalization. More examples for each dataset helps less. | VERIFIED (abstract) |
| "Representation-based Broad Hallucination Detectors Fail to Generalize Out of Distribution", https://aclanthology.org/2025.findings-emnlp.952/ | 2025 | Strong results on RAGTruth came mostly from a spurious correlation. Out of distribution, "all of the analyzed methods perform close to random". | VERIFIED (abstract) |
| "Simple Factuality Probes" (Han et al., EMNLP Findings 2025) | 2025 | Claims that probes do generalize to OOD model outputs for long text. | UNVERIFIED (search snippet) |
| Length baseline in a looped-model study, arXiv 2607.18553 | 2026 | Probe AUROC 0.745. Solution length alone 0.687. Log-probability alone 0.569. | UNVERIFIED (search snippet) |

### 3.3 Is a hidden-state correctness predictor for code credible?

Observations:

- A signal exists. In-distribution AUROC for code or tool-call correctness is 0.75 to 0.88 in four independent sources, for models from 4B to 35B.
- The reported training sizes are 444 tasks (nested cross-validation), 750 examples for each model, and about 2,000 examples. A single direction needs 15 to 46 pairs.
- The best layers are middle to late layers of the residual stream, at a specific token (last prompt token, last token of the call, last code token).
- A linear probe is as good as a non-linear model in the one paper that compared them.
- When probes are used to select a candidate, the gain is 0 to 5 points over log-likelihood on 7-8B models. The oracle is 10 to 26 points higher.
- Function-level probe accuracy (0.63-0.71) is far below an external model judge (0.91-0.97). Repository-level results are reversed.

Known failure modes (all VERIFIED in the sources above):

- **No transfer between models.** A probe belongs to one model. A new GGUF file or a new model needs new training data.
- **Weak transfer between datasets.** Three sources report failure. One source (the universal hyperplane) needs more than 40 training datasets.
- **Shortcut features.** Prompt length alone gives AUC 0.657. A code verifier learned model identity. A hallucination detector learned a dataset artifact. Execution-free verifiers use style.
- **High false-positive rate at small size.** 50-60% at 90% recall for 8B models. A probe at this quality cannot be a veto gate.
- **Missing baselines.** Most code-probe papers do not compare with log-probability, length, or sample agreement.

Inferences:

1. A hidden-state correctness predictor for code is credible as a weak risk signal (AUROC about 0.8 in distribution). It is not credible as a verifier of correctness.
2. The ATLAS Lens does not test this idea. The published C(x) is a network with two hidden layers that was trained on about 60 samples. The literature uses 10 to 30 times more data for a linear probe.
   The Lens failure is explained by the confirmed defects in section 0. It is not evidence that the signal is absent.
3. I found no paper that uses an energy-based model on a language model's own embeddings to select code candidates. The two energy-based verifiers that I found (EORM, the distributional verifier) are separate encoder models that read the candidate text.
4. The Lens reads embeddings from llama-server. The literature finds the signal in middle to late layers at one token position.
   A pooled final-layer embedding is a different feature. Whether it carries the signal is not known. (My statement about what llama-server returns is from memory: UNVERIFIED.)

---

## 4. Activation steering and control vectors

### 4.1 Observations

| Source | Year | What was measured | Status |
|---|---|---|---|
| ActAdd, https://arxiv.org/abs/2308.10248 | 2023-2024 | Sentiment and detoxification on LLaMA-3 and OPT. Claims that off-target tasks keep their performance. No code. | VERIFIED (abstract) |
| CAA, https://arxiv.org/abs/2312.06681 | 2023-2024 | Llama 2 Chat behaviors. Claims a minimal loss of capability. No code. | VERIFIED (abstract) |
| Representation Engineering, https://arxiv.org/abs/2310.01405 | 2023 | Honesty, harmlessness, power-seeking. No coding tasks. | VERIFIED (abstract) |
| AxBench, https://arxiv.org/abs/2501.17148 | 2025 | Gemma-2-2B and 9B. For steering, "prompting outperforms all existing methods, followed by finetuning". Representation methods are best for detection, not for control. | VERIFIED (abstract) |
| "Analyzing the Generalization and Reliability of Steering Vectors", https://arxiv.org/abs/2407.12404 | 2024-2025 | The effect varies a lot between inputs. Spurious biases change it. Vectors are brittle to reasonable prompt changes. | VERIFIED (abstract) |
| "Interpreting Code Correctness in Language Models through Activation Steering", https://icml.cc/virtual/2026/82743 | 2026 | Qwen2.5-Coder 1.5B and 7B, MBPP+. Adding a "correctness direction" raised pass@1 by up to 15.6% (1.5B) and 11.0% (7B). Subtracting it lowered pass@1 by up to 12.9% and 11.7%. Workshop poster. "Up to" numbers. Side effects are not reported. | VERIFIED (abstract) |
| "Steering Code LLMs with Activation Directions for Language and Library Control", https://arxiv.org/abs/2603.23629 | 2026 | Three code models. Steering moves the choice of language or library. "Overly strong interventions can reduce output quality." | VERIFIED (abstract) |
| "Tool Calling is Linearly Readable and Steerable", https://arxiv.org/abs/2605.07990 | 2026 | Eight models, 4B to 27B. Steering changed the called tool in 56-78% of held-out tool pairs. Results on real APIs were "less reliable". No end-to-end task accuracy. | VERIFIED (abstract) |
| PRISMS, https://www.alphaxiv.org/abs/2608.00218 | 2026 | Steering only when a detector fires. Unnecessary tool calls fell from 0.131 to 0.026. Accuracy on tool-required cases rose from 0.689 to 0.831. Steering without the detector has "collateral effects". | VERIFIED (abstract page) |
| ASA (Activation Steering Adapter), https://arxiv.org/abs/2602.04935 | 2026 | Qwen2.5-1.5B, tool-use F1 0.18 to 0.50. **The paper is withdrawn.** The authors cite "an unresolved dispute among the authors regarding the correctness of the experimental results". | VERIFIED (the withdrawal is on the arXiv page) |
| Activation steering for type prediction (Lucchetti and Guha, arXiv 2404.01903) | 2024-2025 | Steering corrects type predictions about as well as fine-tuning on that task. | UNVERIFIED (search snippet) |

### 4.2 Inferences

1. The evidence of benefit for code is one workshop poster on MBPP+ with "up to" numbers and no report of side effects. This is not enough for a product decision.
2. The evidence for tool-call behavior is better, but it measures the choice of tool on clean benchmarks. No source measures end-to-end task success.
3. Do not cite ASA as evidence. The authors withdrew it.
4. The evidence of harm is consistent: the effect is not reliable between inputs, strong vectors lower quality, and prompting beats steering on Gemma-2 models.
5. A steering vector belongs to one model, as a probe does. It has the same maintenance cost for each supported model.

---

## 5. Agentic multi-turn settings

### 5.1 Observations

| Source | Year | What was measured | Status |
|---|---|---|---|
| CodeMonkeys, https://arxiv.org/html/2501.14723v1 | 2025 | "The first few serial iterations have a large impact." After that, configurations of the same cost reach about the same coverage. More parallel candidates "can make selection more difficult". | VERIFIED |
| "Thinking Longer, Not Larger", https://arxiv.org/abs/2503.23803 | 2025 | A trained 32B model. Search with reward models at decision points (repository understanding, fault localization, patch generation). 46% on SWE-bench Verified. Needs special training. | VERIFIED (abstract) |
| EGSS, https://aclanthology.org/2026.acl-long.1359/ | 2026 | Entropy decides which steps get more search. Kimi-K2 63.2% to 72.2%. GLM-4.6 65.8% to 74.6%. 28% fewer tokens than other test-time scaling methods. Large open models only. | VERIFIED (abstract) |
| R2E-Gym, https://arxiv.org/html/2504.07164 | 2025 | SWE-bench Verified with 1 rollout: Qwen2.5-Coder 7B 19.0%, 14B 26.8%, 32B 34.4% (all fine-tuned). Selection among 26 rollouts was measured for 32B only: 51.0%. | VERIFIED |
| Satori-SWE, https://arxiv.org/abs/2505.23604 | 2025 | A 32B model trained to improve its own patches in steps. "Matches or exceeds" models above 100B with a few samples. No score in the abstract. | VERIFIED (abstract) |
| SWE-Search, https://arxiv.org/abs/2410.20285 | 2024 | Tree search with a value model. 23% relative gain. | VERIFIED (abstract) |
| Trae Agent, https://arxiv.org/abs/2507.23370 | 2025 | Candidate generation, pruning and selection. 75.20% on SWE-bench Verified. Frontier models. | VERIFIED (abstract) |
| Agentless, https://arxiv.org/abs/2407.01489 | 2024 | A fixed pipeline: localization, repair, patch validation. 32.00% on SWE-bench Lite at about 0.70 USD for each issue. | VERIFIED (abstract) |
| Self-repair and decay | 2023-2025 | See section 1.1: repair is limited by feedback quality, and its value falls after 2-3 attempts. | VERIFIED |

### 5.2 Gaps in the evidence

- Every agentic method above owns the workspace. It runs each candidate as a full rollout in its own sandbox and then runs tests.
  ATLAS 4.0 cannot do this.
- I found no study of test-time compute for one turn of an agent when the server cannot execute in the workspace.
- I found no agentic test-time-compute result for a model below 15B. The smallest is 32B.
- I found no direct comparison of "verify before deliver" against "deliver, observe, repair".

### 5.3 Inferences

1. The evidence favors serial compute with real execution feedback over parallel compute with weak selection.
   Sources: the first serial iterations in CodeMonkeys, the self-debug rows of S*, the sample efficiency of Self-Debugging, and the feedback-quality result of Olausson et al.
2. In ATLAS 4.0 the client's tool result is the only high-quality feedback. So the repair turn after a failed test is the turn where extra compute has the best support.
3. Repair value falls fast. The evidence supports 2 to 3 repair turns, then a new start with a different plan.
4. Extra compute on every turn is not supported. EGSS shows that step-selective compute gives the same or better result with fewer tokens.
   An entropy or disagreement signal is the published way to choose the turns.
5. Before delivery, only checks with almost no false positives are worth a resample: the syntax parses, the tool call matches its schema, the edit applies to the file text that ATLAS can see.

---

## 6. Compute-matched comparisons

### 6.1 Observations

| Source | Year | What was measured | Status |
|---|---|---|---|
| Hassid et al., https://arxiv.org/html/2404.00725v2 | 2024 | Code Llama 7B/13B/34B/70B at equal compute and equal wall time. Relative cost of 13B is about 1.7-2.0 times 7B. Of 70B: 10-14 times. With unit tests for selection, 7B and 13B beat the larger models "across all compute budgets" on HumanEval and MBPP. | VERIFIED |
| Same paper, without unit tests | 2024 | Ranking by log-likelihood, even with a 70B ranker, loses to one greedy output of the larger model. | VERIFIED |
| Stroebl, Kapoor, Narayanan, https://arxiv.org/abs/2411.17501 | 2024-2026 | With an imperfect verifier, no amount of resampling lets a weaker model match a sufficiently strong model. | VERIFIED (abstract) |
| Large Language Monkeys, https://arxiv.org/html/2407.21787v2 | 2024 | SWE-bench Lite: 5 samples of DeepSeek-Coder-V2 solve 29.62% for 10.8 USD. One sample of GPT-4o solves 24.00% for 39 USD. One sample of Claude 3.5 Sonnet solves 26.70% for 51 USD. The count uses the real tests as an oracle. | VERIFIED |
| S* size ladder, https://arxiv.org/html/2502.14382v1 | 2025 | See section 1.2. 7B with S* (54.4) beats 32B with one sample (47.4). 14B with one sample (44.8) beats 7B with majority vote (40.5) and 7B with self-debug (39.9). | VERIFIED |
| "Can 1B LLM Surpass 405B LLM?", https://arxiv.org/abs/2502.06703 | 2025 | With a trained process reward model, small models beat far larger models on MATH-500 and AIME24. Math only. The best strategy depends on the model, the reward model and the difficulty. | VERIFIED (abstract) |
| Distributional energy-based verifier, https://arxiv.org/abs/2605.18871 | 2026 | See section 2.2. A pool of 7-26B models with a trained verifier beats one Qwen-72B sample. No compute matching on the page. | VERIFIED (abstract) |

### 6.2 Inferences for a 16 GB GPU

1. The answer depends on the verifier. With trustworthy tests, k samples of a small model beat one sample of a model 3 to 10 times larger at equal cost.
   Without trustworthy tests, the larger model wins.
2. On 16 GB, the real choice is about 9B with k samples against about 14B with one sample.
   The S* ladder suggests that 14B with one sample is better than 7B with 16 samples and a vote, and better than 7B with self-debug.
   7B wins only with the full S* method, and that method needs public tests.
3. At every size in the S* ladder, the same method on the larger model gives a better result.
   So the evidence supports the largest model that fits, with a small amount of test-time compute, over a smaller model with more samples.
4. This inference rests on one model family (Qwen2.5-Coder) and one benchmark. I found no compute-matched study for a 16 GB budget.

---

## Design implications for ATLAS 4.0

All items in this section are my inferences from the evidence above.

### The main architectural result

ATLAS 4.0 loses the strong verifier before delivery. The literature states with one voice that the verifier sets the value of extra samples.
So the V3 design (many candidates, then select, then deliver) loses most of its support in 4.0.
The supported design is: deliver one good candidate, read the client's tool result, and spend extra compute on repair.

### V3 stages

| Stage | Decision | Reason |
|---|---|---|
| PlanSearch | Drop from the default path. Keep it as the "new start" strategy after 2-3 failed repairs. | Gains are oracle pass@200 on frontier models. It lowers pass@1. It needs about 10,000 tokens for each problem. Its diversity has value only with a strong verifier or after a real failure. |
| DivSampling | Drop as a separate stage. | Gains are 5-10% relative, oracle, at k=100, on GPT-4o-mini. No evidence at k=3. Gains can disappear under voting. |
| Budget Forcing | Change. Keep only the upper limit on thinking tokens. Remove the forced extension. | The evidence is math on a fine-tuned 32B model. No code evidence. More thinking can change a correct answer to a wrong one. Latency matters for an interactive endpoint. |
| Self-generated tests | Change. Use generated inputs for behavior clustering and for crash or timeout checks. Do not use generated assertions as a pass or fail gate. | 37-54% of the tests from an 8B model are wrong. In S*, generated tests gave no gain. Input-only methods do not have this weakness. |
| Sandbox execution | Keep, with a smaller role. Apply it to self-contained code only. Always run the cheap static checks (syntax, tool-call schema, edit applies). | Execution is the only selection signal with consistent gains. In 4.0 the private sandbox cannot see the project. |
| PR-CoT repair | Keep. Make it the main place for extra compute. Feed it the client's tool result. | Repair with real execution feedback has the best gain for each call in S*. The limit is feedback quality, and the client's tests are the best feedback available. |
| Refinement loop | Keep, and merge it with repair. Add a stopping rule: at most 2-3 repair turns, then a new start, then report failure. | S* gains stop after 2-3 rounds. Debugging value falls 60-80% within 2-3 attempts. |
| Candidate count | Change. Default k=1 for each turn. Use k=2-4 only on turns with a cheap risk signal or after a failure. | Coverage is log-linear. Weak verifiers cap the useful count below 10. EGSS shows that selective compute saves tokens. |
| Geometric Lens | Replace as the selector. See below. | |
| Activation steering | Do not add. | No end-to-end evidence. One code result from a workshop poster. The main small-model paper is withdrawn. Prompting beats steering on Gemma-2. |

### The Geometric Lens: replace as selector, re-scope only if one experiment passes

**Recommendation.** Remove the Lens from the delivery path of 4.0. Replace it with three signals that need no training:
static checks, behavior clustering on generated inputs for self-contained code, and a token-level entropy or sample-disagreement signal to choose when to spend more compute.
Keep one small scoring interface, so that a probe can return if the experiment below passes.

**Reasons.**

- The current Lens has confirmed defects (about 60 training samples, calibration for a different cost field, scoring that does not run, an ablation that could not show an effect).
  "Improve" means a rebuild, not a repair.
- The published ceiling for a rebuilt probe is modest: AUROC about 0.8 in distribution, 0 to 5 points of selection gain on 7-8B models, 50-60% false positives at 90% recall for 8B models.
- A probe belongs to one model. ATLAS supports any compatible GGUF model. Each model needs labeled data, extraction of a middle layer, and calibration.
  This cost works against the maintainability goal.
- The role with the best support is not "pick the correct candidate". It is "estimate risk, so that ATLAS spends compute on the right turn". Entropy does this job in EGSS without training.

**The experiment that decides it.** One bounded experiment, with the decision rule written before the run.

1. Data: at least 1,000 candidates from the target model on at least 300 tasks, with labels from the real hidden tests. Split by task. Add a second benchmark of a different type for the shift test.
2. Arms: (a) random pick, (b) logistic regression on length only, (c) mean token log-probability and entropy, (d) size of the behavior cluster,
   (e) linear probe on the current llama-server embedding, (f) linear probe on a middle-layer hidden state at the last code token, (g) the current C(x).
3. Metrics: AUROC with confidence intervals from nested cross-validation. Selected pass@1 at k=3 on the tasks where the candidates do not agree. The share of the random-to-oracle gap that each arm closes.
4. Decision rule: keep a probe only if arm (e) or (f) closes at least 25% more of the gap than the best of arms (b), (c), (d), and keeps at least half of that advantage on the second benchmark.
   If not, delete the Lens code.
5. Stopping rule: one run. No tuning loop after the result.

What the experiment separates: arm (b) tests the length shortcut. Arm (e) against (f) tests the embedding source. Arm (g) against (e) tests the training-size defect. Arms (c) and (d) test whether a free signal is enough.

**Timing.** The experiment is capability work. The product direction defers capability work until the refactor and organization are finished.
The refactor can already take the Lens out of the default path, because the README states that it gives no usable signal. That step is code health, not capability work.

### Shape of the 4.0 turn loop (proposal)

1. Generate one candidate with a limit on thinking tokens.
2. Run the static checks. Resample only on a definite failure (parse error, invalid tool call, edit does not apply).
3. Deliver.
4. Read the next tool result. On a failed test or an error, run repair with the real output as feedback.
5. After 2-3 failed repairs, start again with a different plan. After that, report the failure to the user.
6. Optional later step: on turns with high entropy or sample disagreement, generate 2-4 candidates and select by behavior clustering when the code can run alone.

## Risks

1. **No local baseline.** ATLAS has no valid benchmark result. All decisions above come from external literature. A measurement on the target model can change them.
2. **Evidence is mostly from large models.** Below 15B, the evidence is S* (one model family), Hassid et al. (Code Llama), and the probe papers. All agentic evidence is at 32B or larger.
3. **Public tests in the benchmarks.** LiveCodeBench and CodeContests give example tests. ATLAS 4.0 has none before delivery. Published selection gains are an upper bound.
4. **Delivery has side effects.** A delivered edit or shell command changes the user's workspace. "Deliver, observe, repair" is safe only for reversible actions.
   ATLAS needs a rule for actions that are not reversible. The literature that I read does not cover this.
5. **The client may never run tests.** Then the strong evidence does not arrive, and the repair loop has no input. ATLAS cannot force the client to run tests.
6. **False positives do not shrink with more samples.** Any gate built on generated tests or on a model judge passes some wrong code, and more samples make this worse.
7. **Latency.** An agent task has tens of turns. Extra compute on each turn multiplies the wall time on one GPU. I found no latency study for this setting.
8. **Quality of sources.** Many 2026 sources are preprints. I read only the abstract for about half of the sources. One source (ASA) is withdrawn. Several numbers are "up to" values.
9. **Probe shortcuts.** If the Lens experiment runs without the length and log-probability baselines, a shortcut can look like a signal.
10. **Sunk cost.** The Lens is a named feature of ATLAS. The decision rule must be fixed before the experiment, or the result will be argued after it.

## What I did not find

- A compute-matched study of small-model sampling against a larger model for a 16 GB GPU.
- A study of test-time compute for one agent turn when the server cannot execute in the workspace.
- A direct comparison of "verify before deliver" against "deliver, observe, repair".
- Budget forcing measured on code, or on a model below 32B.
- An energy-based model on a language model's own embeddings that selects code candidates.
- A study that measures whether a model judges its own code more kindly than other code.
- Per-method token counts for S*, LATS, Reflexion and SWE-Search.
