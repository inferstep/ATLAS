# ATLAS Configuration Reference

Reference for the environment variables, command-line flags, and configuration files across every ATLAS service. Hardware/runtime settings have safe defaults; model selection is explicit. Some variable groups are documented where they are used and only pointed to from here: bootstrap-only knobs (`ATLAS_BOOTSTRAP_*`, `ATLAS_REPO_URL`, `ATLAS_INSTALL_DIR`) in [SETUP.md](SETUP.md), TUI-only variables (`ATLAS_TUI_LOG`, `ATLAS_TUI_MOUSE`, `ATLAS_TUI_STARTUP_NOTE`) in [CLI.md](../reference/CLI.md)'s environment table.

---

## Quick Start

```bash
atlas init                 # selects a registry model and writes .env
atlas serve                # starts the endpoint and prints the connection data
```

For a manual/BYO install, copy `.env.example` and set `ATLAS_MODEL_FILE` and
`ATLAS_MODEL_NAME`. Compose intentionally fails when either is missing instead
of silently choosing a model family.

---

## 1. Docker Compose (.env)

These variables are read by `docker-compose.yml` and control host-side port mappings and model paths. Copy `.env.example` to `.env` to configure:

**Precedence** (highest first): process environment → `.env` file →
in-code default. An empty value in a higher layer is treated as unset
and falls through. The CLI applies this order
(`atlas/env.py`, `atlas.config_schema.resolve()`).

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_MODELS_DIR` | `./models` | Host path to directory containing GGUF model weights. `~/` at the start is your home folder. When you run Docker with `sudo`, write the full path: Compose then uses the home folder of root. |
| `ATLAS_MODEL_FILE` | **required** | Selected model filename (must exist in ATLAS_MODELS_DIR) |
| `ATLAS_MODEL_NAME` | **required** | Selected model identifier; normally the filename without `.gguf`. `.env` must set it; the V3 service and the CLI fall back to `local-model` if unset; the lens does not. |
| `ATLAS_CTX_SIZE` | `65536` | Context window size in tokens, TOTAL across all parallel slots (mapped to `CONTEXT_LENGTH` inside the llama container). Sized per model + GPU by `atlas tier fit --write`. |
| `ATLAS_PARALLEL_SLOTS` | `2` | Concurrent request slots. llama-server divides `ATLAS_CTX_SIZE` by this for per-slot context. |
| `ATLAS_KV_TYPE_K` | `f16` | KV-cache K quantization (`f16`, `q8_0`, `q4_0`). Set by `atlas tier fit --write`. |
| `ATLAS_KV_TYPE_V` | `f16` | KV-cache V quantization. Set by `atlas tier fit --write`. |
| `ATLAS_UBATCH` | `1024` | llama-server micro-batch size (`-ub`). Drives the compute-buffer VRAM cost (~ubatch × n_embd × 280 bytes) — the term that OOMs first on tight cards. Set by `atlas tier fit --write`. |
| `ATLAS_BATCH` | `1024` | llama-server logical batch size (`-b`). Must be no larger than `ATLAS_UBATCH` because self-embeddings are always enabled. Set by `atlas tier fit --write`. |
| `ATLAS_EMBED_POOLING` | `none` | Pooling mode for the self-embedding `/embedding` endpoint (`--pooling`). `--pooling` is server-global in llama.cpp, and two consumers read the endpoint: whole-text `C(x)` and the per-step PRM path, which needs per-token vectors. Only `none` serves both — per-token vectors pool down to the whole-text vector, while a pooled response cannot be unpooled. The lens pools client-side and requests `embd_normalize: -1`, so it reads the same vector under either mode. Do not let the server normalize: `C(x)` is fitted on unnormalized vectors (‖v‖≈137) and reads a flat ~0.8 for every input once they are scaled to unit norm. |
| `COMPOSE_PROFILES` | `endpoint` in `.env.example` and from `atlas init` | The Compose profiles to start. `endpoint` starts atlas-endpoint. Add `lens` for geometric-lens, for example `endpoint,lens`. With no value, atlas-endpoint does not start, and `atlas upgrade` takes the `.env` as the `.env` of a 3.1.x install ([OPERATIONS.md](OPERATIONS.md#an-upgrade-from-31x)). |
| `ATLAS_GHCR_OWNER` | `inferstep` | GHCR namespace to pull images from. Set to your own GitHub username if you've published forked images. |
| `ATLAS_IMAGE_TAG` | `latest` | Image tag to pull (`latest` for main, `dev` for the dev branch, `3.1.3` or `sha-...` for pinned releases). Registry semver tags carry no leading `v`; `atlas upgrade`/`atlas rollback` strip one if given. |
| `ATLAS_LLAMA_PORT` | `8080` | llama-server host port |
| `ATLAS_LENS_PORT` | `8099` | Geometric Lens host port |
| `ATLAS_V3_PORT` | `8070` | V3 Pipeline service host port |
| `ATLAS_CANDIDATES` | `false` | Enables V3 candidate selection in `atlas-endpoint` when set to a Go boolean true value (`true`, `1`, `t`, `T`, `TRUE`, `True`). When enabled, `atlas serve` starts and stops `v3-service` and `atlas doctor` checks `container/v3-service` and `health/v3`. |
| `ATLAS_V3_MODEL_CALLS` | `40` | Maximum number of model calls that `atlas-endpoint` allows per V3 candidate request (`0` or more). Forwarded to `atlas-endpoint` by `docker-compose.yml`. |
| `ATLAS_V3_CANDIDATES` | `6` | Maximum number of candidates that `atlas-endpoint` requests from `v3-service` (`1` or more). Forwarded to `atlas-endpoint` by `docker-compose.yml`. |
| `ATLAS_V3_REPAIRS` | `2` | Maximum number of repair passes that `atlas-endpoint` allows per V3 candidate request (`0` or more). Forwarded to `atlas-endpoint` by `docker-compose.yml`. |
| `ATLAS_LLAMA_MEM` | (unset — no limit) | Memory cap on the inference container. Unset: no limit. Set it only from a measured peak with headroom, never below the observed peak. |
| `ATLAS_LENS_MEM` | `1792m` | Memory cap on the geometric-lens container. |
| `ATLAS_V3_MEM` | `512m` | Memory cap on the v3-service container. |
| `ATLAS_PROXY_MEM` | `256m` | Memory cap on the atlas-endpoint container. |
| `ATLAS_PROXY_PORT` | `8090` | atlas-endpoint host port (coding clients and the TUI connect here) |
| `ATLAS_BACKEND` | `cuda` | Inference backend. `cuda` (NVIDIA, V3.1.0+), `rocm` (AMD, V3.1.1, x86_64 only), `vulkan` (universal fallback), `metal` (Apple Silicon hybrid: native llama-server + Docker for the rest — see [SETUP_MACOS.md](SETUP_MACOS.md)), `sycl` (Intel Arc, roadmap). Set by `atlas init`; the entrypoint scripts read this to pick per-vendor env vars. ROCm + Vulkan + Metal also require bringing up the stack with `-f deploy/compose/docker-compose.rocm.yml`, `-f deploy/compose/docker-compose.vulkan.yml`, or `-f deploy/compose/docker-compose.macos.yml` respectively (`atlas serve` selects these files from `ATLAS_BACKEND`; `atlas init` prints `atlas serve` and writes a start note into `.env`). On aarch64 hosts (DGX Spark, Snapdragon X Elite, Jetson, Pi 5) `atlas init` filters out `rocm` since AMD has no arm64 release — see [SETUP.md § arm64](SETUP.md#arm64). |
| `ATLAS_MACOS_PREFIX` | `~/.atlas/macos` | macOS Metal only. Native llama.cpp install root shared by setup, launcher, and doctor. Set this when setup used `--prefix`. |
| `ATLAS_LLAMA_HOST` | `127.0.0.1` | macOS Metal only. Bind address for the native llama-server launched by `scripts/install/atlas-llama-macos.sh`. Loopback by default; override only when access from another host is intentionally required. |
| `ATLAS_GPU_INDEX` | (unset — all GPUs visible; the ROCm/Vulkan overlay files default it to `0`) | Vendor-local index of the GPU ATLAS should use on multi-GPU hosts. Compose passes it into the llama-server container; the entrypoint maps it to `CUDA_VISIBLE_DEVICES` (NVIDIA) or the HIP/Vulkan equivalent, and skips the export when empty. `deploy/compose/docker-compose.rocm.yml` and `deploy/compose/docker-compose.vulkan.yml` pin it to `0` when unset. |
| `ATLAS_GFX_TARGET` | `gfx1100;gfx1101;gfx1102;gfx1030;gfx90a` | **ROCm only.** AMD compute target(s), semicolon-separated. Forwarded to `Dockerfile.rocm` as `AMDGPU_TARGETS` at build time. Trim to your GPU for a smaller image — see [SETUP.md § AMD GPU Targets](SETUP.md#amd-gpu-targets-dockerfilerocm). |
| `ATLAS_ROCM_TAG` | `6.4.4-complete`, pinned by digest | **ROCm only.** Base image tag for `rocm/dev-ubuntu-22.04`. Bump when you want to test a newer ROCm release. A tag you set is used as a tag, without a digest. |
| `ATLAS_UBUNTU_TAG` | `24.04`, pinned by digest | **Vulkan only.** Base image tag for the `ubuntu` build stage of `Dockerfile.vulkan` (compose build arg). A tag you set is used as a tag, without a digest. |
| `ATLAS_HSA_OVERRIDE_GFX_VERSION` | (unset) | **ROCm only.** Force a specific HSA gfx version at runtime — workaround for "officially unsupported" GPUs (e.g., older Vega) that still work with a compatible target. Example: `10.3.0` makes RDNA1 cards masquerade as RDNA2 for HIP kernel selection. |
| `ATLAS_CONFIG_SCHEMA_VERSION` | (stamped by `atlas config migrate`) | Schema-version stamp that `atlas config migrate` writes into `.env` — leave it in place. |

Docker Compose also sets inter-service URLs using Docker networking (e.g., `http://llama-server:8080`). These are fixed inside the Docker network and usually do not need to be configured by users. On macOS Metal, `deploy/compose/docker-compose.macos.yml` keeps the container-side URL at `llama-server:8080` but forwards it to the native host-side `${ATLAS_LLAMA_PORT:-8080}`, so the port can move when 8080 is already occupied.

