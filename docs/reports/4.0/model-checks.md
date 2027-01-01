# Model checks: Gemma precision replay and bare-engine delivery with Qwen

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result supports no external performance claim.

Registered on 2026-12-20, before any new model request (including setup, readiness, proof and smoke calls) and before any new classification of stored replies.
Results are appended to this page after the measurements end.
This work follows Isaac's approval of 2026-12-20 for baseline investigations and cites the private 4.0 plan by part and section only (Part 5, sections 5.5 and 5.8; Part 7, sections 7.4 and 7.8; Part 8, sections 8.2 and 8.9).
Gate G0 allowed continuation and Gate G1 passed ([Gate G1](gate-g1.md)). These checks do not decide Gate G2.

## Questions

1. **Precision.** On the 101 stored replay requests across two seeds, do the stored reasoning length, cut replies and tool-call form findings for Gemma 4 12B IT change when the same model runs from a `Q6_K` file instead of `Q4_K_M`?
2. **Model comparison.** On the 24 development tasks across three seeds, how does the bare engine deliver and what does it cost with `Qwen3.5-9B-Q6_K` from the [support matrix](../../guides/SUPPORT_MATRIX.md), compared with the default `gemma-4-12b-it-Q4_K_M`?

## Scope and exclusions

- This is a research measurement. It adds no service, product code, switch, model selection, routing, registry change, engine upgrade, endpoint arm or new mechanism.
- [ADR 0016](../../adr/0016-the-engine-is-stock-llama-cpp.md) (stock llama.cpp engine; single-model direction, no second model or router) and [ADR 0026](../../adr/0026-atlas-runs-no-code-of-the-model.md) (ATLAS runs no code of the model; the client owns tools and the workspace) stay intact.
- All earlier registrations, result pages, conclusions, thresholds and interfaces stay unchanged.
- Neither check runs any endpoint mechanism. For the current endpoint state, see the [pipeline inventory](pipeline-inventory.md).
- This work does not repeat Stage 0 ([multi-call-cost.md](multi-call-cost.md)), does not measure the chance rate or session coverage, and reads no file from the sealed confirmation split or its pool.
- Only this report, `scripts/research/model_checks.py`, the two research entries in [registered-artifacts.md](registered-artifacts.md), and the empty arm `"precision-file": {}` in `scripts/research/python_write_replay.py` change in Git. All old arms, requests, parsers and rules in `scripts/research/python_write_replay.py` stay unchanged.

## Known historical counts before registration

- **Stored Gemma `Q4_K_M` replay (`newest-file`).** Published in [model-file-selection.md](model-file-selection.md) and [form-errors-by-model-file.md](form-errors-by-model-file.md): 202 replies (101 requests from 29 tasks, seeds 1040 and 1041), 0 engine errors, 24 replies at the output limit (`finish_reason == "length"`), 18 empty replies, 6 calls at the output limit, 6 invalid calls, 0 unknown tools, 24 invalid forms (11.9 %), 129 replies with a Python write, 0 failed Python writes and 0 unmatched closing brackets. Reasoning token counts, cuts inside reasoning and absent-reasoning counts for these 202 stored replies were not computed before this registration.
- **Earlier bare-engine Level 1 rounds.** [level-1-check-results.md](level-1-check-results.md) reported 44 of 72 deliveries for bare Gemma (seeds 20 to 22), and [level-1-second-round-results.md](level-1-second-round-results.md) reported 81 of 144 deliveries (seeds 50 to 55). Both rounds used client image 7 (without ripgrep) and the older `all_tokens` budget. Those data are not pooled or used as a control here.
- **Check for an existing matched bare Gemma set.** Before registration, a read-only scan read 298 `runs.jsonl` files on the development server (174 files in folders and 124 files inside 89 record archives, 6,147 rows total). No existing bare-engine (`arm A`) set matches `phase0-development-split-v2`, client image 17 (`phase0-client:2.2.7-ripgrep`) and `--generated-token-budget`. The pending chance-rate registration runs the endpoint (`arm B`) on 36 tasks with seeds 74, 75 and 76. Therefore Check 2 runs 72 fresh matched bare Gemma controls alongside 72 bare Qwen runs.

## Pinned artifacts and readiness checks

All artifacts are listed in [registered-artifacts.md](registered-artifacts.md). Each full image digest and model file SHA-256 is verified before every engine start, and the running build, flags, context, slots, cache setting and card allocation are recorded privately.

| Artifact | Source repository and revision | File or reference | Bytes | Full digest / SHA-256 |
| --- | --- | --- | ---: | --- |
| Engine image | Stock llama.cpp v1.1.1, commit `1579b02545274244eb159d204218d8dfab37baf0` | `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` | — | `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033` |
| Control model (GGUF) | `unsloth/gemma-4-12b-it-GGUF` at `fc034cfff751157913579611efad8462ac1be606` | `gemma-4-12b-it-Q4_K_M.gguf` | 7,121,861,440 | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` |
| Precision model (GGUF) | `unsloth/gemma-4-12b-it-GGUF` at `fc034cfff751157913579611efad8462ac1be606` | `gemma-4-12b-it-Q6_K.gguf` | 9,786,022,720 | `6f394336500bb5409bd68c31aa9d75097b5e6104f6cf30c82a09a7b64df41faf` |
| Comparison model (GGUF) | `unsloth/Qwen3.5-9B-GGUF` at `3885219b6810b007914f3a7950a8d1b469d598a5` | `Qwen3.5-9B-Q6_K.gguf` | 7,458,301,152 | `91898433cf5ce0a8f45516a4cc3e9343b6e01d052d01f684309098c66a326c59` |
| Client image (image 17) | Local pinned OpenCode 2.2.7 with ripgrep | `phase0-client:2.2.7-ripgrep` | — | `sha256:4e3d993fe638d44b4413af282790ef0bf21b193e5e52827dfceb5847667a6b0d` |
| Grader image (image 8) | Local pinned eval grader | `phase0-grader:gf551-pinned` | — | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

GGUF is a file format for model weights and metadata. The registered nightly file of `gemma-4-12b-it-Q4_K_M.gguf` on the development server stays intact.
`gemma-4-12b-it-Q6_K.gguf` is chosen over 8-bit quantization because it leaves more card memory for both 32,768-token slots.

### Metadata check before Check 1

Before scoring `gemma-4-12b-it-Q6_K.gguf`, inspect its GGUF header against `gemma-4-12b-it-Q4_K_M.gguf` from the same revision `fc034cfff751157913579611efad8462ac1be606`.
Verify common source revision, tensor names and shapes, tokenizer metadata, chat template and all settings unrelated to quantization precision.
Stop Check 1 on any unexplained difference. Matching headers alone cannot prove identical source weights.

### Engine readiness conformance check before scoring each new file

Before scoring `gemma-4-12b-it-Q6_K.gguf` and before scoring `Qwen3.5-9B-Q6_K.gguf`, start the registered engine image with the registered settings below, verify full card loading (`--fit off`, `-ngl 99`, all layers on the GPU) and run:

```sh
LLAMA_URL="$ENGINE" ATLAS_MODEL_NAME=default \
  python3 -m pytest -q tests/infrastructure/test_engine_conformance.py \
  -k 'chat_tool_call or prompt_reuse_on_one_slot'
