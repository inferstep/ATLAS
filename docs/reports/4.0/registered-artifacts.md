# Registered container images and model files

This file lists each container image and each model file that a registered document or a registered script names.
A contract test (`tests/contracts/docs/test_registered_artifacts.py`) checks every scanned document and script against this file.
Before you delete an image or a model file from a test server, check this list.
Keep each image and each model file that this list names while a registered protocol needs it.
A superseded model file leaves the development server when the work that replaces it is done. Its row stays in this list.

## Scope

The contract check scans these files:

- Every Markdown file in `docs/reports/4.0/` (other than this file).
- The Phase 0 reports: [phase0-development-split.md](../phase0-development-split.md),
  [confirmation-split.md](../confirmation-split.md),
  [p0-5-first-round.md](../p0-5-first-round.md), and
  [p0-5-prototype-acceptance.md](../p0-5-prototype-acceptance.md).
- The scripts and documentation in `scripts/eval/` (including [scripts/eval/README.md](../../../scripts/eval/README.md)) and `scripts/research/`.

## Container images

Every full image identifier, tag, and repository digest appears verbatim below.

### 1. ATLAS engine image (Gate G1, llama.cpp v1.1.1)

- Full digest: `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`
- Local and registry tags: `registered-keep/atlas-llama:2fd1b288cf52`, `ghcr.io/inferstep/atlas-llama:dev` (at commit `ec5866b3d83b50aa1fe1f64f876084a4fdfe4637`)
- Repository digests: `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`, `registered-keep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`
- Recovery: Pull by digest from GitHub Container Registry (`ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`). Keep the local `registered-keep/` tag on the server.
- Named in: [candidate-path-v1.md](candidate-path-v1.md), [gate-g1.md](gate-g1.md), [level-1-check.md](level-1-check.md), [product-masking-replay-results.md](product-masking-replay-results.md), [product-masking-screen.md](product-masking-screen.md), [python-write-replay.md](python-write-replay.md), [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md), [reasoning-loop-check-second-round.md](reasoning-loop-check-second-round.md), [verifier-step-screen.md](verifier-step-screen.md)

### 2. ATLAS engine image (conformance baseline, llama.cpp `2e97c5f9`)

- Full digest: `sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`
- Linux x86-64 manifest digest: `sha256:eaf9acc9afc34d4f371c3084290e9c7040bd5ac798d4ec5ccb4c06e908147d8e`
- Local and registry tags: `registered-keep/atlas-llama:300e0ca4b21c`
- Repository digests: `ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`, `registered-keep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`
- Recovery: Pull by digest from GitHub Container Registry (`ghcr.io/inferstep/atlas-llama@sha256:300e0ca4b21c4b4650f8a9678085629bb384d04a5893e29324f1c6e2532b98b9`). Keep the local `registered-keep/` tag on the server.
- Named in: [client-compaction.md](client-compaction.md), [engine-conformance.md](engine-conformance.md), [experiment-e1-llama-pin.md](experiment-e1-llama-pin.md)

### 3. ATLAS engine image (`sha-d6be513`, llama.cpp v1.1.1)

- Full digest: `sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`
- Local and registry tags: `ghcr.io/inferstep/atlas-llama:sha-d6be513`
- Repository digests: `ghcr.io/inferstep/atlas-llama@sha256:f312769d318848089773ca9f9a8bbd2cc33099540b00b05c61401d8d7c2373b7`
- Recovery: Pull by tag or digest from GitHub Container Registry, or rebuild from commit `d6be51376e823a389a9cfa1d61284dc535263cce` (a rebuild gives a different digest).
- Named in: [agent-slot-choice.md](agent-slot-choice.md), [agent-slot-long-prompts.md](agent-slot-long-prompts.md), [agent-slot-two-sessions.md](agent-slot-two-sessions.md), [host-prompt-cache-memory.md](host-prompt-cache-memory.md)

### 4. ATLAS sandbox runtime image (Phase 0 stock engine runtime)