**Runtime-tuning passthrough.** `.env.example` carries a commented "Runtime tuning" section, and compose passes each key through to the owning container with an empty default. So `ATLAS_V3_TIMEOUT` (v3-service, § 3), the candidate keys `ATLAS_CANDIDATES`, `ATLAS_V3_MODEL_CALLS`, `ATLAS_V3_CANDIDATES` and `ATLAS_V3_REPAIRS` (atlas-endpoint), and `ATLAS_GPU_INDEX` (llama-server) reach the container from `.env` without a compose edit. (`ATLAS_BACKEND` is not in the passthrough: it drives the host-side overlay choice, and the ROCm/Vulkan overlays set their own container-side value.) An empty/unset key means the in-code default applies.

**Restart policy.** Every service in `docker-compose.yml` runs with `restart: unless-stopped`, so the stack comes back up after a host reboot or a container crash without a manual `docker compose up`.

**Removed variables (`.env`).** These keys from older installs are ignored on read; `atlas config migrate` drops them, and `atlas config validate` flags each except `SQLITE_DB_PATH` (it checks only `ATLAS_` keys): `ATLAS_REGISTRY` (the model registry is in-package), `ATLAS_REDIS_MAXMEMORY` and `ATLAS_REDIS_MEM` (lens state moved from Redis to SQLite, [ADR 0007](../adr/0007-sqlite-state-store.md)), `SQLITE_DB_PATH` and `ATLAS_LENS_ONLINE_LEARNING` (the pattern cache and its SQLite store were removed; the lens keeps no state), `ATLAS_LENS_HOST_DIR`, `ATLAS_LENS_DATA_DIR` and `ATLAS_LENS_RETRAIN_MIN` (the proxy no longer collects a lens training corpus from agent use), `ATLAS_ENABLE_TRAINING` (training is always available), `ATLAS_RPG_PLANNING` (RPG planning was removed — [issue #148](https://github.com/inferstep/ATLAS/issues/148) is the record), `ATLAS_CANDIDATE_POLICY` (one rule decides which V3 candidate lands, and nothing selects another — [CANDIDATE_POLICY.md](../reference/CANDIDATE_POLICY.md)), `ATLAS_CALL_GRAPH` (the call graph always runs, for Python files), and `ATLAS_ALLOW_PICKLE_GX` (the lens loads G(x) from `gx_xgboost.json` only). The keys of the 3.x services and the K3s-side removals are listed in § 8.9.

`PARALLEL_SLOTS` and `KV_CACHE_TYPE_K/V` are accepted as fallbacks, but the
canonical `ATLAS_*` names take precedence and are what `atlas init` and
`atlas tier fit --write` write.

#### Backend-vs-Compose-override matrix

| `ATLAS_BACKEND` | Required compose invocation |
|---|---|
| `cuda` (default) | `docker compose up -d` |
| `rocm` | `docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d` |
| `vulkan` | `docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml up -d` |
| `metal` (hybrid) | `./scripts/install/atlas-llama-macos.sh` + `docker compose -f docker-compose.yml -f deploy/compose/docker-compose.macos.yml up -d` |
| `sycl` | Not yet packaged — Intel Arc users should use `vulkan` for now |

`atlas serve` starts the endpoint for a coding client with the same command for each backend, because it selects these files from `ATLAS_BACKEND` (see [Use ATLAS with a client](USE_WITH_A_CLIENT.md)). On `metal`, start the native engine first. The lines of this table start the services that `COMPOSE_PROFILES` in `.env` selects. `atlas init` writes `endpoint`. CLI-managed Compose operations also resolve the overlay from `ATLAS_BACKEND`; `atlas-bootstrap.sh` picks the Linux override automatically from its hardware probe.

### Adding your own model (drop-in / unregistered)

`atlas init` and `atlas model install <name>` only know models in the built-in
registry. To run a model that *isn't* registered (a brand-new release, a custom
quant), wire it up by hand. `atlas onboard` automates the safe parts of this and
stops at the one step only you can do (the rebuild); the manual flow is:

1. **Place the GGUF in `ATLAS_MODELS_DIR`** (default `./models`). Either drop the
   file in yourself, or fetch it with `atlas model install --url <hf-url>`
   (downloads into the models dir; no SHA pin since it's unregistered).

2. **Point `.env` at it** — set both keys:
   ```dotenv
   ATLAS_MODEL_FILE=your-model-Q4_K_M.gguf
   ATLAS_MODEL_NAME=your-model-Q4_K_M
   ```

3. **Size the runtime for this model + your GPU**:
   ```bash
   atlas tier fit          # preview: ctx / KV type / ubatch + the VRAM budget
   atlas tier fit --write  # apply to .env
   ```
   This reads the GGUF header (layer count, KV-head geometry, sliding-window
   layout) and your GPU's VRAM, and solves for the largest context that keeps
   inference **fully on-GPU**. Different models have wildly different KV
   footprints — a budget tuned for one model can OOM or silently spill to CPU
   on another. The server runs with `--fit off`, so an oversized
   config refuses to start rather than spilling. If it reports the model
   doesn't fit, it names the largest quant file size that would — see
   [TROUBLESHOOTING.md § What fits on my GPU?](TROUBLESHOOTING.md#what-fits-on-my-gpu)
   for pre-download sizing guidance.

4. **Restart inference only**: `atlas compose up -d llama-server --no-deps --force-recreate`.

5. **Confirm the engine recognizes the architecture.**
   `docker compose logs -f llama-server` — a healthy load ends in
   `server is listening`. If you instead see `error loading model: unknown
   (model) architecture '<arch>'`, your `atlas-llama` image's bundled llama.cpp
   predates that architecture and **you must rebuild the inference image**:
   ```bash
   # The image pins llama.cpp (LLAMA_CPP_REV in services/inference/Dockerfile.v31).
   # A plain rebuild uses that same pinned revision and will NOT pick up
   # newer architectures. Override the pin with a llama.cpp commit that
   # knows your model's architecture:
   docker compose build --build-arg LLAMA_CPP_REV=<sha> llama-server
   ```
   The image builds stock llama.cpp, so the build applies no patch. See
   [TROUBLESHOOTING.md § Rebuilding llama.cpp](TROUBLESHOOTING.md#rebuilding-llamacpp-new-model-architecture).

6. **Retrain the Geometric Lens for the new model.** The lens `C(x)` is
   dimension-coupled to the model's hidden size, so artifacts trained for one
   model won't load against another. `atlas lens check` reports the mismatch.
   Build the new model's *own* candidates and retrain — all through the CLI.
   Connectivity (ports, model file) resolves automatically from your
   deployment's config (`.env` on Docker, `atlas.conf` on K3s):
   ```bash
   # 1. Generate + self-label this model's solutions (hours on a large model).
   #    Results land in benchmark/results/<run-id>/v3_lcb/per_task/ (code + passed).
   atlas bench --run-id mymodel_lens --tasks 200

   # 2. Retrain C(x) on those candidates. --force overwrites existing
   #    artifacts (writes services/geometric-lens/geometric_lens/models/cost_field.pt)
   atlas lens build --force --from-results benchmark/results/mymodel_lens/v3_lcb/per_task

   # 3. ASA control vector; defaults to 75% of the loaded model's layer count
   #    Needs the research build of llama-server (NVIDIA only): Dockerfile.v31 with --build-arg HIDDEN_STATES_PATCH=1.
   atlas asa build
   ```
   (The candidate sandbox executes locally via a `python3` subprocess — only
   llama-server + geometric-lens are network dependencies. `atlas lens build`
   also writes a `provenance.json` manifest — dataset, sample counts, metrics,
   hyperparameters, per-file hashes — into every activated bundle.)

   **Per-model calibration.** The learned C(x) energy scale and G(x) score
   distribution are model-specific. `atlas lens build` therefore writes
   `model_identity.json` (the loaded model name and embedding dimension),
   `cx_normalization.json` (sigmoid midpoint/steepness derived from this
   model's PASS/FAIL energies) and `gx_thresholds.json` beside the weights.
   One model's grounded G(x) writes may cluster at 0.05, another's
   at 0.45, so a single hardcoded off-rails/regression cutoff fires for one
   model and never for another. A threshold file looks like:
   ```json
   { "off_rails": 0.15, "low": 0.30, "severe": 0.05 }
   ```
   The lens service loads it per-model and returns the values in every score
   response; the proxy uses them for its run-of-N / severe regression checks.
   `off_rails` is the per-token "stop generating" cutoff; `low` is the
   aggregate `gx_min` that counts as a low-quality write (run-of-2 → corrective);
   `severe` is the single-write cutoff that intervenes immediately. **If the
   file is absent or invalid, scores remain visible as uncalibrated telemetry
   but threshold-based intervention is disabled.** ATLAS never borrows another
   model's cutoffs. Calibrate them from the same labeled candidates used in
   step 2. The build uses the 5th, 10th, and 20th percentiles of this model's
   passing scores for `severe`, `off_rails`, and `low`, then writes
   `gx_thresholds.json`
   into `services/geometric-lens/geometric_lens/models/`. It publishes/downloads with the
   rest of the lens artifacts. (`atlas lens build` emits this file
   automatically, calibrated from the run's `pass` percentiles.)

   The Lens service also requires `model_identity.json` to match the
   model llama-server serves (its `/v1/models` id, or `ATLAS_MODEL_NAME` when
   that probe fails). Matching embedding dimensions alone are not sufficient:
   two different models can share a hidden width while having unrelated
   representation geometry. Missing or mismatched identity keeps Lens scoring
   unavailable and is surfaced by readiness and `atlas lens check`;
   the proxy refuses requests until it matches, because the lens is required.

   Do **not** reuse another model's solution set — both lens halves are
   dimension-coupled to the model: `C(x)` must learn *this* model's cost
   geometry, and `G(x)`'s PCA projection is shaped to the embedding width.
   `atlas lens build` trains both from the same samples in one run.
   After the build, restart the lens service so it loads the new artifacts:
   `docker compose restart geometric-lens`.

7. **Verify:** `atlas doctor` should come back green (lens dim now matches, model
   loads, e2e smoke passes).

> **Templating is not a per-model chore.** The chat template ships *inside* the
> GGUF and is rendered via llama-server's `--jinja` — you never hand-write one.
> For reasoning models, ATLAS sends `enable_thinking: false` and falls back to
> `reasoning_content` if a model emits its answer there, so most models work
> without any template work.

---

## 2. atlas-endpoint

The endpoint serves the OpenAI Chat Completions interface to a coding client.
The program is `services/proxy/cmd/atlas-endpoint`, and it runs in the
`atlas-proxy` image. Release 3.x ran the 3.x agent loop (atlas-proxy) in this
place. #1146 removed it from the stack. Its settings are in § 8.9.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_PROXY_HOST` | `127.0.0.1` (compose sets `0.0.0.0`) | Address to listen on |
| `ATLAS_PROXY_PORT` | `8090` | Port to listen on |
| `ATLAS_INFERENCE_URL` | `http://localhost:8080` (compose sets `http://llama-server:8080`) | llama-server address |
| `ATLAS_ENDPOINT_KEY_FILE` | `/run/atlas-secrets/endpoint-key` | File that holds the API key of the clients. `atlas serve` prints the key. |
| `ATLAS_V3_URL` | `http://localhost:8070` (compose sets `http://v3-service:8070`) | v3-service address, used only when `ATLAS_CANDIDATES` is on |

`ATLAS_SERVICE_TOKEN_FILE`, `ATLAS_PARALLEL_SLOTS` and the candidate keys of § 1
also apply. [services/proxy/README.md](../../services/proxy/README.md) lists each setting.

## 3. V3 Pipeline Service

Python HTTP service that orchestrates the V3 code generation pipeline (PlanSearch, DivSampling, Budget Forcing, PR-CoT, etc.).

### Environment Variables

Compose sets the inter-service URLs `ATLAS_INFERENCE_URL` and `ATLAS_LENS_URL`.
It also still sets `ATLAS_SANDBOX_URL`, but no sandbox service runs (#1146).
This table lists only vars unique to the V3 service.

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_V3_PORT` | `8070` | Port to listen on |
| `ATLAS_V3_TIMEOUT` | `300` | Wall-clock cap (seconds) of one V3 call; `0` disables the cap. The service reads it for the refinement budget gate. |
| `ATLAS_MODEL_NAME` | `local-model` | Neutral fallback request identifier; deployments pass the selected model explicitly |
| `ATLAS_PLAN_THINKING` | `0` | Enable template-level reasoning during V3 plan generation for models that support it. `0` keeps planner `max_tokens=2048`; `1` raises it to `8192` so reasoning does not consume the plan JSON budget. |
| `ATLAS_V3_TELEMETRY_DIR` | `/data/telemetry` | Container-side directory for live-pipeline stage telemetry: the same per-stage `*.jsonl` files the bench runner writes (`plan_search_events.jsonl`, `pr_cot_events.jsonl`, …) plus one `pipeline_summary.jsonl` line per task (task id, phases run with outcome and duration, stage records, veto events, final `phase_solved`). Compose mounts the `v3-telemetry` named volume at the default path so lines survive container restarts. Set `0`/`off`/`none` to disable. Fail-soft: an unwritable directory disables telemetry and never affects generation. |
| `ATLAS_V3_MAX_INFLIGHT` | `ATLAS_PARALLEL_SLOTS`, else `PARALLEL_SLOTS`, else `4` | How many generations may be in flight against llama-server at once. `1` runs them one at a time. Compose and the K3s template give V3 the same slot count as llama-server. `docker-compose.yml` does not forward this setting itself, so setting it in `.env` does nothing. |
| `ATLAS_V3_CAPTURE_POOL` | unset (off) | For benchmarks. Absolute path of an append-only JSONL file that records each candidate and its evaluation. See [CANDIDATE_POLICY.md](../reference/CANDIDATE_POLICY.md). |
| `ATLAS_LENS_SCORING_CAPACITY_TOKENS` | unset (off) | For a frozen diagnostic. The qualified embedding capacity, in tokens. With this and the margin set, V3 counts each candidate's tokens before the lens scores it, and a candidate over capacity minus margin stays unscored. Set both or neither: one alone, or a bad value, leaves every candidate unscored. |
| `ATLAS_LENS_SCORING_MARGIN_TOKENS` | unset (off) | The safety margin taken off that capacity. It must be smaller than the capacity. |

Compose does not pass these four to V3, so a value in `.env` does not reach it. They apply to a service run by hand, or through a compose override.

### Internal Constants

| Setting | Value | Description |
|---------|-------|-------------|
| BASE_TEMPERATURE | 0.6 | Default V3 generation temperature (per-service) |
| DIVERSITY_TEMPERATURE | 0.8 | Temperature for diverse candidate sampling |
| MAX_TOKENS | 8,192 | Max output tokens per generation call |
| PlanSearch plans | 3 (max 7) | Number of structural plans generated |
| DivSampling perturbations | 12 | 4 roles + 4 instructions + 4 styles |
| Budget Forcing tiers | 5 | nothink (0), light (1024), standard (2048), hard (4096), extreme (8192) |
| PR-CoT perspectives | 4 | logical_consistency, information_completeness, biases, alternative_solutions |
| PR-CoT max rounds | 3 | Maximum repair attempts |
| Refinement max iterations | 2 | Maximum refinement cycles |
| Refinement time budget | 120s | Maximum time for refinement loop |
| Constraint min cosine distance | 0.15 | Prevents hypothesis repetition |

---

## 4. Geometric Lens

Python FastAPI service for C(x)/G(x) scoring (`/internal/lens/*`). Every route it serves is internal to the stack; its callers are the proxy, v3-service, the benchmark runner (`atlas.bench`) and `atlas doctor`.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GEOMETRIC_LENS_ENABLED` | — | Removed. The lens has no off switch: ATLAS requires it ([ADR 0011](../adr/0011-the-lens-is-required.md)). The service ignores the variable. |
| `LLAMA_URL` | `http://llama-server:8080` | llama-server endpoint. Read by `config.py:LlamaConfig` and also by `embedding_extractor.py` as the embedding source. |
| `LLAMA_EMBED_URL` | (falls back to `LLAMA_URL`) | Dedicated embedding endpoint. Use this if you have a separate embedding server; otherwise embeddings reuse the LLAMA_URL host. |
| `LLAMA_EMBED_CAPACITY_TOKENS` | (unset) | The embedding server's physical batch (`-ub`): the longest input one Lens score can be computed from. Docker Compose sets it from `ATLAS_UBATCH`, the value llama-server runs with, so `/health` reports the capacity before any request is refused; a refusal's own count replaces it. Information only. An input past the capacity is reported `unscored` (typed, with the server's counts), never truncated or split; see [ADR 0010](../adr/0010-lens-capacity-boundary-is-typed.md). Values that are not positive integers are ignored. |

### Scoring Model Parameters

| Parameter | Value | Description |
|-----------|-------|-------------|
| C(x) sigmoid midpoint | Per model | `cx_normalization.json`; energy value mapping to 0.5 |
| C(x) sigmoid steepness | Per model | `cx_normalization.json`; derived from PASS/FAIL separation |
| G(x) `low` threshold | Per model | `gx_thresholds.json`; separates likely-correct from uncertain |
| G(x) `severe` threshold | Per model | `gx_thresholds.json`; below this is likely incorrect |

Missing or invalid calibration never falls back to another model's values.
C(x) reports a neutral normalized score and G(x) reports `uncalibrated`;
threshold-based intervention remains disabled while raw telemetry stays visible.

---

## 5. Shared settings

These settings apply to more than one service. Release 3.x also ran a sandbox
service for code execution. #1146 removed it from the stack, and its settings
are in § 8.9. The program `services/sandbox` stays for its own tests.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_PROXY_UID` / `ATLAS_PROXY_GID` | `1000` | Runtime uid/gid of the llama-server, atlas-endpoint, V3 and lens containers (root after a bootstrap from a root login). All four read the service token, which `atlas init` and the bootstrap make readable for the invoking user only. `atlas init` and the bootstrap write the invoking user's ids. |
| `ATLAS_VIDEO_GID` / `ATLAS_RENDER_GID` | `video` / `render` | The host's group numbers for the ROCm and Vulkan overlays' `group_add`. A name resolves in the image, whose numbers need not match the host's device nodes. `atlas init` and the bootstrap write the numbers; an install made before them gets them from `atlas init --reconfigure`. |
| `ATLAS_LLAMA_USER` | `0:0` | uid:gid of llama-server in the ROCm and Vulkan overlays. `atlas init` and a first bootstrap write the installing user's. A `.env` from before 4.0.0 has none, so llama-server stays root there and keeps the GPU until `atlas init --reconfigure`. |
| `ATLAS_SERVICE_TOKEN_FILE` | `/run/atlas-secrets/service-token` (containers) / `service-token` in the folder of `ATLAS_SECRETS_DIR` (host) | Path to the per-installation internal-auth token. Generated by `atlas init` (0600); mounted read-only into every Docker Compose service. Present => the services require `Authorization: Bearer <token>` on every route except their probes (`/health`; also `/ready` on the lens) and clients inject it automatically. Absent => auth disabled (pre-token behavior; doctor warns). The K3s templates do not mount the token, so internal auth is disabled on K3s (doctor warns there too). Rotate with `atlas init --rotate-token`, then restart with `atlas compose --profile endpoint restart`. On macOS with the native engine, also stop it with Ctrl-C and start it again with `./scripts/install/atlas-llama-macos.sh`. A shell value of `ATLAS_SERVICE_TOKEN_FILE` must name this file, or be unset. The token value itself never goes in `.env`, argv, or logs. |
| `ATLAS_SECRETS_DIR` | `./secrets` | Host dir mounted read-only at `/run/atlas-secrets` in every service (holds `service-token` and the client key `endpoint-key`). The `atlas` commands and the macOS engine launcher use the same folder. A value in the shell wins over `.env`. When you run `sudo docker compose` yourself, set the full path in `.env`: `sudo` uses the home folder of root and drops the value of the shell. Start the path with `/`, `./`, `../`, `~/` or `$HOME/`. A relative path starts at the installation directory. The `atlas` commands and the macOS launcher expand a variable of the shell in a `.env` value, as Compose does. An unset variable, `${VAR:-default}` and a name that only `.env` sets stay as written. `atlas init --reconfigure` keeps the value of `.env`. |
| `ATLAS_LOG_FORMAT` | `line` | `json` emits one structured JSON object per log line (ts, level, service, request_id, invocation_id, msg) across v3/lens. On v3-service `invocation_id` names the single `/v3/generate` or `/v3/plan` call the record belongs to: one request id can cover several invocations (the planner and the generation pipeline share it, and a plan revision adds another), so joining a log line to a specific pipeline run needs both. PlanSearch's worker threads carry both identities explicitly, since a thread inherits neither; `line` is the human-readable default. Both pass through the private-value filter. Compose forwards it from `.env` to v3-service and geometric-lens; `atlas config validate` recognizes the key. |
| `ATLAS_SANDBOX_NET_INTERNAL` | `false` | Set `true` to make the network `sandbox-net` internal. v3-service and geometric-lens are on it, and they lose all egress. Another item removes the network with the V3 sandbox calls (#1146). |

---

## 6. llama-server

C++ inference server (llama.cpp) with CUDA GPU acceleration and grammar-constrained JSON output.

Both Docker Compose and K3s use the same image with the same entrypoint (`services/inference/entrypoint-v3.1.sh`), so the flag set is identical. The only differences are which env vars feed the entrypoint and what default value each deployment passes for them.

### Entrypoint env vars (read by `entrypoint-v3.1.sh`)

| Env var | Docker default | K3s default | Description |
|---------|----------------|-------------|-------------|
| `MODEL_PATH` | `/models/${ATLAS_MODEL_FILE}` | `/models/${ATLAS_MAIN_MODEL}` | GGUF path inside the container |
| `PORT` | `8080` | `${ATLAS_LLAMA_PORT}` (defaults to `8080`) | Listen port |
| `CONTEXT_LENGTH` | `${ATLAS_CTX_SIZE:-65536}` | `${ATLAS_CONTEXT_LENGTH}` (atlas.conf default `16384`) | Context window in tokens, TOTAL across all slots. Size per model + GPU with `atlas tier fit --write`. When the env var is entirely absent (running the entrypoint outside compose/K3s), the script's own fallback is `163840`. |
| `PARALLEL_SLOTS` | `${ATLAS_PARALLEL_SLOTS:-${PARALLEL_SLOTS:-2}}` (compose default `2`) | `${ATLAS_PARALLEL_SLOTS}` (atlas.conf default `1`) | Concurrent request slots. Compose defaults to `2`: with two or more slots, the endpoint gives each session its own slot, and a title call uses the least recently used slot ([measurement](../reports/4.0/session-slots.md)). `/demo` with V3 fan-out (3 parallel PlanSearch candidates beside a base-agent session) can use 4 slots: run `atlas tier fit --slots 4 --write`. The nested name is a `.env` fallback. |
| `KV_CACHE_TYPE_K` | `${ATLAS_KV_TYPE_K:-${KV_CACHE_TYPE_K:-f16}}` | `f16` (entrypoint default) | KV cache key quantization (`f16`, `q8_0`, `q4_0`). Set by `atlas tier fit --write`; the nested name is a fallback. |
| `KV_CACHE_TYPE_V` | `${ATLAS_KV_TYPE_V:-${KV_CACHE_TYPE_V:-f16}}` | `f16` (entrypoint default) | KV cache value quantization. Set by `atlas tier fit --write`; the nested name is a fallback. |
| `UBATCH_SIZE` | `${ATLAS_UBATCH:-1024}` | `1024` (entrypoint default) | Micro-batch size (`-ub`). Drives the compute-buffer VRAM cost (~ubatch × n_embd × 280 bytes). Set by `atlas tier fit --write`. |
| `BATCH_SIZE` | `${ATLAS_BATCH:-1024}` | `1024` (entrypoint default) | Logical batch size (`-b`). Normalized to `UBATCH_SIZE` when larger because self-embeddings require `n_batch <= n_ubatch`. Set by `atlas tier fit --write`. |
| `SLOT_SAVE_PATH` | `/tmp/slots` | `/tmp/slots` | Slot-save directory used by `/slots/0?action=save` |
| `LLAMA_ARG_CACHE_RAM` | `0` (entrypoint default) | `0` (entrypoint default) | Limit in MiB of the host prompt cache: copies of earlier prompts that the engine keeps in host memory. `0` turns the cache off. The engine default is `8192`. The entrypoint keeps a value that the container environment already has; Compose does not pass one from `.env`. See the memory note below the flag table before you set a limit. |
| `ATLAS_CONTROL_VECTOR` | `/models/ast_edit_steering.gguf` | same | ASA control-vector path (requires matching `.model` marker). Compose forwards it from `.env`, like the three knobs below; an empty value keeps the entrypoint default. |
| `ATLAS_CONTROL_VECTOR_SCALE` | `0.5` | same | Scale applied to the control vector |
| `ATLAS_CONTROL_VECTOR_LAYER_RANGE` | (unset → all layers) | same | Optional layer restriction — two space-separated integers, e.g. `"24 30"`, passed to `--control-vector-layer-range` |
| `ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED` | `0` | same | Emergency opt-out of the `.model` marker gate. Setting `1` can apply an incompatible vector and is not recommended. |
| `ATLAS_GPU_INDEX` | (unset → all GPUs visible) | — | GPU selection on multi-GPU hosts. Mapped to `CUDA_VISIBLE_DEVICES` (or the HIP/Vulkan equivalent); the export is skipped when empty. |

### Effective llama-server flags

The entrypoint always launches with this flag set (regardless of deployment mode):

| Flag | Value | Description |
|------|-------|-------------|
| `-m` | `$MODEL_PATH` | Model path |
| `-c` | `$CONTEXT_LENGTH` | Context window |
| `-ctk` / `-ctv` | `$KV_CACHE_TYPE_K` / `_V` | KV cache quantization (default `f16` / `f16`) |
| `--parallel` | `$PARALLEL_SLOTS` | Concurrent request slots |
| `--cont-batching` | — | Continuous batching |
| `-ngl` | `99` | Offload all GPU layers |
| `--fit off` | — | Refuse to start if the model + KV + compute buffers don't fit in VRAM (instead of silently demoting layers to CPU). Size the budget with `atlas tier fit --write`. |
| `--host` | `0.0.0.0` | Listen on all interfaces |
| `--port` | `$PORT` | Listen port |
| `--flash-attn` | `on` | Flash attention |
| `--load-mode mmap+mlock` | — | Map the model file and lock it in RAM (prevents swapping). llama.cpp v1.1.1 removed `--mlock`; this is the same behavior |
| `-b` / `-ub` | `$BATCH_SIZE` / `$UBATCH_SIZE` | Batch / micro-batch size (defaults `1024` / `1024`; batch cannot exceed micro-batch while embeddings are enabled) |
| `--slot-save-path` | `$SLOT_SAVE_PATH` | Where llama-server persists slot state |
| `--ctx-checkpoints` | `8` | Keep at most eight context checkpoints for each slot, so the engine reuses a shared prompt start when only the end changes. Checkpoints use host memory, not VRAM: see the note below the table. |
| `--embeddings` | — | Enable self-embedding endpoint (lens C(x)/G(x) needs this) |
| `--jinja` | — | Jinja chat-template support |
| `--control-vector-scaled` | `$ATLAS_CONTROL_VECTOR:$ATLAS_CONTROL_VECTOR_SCALE` | Added only when the vector exists and its `.model` marker matches the selected model |
| `--pooling` | `$ATLAS_EMBED_POOLING` | Embedding pooling (Docker default `none`; the K3s template sets `mean`) |
| `--api-key-file` | `$ATLAS_SERVICE_TOKEN_FILE` | Added only when the token file is present and not empty |

Context checkpoints use host memory for each slot. Measured with two slots of 32,768 tokens: one checkpoint used at most 320 MiB,
and the engine held 2,625 to 3,917 MiB of host memory at the end of a ten-session replay, beside 1,295 MiB with no checkpoints.
That replay ran with the host prompt cache off.
The process peak was 7,203 MiB, which the model load also causes with checkpoints off
([measurement](../reports/4.0/prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget)).
Other slot counts and slot sizes are not measured. As an estimate only, plan for the slot count x 8 x the size of one checkpoint;
a larger slot can make a larger checkpoint. If you set `ATLAS_LLAMA_MEM`, include this memory.

The host prompt cache is a second store in host memory. When a slot changes to another prompt, the engine copies the old prompt and its checkpoints there.
The launchers turn it off with `LLAMA_ARG_CACHE_RAM=0`. With this setting and two slots of 32,768 tokens, the engine held at most 2,556 MiB
after the model load, in a load of eight sessions ([measurement](../reports/4.0/host-prompt-cache-memory.md)). Each slot then held two checkpoints at most.
With the engine default of 8192 MiB, the engine held 9,673 MiB and did not fit in a container of 9 GiB.
With the cache off, a session that returns to a slot after another session processes its prompt again: 17.5 seconds at the median for about 26,000 tokens, beside 1.8 seconds from the cache.
Four slots and a Mac are not measured.

Prompt caching stays enabled so each turn of a session reuses its encoded prefix.
An erase of a slot does not remove a copy in the host prompt cache. With the shipped value of `0`, no such copy exists.

> **Note:** The Docker entrypoint and the K3s entrypoint are the same script. The practical knobs that diverge are `CONTEXT_LENGTH` (Docker defaults `65536` via `ATLAS_CTX_SIZE`; K3s defaults `16384` via `ATLAS_CONTEXT_LENGTH`), `PARALLEL_SLOTS` (Docker compose defaults `2` via `ATLAS_PARALLEL_SLOTS`, so that each of two sessions has its own slot and keeps its cache ([measurement](../reports/4.0/session-slots.md)); `/demo` with V3 fan-out can use 4 slots with `atlas tier fit --slots 4 --write`; K3s defaults `1` via `atlas.conf`) and `ATLAS_EMBED_POOLING` (Docker `none`; the K3s template pins `mean`). The runtime-sizing keys (`ATLAS_KV_TYPE_K/V`, `ATLAS_UBATCH`, `ATLAS_BATCH`) are compose-only; on K3s the entrypoint defaults apply unless set in the deployment manifest.

---

## 7. Python CLI

The standalone Python CLI (`pip install -e . && atlas`) reads these variables. Service URLs resolve in order: explicit URL env var → the corresponding `ATLAS_*_PORT` key (shell env, then the checkout's Docker `.env`) → built-in default — so on a Docker install with non-default ports, bare `atlas` commands work without any `ATLAS_*_URL` exports.

The inter-service URLs (`ATLAS_INFERENCE_URL`, `ATLAS_LENS_URL`,
`ATLAS_V3_URL`) use the port-fallback chain described above. This table lists only vars unique to the
CLI. TUI-only variables (`ATLAS_TUI_LOG`, `ATLAS_TUI_MOUSE`,
`ATLAS_TUI_STARTUP_NOTE`) are documented in [CLI.md](../reference/CLI.md)'s environment
table; bootstrap-only knobs (`ATLAS_BOOTSTRAP_*` and friends) in
[SETUP.md](SETUP.md).

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_PROXY_URL` | `http://localhost:${ATLAS_PROXY_PORT:-8090}` | atlas-endpoint address (used by `atlas doctor` and honored by the TUI as its `--proxy` default) |
| `ATLAS_RAG_URL` | (unset) | Deprecated spelling of `ATLAS_LENS_URL`, still honoured by `atlas/client.py` so an existing `.env` keeps working. `ATLAS_LENS_URL` takes precedence. Prefer `ATLAS_LENS_URL`. |
| `ATLAS_MODELS_DIR` | `./models` | Host directory holding GGUF model files (used by `atlas doctor` and `atlas model`). |
| `ATLAS_MODEL_FILE` | **required** | Selected model filename inside `ATLAS_MODELS_DIR`. |
| `ATLAS_LENS_MODELS` | `./services/geometric-lens/geometric_lens/models` | Host path that maps to the lens's weight directory. Used by `atlas doctor` so it checks the same directory Docker bind-mounts into the lens container. |
| `ATLAS_MODEL_NAME` | `local-model` | Neutral fallback request identifier; normal installs set the selected model |
| `HF_TOKEN` | (unset) | HuggingFace write token used by `atlas lens publish` / `atlas asa publish` for artifact upload. Get one at https://huggingface.co/settings/tokens (scope: write). `HUGGINGFACE_HUB_TOKEN` and `HUGGING_FACE_HUB_TOKEN` are also honored. Full walkthrough: [PUBLISHING.md](../project/PUBLISHING.md). |
| `ATLAS_BACKEND` | `cuda` (default) / `rocm` / `vulkan` / `metal` | Which llama-server build dispatch path is active. Written by `atlas init` based on GPU vendor (or `--backend vulkan` override). The entrypoint reads this to pick vendor-specific runtime flags. `vulkan` is the universal fallback: it covers AMD/Intel/Snapdragon/CPU with one image, but not a Mac. `metal` is the macOS hybrid (native llama-server + Docker for the rest, [SETUP_MACOS.md](SETUP_MACOS.md)). See [SETUP.md § Vulkan](SETUP.md). |
| `ATLAS_VK_DEVICE_SELECT` | (unset → first Vulkan ICD enumerated) | Vulkan-only: forwarded to `MESA_VK_DEVICE_SELECT` to pin a specific physical device when multiple ICDs are visible (e.g., dGPU + iGPU, two Intel Arc cards). Format: `"vendorID:deviceID"` (hex) or a device-name substring. Use `GGML_VK_VISIBLE_DEVICES` (numeric index) instead when the Mesa selector isn't granular enough. |
| `ATLAS_GPU_VENDOR` | (auto-detected) | Process-env override read by `atlas init` / `atlas tier` on multi-vendor hosts: `nvidia`, `amd`, `apple`, `intel`. Auto-detect picks the largest-VRAM GPU. Not read from `.env`. |
| `ATLAS_UPSTREAM_REPO` | `inferstep/ATLAS` | GitHub repo that `atlas lens publish` / `atlas publish` open the registry PR against. Override to target a fork. |
| `ATLAS_PARALLEL_TASKS` | `4` (worker count) | Benchmark runner: number of tasks `atlas.bench.v3_runner` processes concurrently when `ATLAS_LLM_PARALLEL=1` (default `4`; otherwise tasks run one at a time; the runner's per-call timeout scaler reads the same var with default `1`). `atlas bench` pins it to `1` — the safe setting for any model; export a higher value only when driving `atlas.bench.v3_runner` directly on hardware that can take it. |
| `ATLAS_LLM_PARALLEL` | `0` | Benchmark runner: set `1` to allow concurrent llama-server calls instead of serialized generation. |
| `ATLAS_API_KEY` | (unset) | The client key of the endpoint, which `atlas key` prints. `atlas chat` reads it, and runs `atlas key` when it is not set. The TUI reads it and does not start without it. |
| `ATLAS_UPGRADE_PULL_TIMEOUT` | `3600` | Timeout (seconds) `atlas upgrade` allows for pulling the target images before the staged upgrade aborts and restores the previous release. |
| `ATLAS_UPGRADE_SKIP_VERIFY` | (unset) | Set `1` to skip the keyless cosign signature verification `atlas upgrade` and `atlas rollback` run on each target image before applying (skipped, with a note, when `cosign` is not installed). |

The CLI sends no generation parameters of its own; interactive generation runs through the endpoint (§ 2). The CLI and the endpoint send no stop sequences (the V3 service stops on four newlines) — llama-server applies the GGUF's own chat template (`--jinja`).

---

## 8. K3s Configuration (atlas.conf)

For K3s deployment only. Copy `atlas.conf.example` to `atlas.conf` and edit. The install pipeline reads this file, renders `deploy/k3s/*.yaml.tmpl` via `envsubst`, and applies the resulting manifests in `manifests/*.yaml`.

> **Note:** `atlas.conf` is only used by K3s deployment scripts. Docker Compose uses `.env` instead. The two files configure different deployment targets and should not be mixed.

> Every variable below is consumed by at least one of: the install/uninstall scripts, the K3s manifest templates, or the benchmark ablation runner (`atlas.bench.v3_runner`). Vars an older `atlas.conf` sets that aren't listed here are ignored (see § 8.9).

### 8.1 Cluster & Network

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_NAMESPACE` | `atlas` | Kubernetes namespace for every ATLAS pod / service / PVC |
| `ATLAS_NODE_IP` | `auto` | Node IP for NodePort URL output. `auto` runs `ip` then `hostname -I` then `hostname -i`. |
| `ATLAS_KUBECONFIG` | `/etc/rancher/k3s/k3s.yaml` | Path to kubeconfig the install scripts use. Leave `auto` to inherit from environment. |
| `ATLAS_PROXY_NODEPORT` | `30080` | atlas-endpoint external port. Give this port to a coding client: the base URL is `http://<node address>:30080/v1`. |
| `ATLAS_LENS_NODEPORT` | `31144` | geometric-lens external port |
| `ATLAS_LLAMA_NODEPORT` | `32735` | llama-server external port |
| `ATLAS_V3_NODEPORT` | `30070` | v3-service external port. The template exposes it on NodePort `30070` by default (debug access to `/v3/*`); delete the `type: NodePort` / `nodePort:` lines in `deploy/k3s/v3-service-deployment.yaml.tmpl` to make the service cluster-internal. |
| `ATLAS_LLAMA_PORT` | `8080` | llama-server internal port (matches Dockerfile EXPOSE) |
| `ATLAS_LENS_PORT` | `8099` | geometric-lens internal port |
| `ATLAS_V3_PORT` | `8070` | v3-service internal port |
| `ATLAS_PROXY_PORT` | `8090` | atlas-endpoint internal port |

### 8.2 Storage paths

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_MODELS_DIR` | `/opt/atlas/models` | GGUF model files. Mounted into llama-server at `/models` (read-only) via `hostPath` in `deploy/k3s/llama-deployment.yaml.tmpl`. |
| `ATLAS_PROJECTS_DIR` | `/opt/atlas/data/projects` | The project folder of the 3.x services. No K3s template mounts it since #1146. `uninstall.sh --data` removes this folder too, also when it is not inside `ATLAS_DATA_DIR`; the script lists it with its path before it asks. |
| `ATLAS_DATA_DIR` | `/opt/atlas/data` | Parent of `ATLAS_PROJECTS_DIR`. atlas-endpoint keeps its sessions in the session folder `$ATLAS_DATA_DIR/endpoint`, which the installer makes for the user 1001 with mode 0700. Printed at install time; `uninstall.sh` removes it when `--data` is set, and refuses to run with `--data` when this setting or `ATLAS_PROJECTS_DIR` is empty, is not a full path, or names the root folder, your home folder or a folder that holds this repository. Only its session folder is mounted, in atlas-endpoint. |

### 8.3 Model & Inference

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_MAIN_MODEL` | **required** | Main GGUF filename. Becomes `MODEL_PATH=/models/<name>` inside the container. |
| `ATLAS_DRAFT_MODEL` | (unset) | Draft model for speculative decoding. **Deliberately inert** — see `ATLAS_ENABLE_SPECULATIVE`. |
| `ATLAS_CONTEXT_LENGTH` | `16384` | Context window in tokens, TOTAL across all slots (llama-server divides it by `ATLAS_PARALLEL_SLOTS`; at the default `1` slot, total = per-slot). Size it for the model and GPU with `atlas tier fit`; a larger window needs more KV-cache memory. |
| `ATLAS_PARALLEL_SLOTS` | `1` | Concurrent KV slots. `1` is `atlas.conf.example`'s conservative default; size it with `atlas tier fit`. V3 gets the same count (the K3s template passes it, and `ATLAS_V3_MAX_INFLIGHT` defaults to it), so at `1` every V3 generation, PlanSearch's candidates included, runs one at a time. |

### 8.4 Resource limits (Kubernetes pod spec)

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_LLAMA_CPU_REQUEST` | `2` | CPU request for llama-server |
| `ATLAS_LLAMA_CPU_LIMIT` | `4` | CPU limit for llama-server |
| `ATLAS_LLAMA_MEMORY_REQUEST` | `8Gi` | Memory request for llama-server |
| `ATLAS_LLAMA_MEMORY_LIMIT` | `16Gi` | Memory limit for llama-server |
| `ATLAS_SERVICE_CPU_REQUEST` | `0.5` | CPU request for non-llama services (lens, v3-service) |
| `ATLAS_SERVICE_CPU_LIMIT` | `2` | CPU limit for non-llama services |
| `ATLAS_SERVICE_MEMORY_REQUEST` | `512Mi` | Memory request for non-llama services |
| `ATLAS_SERVICE_MEMORY_LIMIT` | `2Gi` | Memory limit for non-llama services |

> GPU is requested as a count (`nvidia.com/gpu: 1`), not a memory budget — there is no `ATLAS_LLAMA_GPU_MEMORY` knob.

### 8.5 Feature flags

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_ENABLE_SPECULATIVE` | `false` | **Speculative decoding is off, and the knob is not wired.** No entrypoint passes llama.cpp's draft flags (`-md` / `--model-draft`); `scripts/install/verify-install.sh` only checks that the draft file exists. |

### 8.6 Timeouts (seconds)

| Variable | Default | Used by |
|----------|---------|---------|
| `ATLAS_LLM_TIMEOUT` | `120` | `scripts/install/verify-install.sh` for the smoke-test `curl` against llama-server |
| `ATLAS_HEALTH_CHECK_TIMEOUT` | `10` | `scripts/install/verify-install.sh` `--max-time` for `curl` against each `/health` endpoint during post-install verification. (The healthchecks defined inside the K3s templates use hardcoded timeouts, not this var.) |

### 8.7 V3 ablation knobs (benchmark-only)

Consumed by `atlas/bench/v3_runner.py:_load_v3_config` for ablation studies. The production `v3-service` reads its own constants from the `services/v3-service/stages/*.py` config dataclasses and does NOT pick these up at runtime.

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_V3_BUDGET_FORCING_DEFAULT_TIER` | `"standard"` | Default Budget Forcing tier when difficulty estimation is unavailable |
| `ATLAS_V3_PLAN_SEARCH_NUM_PLANS` | `3` | Plans generated per problem (overrides `PlanSearchConfig.num_plans`) |

### 8.8 Advanced

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_GHCR_OWNER` | `inferstep` | GHCR namespace for service images. Read by the K3s manifests **and** `scripts/install/build-containers.sh`, which tags local builds exactly as the manifests reference them (`ghcr.io/${ATLAS_GHCR_OWNER}/atlas-*`) so side-loaded images are picked up without editing manifests. |
| `ATLAS_IMAGE_TAG` | `latest` | Image tag for both the local-build path and the GHCR pull path |

The install scripts also honor three runtime-only env vars (not in `atlas.conf` itself):

| Variable | Default | Description |
|----------|---------|-------------|
| `ATLAS_CONFIG_FILE` | (auto) | Path override for `atlas.conf` itself. `scripts/lib/config.sh` looks at this before falling back to `$K8S_DIR/atlas.conf`. |
| `ATLAS_AUTO_CONFIRM` | `false` | Set to `true` in the environment to skip the interactive install prompts in `scripts/install/install.sh` |
| `ATLAS_MODEL_URL` | (unset) | Direct GGUF URL for an unregistered model. `scripts/install/download-models.sh` passes it to `atlas model install --url`, bypassing the registry lookup. |

### 8.9 Removed variables

These variables are ignored if left in an `atlas.conf` (see CHANGELOG): `ATLAS_PVC_PROJECTS_SIZE`, `ATLAS_V3_EWC_LAMBDA`, `ATLAS_V3_REPLAY_BUFFER_MAX_SIZE`, `ATLAS_V3_REPLAY_BUFFER_REPLAY_RATIO`, `ATLAS_V3_LENS_FEEDBACK_ENABLED`, `ATLAS_V3_LENS_FEEDBACK_RETRAIN_INTERVAL`, `ATLAS_LENS_TRAINING_DIR`, `ATLAS_PVC_LENS_STATE_SIZE`, `ATLAS_JWT_SECRET`, `ATLAS_LORA_DIR`, `ATLAS_TRAINING_DIR`, `ATLAS_ENABLE_TRAINING`. Lens retraining is host-side `atlas lens build`.

These `atlas.conf` variables were removed with the 3.x sandbox service (#1146):
`ATLAS_SANDBOX_NODEPORT` and `ATLAS_SANDBOX_PORT`. The K3s installer ignores them.
`ATLAS_PROXY_NODEPORT` and `ATLAS_PROXY_PORT` now set the ports of atlas-endpoint.

**Removed with the 3.x services (`.env`).** Release 4.0 does not run the 3.x
services atlas-proxy and sandbox (#1146). These `.env` keys were settings of
those services only, and no service reads them now. `atlas config validate`
gives a deprecated warning for each of them. Remove them from `.env`:
`ATLAS_GRAMMAR_MODE`, `ATLAS_TRUST_MODE`, `ATLAS_VERIFY_IN`, `ATLAS_ALLOWED_ORIGINS`, `ATLAS_KEEP_LLAMA_WARM`, `ATLAS_FRESH_SLOT_PER_SESSION`, `ATLAS_DEDUP_READS`, `ATLAS_MAX_TOKENS`, `ATLAS_MAX_COMPLETION_TOKENS`, `ATLAS_DRY_MULTIPLIER`, `ATLAS_DRY_BASE`, `ATLAS_DRY_ALLOWED_LENGTH`, `ATLAS_DRY_PENALTY_LAST_N`, `ATLAS_REPEAT_PENALTY`, `ATLAS_REPEAT_LAST_N`, `ATLAS_TRANSCRIPTION_SAMPLER`, `ATLAS_RESTATE_LAST_READ`, `ATLAS_MAX_TURNS`, `ATLAS_SANDBOX_PIDS`, `ATLAS_SANDBOX_UID`, `ATLAS_SANDBOX_GID`, `ATLAS_SANDBOX_MAX_EXECUTION_TIME`, `ATLAS_SANDBOX_PORT`, `ATLAS_SHELL_SNAPSHOT_MAX_FILES`, `ATLAS_SHELL_SNAPSHOT_MAX_BYTES`, `ATLAS_SHELL_SNAPSHOT_MAX_FILE_BYTES`, `ATLAS_REASONING_BUDGET`, `ATLAS_PERMISSION_TIMEOUT_SEC`, `ATLAS_FENCED_FIRST_CONTENT_SEC`, `ATLAS_FENCED_IDLE_SEC`, `ATLAS_FENCED_STALL_SEC`, `ATLAS_ALLOW_CREDENTIAL_READS`, `ATLAS_PROJECT_DIR`, `ATLAS_DIAGNOSTIC_HOST_DIR`, `ATLAS_MAX_READ_BYTES`, `ATLAS_AGENT_HISTORY_BUDGET`, `ATLAS_SANDBOX_MEM`, `ATLAS_SANDBOX_CPUS`, `ATLAS_SANDBOX_TMP_SIZE`, `ATLAS_SANDBOX_PIP_SIZE`, `ATLAS_SANDBOX_CACHE_SIZE`, `ATLAS_EXEC_MEMORY_BYTES`, `ATLAS_EXEC_MAX_PROCESSES`, `ATLAS_EXEC_OUTPUT_BYTES`, `ATLAS_EXEC_CONCURRENCY`, `ATLAS_HOST_MEMORY_BYTES`, `ATLAS_HOST_RESERVE_BYTES`, `ATLAS_LLAMA_BUDGET_BYTES`.