```

Require 3 passes and 0 skips (`test_chat_tool_call`, `test_streamed_chat_tool_call`, `test_prompt_reuse_on_one_slot`).
Isolate all readiness calls from scored records. On a confirmed incompatibility or failure to fit, report the failed condition and stop that check. Do not shorten context or change templates to force a pass.

## Check 1: Gemma precision replay

### Inputs and stored control

- Restore only the required members into the private temporary directory on the development server:
  - Private request list `manifest.jsonl` from the GF-1040 archive: 101 distinct requests from 29 tasks, all with streaming enabled and output limit 4,096. Required SHA-256: `262d9acd3783517576d89b1e83fdae9e8ad63d1851485c5eb953df30b2cfa044`.
  - Stored Gemma `Q4_K_M` (`newest-file`) replies and original launch record from the GF-1058 archive: 202 replies (101 requests × seeds 1040 and 1041). Required SHA-256 of the private rows file `rows.jsonl`: `bd6cc71f640ca59f4fd65e7f0b5e424ee756231fb30a9f4a061a41cb761d9cf7`.
- Use only the stored `newest-file` rows as the control. The superseded `control` arm is excluded. Generate no new `Q4_K_M` baseline replies.

### Fixed launch settings and execution order

Check 1 runs on the home development server RTX 5060 Ti 16 GB so that the replay stays on the same card as the stored `Q4_K_M` control.

| Setting | Value |
| --- | --- |
| Machine | Development server RTX 5060 Ti 16 GB |
| Engine command | `/usr/local/bin/llama-server -m /models/<file> -c 65536 -ctk f16 -ctv f16 --parallel 2 --cont-batching -ngl 99 --fit off --host 0.0.0.0 --port 8080 --flash-attn on --load-mode mmap+mlock -b 1024 -ub 1024 --slot-save-path /slots --ctx-checkpoints 8 --embeddings --pooling none --jinja` |
| Environment | `LLAMA_ARG_ALIAS=default`, `LLAMA_ARG_CACHE_RAM=0`, `CONTEXT_LENGTH=65536`, `PARALLEL_SLOTS=2`, `SLOT_SAVE_PATH=/slots` |
| Container limits | Memory limit 10 GiB (`--memory 10g --memory-swap 10g`), `--ulimit memlock=-1`, no steering vector, no API key, loopback only |
| Slots and output limit | Two slots of 32,768 tokens; stored request bodies, tools, sampling and output limit 4,096 unchanged |
| Order | Readiness check; proof (2 requests, seed 1, separate file); `--arm precision-file` with seed 1040 in manifest order; then seed 1041 in manifest order |
| Isolation | One request at a time; driver erases both slots before each call and adds only `seed`; no tool is executed |
| GPU cap | 5 GPU hours total across bookings of at most 120 minutes each (setup, readiness, proof and retries included) |

Driver commands:

```sh
python3 scripts/research/python_write_replay.py run --arm precision-file --proof \
  --manifest "$WORK/manifest.jsonl" --engine "$ENGINE" --rows "$WORK/proof-rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/python_write_replay.py run --arm precision-file --seed 1040 \
  --manifest "$WORK/manifest.jsonl" --engine "$ENGINE" --rows "$WORK/precision-rows.jsonl" --minutes "$MINUTES"
python3 scripts/research/python_write_replay.py run --arm precision-file --seed 1041 \
  --manifest "$WORK/manifest.jsonl" --engine "$ENGINE" --rows "$WORK/precision-rows.jsonl" --minutes "$MINUTES"