- Full digest: `sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`
- Local and registry tags: `registered-keep/atlas-sandbox:8e012110c9c8`
- Repository digests: `ghcr.io/inferstep/atlas-sandbox@sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`, `registered-keep/atlas-sandbox@sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`
- Recovery: Pull by digest from GitHub Container Registry (`ghcr.io/inferstep/atlas-sandbox@sha256:8e012110c9c85e243b6765ef477802071c5a18abc781e29e20436bee8fc57aeb`). Keep the local `registered-keep/` tag on the server.
- Named in: [context-replay-session-supply.md](context-replay-session-supply.md), [prompt-cache-replay.md](prompt-cache-replay.md), [silent-reply-replay.md](silent-reply-replay.md), [verifier-bench-run.md](verifier-bench-run.md), [p0-5-first-round.md](../p0-5-first-round.md), [p0-5-prototype-acceptance.md](../p0-5-prototype-acceptance.md), [phase0-development-split.md](../phase0-development-split.md), [prompt_cache.py](../../../scripts/research/prompt_cache.py)

### 5. ATLAS sandbox image (`sha-d6be513`)

- Full digest: `sha256:01188b86bb84c39348da5f456d1dd2ae12fd659a0efbb215d6e2daa50ce109a1`
- Local and registry tags: `ghcr.io/inferstep/atlas-sandbox:sha-d6be513`
- Repository digests: `ghcr.io/inferstep/atlas-sandbox@sha256:01188b86bb84c39348da5f456d1dd2ae12fd659a0efbb215d6e2daa50ce109a1`
- Recovery: Pull by tag or digest from GitHub Container Registry, or rebuild from commit `d6be51376e823a389a9cfa1d61284dc535263cce` (a rebuild gives a different digest).
- Named in: [scratch-sandbox-review.md](scratch-sandbox-review.md)

### 6. ATLAS endpoint image (`sha-d724633`)

- Full digest: `sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac`
- Local and registry tags: `ghcr.io/inferstep/atlas-proxy:sha-d724633`
- Repository digests: `ghcr.io/inferstep/atlas-proxy@sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac`, `atlas-proxy@sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac`
- Recovery: Pull by tag or digest from GitHub Container Registry, or rebuild from commit `d724633e7b65694473747c78404d7fce66fce391` (a rebuild gives a different digest).
- Named in: [client-live-run.md](client-live-run.md)

### 7. Phase 0 client image (OpenCode 2.2.7, local build)

- Full digest: `sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`
- Local and registry tags: `phase0-client:gf258-verified` (also shown as example build tag `phase0-client:2.2.7` in [scripts/eval/README.md](../../../scripts/eval/README.md))
- Repository digests: `phase0-client@sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`
- Recovery: Needs an offline archive (`phase0-pinned-images.tar`). Do not rebuild for a registered run because a new build produces a different image ID.
- Named in: [candidate-path-v1.md](candidate-path-v1.md), [client-compaction.md](client-compaction.md), [context-replay-session-supply.md](context-replay-session-supply.md), [level-1-check.md](level-1-check.md), [product-masking-replay.md](product-masking-replay.md), [product-masking-screen.md](product-masking-screen.md), [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md), [reasoning-loop-check-second-round.md](reasoning-loop-check-second-round.md), [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-claim-test.md](verifier-claim-test.md), [verifier-step-screen.md](verifier-step-screen.md), [p0-5-first-round.md](../p0-5-first-round.md), [phase0-development-split.md](../phase0-development-split.md), [scripts/eval/README.md](../../../scripts/eval/README.md), [masking_screen.py](../../../scripts/research/masking_screen.py)

### 8. Phase 0 grader image (local pinned build)

- Full digest: `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`
- Local and registry tags: `phase0-grader:gf551-pinned`
- Repository digests: `phase0-grader@sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`
- Recovery: Needs an offline archive (`phase0-pinned-images.tar` or `pinned-grader.tar`). Do not rebuild for a registered run because a new build produces a different image ID.
- Named in: [candidate-path-v1.md](candidate-path-v1.md), [context-replay-session-supply.md](context-replay-session-supply.md), [level-1-check.md](level-1-check.md), [product-masking-screen.md](product-masking-screen.md), [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md), [reasoning-loop-check-second-round.md](reasoning-loop-check-second-round.md), [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-claim-test.md](verifier-claim-test.md), [verifier-step-screen.md](verifier-step-screen.md), [confirmation-split.md](../confirmation-split.md), [p0-5-first-round.md](../p0-5-first-round.md), [phase0-development-split.md](../phase0-development-split.md), [scripts/eval/README.md](../../../scripts/eval/README.md), [masking_screen.py](../../../scripts/research/masking_screen.py)

