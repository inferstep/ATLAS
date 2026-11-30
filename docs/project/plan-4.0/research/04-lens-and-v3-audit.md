# 04 — Audit of the Geometric Lens, ASA steering and the V3 pipeline

Date: 2026-11-11. Source: `inferstep/ATLAS`, branch `dev`, commit `fca6942` (shallow clone, read-only).
History comes from `gh` (issues and pull requests) and from `CHANGELOG.md`.

How to read the references:

- A path such as `services/proxy/lens.go:139` is relative to the repository root.
- `#281` is a GitHub issue or pull request in `inferstep/ATLAS`.
- "CL" is `CHANGELOG.md`. "ARCH" is `docs/reference/ARCHITECTURE.md`.
- **[me]** = I read the lines. **[sub]** = a delegated search read the lines and I did not read them again.

Terms used in this report:

- **Lens**: the Geometric Lens service (`services/geometric-lens`). It gives two scores for a text.
- **C(x)**: the "cost field" score. A small neural network gives one energy number. High energy is meant to say "more likely wrong".
- **G(x)**: the second score. A gradient-boosted tree model gives a probability that the text passes.
- **AUC**: area under the ROC curve. 0.5 is chance. 1.0 is perfect separation of PASS and FAIL.
- **ASA**: activation steering. A fixed vector that llama.cpp adds to the model's hidden states at inference.
- **V3**: the candidate pipeline (`services/v3-service`). It makes several candidate files and selects one.
- **LCB**: LiveCodeBench, a public benchmark of Python stdin/stdout tasks.
- **k**: the number of candidates V3 generates for one write.

---

## 0. Summary of the findings