```

### Measures and scoring for Check 1

- **Reasoning tokens and cuts.** Use `read_stream` and `token_count` from `scripts/eval/first_turn_length.py` and `read_reply` from `scripts/eval/phase0_relay.py`, following [reasoning-budget-replay.md](reasoning-budget-replay.md):
  - `finish_reason == "length"` counts as a cut.
  - A cut with no visible text (`not content.strip()`) and no tool call counts as a cut inside reasoning.
  - Replies with empty `reasoning_content` are flagged separately as absent reasoning.
  - For a cut inside reasoning, reasoning tokens equal `completion_tokens` (when valid usage is present). Otherwise, tokenize the joined `reasoning_content` through the verified Gemma engine `/tokenize` endpoint with `add_special` false.
  - Cache the anonymous per-reply numbers privately so all tables can be recounted without a running model.
  - Report median reasoning tokens, nearest-rank 90th percentile, total reasoning tokens divided by total generated tokens (pooled reasoning share) and the count of replies with usable usage. Never replace missing usage with zero.
- **Tool-call forms.** Use `count_forms` from `scripts/research/python_write_replay.py` and the definitions of [form-errors-by-model-file.md](form-errors-by-model-file.md). Verify that the stored reference gives 202 replies, 0 engine errors, 24 cuts and 24 invalid forms; stop on disagreement. Report per-file counts and denominators plus paired changes across the 202 matched `(request, seed)` pairs for engine errors, all cuts, cuts inside reasoning, absent reasoning, replies with calls, empty replies, cut calls, invalid arguments, unknown tools and the union of invalid forms (overlapping classes counted once). Do not apply the old Python-write selection verdict.
- **Primary descriptive comparison.** Signed difference in pooled reasoning share (`Q6_K` minus `Q4_K_M`) with a paired 95 % bootstrap interval over 10,000 draws of whole tasks with replacement (seed 938, keeping all requests and seeds together within each task, sorted ranks 250 and 9,750).

## Check 2: Bare-engine model comparison (Qwen3.5-9B-Q6_K vs Gemma 4 12B IT Q4_K_M)

### Suite, seeds and run order

- **Suite.** All 24 tasks of the private development suite `phase0-development-split-v2` at commit `9f3909650952c2444dab0735cdc30e59cf4d6619`. Required `suite.json` SHA-256: `e2efcf62879ab99fdb5f7df8776779189a3daa6e5d610713c68432e2a26bedde` (matching [level-1-check.md](level-1-check.md)). No task is selected by outcome.
- **Seeds.** Seeds **77, 78 and 79** — the first three consecutive unused, unreserved seeds from 74 upward excluding 99 (seeds 74 to 76 are reserved by the pending chance-rate registration). A fresh seed scan on the development server must confirm zero existing rows with seeds 77, 78 or 79 before the first scored run.
- **Total runs.** 72 bare Gemma runs and 72 bare Qwen runs (144 scored runs total), using arm `A` (bare engine) in separate output directories (`gemma/` and `qwen/`). Neither arm is relabeled as an endpoint arm.
- **Order.** Seeds run in ascending order (77, 78, 79), and tasks run in sorted identifier order within each seed. One model is loaded on the card at a time. To balance order drift across seeds while avoiding per-task model reloads, each seed runs all 24 tasks of its first model and then all 24 tasks of its second model, alternating which model runs first by seed:
  - Seed 77: Gemma (24 tasks), then Qwen (24 tasks).
  - Seed 78: Qwen (24 tasks), then Gemma (24 tasks).
  - Seed 79: Gemma (24 tasks), then Qwen (24 tasks).

### Fixed settings and commands

Follow the Registered run rules of `scripts/eval/README.md`.

| Setting | Value |
| --- | --- |
| Harness | One clean commit of `scripts/eval/phase0.py` across all 144 runs |
| Client and grader images | Full IDs of image 17 (`phase0-client:2.2.7-ripgrep`) and image 8 (`phase0-grader:gf551-pinned`) |
| Engine | Registered llama.cpp v1.1.1 image, two slots of 32,768 tokens (`-c 65536 --parallel 2`), `f16` KV caches, batch/ubatch 1,024, 8 checkpoints, `--fit off`, `-ngl 99`, `LLAMA_ARG_CACHE_RAM=0`, steering off, alias `default`, each file's own verified `--jinja` chat template |
| Run budget | `--generated-token-budget`: short 36 calls and 13,000 generated tokens; medium 64 calls and 16,000; long 120 calls and 25,000 |
| Context and output limits | `--context-tokens 32768 --output-tokens 4096` |
| Isolation | Fresh client container and workspace per run; harness erases both engine slots before each run; client owns every tool and workspace |
| Smoke test | One unscored run with seed 99 on the first task for each model configuration (checking settings, cache clearing, usage records and grading procedure) before scoring |
| GPU cap | 22 GPU hours total (setup, readiness, proofs, smoke tests and retries included) |

Run command for each task and seed (with separate `$OUT` for `gemma` and `qwen`):

```sh
python3 scripts/eval/phase0.py "$SUITE" --arm A --seeds "$SEED" --tasks "$TASK" --out "$OUT" \
  --client-image "$CLIENT" --grader-image "$GRADER" --engine-url "$ENGINE" \
  --model default --context-tokens 32768 --output-tokens 4096 --generated-token-budget