### 9. GLiDE CPU verifier image (local build)

- Full digest: `sha256:8ea938bb9bf3d1198db8310f6958a425315435169be80a82b26b305dd95900ad`
- Local and registry tags: `verifier-test/glide:cpu`
- Repository digests: `verifier-test/glide@sha256:8ea938bb9bf3d1198db8310f6958a425315435169be80a82b26b305dd95900ad`
- Recovery: Needs an offline archive (`verifier-test-glide-cpu.tar`). It is a local build with no registry copy.
- Named in: [verifier-bench-run.md](verifier-bench-run.md)

### 10. Upstream llama.cpp image (build 12921, commit `08dc1cea9`)

- Full digest: `sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6`
- Local and registry tags: none (referenced by digest)
- Repository digests: `ghcr.io/ggml-org/llama.cpp@sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6`
- Recovery: Pull by digest from GitHub Container Registry (`ghcr.io/ggml-org/llama.cpp@sha256:850ad22bd543f224daf57c2c33969ef2e47eb02061f6b4f5cca915b31bd4f3c6`).
- Named in: [prompt-cache-replay.md](prompt-cache-replay.md), [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-bench-run.md](verifier-bench-run.md), [verifier-claim-test.md](verifier-claim-test.md), [p0-5-first-round.md](../p0-5-first-round.md), [p0-5-prototype-acceptance.md](../p0-5-prototype-acceptance.md), [phase0-development-split.md](../phase0-development-split.md)

### 11. Upstream llama.cpp image (v1.1.0, commit `17152752`)

- Full digest: `sha256:3d2ef403d7ce545ea95f1f37c13231afe8b7f78e609f1c7a5dc098d21bc54d81`
- Local and registry tags: none (referenced by digest)
- Repository digests: `ghcr.io/ggml-org/llama.cpp@sha256:3d2ef403d7ce545ea95f1f37c13231afe8b7f78e609f1c7a5dc098d21bc54d81`
- Recovery: Pull by digest from GitHub Container Registry (`ghcr.io/ggml-org/llama.cpp@sha256:3d2ef403d7ce545ea95f1f37c13231afe8b7f78e609f1c7a5dc098d21bc54d81`).
- Named in: [experiment-e1-llama-pin.md](experiment-e1-llama-pin.md)

### 12. Upstream llama.cpp image (v1.1.1, commit `1579b025`)

- Full digest: `sha256:ff3ec44c3a57184d30690f6873b7f420261c856b52b27bb1ab9e13a7f443c7d7`
- Local and registry tags: none (referenced by digest)
- Repository digests: `ghcr.io/ggml-org/llama.cpp@sha256:ff3ec44c3a57184d30690f6873b7f420261c856b52b27bb1ab9e13a7f443c7d7`
- Recovery: Pull by digest from GitHub Container Registry (`ghcr.io/ggml-org/llama.cpp@sha256:ff3ec44c3a57184d30690f6873b7f420261c856b52b27bb1ab9e13a7f443c7d7`).
- Named in: [experiment-e1-llama-pin.md](experiment-e1-llama-pin.md)

### 13. ATLAS endpoint image (`sha-949be32`)

- Full digest: `sha256:17d54e1cedf176db1625cc47b745877e41964f6daf3d4a6e3823b70fd2886d69`
- Local and registry tags: `ghcr.io/inferstep/atlas-proxy:sha-949be32`
- Repository digests: `ghcr.io/inferstep/atlas-proxy@sha256:17d54e1cedf176db1625cc47b745877e41964f6daf3d4a6e3823b70fd2886d69`
- Recovery: Pull by tag or digest from GitHub Container Registry, or rebuild from commit `949be32def9152b0d140cd7d322fb003411e7d85` (a rebuild gives a different digest). The development server does not keep a copy.
- Named in: [installed-live-check.md](installed-live-check.md)

### 14. ATLAS engine image (`dev` on 2026-12-13)

- Full digest: `sha256:a49c17877f3cd8be11fb8a5513f367f1425323bdb8c4c5a93bff7496ded96535`
- Local and registry tags: `ghcr.io/inferstep/atlas-llama:sha-949be32` (a local tag for the run only; the registry has no such tag)
- Repository digests: `ghcr.io/inferstep/atlas-llama@sha256:a49c17877f3cd8be11fb8a5513f367f1425323bdb8c4c5a93bff7496ded96535`
- Recovery: Pull by digest from GitHub Container Registry while the registry keeps this version. The run is an acceptance record, and no registered protocol needs this image again.
- Named in: [installed-live-check.md](installed-live-check.md)