1. No current, valid measurement shows that the lens improves task success. The project says this itself (`README.md:146`, `docs/reference/CANDIDATE_POLICY.md:300`).
2. Every positive lens number in the records is withdrawn, or comes from one model on LCB with no task-grouped split, or was selected on its own test set.
3. The only recent paired measurement that changed nothing but the lens files gave 20/28 (calibrated lens, interventions active) against 23/28 (neutral lens). Fisher p = 0.53 (#281 comment 2026-10-01). No difference is resolved.
4. On a release-layout install the lens gave one identical G(x) value (0.6142) for five different inputs, and C(x) near 0 for all five (#281).
5. The lens that ships for the default model (gemma-4-12b) has validation AUC 0.73 on about 290 to 310 samples (`models/retrain_stats.json`, `models/gx_weights.json`).
6. The project now describes the working lens signal as a "degeneracy veto, not a correctness predictor" (`CANDIDATE_POLICY.md:293`).
7. ASA steering: the one A/B on gemma (2026-09-27) found no measurable effect. Whole-task effect is not measured (CL:1172-1181, #239).
8. V3: the last valid comparisons are not in its favour or do not resolve a gain. Held-out block 1: ATLAS 3/72 against the bare model 1/72 (#242). V3 used about one third of model-server time in that run.
9. V3 assumes "one whole Python file" in about 12 places. A turn that returns a tool call in a client's schema needs a different unit of work.

---

## Part 1 — The Geometric Lens and ASA steering

### 1.1 What C(x) computes

| Item | Fact | Reference |
|---|---|---|
| Input | The served model's own last-layer hidden states for the text, from llama-server `POST /embedding` with `embd_normalize: -1` | `services/geometric-lens/geometric_lens/embedding_extractor.py:145-187` [me] |
| Pooling | llama-server runs `--pooling none`. The lens mean-pools the per-token rows itself. The vector is not L2-normalized. | `embedding_extractor.py:204-222`; `services/inference/entrypoint-v3.1.sh:165-181, 241-242`; `docs/adr/0009-embedding-convention-owned-client-side.md:18-45` [me] |
| Why no normalization | The fitted model reads vector scale. Unnormalized vectors (norm about 137) score 4.8 to 14.2. The same vectors L2-normalized score 0.78 to 0.80, "one flat value with no separation". | `embedding_extractor.py:178-183` [me] |
| Architecture | MLP `dim → 512 → 128 → 1`, SiLU, SiLU, Softplus. About 2.16 M parameters. | `geometric_lens/cost_field.py:6, 25-32` [me] |
| Loss (current trainer) | Ranking loss on all PASS × FAIL pairs: `relu(c_pass - c_fail + margin)`, margin 1.0. Adam, lr 1e-3, weight decay 1e-4, 200 epochs, patience 40. | `geometric_lens/training.py:36-44, 47-141, 181` [me] |
| Loss (shipped gemma bundle) | A removed trainer. Class-weighted MSE to energy targets PASS = 2.0, FAIL = 25.0. Its name said "BCE". | #233 [me] |
| Split | 70/30, stratified by label only, by sample index. No grouping by task. | `training.py:144-161` [me] |
| Reported AUC | Test AUC is computed each epoch. The checkpoint with the best test AUC is kept and that AUC is reported. There is no third (validation) split. | `training.py:115-120, 134-137`; `atlas/commands/lens.py:931-937` [me] |
| Calibration | `cx_normalization.json`: a sigmoid. Midpoint = mean of the PASS and FAIL energy means. Steepness = 4 / separation. | `geometric_lens/calibration.py:12-27` [me] |
| Length baseline | Raw C(x) rises with token count for any content. The project measured 1.84 at 20 tokens and 13.91 at 305 tokens for the same function repeated. A log-length baseline was added. The runtime uses character length, not token count. | `calibration.py:35-42, 101, 104-130` [me] |

### 1.2 What G(x) computes

| Item | Fact | Reference |
|---|---|---|
| Input | The same mean-pooled vector as C(x) | `geometric_lens/service.py:503-584` [me] |
| Architecture | PCA to 128 dimensions, then XGBoost `binary:logistic` (depth 4, eta 0.1, up to 300 rounds) | `training.py:288-419` [me] |
| Output | `proba[1]`, the probability of PASS | `service.py:547-550` [me] |
| Cross-validation | 5 folds, stratified by label, no grouping by task. PCA is fitted on all samples before the folds. Early stopping uses the fold that is then scored. | `training.py:331-332, 348, 352-354` [me] |
| Thresholds | From the out-of-fold scores of PASS samples: severe = 5th percentile, off_rails = 10th, low = 20th, clamped to 0.02 to 0.6. Needs 20 PASS scores. | `geometric_lens/thresholds.py:41-66` [me] |
| History | The first G(x) was a "metric tensor" (5.2 M parameters). The project removed it after it measured zero contribution. | `training.py:5-7`; CL:3366-3371 [me] |

### 1.3 Training data

| Bundle | Model | Samples | AUC as recorded | Reference |
|---|---|---|---|---|
| "Phase 0" C(x) | Qwen3-14B, dim 4096 | 597 (504 PASS, 93 FAIL) from LCB | val 0.9467, train 0.9327, 5-fold 0.8545 ± 0.0919 | `models/phase0_stats.json`; ARCH:1028-1029 [me] |
| Old G(x) | Qwen, dim 4096 | 13,398 (4,835 PASS, 8,563 FAIL) | none recorded; PCA keeps 80.8 % of variance | `models/gx_train_stats.json` [me] |
| Shipped C(x), default model | gemma-4-12b-it-Q4_K_M, dim 3840 | 287 (196 PASS, 91 FAIL) | val 0.7322 | `models/retrain_stats.json`; `docs/guides/SUPPORT_MATRIX.md:113` [me] |
| Shipped G(x), default model | same | 314 | 5-fold 0.732 ± 0.062, accuracy 0.723 | `models/gx_weights.json` [me] |

Other facts about the data:

- `atlas lens build --from-results` takes one sample for each task file: the final `code` and the `passed` flag (`atlas/commands/lens_samples.py:79-98`). It then adds every sandbox-tested candidate that the bench run stored (`atlas/commands/lens.py:1130-1137`, `lens_samples.py:17-44`). So one task gives several samples. The split does not keep them together. [me]
- The labels come from the bench sandbox. In the era of the withdrawn result, the sandbox graded only the examples printed in each problem (CL:1678-1700). [me]
- Texts longer than the server's micro-batch are split at line breaks, and the chunk vectors are averaged (`atlas/commands/lens.py:448-493`). The shipped calibration records no length range (`docs/adr/0010-lens-capacity-boundary-is-typed.md:36-42`). [me]
- The build needs 50 samples and recommends 200 (`atlas/commands/lens.py:797-800`). The code says "a 20-sample C(x) is worse than no C(x)" (`lens.py:1107-1109`). [me]
- A corpus of 2,425 samples on the development server was removed. 1,198 of them came from the benchmark the lens would be measured on (CL:1702-1713). [me]
- An outside reader said the lens "was trained on ~60 samples". The owner replied "~600" (#15). [me]

### 1.4 How the scores are used in decisions today

| Decision | Signal | Rule | Reference |
|---|---|---|---|
| Agent loop: corrective message | per-token `gx_score_min` of the content of `write_file`, or of `edit_file.new_str` (a fragment) | Inject a warning when the last score is below "severe", or the last 2 are below "low". Only when the bundle is calibrated. | `services/proxy/lens.go:50, 130-167, 202-226, 257-300`; `services/proxy/loop_results.go:180-215` [me] |
| V3: how many candidates (k) | C(x) normalized and G(x) of the probe candidate | C(x) picks a base tier. G(x) below severe adds 1 tier; below 0.75 × severe adds 2. The floor is k = 3. An uncalibrated lens gives k = 3. | `services/v3-service/stages/cxgx_gate.py:55-73, 251-307`; ARCH:906-908 [me] |
| V3: veto of a sandbox-passing candidate | `gx_score_mean < severe_mean` (0.52), else `gx_score_min < severe` | The candidate is marked as failing with `vetoed_by = "lens"`. | `services/v3-service/vetoes.py:10-87`; `models/gx_thresholds.json` [me] |
| V3: the winner | C(x) energy | Lowest energy among passing candidates. | `services/v3-service/stages/candidate_selection.py:76-86` [me] |
| Availability | lens `/ready` and `/health` | Lens down → HTTP 503 before a request; run ends `lens_unavailable` during a request. | `services/proxy/lens_required.go:72-168`; `docs/adr/0011-the-lens-is-required.md:48-72` [me] |

Two facts about how the models are applied:

- The per-step path applies the C(x) and G(x) models to **each single token vector** (`service.py:704-741`). Both models were fitted on **mean-pooled whole-candidate vectors** (`training.py:297`). [me]
- The proxy scores `edit_file.new_str`, a fragment of a file (`lens.go:202-226`). The training samples are whole LCB solutions (`lens_samples.py:79-98`). [me]

### 1.5 What the project's own evidence says

Each row is a recorded measurement. "Status" says if the project still stands behind it.

| # | Claim | Number | n, model, data | Status | Reference |
|---|---|---|---|---|---|
| 1 | V2.0 lens | Val AUC 0.968; first-pick accuracy about 80 % (151/188) | LCB, k = 3, one run, "variance unknown" | Old. Same example-only grading. | CL:3391-3395, 3411 |
| 2 | V2.5.0, external (nomic) embeddings | C(x) selection 37.7 % against 37.1 % random, inside 3.4 points of seed variance. Energy tracks difficulty: 58.5 % against 18.9 % pass rate across tiers. | LCB | Stands as a negative result | CL:3366-3371 |
| 3 | V2.5.1, self-embeddings | C(x) picks a passing candidate 87.8 % against 48.3 % random on mixed-result tasks (p < 1e-6). Val AUC 0.9934. Lowest-energy quartile 100 % oracle pass, highest 0.3 %. | LCB v5, 599 tasks, k = 3, Qwen3-14B. The number of mixed-result tasks is not given. | Not withdrawn by name. Uses the same example-only labels. | CL:3346-3362 |
| 4 | V2.5.1 G(x) metric tensor | 0.0 points at any strength | same | Component removed | CL:3346-3362; `training.py:5-7` |
| 5 | V3.0 ablation | A 54.9 % (329/599), B 67.3 % (403/599), C 67.3 %, D 74.6 % (447/599). Phase 2 (lens routing): +0.0 points. | Qwen3-14B, LCB v5, 1 seed, k = 3 | **Withdrawn** 2026-09-25 | `docs/reports/ablation/README.md:4-9, 27-38, 89-94`; CL:1678-1700, 3336-3338 |
| 6 | Reason for the withdrawal | The runner graded only printed examples. A task passed when any of 3 candidates passed, "so lens selection could not change the count". Re-grade of 130 tasks: 14 of 90 published passes fail hidden tests. | 130 tasks | Fact of record | CL:1678-1700; #28 |
| 7 | "CxGx gate" comparison | 66.9 % | another model, a patched runner not in the repository, tasks the lens was trained on, inside noise of the other arms | **Withdrawn** | CL:1678-1700 |
| 8 | ADR 0009 old text | "54 % to 75 % task success" | — | **Withdrawn** | CL:1678-1700 |
| 9 | C(x)-only allocation | +0.0 points. It gave k = 1 to 60 % of tasks whose probe had just failed. | — | Replaced by the floor k = 3 | `cxgx_gate.py:1-32`; ARCH:908 |
| 10 | G(x) escalation | Four arms at n = 175 each on Qwen3.5-9B, inside noise. "Not evidence either way." | 700 runs | Unmeasured | `cxgx_gate.py:23-26`; ARCH:908 |
| 11 | Selector tie-break | 118 tie-breaks: every pair scored 0-0, and 110/110 winners equalled the lowest-energy pick. | "H200" run | The second signal added nothing | `services/v3-service/pipeline.py:1637-1639` [sub] |
| 12 | Unscored candidate | Energy 0.0 was read as "best", so the selector ranked the unscored candidate first. Seen 2026-09-04. | — | Fixed (typed failure) | CL:1788-1815; ADR 0010 |
| 13 | Hardcoded G(x) cut-offs 0.3 / 0.15 / 0.05 | "Never fired" for gemma, whose scores cluster higher. | — | Replaced by per-model thresholds | CL:3091-3095 |
| 14 | `severe_mean` 0.52 beside 0.5 placeholders | "Made every candidate read as severe." | — | Fixed | CL:1253-1255; `service.py:673-675` |
| 15 | Per-token minimum falls with length | 0.468 at 20 tokens, 0.305 at 305. Real code 0.325, repetition loop 0.320, stub spam 0.286: no separation. The per-token mean separates them: 0.594 / 0.485 / 0.467. | one function repeated, 2026-08-04 | Stands | `thresholds.py:23-32` |
| 16 | Shipped gemma bundle | Val AUC 0.732 (C(x)); 5-fold 0.732 ± 0.062 (G(x)) | 287 and 314 samples | Registry flag `lens_calibrated=False`, "legacy uncalibrated" | `models/retrain_stats.json`; `models/gx_weights.json`; `atlas/commands/model_registry.py:374-375`; `SUPPORT_MATRIX.md:63-64, 113` |
| 17 | Release-layout install (3.1.6) | 5 varied inputs: G(x) = 0.6142 for all; C(x) normalized about 0 for all. The calibration was fitted to a different cost field. Per-token scoring could not run under `mean` pooling. | 5 inputs | Open | #281 |
| 18 | Lens files A/B | Calibrated with interventions 20/28 (71 %); neutral 23/28 (82 %). Fisher p = 0.53. | 14 smoke tasks × 2 per arm, same commit and images | No difference resolved | #281 comment 2026-10-01 |
| 19 | Held-out block 1 | ATLAS 3/72 = 4.2 % (95 % interval 1.4 to 11.6); bare model 1/72 = 1.4 % (0.3 to 7.5). Difference +2.8 points (0.0 to +8.3). The lens was uncalibrated (neutral) in this run. | 24 tasks × 3, gemma, 600 s | "Does not show a capability gain" | #242 comment 2026-09-30 |
| 20 | Drift check | Nothing wrote `drift_fingerprint.json`, so the check never ran until 2026-09-29. | — | Fixed | #230 |
| 21 | 2026-07-15 incident | A rebuilt embedding server changed its response form. C(x) returned about 600 against a calibrated range of 20 to 30. All health checks stayed green. | — | Reason for ADR 0009 | `geometric_lens/drift.py:3-10` |
| 22 | Policy statement | The `severe_mean` veto is "calibrated, on 188 live scores — as a degeneracy veto, not a correctness predictor". "No defensible correctness threshold exists yet." | 188 scores; the data set is not in the repository | Current | `CANDIDATE_POLICY.md:293, 300` |
| 23 | README | "ATLAS has no current benchmark result." | — | Current | `README.md:146` |

**Can I compute lens numbers from the repository? No.**

- The 94 per-task files of condition E hold no per-candidate records and no energy, C(x) or G(x) field. [sub]
- The HuggingFace traces hold only 3 PASS records (`docs/reports/ablation/README.md:18-23`). [me]
- `services/geometric-lens/data/sample/embeddings.json` holds 10 vectors of dimension 3840. That is too few for a number. [me]
- `cost_field.pt` is not in the clone. [me]

The open rework issue #237 asks for "an anomaly detector with per-model thresholds" and says the lens "must be measured on held-out tasks of the kinds of work it judges (#238), not on LiveCodeBench".

### 1.6 ASA steering (`ast_edit_steering.gguf`)

**What it is.** One direction in the model's hidden-state space. llama.cpp adds it during generation with `--control-vector-scaled FILE:SCALE` (`services/inference/entrypoint-v3.1.sh:124-162`). Its purpose is to make the model choose ATLAS's `structural_edit` tool (old name `ast_edit`) instead of `edit_file` for whole-function rewrites (`services/geometric-lens/asa_calibration/README.md:1-7`). [me]

**How it is built.** [me]

1. `generate_pairs.py` makes 1,000 contrast pairs (seed 42). Each pair is one correct `structural_edit` example and one wrong `edit_file` example for the same task (`asa_calibration/README.md:52-68`). The mix is function selectors 54 %, HTML tags 27 %, CSS classes 19 % (CL:3234-3237).
2. `build_steering_vector.py` reads the per-token hidden states at one layer for each prompt. It needs the hidden-states patch (`build_steering_vector.py:5-6, 46, 90-101`).
3. It takes the mean over tokens, then the mean over prompts, then `mean(positive) − mean(negative)` (`build_steering_vector.py:146-169, 219-228`).
4. The layer is 75 % of the model depth (`atlas/commands/asa.py:584-590`). For Qwen3.5-9B that was layer 27 of 36. The vector norm was 8.6444 (CL:3234-3237).

**How it is applied.** [me]

- Always on when a vector with a matching `.model` marker file is present. Default scale 0.5. Default layer range: all layers (`entrypoint-v3.1.sh:134-162`; `asa_calibration/README.md:108-111, 119-130, 134-138`).
- The status in the registry "labels evidence; it does not switch steering" (`atlas/commands/model_registry.py:125-136`).
- The bare-model baseline of the held-out suite also runs steered (#242, #238). So no recorded run compares "steered" with "not steered" on whole tasks.

**Evidence.**

| Model | Evidence | Reference |
|---|---|---|
| Qwen3.5-9B-Q6_K | Status "supported (A/B-validated May 2026)". I found no number for this A/B in the repository or in #113. The A/B was done before the tool was renamed. | `SUPPORT_MATRIX.md:63`; `model_registry.py:286-287`; CL:1289-1307; `docs/adr/0005-lens-optionality.md:22-31` |
| gemma-4-12b (default) | A/B on 2026-09-27: shipped vector, no vector, rebuilt vector. 120 held-out probes, 2 samples per arm, scale 0.5. "Neither vector changed the first file-writing tool measurably." Unsteered gemma already picks `structural_edit` for 95 % of whole-function rewrites. Status stays `unverified`. Whole-task outcomes were not measured. | CL:1172-1181; `SUPPORT_MATRIX.md:64, 166`; `model_registry.py:401-406`; #239 |
| Possible harm | In held-out block 1, `structural_edit` "never succeeded on a Python method: 0 of 16". Long `structural_edit` bodies end in loops (#261). The vector pushes toward this tool. No measurement links the vector to these failures. | #242 comment 2026-09-30; #261 |
| Confound | "Every recorded dev-server run was steered." | CL:1261-1265 |

### 1.7 Why the lens is "required", and what that costs

**Why (ADR 0011).** A lens that answers neutral numbers "looks healthy while it adds nothing" (`docs/adr/0011-the-lens-is-required.md:13-16`). The 2026-07-15 incident and the 0.0-energy selection bug (rows 12 and 21) are the examples. The decision removes the off switch (`GEOMETRIC_LENS_ENABLED`, CL:1211-1218). [me]

Note the logic: ADR 0011 does not say the lens improves results. It says a silent neutral lens is worse than a visible stop.

**Cost.**

| Cost | Fact | Reference |
|---|---|---|
| Availability | A model with no lens bundle runs no request (HTTP 503). This covers the other Qwen sizes and quants and any user-supplied GGUF. A quant of the same model needs its own bundle. | ADR 0011:96-111; CL:1256-1259; #247; `SUPPORT_MATRIX.md:65-67` |
| A bundle needs a bench run | `atlas bench --tasks 200`, then `atlas lens build`. Embedding extraction is about 15 minutes for a few hundred samples. | `models/README.md`; `atlas/commands/lens.py:503-505` |
| Capacity | llama-server refuses an embedding input longer than the physical batch (2,048 tokens). Generation budgets are 4,096 to 12,288 tokens. The buffer is about 4.4 GB at batch 4,096 on a 3,840-dim model. "No configuration on the reference hardware scores every candidate ATLAS can generate." | `docs/adr/0010-lens-capacity-boundary-is-typed.md:6-10, 22-31, 89-93` |
| Latency | Per-step scoring is about 3 to 7 s for each candidate on the reference GPU, or 7 to 15 ms for each token. Timeouts: 30 s (proxy), 60 s (V3 per-step), 30 s (V3 combined), 120 s (lens to llama-server). | `cxgx_gate.py:98-100`; `services/v3-service/scoring.py:207, 226, 336`; `services/proxy/lens.go:139`; `embedding_extractor.py:107` |
| GPU contention | Each score is one more forward pass of the generation model on the same GPU. In block 1 the model server was busy 98 % of session time. | #242 comment 2026-09-30 |
| llama-server settings | `--embeddings`, `--pooling none`, and batch ≤ micro-batch are forced for all requests. | `entrypoint-v3.1.sh:23-45, 165-181, 237-242` |
| Coupling to the patch | The default scoring path (last layer) works on stock llama-server. The patch is needed only for (a) per-layer scoring, which no caller requests today, and (b) the ASA vector build. But the image pins llama.cpp to commit `2e97c5f` so that the patch applies. An upstream change broke the build on 2026-05-20. | `embedding_extractor.py:244-313`; `services/geometric-lens/main.py:417-420`; `atlas/commands/lens.py:312-320`; `services/inference/Dockerfile.v31:61-73, 100-110` |

So the patch is not a runtime need of the lens. It holds the llama.cpp version back for a build-time tool (ASA) and for an unused option.

### 1.8 Assessment

#### Observations (each has a reference above)

- O1. No valid measurement shows a lens gain in task success. Rows 5 to 10, 18, 19, 23.
- O2. The reported AUCs are optimistic by construction. C(x): the checkpoint and the reported AUC are both chosen on the test split. G(x): PCA sees all data, and early stopping uses the scored fold. (§1.1, §1.2.)
- O3. No split groups samples by task, and one task gives several samples. (§1.3.)
- O4. Raw C(x) and per-token minimum G(x) change with length for the same content. (Row 15, §1.1.)
- O5. Energy tracks task difficulty (row 2: 58.5 % against 18.9 %; row 3: quartiles 100 % against 0.3 %).
- O6. The high AUCs (0.95 to 0.99) are from Qwen3-14B on LCB with 93 FAIL samples or an unstated count. The default model's bundle is at 0.73 on about 300 samples. (§1.3.)
- O7. The models are fitted on pooled whole-file vectors, and are used on single tokens and on edit fragments. (§1.4.)
- O8. The labels of the LCB-era data came from example-only grading. 14 of 90 re-graded "passes" were wrong (row 6). That is label noise of about 16 % on the PASS side, in that sample.
- O9. The selection use (lowest energy among sandbox-passing candidates) was never measured against hidden-test outcomes. The withdrawal text says the old count could not show it (row 6).
- O10. Calibration files and the cost field were not checked as a pair, and an install gave a constant output (row 17).
- O11. The project re-scoped the lens in practice to a degeneracy detector (rows 15, 22; #237).

#### Hypotheses (not established)

| # | Hypothesis | What makes it plausible | Smallest experiment that tells it apart |
|---|---|---|---|
| H1 | **Task-difficulty leakage.** The lens learns "which task is this", not "is this candidate right". Between tasks it separates PASS from FAIL. Inside one task it does not. | O3, O5. Selection among candidates of one task is the only use in V3 where the lens decides the output. | Take any stored set with a task id and ≥ 2 candidates for each task. Compute (a) AUC with a task-grouped split, and (b) **within-task** pairwise accuracy on tasks that have both a PASS and a FAIL. If (a) or (b) falls to about 0.5, H1 holds. No GPU is needed if the vectors are stored. |
| H2 | **Length is a shortcut feature.** FAIL candidates are longer (runaway output), and unnormalized mean-pooled vectors carry length. | O4. Chunk-averaging of long FAIL samples (`lens.py:448-493`) adds a second length-linked artefact. | On the same data: AUC of token count alone; then lens AUC inside length-matched bins, or after regressing out log-length. If length alone reaches about the lens AUC, H2 holds. |
| H3 | **Optimistic evaluation.** The true held-out AUC of the current trainer is lower than reported. | O2. | Re-run `train_cost_field` and `train_gx` with a three-way, task-grouped split. Fit PCA inside each fold. Compare with the recorded numbers. CPU only. |
| H4 | **Too few samples for 3,840 dimensions.** 287 samples train a 2.16 M-parameter network. | O6. The G(x) fold spread is ± 0.062. | Learning curve: train at 25 %, 50 %, 100 % of the data with the H3 protocol. A curve that still rises says "more data helps". A flat curve near 0.5 to 0.6 says "the signal is weak in this representation". |
| H5 | **Distribution shift.** A lens fitted on whole LCB stdin/stdout programs is used on project files, fragments and single tokens. | O7. In #281, prose, a class and repeated stubs all got one score. | Score a labeled set of real edit fragments (from recorded sessions with a later test verdict). Compare AUC with the LCB AUC of the same bundle. |
| H6 | **Mean pooling and last layer lose the signal.** | Rows 2 and 3 show the embedding source matters a lot. Per-layer scoring exists but is unused. | With the patch: logistic probe on layers at 25 %, 50 %, 75 %, 100 % depth, with mean pooling and with last-token pooling, under the H3 protocol. One GPU booking. |
| H7 | **Noisy labels.** Example-only grading put wrong programs in PASS. | O8. | Train only on hidden-test labels (needs the fixed runner of #28). Compare with H3. |
| H8 | **Wrong decision use.** A between-task difficulty signal cannot choose among already-passing candidates. It may still be a valid loop or stub detector. | O9, O11, row 11. | (a) Selection: on tasks with ≥ 2 sandbox-passing candidates that differ on hidden tests, compare lowest-energy against random and against first. (b) Degeneracy: on the recorded streams of #261 (1,180 streams, 25 real loops), compare the lens `severe_mean` veto with a plain text check (compression ratio or repeated n-grams) on precision and recall. If the text check matches the lens, the lens is not needed for that use. |
| H9 | **The released pairing was broken**, apart from any model quality. | O10. | Already confirmed for release 3.1.6 by #281. The remaining check: the `dev` install layout, 20 labeled inputs, do the scores differ? |

These hypotheses are not exclusive. H1 and H2 are the cheapest to test, and they decide the most. If the within-task accuracy is near 0.5, selection by C(x) has no basis for any model size, and no more data of the same kind repairs it.

What the evidence does **not** show: that the hidden states hold no correctness signal. No experiment here tested a task-grouped probe on a clean label set. So "replace" and "improve" both stay open until H1 to H4 run.

All of the experiments above are measurement work. The product direction defers capability and reliability work until the refactor is finished. H1 to H4 use stored data and CPU only. H5 to H7 need a GPU booking on the development server.

---

## Part 2 — The V3 pipeline stages

Source: a delegated search read `services/v3-service/pipeline.py` (below: `P`) and `services/v3-service/stages/` (below: `S/`). All rows are **[sub]** unless marked.

### 2.1 Shape of the pipeline

- Entry: `POST /v3/generate` (`services/v3-service/main.py:335`), `V3PipelineService.run` (`P:2097`), `_run_impl` (`P:2214-2307`).
- The request must carry `file_path` and `baseline_code`, or the service answers HTTP 400 (`main.py:393-395`). Other fields: project context, framework, build command, constraints, user message, tier, working directory, budget in ms (`main.py:382-391`; `services/proxy/internal/wire/v3.go:26-46`).
- Phase order (`P:2257-2300`): probe → classify and self-tests → score and test the probe → early exits → allocate k (lens gate) → PlanSearch → DivSampling → sandbox test, three vetoes, select → PR-CoT repair → Refinement Loop → budget exhausted → best so far.
- All stages are built with `enabled=True`. There is no flag for a single stage (`P:2086-2094`). Default time limit 300 s. Thinking is off in every pipeline call (`P:1212`). Maximum 8,192 tokens for each call, temperatures 0.6 and 0.8 (`P:58-60`).
- Calls: "Minimum 3 llama-server calls ... Maximum 30+" (ARCH:1262). Median 7 calls for each session across 43 runs (`S/cxgx_gate.py:100-105`). k = 3 costs about 162 s (`services/proxy/tool_write_v3.go:187-191`).
- The proxy sends a write to V3 for `write_file` and `edit_file` at tier T2 or higher. Files under 10 lines stay at T1 (ARCH:855; `services/proxy/tools.go:645`).

### 2.2 Each stage

"Scratch only" = can the stage run with a chat transcript and a private scratch sandbox, with no access to the client's workspace?

| Stage | What it does | Needs | LLM cost | Evidence that it helps | Scratch only? |
|---|---|---|---|---|---|
| Probe | One direct candidate, then lens score and sandbox test | whole baseline file | 1 call | Early exit "probe" needs a behavioural check. For Python there is none, so the exit never fires and V3 always spends its full budget (#234 [me]). | Yes |
| Self-test generation (`S/self_test_gen.py:337-403`) | Asks the model for 5 stdin/stdout test cases | task text | 1 call, 2,048 tokens | Against: "21 of 36 valid generated keys disagreed with the task's own reference" (47-53). Condition E: 3 of 32 generated test sets passed. Results are now diagnostic only (`P:2018-2056`; #64). | Yes, but the test form fits only stdin/stdout programs |
| Lens gate (`S/cxgx_gate.py:251-307` [me]) | Sets k from the probe's lens scores and the time left | lens scores | 0 calls; 1 lens score | Unmeasured (rows 9, 10). In 43 runs the budget cap never fired in 33 allocations; sessions spent a median 207 s of a 180 s budget; refinement was skipped 19 times (228-233). | Yes |
| PlanSearch (`S/plan_search.py:451-511`) | Constraints → plans → one candidate for each plan | task text, whole-file prompt (281, 295, 307) | 1 + n + n calls at 1,024 / 1,024 / 4,096 tokens; about 22 s for each candidate (535-537) | The only gain figure (+12.4 points, with DivSampling) is withdrawn (CL:3336-3343). 14 invocations returned 0 candidates after HTTP 403 (54-59). | Yes |
| DivSampling (`S/div_sampling.py:246-273`) | Adds one of 12 prompt perturbations to diversify candidates | task text | 1 call for each candidate | No isolated evidence. The wording is for contest problems (58-59, 114-115). | Yes |
| Budget Forcing (`S/budget_forcing.py:49-75, 164-172, 213-236`) | Sets the thinking budget by tier | — | 0 calls | "Wait" injection is not implemented (46-47). Thinking is off in all pipeline calls, so the stage has little effect. | Yes |
| Sandbox test (`services/v3-service/adapters.py:749, 801`) | Runs the candidate as `solution.py`, 15 s limit | executable Python file | 0 calls | The oracle is "the file imports and runs without an error". Other languages get a syntax check only (`adapters.py:835-859`; `scoring.py:436-460`). | Yes for Python. `verify_build_command` runs on a snapshot of the real `/workspace` (`scoring.py:532-594`): No. |
| Vetoes (`services/v3-service/vetoes.py`) | Lens veto, structural veto, call-graph veto | lens; Python AST | 1 per-step lens score for each candidate | Lens veto: "degeneracy veto" on 188 scores (row 22). Structural and call-graph vetoes are Python only (116, 190). | Lens: yes. Call-graph: needs project files. |
| Selection (`S/candidate_selection.py:76-86` [me]) | Lowest C(x) energy among passing candidates | lens | 0 calls | Never measured against outcomes (O9, row 11). `random`, `logprob` and `oracle` strategies exist (138). | Yes |
| PR-CoT (`S/pr_cot.py:216-305`) | 4 "perspectives" analyse a failure, then repair | failing candidate and error text | 2 calls for each perspective, 6 to 8 calls | Condition E: solved 3 of 94 tasks. Repairs only the first failing candidate (`P:2522-2561`). Python-specific prompts (148, 165, 173). #90. | Yes |
| Refinement Loop (`S/refinement_loop.py:222-316`) | Failure analysis → constraint refinement → new candidate | embeddings, sandbox | 3 calls for each iteration, 2 iterations, 120 s | Against: "453/487 refinement entries exhausted their budget with ZERO completed iterations while burning ~6 minutes each" (69-73). | Yes |
| Code extraction (`S/llm_client.py:102-173`) | Takes the longest fenced code block from the reply | — | — | No tool-call handling. | Must change |

### 2.3 Measured cost (condition E, 94 tasks, withdrawn grading, Qwen3-14B)

[sub] computed these from `docs/reports/ablation/condition_e_full`.

| Measure | All | Passed | Failed |
|---|---|---|---|
| Tasks | 94 | 65 (69.1 %) | 29 |
| Tokens, median | 4,362 | 1,294 | 51,898 |
| Tokens, mean / max | 17,294 / 60,392 | — | about 88 % of all tokens |
| Time, median | 110 s | 37 s | 1,070 s |
| Time, mean / max | 394 s / 1,613 s | — | — |

- Phase that solved: phase 1, 62; PR-CoT, 3; none, 29.
- k: 1 in 52 tasks, 3 in 21, 5 in 7, 8 in 14. Pass by k: 33/52, 17/21, 6/7, 9/14.

Observation: the pipeline spends most of its tokens and time on tasks it then fails. The stages after phase 1 solved 3 of 94.

### 2.4 Recorded harm

| Record | Reference |
|---|---|
| V3 replaced a test file with module code in 3 of 6 sessions (84-session smoke run) | #259 |
| Delivering unverified candidates lowered task success from 20/28 to 17/28 | `P:1475-1477` |
| 9 of 12 pipeline candidates read stdin for a task that is not a stdin program (7/26 against 12/12 without the pipeline) | `P:877-880` |
| "The ATLAS arm of the benchmarks generated no V3 candidate at all under the old default policy" | CL:1261-1265 [me] |
| V3 used about one third of model-server time in held-out block 1, "including generation for writes the gates then refused" | #242 [me] |

### 2.5 Where the pipeline assumes "one whole file is being written"

[sub] `P:2669`, `P:2694-2698`, `P:1135-1171`; `S/budget_forcing.py:90-91`; `S/plan_search.py:281, 295, 307`; `S/pr_cot.py:148, 173`; `S/refinement_loop.py:433, 445`; `S/llm_client.py:154, 398-421`; `adapters.py:801`; `main.py:393-395, 413`; `S/self_test_gen.py:132-156`.

### 2.6 What must change if the unit is "one turn that returns a tool call in a client's schema"

1. **The request.** Today: `file_path` and `baseline_code`. New: the chat transcript and the client's tool list. The pipeline cannot assume it knows the file on disk.
2. **The candidate.** Today: the longest fenced code block. New: one assistant message that holds text or one or more tool calls. Each candidate must be valid against the client's JSON schema.
3. **Partial edits.** A candidate can be a search-and-replace fragment or a patch. To test it, the pipeline must apply it to a private copy of the file. The file content must come from the transcript (a past read result), and that content can be stale or cut.
4. **The oracle.** "Runs as `solution.py`" has no meaning for a fragment, a shell command or a read call. Most turns in an agent session are not writes. A check must exist for each kind of tool call, or the turn must pass through with one candidate.
5. **Side effects.** V3 today can run a build command on a workspace snapshot. An endpoint has no workspace. All checks must run in the scratch sandbox on files rebuilt from the transcript.
6. **Latency.** A client waits for one turn. k = 3 at about 162 s is longer than many client timeouts. Streaming must start before the selection ends, or the pipeline must run only on turns that are worth it.
7. **Prompts.** PlanSearch, PR-CoT, Refinement and self-test prompts are written for whole Python stdin/stdout programs. They must be rewritten or dropped.
8. **Selection signal.** Lowest C(x) energy was fitted on whole LCB files. It has no evidence for tool-call JSON (H5).

---

## Implications for ATLAS 4.0

4.0 makes ATLAS an OpenAI-compatible endpoint under third-party clients. ATLAS does not own the tools or the workspace.

"Decision" is my recommendation from the records. "Deciding experiment" is the smallest test that can change it.

### Lens

| Component | Decision | Reason | Deciding experiment |
|---|---|---|---|
| "Lens is required" (ADR 0011) | **Change.** Do not make the endpoint refuse requests when no bundle exists. Keep the rule behind it: a score that did not run must be visible as "not scored", never as a neutral number. | An endpoint that returns 503 for every model without a bundle cannot serve third-party clients. The requirement protects against silent neutrality, not against a known loss of quality (§1.7). | None needed. This is a design choice. The owner must agree, because it reverses an accepted ADR. |
| C(x) as the selector among candidates | **Drop, unless H1 passes.** | Never measured against outcomes. Energy tracks task difficulty. The unit in 4.0 is a tool call, not a whole file. | H1: task-grouped AUC and within-task pairwise accuracy on stored candidates. Keep only if within-task accuracy is clearly above 0.5 on held-out tasks. |
| C(x) and G(x) as the allocator of k | **Drop.** | +0.0 points; the G(x) form is inside noise at n = 175 per arm. An endpoint turn has a tight latency budget, so k must come from the clock and the turn kind. | A paired run "lens allocation against fixed k" on the #238 suite, only if someone wants it back. |
| G(x) per-token mean as a degeneracy veto (loops, stub spam) | **Re-scope, then compare with a text check.** | This is the one use with a calibrated basis (188 scores). It costs one more forward pass for each candidate. | H8(b): lens veto against a compression-ratio or n-gram check on the 1,180 recorded streams of #261. Keep the lens only if it finds loops that the text check misses. |
| Lens corrective message in the agent loop | **Drop from the endpoint.** | ATLAS no longer owns the loop. Injecting a "system note" into a client's transcript changes the client's conversation. | None. |
| Training and evaluation code | **Change before any reuse.** Task-grouped split, a third split, PCA inside folds. | O2, O3. Every AUC in the records is optimistic by construction. | H3. CPU only, on stored data. |
| A new correctness probe on hidden states | **Open research. Not part of the 4.0 base.** | The records do not show that the hidden states lack a signal. They show that the past tests could not tell. | H1 to H4 first. If a task-grouped probe passes, then H6 (layers and pooling). |
| Hidden-states patch and the llama.cpp pin | **Drop from the runtime image.** | The default scoring path does not need it. It holds llama.cpp at a May 2026 commit. | Build the image on stock llama.cpp and run the lens tests. If ASA is kept, build its vector with stock `llama-cvector-generator` (`asa_calibration/README.md:81-91`). |
| `--embeddings`, `--pooling none`, batch ≤ micro-batch on the generation server | **Change only if the lens stays.** | These settings exist only for the lens. | Measure generation throughput with and without them on one booking. |

### ASA steering

| Component | Decision | Reason | Deciding experiment |
|---|---|---|---|
| `ast_edit_steering.gguf` always on | **Off by default in endpoint mode.** | The vector pushes toward ATLAS's own `structural_edit` tool. A third-party client has other tool names and schemas. On gemma the vector showed no effect on its own target. Its effect on other tools is unknown, and an always-on bias with no measured gain is a risk without a benefit. | Paired run with and without the vector through one third-party client: tool-call validity, first tool chosen, task result. #239 covers the ATLAS-tools case. |
| The steering method (control vectors for a client's tool bias) | **Park.** | It may be useful later for a specific client schema. It needs a per-model, per-client vector and an A/B each time. | Only after the base endpoint works. |

### V3 stages

| Stage | Decision | Reason | Deciding experiment |
|---|---|---|---|
| Whole pipeline as the default path for each turn | **Drop as default.** Run extra compute only on turns where a check exists. | No valid gain on record. One third of server time in block 1. k = 3 costs about 162 s. | #242 block 2 style paired run: endpoint with k = 1 against endpoint with best-of-k on write turns only. |
| Generate k candidates + sandbox check + pick a passing one | **Keep the idea, rebuild the unit.** Candidate = one tool-call message. Check = apply to a scratch copy, then syntax, then tests if the transcript holds a test command. | This is the only part with an objective oracle. It needs no lens. | On recorded write turns: how often does any of k candidates pass a check that the first fails? If rare, k = 1. |
| Probe with early exit | **Keep.** It is "k = 1 with a check". | Cheapest path. | Same as above. |
| PlanSearch | **Drop for now.** | Whole-file contest prompts; the gain figure is withdrawn; 2n + 1 calls. | Add back only with a paired gain on the #238 suite. |
| DivSampling | **Drop the 12 contest perturbations.** Temperature can give diversity. | No isolated evidence. | Diversity measure: distinct candidates for each k, with and without perturbation. |
| Budget Forcing | **Drop.** | Thinking is off in all calls; half of it is not implemented. | None. |
| Self-test generation | **Drop as a gate. Keep at most as diagnostic.** | 21 of 36 generated keys were wrong. | None until a model writes tests that agree with references. |
| PR-CoT | **Drop.** | 6 to 8 calls; 3 of 94 solved. The client's own loop already does repair turns. | None. |
| Refinement Loop | **Drop.** | 453 of 487 entries finished zero iterations. | None. |
| Structural and call-graph vetoes | **Change.** Keep the syntax check for each language. The call-graph veto needs project files that the endpoint does not have. | Python only today. | Count how many recorded turns hold enough file content to rebuild the edited file. |
| Code extraction | **Replace** with a tool-call parser and a schema validator for the client's tools. | It reads fenced blocks only. | Tool-call validity rate through each target client. |

### Order of the cheap experiments

1. H1 + H2 + H3 on stored candidate vectors (CPU, no booking). This decides "improve or replace" for the lens.
2. H8(b) on the recorded streams (CPU). This decides if the degeneracy use needs hidden states.
3. Image build on stock llama.cpp (no GPU). This decides the patch.
4. Steering on/off through one third-party client (one GPU booking).
5. Best-of-k on write turns against k = 1 (GPU bookings; after the endpoint exists).

Items 1 to 3 are analysis and build checks. Items 4 and 5 are capability measurements, which the product direction defers until the refactor is finished.

---

## Limits of this audit

- Part 2 comes from a delegated search. I did not read each cited line again.
- I did not read pull request diffs or review comments. I read 19 issues with their comments.
- I did not open the HuggingFace data sets. Stored candidate vectors for H1 may or may not exist there or on the development server.
- I found no number for the Qwen "May 2026" steering A/B.
- The origin of the "188 live scores" is not in the repository.
- `cost_field.pt` is not in the clone, so I ran no lens model.
- The bundled statistics show C(x) val AUC 0.7322 (n = 287) and G(x) cross-validation AUC 0.7321 (n = 314). I did not find why the two numbers are so close.
- The steering file holds a direction for one layer. I did not check what llama.cpp does at the other layers under "all layers".
- Several code-comment measurements name no model or commit. I report them as the project's own notes, not as checked results.