```

Record effective sampling defaults, chat template, tokenizer metadata, slot usage and any differences from `/props` and `/v1/models` for both files.

### Machine and rental policy for Check 2

All 144 runs of Check 2 run on a single RTX 5060 Ti 16 GB machine so that Gemma and Qwen GPU times are compared on the same card.
The home card prioritizes GF-1325 and registered rounds. If a guarded Vast.ai rental (one verified on-demand RTX 5060 Ti 16 GB VM) materially shortens the critical path or frees the home card:

- Follow the host rental guard and [rented-gpu-worker-check.md](rented-gpu-worker-check.md), staying inside the shared 50-dollar cap and 3-machine limit.
- Pass the two-request proof on the rented machine and commit a dated machine amendment to this page (naming instance, host ID, card, driver, price, proof result and sanitized suite SHA-256) before the first scored run.
- Keep hidden tests, reference solutions, keys and credentials off the rented machine. Send only the sanitized development suite (packing workspaces into records as in [output-limit-test.md](output-limit-test.md)) and grade all collected work folders at home on the development server.
- Verify copied records after each timed block and destroy the rental immediately after collection or an unrecoverable stop.

### Measures and scoring for Check 2

- Validate one row per registered `(task, seed, model)` key, checking actual model file digest at every start (since both models use alias `default`).
- Use `check_settings` and `delivered` from `scripts/eval/phase0_compare.py`. A delivery requires `status == "ok"`, `grade == "pass"`, `check == "pass"`, consistent `grader_state == "PASS"`, and `messages_sent == messages`.
- Report deliveries out of 72 per model (overall, by stratum and on session scripts), paired counts (both, Gemma only, Qwen only, neither) and signed difference in percentage points (`Qwen` minus `Gemma`).
- **Primary descriptive comparison.** Signed difference in delivery rate (`Qwen` minus `Gemma`) with a paired 95 % bootstrap interval over 10,000 draws of whole tasks with replacement (seed 938, keeping all three seeds together within each task, sorted ranks 250 and 9,750).
- **Compute and cost (all runs including failures).** Record prompt tokens, cached prompt tokens, generated tokens, total calls, side calls (including title calls), wall time, non-overlapping GPU seconds (`gpu_s`), GPU seconds per 1,000 generated tokens, deliveries per GPU hour, generated tokens per delivery and GPU seconds per delivery. Show undefined rates explicitly when a denominator is zero. Flag any relative difference in GPU seconds per 1,000 generated tokens exceeding 5 % against control and investigate using stored prompt, cache and generation timings.

## Fault handling, blinding and stopping rules

- Order and caps are frozen before any model call. Grades and aggregate results stay out of view until each check closes; read only fault details during execution. Never stop early for a promising difference.
- After a booking boundary, resume only unfinished keys in registered order.
- Repeat a documented infrastructure failure (booking stop, container/harness failure, engine crash with evidence) once within the cap, following the record handling of [reasoning-loop-check-second-round.md](reasoning-loop-check-second-round.md) (keep the second row; preserve all attempts and reasons privately). A second failed attempt counts as undelivered when its measurements remain valid.
- Never retry a model error, bad reply, client exit caused by a reply or failed grade to improve a score. Count model errors as observed.
- Reject duplicate keys, settings drift or mismatched pairs. Stop the affected check on unresolved infrastructure failure, data loss, machine loss after scoring or exhausted cap, and report **No result** with the cause and remaining counts. Do not mix machines within a check.
- Both checks are independent: complete the other check even if one ends in No result, within safety and spending limits.

## Interpretation and limits

- If the paired 95 % bootstrap interval contains zero, report **no clear difference**. Otherwise describe the direction **on this sample only**.
- Separate observations, possible explanations and established causes. Make no mechanism verdict.
- **Low power.** Both checks are small (101 replay requests across 29 tasks; 24 tasks across 3 seeds), so "no clear difference" is the most probable outcome and cannot prove equality.
- **Check 1 limits.** The 101 requests come from histories preceding the first Python write on an earlier upload. A single-turn replay executes no tool, grades no completed task and does not show what a later prompt contains after a cut. Comparing a new booking against stored December 13 rows cannot isolate every conversion or host-drift effect.
- **Check 2 limits.** Switching from Gemma 4 12B IT `Q4_K_M` to `Qwen3.5-9B-Q6_K` changes model family, parameter count, quantization precision, tokenizer and chat template simultaneously. These runs compare two concrete configurations and cannot isolate a family effect, establish a model capability ceiling, show an endpoint benefit or prove equality. Equal generated-token allowances do not imply equal compute.

## Scripts and reproducible commands

Registered script digests (checked before the first model call):

| File | SHA-256 |
| --- | --- |
| `scripts/research/model_checks.py` | `30a3fbe8605aeb536ad15be0d3023aec728207a44eb59492fbdb7b255c3da478` |
| `scripts/research/python_write_replay.py` | `b51f02237eed3a8afcdf59553a3d1174e99d9c51dea92736641b801f500fbb16` |

Commands to reproduce the self-checks and all aggregate counts from private records without generating new replies:

```sh
python3 scripts/research/python_write_replay.py --self-check
python3 scripts/research/model_checks.py --self-check
python3 scripts/research/model_checks.py precision \
  --manifest "$WORK/manifest.jsonl" \
  --control-rows "$WORK/control-rows.jsonl" \
  --precision-rows "$WORK/precision-rows.jsonl" \
  --control-tokens "$WORK/control-tokens.jsonl" \
  --precision-tokens "$WORK/precision-tokens.jsonl"
python3 scripts/research/model_checks.py live \
  --gemma "$WORK/graded/gemma" \
  --qwen "$WORK/graded/qwen" \
  --seeds 77 78 79 \
  --tasks-file "$WORK/tasks.txt" \
  --qwen-first-seeds 78