### 15. ATLAS endpoint image (nightly of 2026-12-13)

- Full digest: `sha256:3c64c8eb21d728ecf0c1adffd4c38d76289768d3624f6a913d38f330d2942991`
- Local and registry tags: `localhost/atlas-nightly/atlas-proxy:night` (a local tag of the development server; the night moves it)
- Repository digests: `ghcr.io/inferstep/atlas-proxy@sha256:3c64c8eb21d728ecf0c1adffd4c38d76289768d3624f6a913d38f330d2942991`, `atlas-proxy@sha256:3c64c8eb21d728ecf0c1adffd4c38d76289768d3624f6a913d38f330d2942991`
- Recovery: Pull by digest from GitHub Container Registry while the registry keeps this version, or rebuild from commit `0580a5978028f30411c31e066cddee8dac14a661` (a rebuild gives a different digest).
- Named in: [client-live-run.md](client-live-run.md)

### 16. Node.js image of the live client containers (`node:24-slim`)

- Full digest: `sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8` (the index of all platforms)
- Local and registry tags: `docker.io/node:24-slim`
- Repository digests: `docker.io/node:24-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8`
- Recovery: Pull by digest from Docker Hub. `scripts/client_smoke.py` pins this digest, and the development server keeps a copy for the nightly check.
- Named in: [client-live-run.md](client-live-run.md)

## Model, tokenizer, and steering files

Keep the row of each superseded file, with its repository, revision, size and SHA-256. An earlier result stays reproducible from the row: download the file at that revision and check its SHA-256.

| Artifact | Repository and revision | File | Full SHA-256 | Named in |
| --- | --- | --- | --- | --- |
| Gemma 4 12B IT Q4_K_M (early / superseded upload) | `unsloth/gemma-4-12b-it-GGUF` at `9330eeb1288166a2113c65d3890de58804ec6c89` | `gemma-4-12b-it-Q4_K_M.gguf` (7,121,860,000 bytes) | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` | [agent-slot-choice.md](agent-slot-choice.md), [agent-slot-two-sessions.md](agent-slot-two-sessions.md), [client-live-run.md](client-live-run.md), [context-replay-session-supply.md](context-replay-session-supply.md), [engine-conformance.md](engine-conformance.md), [experiment-e1-llama-pin.md](experiment-e1-llama-pin.md), [installed-live-check.md](installed-live-check.md), [level-1-check.md](level-1-check.md), [model-file-selection.md](model-file-selection.md), [product-masking-replay-results.md](product-masking-replay-results.md), [product-masking-screen.md](product-masking-screen.md), [prompt-cache-replay.md](prompt-cache-replay.md), [python-write-replay.md](python-write-replay.md), [reasoning-loop-check-gain.md](reasoning-loop-check-gain.md), [silent-reply-replay.md](silent-reply-replay.md), [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-bench-run.md](verifier-bench-run.md), [verifier-claim-test.md](verifier-claim-test.md), [verifier-reader-test.md](verifier-reader-test.md), [verifier-step-screen.md](verifier-step-screen.md), [confirmation-split.md](../confirmation-split.md), [p0-5-first-round.md](../p0-5-first-round.md), [p0-5-prototype-acceptance.md](../p0-5-prototype-acceptance.md), [phase0-development-split.md](../phase0-development-split.md) |
| Gemma 4 12B IT Q4_K_M (replacement upload) | `unsloth/gemma-4-12b-it-GGUF` at `df47e33492b5a7385349287c7b54341faaab8e0c` (also `b2f1b1f5549253e499db75d34f94acb233d8b7ca`) | `gemma-4-12b-it-Q4_K_M.gguf` (7,121,860,000 bytes); the development server no longer keeps it (removed on 2026-12-15) | `5e6cf45aecd660fc1352c3b86d0c7fc34e5d7d17db2466ed7a40d19ad9a62626` | [python-write-replay.md](python-write-replay.md), [verifier-reader-test.md](verifier-reader-test.md), [model-file-selection.md](model-file-selection.md) |
| Gemma 4 12B IT Q4_K_M (first upload) | `unsloth/gemma-4-12b-it-GGUF` at `b438359fbbc7918be647dc7956a33415c649cf66` | `gemma-4-12b-it-Q4_K_M.gguf` (7,121,859,904 bytes) | `dce682a0a125a4080217b0305a4b0af13229458b8f98c9fc3a02360b158c52da` | [model-file-selection.md](model-file-selection.md) |
| Gemma 4 12B IT Q4_K_M (fourth upload) | `unsloth/gemma-4-12b-it-GGUF` at `aa3ee13fddd43864c3656fc17220c34c395e36cc` | `gemma-4-12b-it-Q4_K_M.gguf` (7,121,860,000 bytes) | `43fec98c5102b1c446b4ddd0a9439f1db3a2e1f2e0b8cd143ce1ea619a9403d6` | [model-file-selection.md](model-file-selection.md) |
| Gemma 4 12B IT Q4_K_M (newest upload, selected for the next registered tests) | `unsloth/gemma-4-12b-it-GGUF` at `fc034cfff751157913579611efad8462ac1be606` | `gemma-4-12b-it-Q4_K_M.gguf` (7,121,861,440 bytes); on the development server at `/srv/atlas-models/gemma-4-12b-it-Q4_K_M.gguf`, the model of the nightly run (the selection report calls it `newest.gguf`) | `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42` | [agent-slot-long-prompts.md](agent-slot-long-prompts.md), [candidate-path-v1.md](candidate-path-v1.md), [client-evidence-count.md](client-evidence-count.md), [host-prompt-cache-memory.md](host-prompt-cache-memory.md), [level-1-check.md](level-1-check.md), [level-1-masking-check.md](level-1-masking-check.md), [model-file-selection.md](model-file-selection.md), [reasoning-loop-check-second-round.md](reasoning-loop-check-second-round.md), [verifier-reader-test.md](verifier-reader-test.md) |
| Qwen3.5 0.8B Q4_K_M | Not pinned by commit in the reports | `Qwen3.5-0.8B-Q4_K_M.gguf` | `bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517` | [client-compaction.md](client-compaction.md), [prompt-cache-replay.md](prompt-cache-replay.md), [silent-reply-replay.md](silent-reply-replay.md) |
| Qwen3.5 2B Q4_K_M | Not pinned by commit in the report | `Qwen3.5-2B-Q4_K_M.gguf` | `aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223` | [prompt-cache-replay.md](prompt-cache-replay.md) |
| Qwen3 14B Q4_K_M | `Qwen/Qwen3-14B-GGUF` at `530227a7d994db8eca5ab5ced2fb692b614357fd` | `Qwen3-14B-Q4_K_M.gguf` (9,001,752,960 bytes) | `500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0` | [verifier-reader-test.md](verifier-reader-test.md), [verifier_reader_test.py](../../../scripts/eval/verifier_reader_test.py) |
| Ministral 3 14B Instruct Q4_K_M | `mistralai/Ministral-3-14B-Instruct-2512-GGUF` at `74fac473c43357d7fb2671713608183cc72496d0` | `Ministral-3-14B-Instruct-2512-Q4_K_M.gguf` (8,239,593,024 bytes) | `824e0f3373e69b84f2cae46fdcb9bd1ebc6ab3bfc7acc125d818b7b8178cc613` | [verifier-reader-test.md](verifier-reader-test.md), [verifier_reader_test.py](../../../scripts/eval/verifier_reader_test.py) |
| GLiDE 0.4B verifier | `fastino/GLiDE-0.4B` at `6bda7ab91aeb36dcad6d27828a8871e548c7fc71` (`6bda7ab`) | `model-00001-of-00001.safetensors`, `readout.safetensors` | `4540aa6d168fd15b06f7d6a61c34dd45523b5a0a1a72f98f1b2a81cf60774f34` (weights), `0cb6da049081b05dc60dcf0c9f95dc4309c8849ab921f61f67f4658172b57f2a` (readout) | [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-bench-run.md](verifier-bench-run.md), [verifier-bench-result.md](verifier-bench-result.md), [verifier_bench_scores.py](../../../scripts/eval/verifier_bench_scores.py), [verifier_bench_result.py](../../../scripts/eval/verifier_bench_result.py) |
| ModernBERT-base tokenizer | `MoritzLaurer/ModernBERT-base-zeroshot-v2.0` at `d421c4545a438fd006fb43f8b981c5d908faa1e1` | `tokenizer.json` | `6c8aaa9a542084f2457eab775d4eeb51f92a70c0fd9de28d5edb0ddec3c08d30` | [verifier-reader-test.md](verifier-reader-test.md) |
| ModernBERT-large classifier | `MoritzLaurer/ModernBERT-large-zeroshot-v2.0` at `a51e07b524299e309dd2b88d48b0cfa2bd9ec598` | `model.safetensors` (791,684,972 bytes), `onnx/model_int8.onnx` (398,075,859 bytes) | `9e88e3ba0721cee770645d262f10dbe8125ed592ff349b7ba2eedaaded97230a` (`model.safetensors`), `4fcd879d3433e2fff506ac86221b4656f6a960653752ee87d087efd3a64cc128` (`onnx/model_int8.onnx`) | [verifier-research-assessment.md](verifier-research-assessment.md) |
| OpenHands critic reference (weights never downloaded) | `OpenHands/openhands-critic-4b-v1.0` at `80369c1468c5f0cad30f3cd8e9b8b7371e9d9b41` | `config.json`, `chat_template.jinja` (model weights were never downloaded) | `3b7b068023ccb70308bac0cc15bff525db60f1f0ec4f81760abbdfae58a441a2` (`config.json`), `64f85b198065d0fba2a81f37e10ed68161ce2c19a754c7100e67e0ca2ee9c326` (`chat_template.jinja`) | [verifier-bench-registration.md](verifier-bench-registration.md), [verifier-bench-run.md](verifier-bench-run.md) |
| Qwen3 4B chat template reference | `Qwen/Qwen3-4B-Instruct-2507` at `cdbee75f17c01a7cc42f958dc650907174af0554` | Chat template text only (no model weights downloaded) | Not applicable (template reference) | [verifier-bench-registration.md](verifier-bench-registration.md) |
| AST edit steering vector | Local control vector in the model folder | `ast_edit_steering.gguf` (15,712 bytes) | `fbcfd8af85980c21fd0eb7d37c5627b027008934ad6c626b99eabf6e5587bb46` | [engine-conformance.md](engine-conformance.md) |
| GloVe 6B 50d word vectors | `https://downloads.cs.stanford.edu/nlp/data/glove.6B.zip` | `glove.6B.zip` (862,182,613 bytes), `glove.6B.50d.txt` (171,350,079 bytes) | `617afb2fe6cbd085c235baf7a465b96f4112bd7f7ccb2b2cbd649fed9cbcf2fb` (`glove.6B.zip`), `d8f717f8dd4b545cb7f418ef9f3d0c3e6e68a6f48b97d32f8b7aae40cb31f96f` (`glove.6B.50d.txt`) | [context-replay-test.md](context-replay-test.md) |