```

## Amendment before the first scored run of Check 2

Added on 2026-12-20 at 22:21 UTC, before the first scored run of Check 2.
No question, seed, task, order, setting, measure, fault rule, cap or calculation line changed.

**Machine.** All 144 scored runs of Check 2 (72 Gemma `Q4_K_M` controls and 72 `Qwen3.5-9B-Q6_K` runs) run on one rented RTX 5060 Ti 16 GB machine to free the development server card for Check 1 and GF-1325.

| Property | Value |
| --- | --- |
| Machine | On-demand virtual machine of Vast.ai, instance 67019588, host id 838611, machine id 156805 |
| Card | One NVIDIA GeForce RTX 5060 Ti with 16 GB (16,311 MiB), power limit 180 W |
| Graphics driver | 580.95.05 |
| Docker, kernel, Python | 29.0.3 (`overlayfs` containerd store), 6.8.0-87-generic, 3.10.12 |
| Price | 0.1704 dollars for each hour |
| Shared rental spend before this rental | 20.81 dollars of the 50.00-dollar shared cap (0 other live instances) |

- **Rental proof.** On 2026-12-20 at 22:12 UTC, instance 67019588 passed the two-request proof of [rented-gpu-worker-check.md](rented-gpu-worker-check.md): 2 replies with 11,509 characters, 0 differences against the development server reference (`IDENTICAL`). SHA-256 of the private rows file `proof-rows-67019588.jsonl`: `6d0a7b6acb79c06931758bdaebfcf530b68c84a2cef69098d357875f0d3b219d`.
- **Timings.** Times from Check 2 compare Gemma and Qwen on this single card only. They are descriptive and are not compared with wall or GPU times from the development server.
- **Qwen readiness conformance.** On 2026-12-20 at 22:12 UTC, `Qwen3.5-9B-Q6_K.gguf` loaded on full card (`b1-1579b02`, 9,704 MiB VRAM, two 32,768-token slots, `f16` KV caches, `LLAMA_ARG_CACHE_RAM=0`, alias `default`) and passed `tests/infrastructure/test_engine_conformance.py -k 'chat_tool_call or prompt_reuse_on_one_slot'` with 3 passed and 0 skipped.
- **Sanitized suite and home grading.** Hidden tests, reference solutions and answer fields stay on the development server. Instance 67019588 receives only the sanitized 24-task development bundle, whose check script packs workspaces into private records for home grading (following [output-limit-test.md](output-limit-test.md)). SHA-256 of the sanitized suite file `suite.json`: `2a8803d504493bd6d345ee985e350f17fb9c50cc4c919fc37f5a00cd1915e3ea`.
- **Fresh seed recheck.** A recheck of unpacked `runs.jsonl` files on the development server before scoring found 0 rows with seeds 77, 78 or 79.
- **Harness commit.** All 144 scored runs use the clean commit that adds this amendment.

## Results of Check 1: Gemma precision replay

Added on 2026-12-21 at 01:17 UTC, after Check 1 closed and before Check 2 closed.
The registration text above stays unchanged. Grades and aggregate results of Check 2 were not in view when this section was written.

### Run record of Check 1

| Item | Value |
| --- | --- |
| Method commit | `cf01e0205f62ad83d64358022c55f4aba463a015` (committed 2026-12-20 at 21:43:07 UTC); the server checkout stayed on this commit |
| Machine | Development server RTX 5060 Ti 16 GB, engine build `b1-1579b02`, 12,924 MiB card memory in each booking |
| Booking 1 | 2026-12-20 21:55:30 to 23:50:56 UTC, 6,926 GPU seconds: readiness check, proof, tokens of the stored control, all of seed 1040, 25 requests of seed 1041 |
| Booking 2 | 2026-12-20 23:59:20 to 2026-12-21 01:08:39 UTC, 4,159 GPU seconds: the other 76 requests of seed 1041, tokens of the new replies |
| GPU time | 11,085 GPU seconds (3.08 GPU hours) of the 5-hour cap |
| Scored requests | 202 of 202 (101 requests × seeds 1040 and 1041) in the registered order; first request 2026-12-20 21:57:15 UTC, last request 2026-12-21 01:07:37 UTC |
| Faults | None. 0 duplicate keys, 0 missing keys, 202 replies with HTTP status 200, no repeated request |
| Private files (SHA-256) | `precision-rows.jsonl` `256555c657fc248c257acb6995673fd832ed5a14d17a1b927e70e1716055c121`; `precision-tokens.jsonl` `3c1f375b37ab2f484a2ddd42e706e8df1f5f89b897c0671c3b149b2e5a1f8ea3`; `control-tokens.jsonl` `30836fd6859d3322e54cac008502c57fe3b906c0febbe2e3b768367d396ccfd8`; `proof-rows.jsonl` `0e9533dad0db613851a46f9ccb259b3261ffc8439570869f4c226e6ad501dce2` |

- **Metadata check.** Both files come from revision `fc034cfff751157913579611efad8462ac1be606` (each file SHA-256 checked). The headers have the same 667 tensor names and shapes. 285 tensors have a different quantization type. The only different header key is `general.file_type` (15 for `Q4_K_M`, 18 for `Q6_K`). The tokenizer keys are equal, and the chat template is the same 18,924 bytes (SHA-256 `845f1ee48e39fc942fe190da9df6a1c5db229e17a96ea08966ad1c9274e73d1b`).
- **Readiness check.** On 2026-12-20 at 21:56 UTC, the `Q6_K` file passed the readiness conformance check with 3 passed and 0 skipped.
- **Proof.** The 2 proof requests (seed 1) ran from 21:56:26 to 21:56:58 UTC into their own file. No scored row comes from them.
- **Stored reference.** The calculation found the registered stored counts: 202 replies, 0 engine errors, 24 cuts and 24 invalid forms.

### Tables of Check 1

The tables come from the `precision` command of the reproduce section, run on the method commit.

| File | Replies | Usable counts | Engine errors | Cuts | Cuts in reasoning | Absent reasoning | Median reasoning | P90 reasoning | Total reasoning | Total generated | Reasoning share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma Q4_K_M (control) | 202 | 202 | 0 | 24 | 18 | 2 | 962.0 | 3889.0 | 293813 | 369505 | 79.52% |
| Gemma Q6_K (precision-file) | 202 | 202 | 0 | 19 | 16 | 4 | 907.0 | 3560.0 | 271298 | 335870 | 80.77% |

Primary comparison (`Q6_K` minus `Q4_K_M` reasoning share): +1.26 percentage points, paired 95 % task bootstrap interval [-2.35, +4.67] percentage points: **no clear difference**.

| File | Replies | Engine errors | Output limit | Cuts in reasoning | Replies with calls | Empty replies | Cut calls | Invalid arguments | Unknown tools | Invalid forms (union) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma Q4_K_M (control) | 202 | 0 | 24 | 18 | 183 | 18 | 6 | 6 | 0 | 24 |
| Gemma Q6_K (precision-file) | 202 | 0 | 19 | 16 | 179 | 16 | 3 | 3 | 0 | 19 |

Paired changes over the 202 matched `(request, seed)` pairs:

| Class | Both | Q4_K_M only | Q6_K only | Neither | Q6_K minus Q4_K_M |
| --- | ---: | ---: | ---: | ---: | ---: |
| engine_error | 0 | 0 | 0 | 202 | +0 |
| cut | 7 | 17 | 12 | 166 | -5 |
| cut_in_reasoning | 5 | 13 | 11 | 173 | -2 |
| absent_reasoning | 2 | 0 | 2 | 198 | +2 |
| has_tool_call | 167 | 16 | 12 | 7 | -4 |
| empty_reply | 5 | 13 | 11 | 173 | -2 |
| cut_call | 0 | 6 | 3 | 193 | -3 |
| invalid_call | 0 | 6 | 3 | 193 | -3 |
| unknown_tool | 0 | 0 | 0 | 202 | +0 |
| invalid_form | 7 | 17 | 12 | 166 | -5 |

| File | Calls | Prompt tokens | Cached prompt tokens | Generated tokens | Wall / GPU s | GPU s / 1k gen | Prompt ms | Generation ms | First call (UTC) | Last call (UTC) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Gemma Q4_K_M (control) | 202 | 1659464 | 0 | 369505 | 9181.878 | 24.849 | 1043114.5 | 8132553.2 | 2026-12-13T19:22:38+00:00 | 2026-12-13T22:42:27+00:00 |
| Gemma Q6_K (precision-file) | 202 | 1659464 | 0 | 335870 | 10903.192 | 32.463 | 1236091.3 | 9657656.0 | 2026-12-20T21:57:15+00:00 | 2026-12-21T01:07:37+00:00 |

Cost difference (GPU seconds for each 1,000 generated tokens, `Q6_K` against `Q4_K_M`): +30.64 %, above the 5 % flag.

### Observations, explanations and limits of Check 1

- **Observation.** On this sample, the reasoning share did not change clearly. The interval contains zero.
- **Observation.** Cuts and invalid forms went from 24 to 19, and cut calls from 6 to 3. The paired changes go in both directions (17 pairs only with `Q4_K_M`, 12 pairs only with `Q6_K`). No interval was registered for these counts, so they are descriptive only. This sample does not show an effect of precision on cuts or forms.
- **Cost flag, observation.** Generation time for each generated token went from 22.01 ms to 28.75 ms (+30.6 %). Prompt time for each prompt token went from 0.629 ms to 0.745 ms (+18.5 %) for the same 1,659,464 prompt tokens. Generation is 89 % of the time of the `Q6_K` file. Wall time outside prompt and generation is 6 to 10 seconds for each file.
- **Cost flag, possible explanation (not established).** The `Q6_K` file is 37.4 % larger, and the engine reads all weights for each generated token. This explanation fits the size of the change, but this check did not test it. The control rows come from a booking of 2026-12-13 on the same card, so a change of the host between the two dates is not excluded.
- **Limits.** The replay is one turn for each request. It runs no tool, grades no task and does not show what a later prompt contains after a cut. Equal reasoning share does not prove equal quality.

## Results of Check 2: bare-engine delivery with Qwen

Added on 2026-12-21 at 07:25 UTC, after Check 2 closed.
The registration text above stays unchanged.
Grades and aggregate results of Check 2 were not in view before the calculation below.

### Run record of Check 2

| Item | Value |
| --- | --- |
| Harness commit | `c73f4b772f99ce12fdad7eec9ade96d7c7f9b464` (the commit of the amendment), clean in all 144 scored rows |
| Machine | Instance 67019588 of the amendment, rented from 2026-12-20 21:44:32 to 2026-12-21 06:41:48 UTC (8.95 hours), about 1.53 dollars |
| Proof and readiness | Proof 22:10:23 to 22:12:11 UTC, Qwen readiness 22:12:14 to 22:12:46 UTC (see the amendment) |
| Smoke test | 22:14:43 to 22:20:31 UTC, seed 99, one task for each model, not scored: both runs ended with status `ok` |
| Block 1 | 2026-12-20 22:22:14 to 2026-12-21 00:04:30 UTC, 6,136 GPU seconds |
| Block 2 | 00:04:59 to 01:51:02 UTC, 6,363 GPU seconds |
| Block 3 | 01:51:32 to 03:34:22 UTC, 6,170 GPU seconds |
| Block 4 | 03:35:08 to 05:17:57 UTC, 6,169 GPU seconds |
| Block 5 | 05:18:51 to 06:35:02 UTC, 4,571 GPU seconds |
| GPU time | 29,897 GPU seconds (8.30 GPU hours) of the 22-hour cap, with proof, readiness and smoke test |
| Scored runs | 144 of 144 in the registered order: 72 Gemma and 72 Qwen, one row for each `(task, seed, model)` key, 0 duplicate keys, 0 missing keys. First run 2026-12-20 22:22:40 UTC, last run ended 2026-12-21 06:35:01 UTC |
| Engine starts | 7 scored starts and 2 smoke starts. Each start matched the model file SHA-256 and the engine image digest of the registration |
| Repeats | None. No run was repeated |
| Copies | The guard checked each block copy and the final copy of 2,652 files by SHA-256, then destroyed the machine |
| Home grading | All 144 rows graded on the development server, as the amendment registered (following [output-limit-test.md](output-limit-test.md)): 494 work folders, no fault |
| Private files (SHA-256) | graded `gemma/runs.jsonl` `0b90f52a5d308ce9ebb3115af3680266534e5e5aca0f19fd607d5f55c244f4e2`; graded `qwen/runs.jsonl` `38c70aa3977273ca48f786b8c545d01ee225d878455154eb3312a0dc5f2bf626`; home grading script `e9f7fbadc8a1ccf71361e64be6542c0c5e77f9871b084a8062b67809c692da45` |

- **Faults.** 6 runs ended because the client exited with status 1. No engine crashed, and no booking or container failed.
  - In 4 runs (2 Gemma, 2 Qwen), a large tool result made the next prompt 35,214 to 43,347 tokens long. The slot holds 32,768 tokens, so the engine refused the request with HTTP status 400, and the client exited.
  - In 2 Gemma runs, the client exited after replies that were cut at the output limit: one run after three cut replies, and one run after a cut summary of the client.
  - These exits come from replies, so the fault rule keeps all 6 runs as observed and undelivered, with no repeat.
- **Trial grading.** At 02:10 UTC, during the round, the home grading ran once on the 24 copied Gemma rows of block 1, as a check of the grading procedure. Only its fault count was read (none). Its output was deleted before the full grading.

**Engine settings from `/props` and `/v1/models`.** The settings were the same at each start of a model.

| Property | Gemma 4 12B IT Q4_K_M | Qwen3.5 9B Q6_K |
| --- | --- | --- |
| Parameters, file bytes reported | 11,907,350,576, 7,106,035,904 | 8,953,803,264, 7,447,332,864 |
| Vocabulary, trained context | 262,144, 262,144 | 248,320, 262,144 |
| Slots | 2 of 32,768 tokens | 2 of 32,768 tokens |
| Chat template reported by `/props` | 18,923 bytes, SHA-256 `aa3185dfc650…` (1 byte fewer than the 18,924 bytes of the file header in Check 1; the cause was not checked) | 7,816 bytes, SHA-256 `7f0e529032c2…` |
| Sampling defaults | temperature 1.0, top-k 64, top-p 0.95, min-p 0.05 | temperature 0.8, top-k 40, top-p 0.95, min-p 0.05 |
| Other sampling defaults | Equal: repeat penalty 1.0, no presence or frequency penalty, no DRY, no XTC | Equal |

- The client sent no sampling value in any request. Thus each run used the sampling defaults of the engine for its file.
- The Qwen values are equal to the general defaults of the engine. The Gemma values are not. The source of each value was not checked.
- No reply held a `<think>` tag in its answer text. The separate reasoning field is in 1,114 of 1,176 Gemma request records and in 1,032 of 1,038 Qwen request records.

### Tables of Check 2

The tables come from the `live` command of the reproduce section, run on the harness commit.

| Model | Runs | Delivered | Delivery rate | Unverified | Short | Medium | Long | Session scripts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma 4 12B IT Q4_K_M | 72 | 51 | 70.8% | 4 | 24/24 | 18/24 | 9/24 | 3/12 |
| Qwen3.5 9B Q6_K | 72 | 28 | 38.9% | 2 | 19/24 | 6/24 | 3/24 | 0/12 |

Paired delivery across 72 pairs: both 26, Gemma only 25, Qwen only 2, neither 19.

Primary comparison (Qwen minus Gemma delivery rate): -31.94 percentage points, paired 95 % task bootstrap interval [-50.00, -15.28] percentage points.
The interval does not contain zero: **Qwen3.5 9B Q6_K delivered less than Gemma 4 12B IT Q4_K_M on this sample only**.

| Model | Calls | Side calls | Cut work calls | Prompt tokens | Cached prompt tokens | Generated tokens | Wall s | GPU s | GPU s / 1k gen | Deliveries / GPU h | Gen tokens / delivery | GPU s / delivery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma 4 12B IT Q4_K_M | 1169 | 72 | 36 | 11219934 | 10155912 | 669182 | 15563.4 | 14980.3 | 22.386 | 12.256 | 13121.2 | 293.7 |
| Qwen3.5 9B Q6_K | 1034 | 90 | 4 | 9959107 | 7939833 | 688154 | 13513.7 | 12978.0 | 18.859 | 7.767 | 24576.9 | 463.5 |

| Model | Prompt ms | Generation ms | Cached share | Undelivered stops | First run (UTC) | Last run (UTC) |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Gemma 4 12B IT Q4_K_M | 928966.6 | 14016205.9 | 90.5% | client_ended: 11, infra_error: 4, token_limit: 6 | 2026-12-20T22:22:40Z | 2026-12-21T05:11:02Z |
| Qwen3.5 9B Q6_K | 782079.8 | 12177267.7 | 79.7% | client_ended: 40, infra_error: 2, token_limit: 2 | 2026-12-20T23:38:41Z | 2026-12-21T06:31:13Z |

Cost difference (GPU seconds for each 1,000 generated tokens, Qwen against Gemma): -15.75 %, above the 5 % flag.
The "Unverified" column counts the runs whose status is not `ok` or whose grade is `unverified`. Here, these are the 6 client exits of the fault list.

### Observations, explanations and limits of Check 2

- **Observation.** On this sample, Qwen delivered 28 of 72 runs and Gemma 51 of 72. The interval does not contain zero. Qwen delivered fewer runs in each stratum and on the session scripts.
- **Observation.** 40 of the 44 undelivered Qwen runs ended when the client ended the session, with no budget stop. For Gemma, this was 11 of 21. Qwen ran 14.4 calls for each run, and Gemma 16.2.
- **Cost flag, observation.** Generation time for each generated token was 17.70 ms for Qwen and 20.95 ms for Gemma (-15.5 %). Generation was 94 % of the engine time for each model. The mean prompt for each call was almost equal (9,632 and 9,598 tokens). So the flag comes from the generation time for each token, not from longer prompts. These means divide by all calls; see the [correction of 2026-12-21](#correction-of-2026-12-21).
- **Cost flag, possible explanations (not established).** Qwen has 25 % fewer parameters, and its layers differ from those of Gemma. This check did not test either explanation. Its file is 4.8 % larger, so file size alone does not explain the lower time.
- **Observation.** The cached share of prompt tokens was 79.7 % for Qwen and 90.5 % for Gemma. This check did not test a cause.
- **Observation.** Because Qwen delivered fewer runs, it used more GPU time for each delivery (463.5 seconds, against 293.7 for Gemma), although each generated token cost less.
- **Limits.** The two configurations differ in model family, parameter count, quantization, tokenizer, chat template and sampling defaults at the same time. The result compares these two configurations as they ran. It does not isolate the effect of one difference. It does not establish a limit of the Qwen model, an endpoint benefit or a result for other sampling values. All runs used one rented card, so the times compare the two models on that card only.

## Record of commit changes before the measurements

Added on 2026-12-21 at 07:25 UTC.
These facts come from the local history of the branch. No rule changed after a model request.

- **Registration.** A first registration commit `6cff99daf1a4b697d30f502f8ed14a0b18f3d49b` was made at 21:37:52 UTC on 2026-12-20. At 21:43:07 UTC, it was replaced by `cf01e0205f62ad83d64358022c55f4aba463a015`, before any model request. The order check of `model_checks.py` then checked pairs of tasks in turn. The replacement made it check the model blocks for each seed that the page already registered, and changed its self-check data. On the page, only the digest line of `model_checks.py` changed.
- **Amendment.** A first amendment commit `06458756e97e011b84dd2168f4a73513442a24a0` was made at 22:13:59 UTC with an empty page by mistake. At 22:21:02 UTC, it was replaced by `c73f4b772f99ce12fdad7eec9ade96d7c7f9b464`, which holds the full page. The scripts of the two commits are the same. The two unscored smoke runs of 22:14:43 to 22:20:31 UTC ran on a checkout of `06458756`. All 144 scored runs ran on `c73f4b77`.
- **Digest copy error.** The registered digest of `scripts/research/python_write_replay.py` reads `…4e99d9c5…`. The file at every commit of this branch, and on the server checkout, has the digest `b51f02237eed3a8afcdf59553a3d1174e19d9c51dea92736641b801f500fbb16` (`…4e19d9c5…`). The file did not change. The registration text above keeps the copy error.
- **First model requests.** The first model request of Check 1 was at 21:56:26 UTC, and the first of Check 2 at 22:10:23 UTC. Both came after the registration commit of 21:43:07 UTC. These two times are wrong; see the [correction of 2026-12-21](#correction-of-2026-12-21).

## Correction of 2026-12-21

Added on 2026-12-21, after a review of the branch.
The registration, the amendment and the result sections above stay as they were written.
Two lines above now point to this section.
No model request was made for this correction. All calculations come from the saved records.

### Changes to the script

The registered `model_checks.py` had two defects:

- **Task list.** When the `live` command had no `--tasks-file`, it took the task list from the results. If both groups lacked the same task, the command then gave a signed result. Now the command needs `--tasks-file`. It refuses a list that does not name 24 distinct tasks, and seeds other than 77, 78 and 79. A task that is missing from both groups gives "No result" and keeps the available counts. The self-check now tests this case.
- **Missing usage.** The script counted a call with no usage report as zero tokens, and did not say so. Now the report gives the number of calls with reported usage, labels the token totals as reported usage, and gives the mean prompt over the calls with usage. All calls and their elapsed time stay in the call counts and in the GPU time.

The script also counts the client exits at a token-limit stop apart from the unverified runs.

| File | SHA-256 |
| --- | --- |
| `scripts/research/model_checks.py` (registered) | `30a3fbe8605aeb536ad15be0d3023aec728207a44eb59492fbdb7b255c3da478` |
| `scripts/research/model_checks.py` (corrected) | `24b09198835ec75d8dc098e0472681c06fbc67326162fac7a3a96965b5d075c7` |

The registered run used `--tasks-file` with the 24 tasks of the suite. Thus the defect of the task list had no effect on the results above.

### Repeated calculations

On 2026-12-21, the corrected script ran the `precision` and `live` commands of the reproduce section on the saved records.

- All tables of Check 1 are equal to the tables above.
- All rows of the Check 2 tables are equal to the tables above. The corrected output adds the calls with reported usage, the mean prompt over those calls and the count of client exits at a token-limit stop.
- Without `--tasks-file`, the corrected `live` command stops with exit status 2 and gives no table.

The corrected compute table of Check 2:

| Model | Calls | Calls with reported usage | Side calls | Cut work calls | Prompt tokens (reported) | Cached prompt tokens (reported) | Generated tokens (reported) | Wall s | GPU s | GPU s / 1k gen | Deliveries / GPU h | Gen tokens / delivery | GPU s / delivery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma 4 12B IT Q4_K_M | 1169 | 1167 | 72 | 36 | 11219934 | 10155912 | 669182 | 15563.4 | 14980.3 | 22.386 | 12.256 | 13121.2 | 293.7 |
| Qwen3.5 9B Q6_K | 1034 | 1032 | 90 | 4 | 9959107 | 7939833 | 688154 | 13513.7 | 12978.0 | 18.859 | 7.767 | 24576.9 | 463.5 |

Mean prompt tokens for each call with reported usage: Gemma 9614.3 (1167 of 1169 calls), Qwen 9650.3 (1032 of 1034 calls).

- **Calls without usage.** The 2 Gemma calls and the 2 Qwen calls without usage are the 4 HTTP 400 refusals of the fault list. The engine refused each prompt before it made a reply. The rejected prompt sizes (35,214 to 43,347 tokens) come from the error replies of the engine. They are not in the prompt totals. The elapsed time of these calls (0.024 to 0.055 seconds each) is in the GPU time.
- **Mean prompt.** The cost-flag line of Check 2 gave 9,632 tokens for Qwen and 9,598 for Gemma. Those means divide by all calls. Over the calls with reported usage, the means are 9,650 for Qwen and 9,614 for Gemma. The conclusion of that line does not change: the prompts were almost equal, and the flag comes from the generation time for each token.
- **Client exits.** The 6 unverified runs are the 6 client exits of the fault list. In 3 further Gemma runs, the client also exited with status 1, at a token-limit stop. The harness correctly counted these 3 runs as budget stops: each has the status `ok` and a grade, and none was delivered. The token-limit count of Gemma (6) includes them. The delivery comparison keeps all 144 runs.

### Request times

The page gave run times and booking times, and its last line gave wrong times for the first model requests. These times come from the engine logs. Each time is the start of a request in the engine.

| Event | Time (UTC) |
| --- | --- |
| Registration commit | 2026-12-20 21:43:07 |
| First model request: readiness check of Check 1 | 2026-12-20 21:56:19 |
| Proof requests of Check 1 | 21:56:26 and 21:56:58 |
| First scored request of Check 1 | 21:57:15 |
| Last scored request of Check 1 | 2026-12-21 01:07:37 |
| First proof request on the rented machine | 2026-12-20 22:10:49 |
| Readiness requests of Qwen | 22:12:43 to 22:12:46 |
| Smoke test requests (not scored) | 22:15:10 to 22:20:19 |
| First scored request of Check 2 | 22:22:42 |
| Last scored request of Check 2 | 2026-12-21 06:34:55 |

The registration commit came before every model request. The amendment commit (22:21:02 UTC) came before the first scored request of Check 2.
A booking starts before the engine, and a run starts before its first request. Thus the booking times and the run times above are earlier than these request times.

### Findings that need narrower wording or another test

- **Check 1, reasoning share and cuts.** These findings apply only to the 101 selected histories: the requests before the first Python write of 29 tasks, on an earlier upload of the model file. The histories are not a random sample of all requests. A replay of other histories is necessary for a general statement.
- **Check 1, what follows a cut.** The replay is one turn for each request. It does not show the next prompt after a cut reply. A test of that next prompt needs another turn, for example a replay that sends the next request after each cut.
- **Check 1, cost flag.** The control rows come from 2026-12-13, and the new rows from 2026-12-20. A change of the host between the two dates is not excluded. A test with both files in one booking can separate the file from the host.
- **Check 2, delivery.** The supported wording is: on these 72 pairs of runs, with this client, this suite and these limits, `Qwen3.5-9B-Q6_K` with its engine defaults delivered fewer runs than Gemma 4 12B IT `Q4_K_M` with its engine defaults. The result is not a statement about the model family. A claim about the family needs controls for the other differences: sampling defaults (temperature 1.0 and top-k 64 against 0.8 and top-k 40), quantization, parameter count, tokenizer and chat template. Sampling is the smallest control: a rerun of the Qwen runs with matched sampling values.
- **Check 2, sessions that the client ended.** 40 of the 44 undelivered Qwen runs ended when the client ended the session. This check did not test a cause. Sampling, the chat template and the model are all possible causes.
- **Check 2, cost flag and cached share.** The page gives possible explanations, but this check did not test them. They stay hypotheses.
- **Check 2, cut work calls.** Gemma had 36 cut work calls and Qwen 4. This count applies only to these runs, with these sampling defaults and the output limit of 4,096 tokens.