## Offline archives for local builds

Three local builds have no registry copy. Private tar archives hold these images on separate storage so a server rebuild or image loss cannot destroy them.

| Archive file | Archive SHA-256 | Images inside |
| --- | --- | --- |
| `phase0-pinned-images.tar` | `b9b3f87a71e76e1fd36f2866e93307a89e4ad619977e6bfc3942bf2d8f4c0332` | `phase0-client:gf258-verified` (`sha256:8e7ea177a9205a73a0b70e4f45628d5229f7d36073e8e3dac9d3881febe913db`), `phase0-grader:gf551-pinned` (`sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`) |
| `pinned-grader.tar` | `9c6123b13b141dfce700a3b0b9d7167d5ec3f996ac776501d4fe9b9868e78809` | `phase0-grader:gf551-pinned` (`sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b`) |
| `verifier-test-glide-cpu.tar` | `d7558dca1da12a3e4a72bd2edd0988634914c3806412244e0710a2da43175316` | `verifier-test/glide:cpu` (`sha256:8ea938bb9bf3d1198db8310f6958a425315435169be80a82b26b305dd95900ad`) |

### How to restore an offline archive

1. Verify the SHA-256 checksum of the archive file against the table above:

   ```sh
   sha256sum ARCHIVE.tar
   ```

2. Load the archive into Docker (Docker must use the containerd image store so the image IDs match):

   ```sh
   docker load -i ARCHIVE.tar
   ```

3. Verify the restored image ID against this file:

   ```sh
   docker image inspect --format '{{.Id}}' IMAGE_TAG
   ```
