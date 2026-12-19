> **English** | **[简体中文](../lang/zh-CN/ARCHITECTURE.md)** | **[日本語](../lang/ja/ARCHITECTURE.md)** | **[한국어](../lang/ko/ARCHITECTURE.md)**

# ATLAS Architecture

System architecture for ATLAS V3.1.8. The services are those of release 4.0: an endpoint with the OpenAI Chat Completions interface, between a coding client and a local model.
The client owns the tools and the workspace. The endpoint can send code changes to the V3 pipeline, which generates more candidates and selects one with energy-based scoring.

---

## 1. System Overview

```mermaid
graph LR
    User["User"] --> Client["coding client\n(OpenCode, editor extension)"]
    Client -->|"/v1/chat/completions"| Endpoint["atlas-endpoint\n:8090"]
    Endpoint --> LLM["llama-server\n:8080"]
    Endpoint -.->|"ATLAS_CANDIDATES=true"| V3Service["v3-service\n:8070"]
    V3Service --> LLM
    V3Service -.->|"profile lens"| Lens["geometric-lens\n:8099"]
    Lens --> LLM

    style User fill:#333,color:#fff
    style Client fill:#1a3a5c,color:#fff
    style Endpoint fill:#1a3a5c,color:#fff
    style LLM fill:#5c1a1a,color:#fff
    style V3Service fill:#2d5016,color:#fff
    style Lens fill:#2d5016,color:#fff
```

Services run as containers via Docker Compose (recommended) or as local processes on bare metal. Only llama-server uses the GPU. Everything else runs on CPU.

The terminal interface, **atlas-tui** (Bubbletea), is an optional debug tool of the release 4.0 endpoint, not a coding client. It reads `/events` of the endpoint and shows the stages and the events. It can send one test message with `/chat` ([CLI.md § Send a test message in the terminal interface](CLI.md#send-a-test-message-in-the-terminal-interface)). Build it and start it by hand ([CLI.md § The terminal interface](CLI.md#the-terminal-interface)).

A coding client sends `POST /v1/chat/completions` to the endpoint with the API key that `atlas serve` prints. The client runs each tool call in its own workspace. [API.md](API.md) gives the contract.

### 1.1 Supported Accelerators

llama-server is the only GPU-using service; every other ATLAS service runs on CPU (atlas-endpoint is Go, v3-service and geometric-lens are Python). That keeps the multi-backend surface small — adding a new accelerator means a new Dockerfile + an entrypoint env-var branch, not changes to the pipeline.

| Backend | Status (V3.1.x) | Image / build path | Compose override | Tested cards |
|---|---|---|---|---|
| **CUDA** (NVIDIA) | Supported (since V3.1.0) | `services/inference/Dockerfile.v31` → `atlas-llama` | (default) | RTX 5060 Ti 16GB (canonical). The published image is compiled for Blackwell (compute capability 12.0/12.1) only; earlier generations need a local rebuild — see [SETUP.md](../guides/SETUP.md) |
| **ROCm / HIP** (AMD) | Community-tested (since V3.1.1) | `services/inference/Dockerfile.rocm` → `atlas-llama-rocm`, built on the host (`pull_policy: build`; no GHCR image) | `deploy/compose/docker-compose.rocm.yml` | RX 7900 XTX (community smoke-test, GH #26) |
| **Metal** (Apple Silicon) | Supported ([#32](https://github.com/inferstep/ATLAS/issues/32)) | Hybrid: native llama-server (Metal) + Docker for the rest (macOS can't passthrough GPU to containers) | `deploy/compose/docker-compose.macos.yml` | M2 Pro 32 GB; MacBook Air M2 16 GB (see [SUPPORT_MATRIX.md](../guides/SUPPORT_MATRIX.md)); see section 7.1 for the memory |
| **Vulkan** (cross-vendor fallback) | Preview | `services/inference/Dockerfile.vulkan` → `atlas-llama-vulkan` | `deploy/compose/docker-compose.vulkan.yml` | lavapipe CPU boot path (smoke-tested); no real-GPU validation yet |
| **SYCL** (Intel Arc) | Roadmap — Intel Arc uses `vulkan` today | TBD | TBD | — |

**Backend selection happens at install time, not runtime.** `atlas init` runs `tier.detect_gpu()` (see `atlas/commands/tier.py`), picks the largest-VRAM GPU across all detected vendors (override with `ATLAS_GPU_VENDOR` / `ATLAS_GPU_INDEX`), and writes `ATLAS_BACKEND={cuda|rocm|metal|vulkan}` into `.env`. Detection resolves to the packaged native backend when one exists: CUDA for NVIDIA, ROCm for AMD on x86_64, the hybrid Metal path on macOS. When no native backend is packaged for the host (Intel Arc, AMD on arm64, unrecognized vendors), the wizard offers the Vulkan universal fallback (default-yes): one image covers AMD, Intel, Adreno, and the lavapipe CPU rasterizer, at roughly 20–40% below a tuned native backend. It refuses — rather than writing a `.env` that won't boot — only when nothing usable exists. Each backend has its own image — CUDA and Vulkan prebuilt on GHCR, ROCm compiled on the AMD host at first `up` — so users don't run a fat image that ships every backend's libraries.

**Bring-your-own-model surface (V3.1.1).** `atlas lens check` is a cheap pre-flight against a running llama-server that reports whether the loaded model is Lens-compatible. `atlas lens build --samples <path>` wraps `services/geometric-lens/geometric_lens/training.py` to train fresh C(x) (`cost_field.pt`) **and** G(x) (XGBoost) artifacts at the model's native embedding dim. Together they let users swap in non-default GGUFs without forking the lens code — the C(x) constructor accepts arbitrary `input_dim`, so the only thing that changes per-model is the trained weights. See [CLI.md § atlas lens](CLI.md#atlas-lens) for the user-facing flow; `atlas lens publish` (or the combined `atlas publish`) uploads the artifacts to HuggingFace and opens the registry PR that pins their hashes.

**What's vendor-agnostic** (works on every backend): grammar-constrained JSON, self-embeddings (`/embedding`), ASA control vectors (loaded by llama.cpp's `control_vector_load` regardless of backend), KV cache quantization, the endpoint, the V3 pipeline and the Geometric Lens.

**What differs per backend:**
- **Flash attention.** CUDA + ROCm: full support. Metal: limited (llama.cpp Metal backend supports flash-attn for some head sizes; defaults to off if unsupported). Vulkan: driver-dependent.
- **Pinned host memory.** `GGML_CUDA_NO_PINNED` applies to CUDA + ROCm (HIP mirrors the CUDA path at the GGML compat layer). Metal/Vulkan don't use the CUDA/HIP pinning path.
- **Multi-GPU + tensor parallelism.** V1 supports single-GPU only on every backend; multi-GPU is GH #34, not bound to a specific vendor.
- **Apple unified memory.** macOS shares GPU+system memory; "VRAM" math is actually "16 GB total minus OS + apps." See §7.

The K3s deployment path (`scripts/install/install.sh`, manifests in `deploy/k3s/`) supports only CUDA as of V3.1.1.
To support ROCm on Kubernetes, the cluster would need `hostPath` mounts for `/dev/kfd` and `/dev/dri`.
It would also need `render` and `video` group membership, as in `deploy/compose/docker-compose.rocm.yml`.

---

## 2. Services

| Service | Port | Language | Purpose |
|---------|------|----------|---------|
| **llama-server** | 8080 | C++ (llama.cpp) | LLM inference (CUDA / ROCm / Metal / Vulkan; SYCL on roadmap — see §1.1), grammar-constrained JSON, self-embeddings |
| **atlas-endpoint** | 8090 | Go | The OpenAI Chat Completions interface for a coding client (section 3). It runs in the image `atlas-proxy`, with the Compose profile `endpoint`. |
| **atlas-tui** | (client) | Go | Optional Bubbletea debug tool of the release 4.0 endpoint; calls only `/events`, `/v1/models` and `/v1/chat/completions` of the endpoint. |
| **v3-service** | 8070 | Python | V3 pipeline HTTP wrapper (PlanSearch, DivSampling, PR-CoT, etc.). The endpoint calls it only when `ATLAS_CANDIDATES=true`. |
| **geometric-lens** | 8099 | Python (FastAPI) | Internal `/internal/*` scoring service: C(x) energy scoring, G(x) XGBoost quality prediction, per-step scoring. Opt-in with the Compose profile `lens`, for example `COMPOSE_PROFILES=endpoint,lens`. |

Release 3.x also ran two other services: `atlas-proxy`, the agent loop on `/v1/agent`, and `sandbox`, the code runner on host port 30820.
[#1146](https://github.com/inferstep/ATLAS/issues/1146) removed them from the stack. To go back to release 3.1.x, see [OPERATIONS.md § An upgrade from 3.1.x](../guides/OPERATIONS.md#an-upgrade-from-31x).

---

## 3. atlas-endpoint

The endpoint is the entry point for a coding client. It is the Go program `atlas-endpoint` (`services/proxy/cmd/atlas-endpoint/`), and it runs in the image `atlas-proxy`.
It serves the OpenAI Chat Completions interface on host port 8090 (`ATLAS_PROXY_PORT`).

The client owns the tools and the workspace. The endpoint runs no tool, and it has no bind mount of a project folder. For each request, the endpoint does these steps:

1. It reads the transcript and the tool list that the client sends.
2. It sends a chat completion to llama-server.
3. It checks the form of the reply.
4. It streams the reply to the client.

The client runs each tool call and sends the result in its next request.

When `ATLAS_CANDIDATES=true`, the endpoint also sends each code write or edit of a reply that passed its checks to v3-service (`POST /v3/generate`).
The service can return a new file. The endpoint puts that file in the tool call when the new message passes the form check. Section 4 describes the pipeline.

| Route | API key | Purpose |
|---|---|---|
| `POST /v1/chat/completions` | Yes | A chat completion with tool calls |
| `GET /v1/models` | Yes | The model list |
| `GET /events` | Yes | The stage events, for example for atlas-tui |
| `GET /health` | No | The state of the endpoint and its session store |
| `GET /ready` | No | 200 when llama-server answers its health check, otherwise 503 |
| `GET /version` | No | The format version of the endpoint |

[The architecture of release 4.0](../architecture/README.md) gives the design of the endpoint. [API.md](API.md) gives the contract of each route.

> **Release 3.x.** Release 3.x ran an agent loop in the service `atlas-proxy`. That service ran the tools itself and served `/v1/agent`.
> [#1146](https://github.com/inferstep/ATLAS/issues/1146) removed it from the stack. Its code is still in `services/proxy/internal/app/`, but no service of the stack runs it.

---

## 4. V3 Pipeline (Inner Layer)

The endpoint calls the pipeline only when `ATLAS_CANDIDATES=true`, for a write or edit of a code file of Tier 2 or above (section 3). The pipeline has four phases with early exits at every stage.

> **No sandbox in release 4.0.** Each request from the endpoint carries `first_reply` or `turn`. For such a request, V3 calls no sandbox: it parses Python in its own process and checks no other language. The sandbox steps below apply only to a request without these fields, as the 3.x agent loop sent. No install runs a sandbox since #1146.

### Pipeline Flow

```mermaid
flowchart LR
    Entry["T2 detected"] --> Probe["Probe"] --> Score1["C(x)/G(x)"] --> SB1["Sandbox"]
    SB1 --> Pass1{"Pass?"}
    Pass1 -->|"Yes"| Done["Done"]

    Pass1 -->|"No"| Alloc["CxGx Gate\nk >= 3"] --> PS["PlanSearch"] --> DS["DivSampling"] --> BF["BudgetForcing"] --> Build["Build Check"] --> Score2["Score K"] --> SB2["Test K"]

    SB2 --> AnyPass{"Passed?"}
    AnyPass -->|"1+"| Select["Lens Select"] --> Done

    AnyPass -->|"0"| FA["Failure Analysis"] --> PRCOT["PR-CoT"]
    PRCOT --> PRPass{"Pass?"}
    PRPass -->|"Yes"| Done
    PRPass -->|"No"| Refine["Refinement"] --> Done

    style Entry fill:#1a3a5c,color:#fff
    style Done fill:#333,color:#fff
    style Probe fill:#1a3a5c,color:#fff
    style Alloc fill:#1a3a5c,color:#fff
    style PS fill:#1a3a5c,color:#fff
    style DS fill:#1a3a5c,color:#fff
    style BF fill:#1a3a5c,color:#fff
    style Select fill:#2d5016,color:#fff
    style Score1 fill:#2d5016,color:#fff
    style Score2 fill:#2d5016,color:#fff
    style SB1 fill:#2d5016,color:#fff
    style SB2 fill:#2d5016,color:#fff
    style Build fill:#2d5016,color:#fff
    style PRCOT fill:#5c3a1a,color:#fff
    style Refine fill:#5c3a1a,color:#fff
    style FA fill:#5c3a1a,color:#fff
```

Legend: blue = generation, green = verification/selection, brown = repair.

### Phase Details

**Phase 0: Probe** generates a single baseline candidate with progressive budget retry (light → standard → nothink). It is scored with the selected model's C(x)/G(x) artifacts and tested in the sandbox. If it passes and its evidence record closes, the pipeline exits early; otherwise generation continues.

**The incumbent** (#259). The caller sends its own file as `baseline_code`. Its exact bytes are a candidate too:
- It gets the same sandbox verification, contract record and vetoes, and a lens score. It is ranked with the generated candidates at pool index -1, and it takes no generation slot. If its own record closes, it is returned at once.
- A generated candidate replaces it only by passing the same checks and ranking higher. The candidate must also keep the file's role: every top-level def, class and assignment name, and every name imported from another project file.
- A copy that differs from it only in whitespace never replaces it.

When the incumbent holds, `phase_solved` is `incumbent`, and the caller keeps its own bytes.

**Candidate Allocation: the CxGx gate** (emitted as `phase2` / `phase2_allocated`) decides how many candidates the failed probe earns. The probe's combined C(x)+G(x) score (one embedding extraction, both models) drives a two-step rule: the calibrated C(x) normalized energy picks a base tier on the same ladder Budget Forcing uses, and the G(x) quality score escalates that tier by +1 when it falls below the model's calibrated severe boundary and +2 when it falls well below (0.75x it) — the case where the probe looks cheap to C(x) but wrong to G(x). The tier sets k (`nothink` 1, `standard` 3, `hard` 5, `extreme` 8) under a hard **k >= 3 floor**, so the gate can only add candidates to the previously pinned k=3, never remove them; its worst case is the old behavior. Both signals require this model's calibration files (`cx_normalization.json`, `gx_thresholds.json`): an uncalibrated lens, or a probe the lens declines (too long for the embedding batch, empty), allocates exactly k=3 at `standard`, so an uncalibrated bundle runs the pipeline it ran before rather than routing on a scale that means nothing for it. A lens that cannot score at all stops the run instead ([ADR 0011](../adr/0011-the-lens-is-required.md)).

The floor is the difference between this and the C(x)-only allocator removed earlier: that one had no floor, so it handed k=1 to tasks whose probe had *just failed*. Whether lens-driven allocation beats fixed or randomly assigned tiers is unmeasured. An earlier four-arm comparison (gated, fixed k=3, the same tier mix shuffled across tasks, and k=8, at n=175 per arm) is not evidence either way: it ran on Qwen3.5-9B with a patched runner that is not in this repository, with thinking enabled on escalation, which the live gate cannot apply, on LiveCodeBench tasks the G(x) head was trained on, and at that sample size its arms are within noise of each other.

Live-path difference: a live pipeline call has a cap of `ATLAS_V3_TIMEOUT` (default 300s), a cap the bench never had, so an unbounded escalation to k=8 would spend the budget on generation and return a timeout fallback instead of the k=3 answer the clock could have produced. The live orchestrator therefore passes its remaining wall-clock and the per-call latency observed on that task, and the gate lowers the tier to what the budget can actually generate — reserving one refinement iteration so the escalation cannot starve Phase 3 — never below the floor. The bench runner passes no budget and allocates exactly what was measured. `services/v3-service/stages/cxgx_gate.py`, shared by both orchestrators.

**Phase 1: Constraint-Driven Generation**

**V3 always runs.** Planning and candidate generation run on every request the routing rules send to them: a file of Tier 2 or above, `ATLAS_CANDIDATES=true` on the endpoint, and a session not iterating on a file it just watched fail. No request field turns either off. `bypass_v3`, `v3_mode` and `feasibility_mode` were removed, and a request that asks for V3 off, planner-only or `enforce` is a 400, never a quiet run under another system. A measurement without V3 takes a research build.

- **PlanSearch** generates structurally different implementation plans by extracting distinct constraint sets — one per allocated candidate slot the probe did not already fill (k-1). Its plan-construction and code-generation steps fan out across worker threads (`_fan_out` in `services/v3-service/stages/plan_search.py`), which makes it the only V3 stage that dispatches inference off the request thread. A worker inherits no ContextVar and no local from its parent, so request-scoped state reaches it on the request-scoped `LLMAdapter` — the same carrier as the cancellation scope. That is where the identity each inference call is sent under lives (`LLMAdapter.request_identity`); the header resolver takes no ContextVar fallback, because in a worker a fallback reads as "no request" and silently strips attribution. A PlanSearch call that cannot reach the model at all raises `PlanSearchInfrastructureError` rather than returning a short candidate list: DivSampling still backfills the slots below, and an empty batch and a refused one are otherwise indistinguishable downstream.
- **DivSampling** applies perturbation diversity: 4 roles (competitive_programmer, systems_engineer, mathematician, pragmatist) + 4 instructions (step_by_step, edge_case_first, complexity_aware, constraint_driven) + 4 styles (functional, pythonic, optimize_iteratively, structured)
- **Budget Forcing** controls thinking token allocation:

| Tier | Thinking Tokens |
|------|----------------|
| nothink | 0 (template-level thinking disabled) |
| light | 1,024 |
| standard | 2,048 |
| hard | 4,096 |
| extreme | 8,192 |

Each tier maps to a system prompt (direct vs. think-step-by-step) and a max-token budget. Tier selection uses the selected model's calibrated C(x) energy; absent calibration, ATLAS uses the configured default budget rather than another model's constants.

**Phase 2: Verification and Selection**

- **Build Verification**: the pipeline sends each candidate to the `/execute` and `/syntax-check` routes of a sandbox. A request from the endpoint skips this step (see the note at the start of this section).
- **Vetoes**: three checks can reject a sandbox-passing candidate — the lens veto (per-step `gx_min` below the model's calibrated severe threshold: the code executes but the generation pattern collapsed toward a stub), the structural veto (Python targets only: tree-sitter finds a direct-identifier call resolving to no local def, import, builtin, or project symbol — a `NameError` in waiting; the Python grammar parses any other language tolerantly and reported an HTML template's `Time (mins)` as a call), and the call-graph veto (Python targets only, for the same reason: cross-file calls with no in-scope definition). A vetoed candidate is marked failed (`passed=false`, `vetoed_by`, veto reason as its error output) and joins the Phase-3 repair pool like any failing candidate; the final energy fallback never returns it. If every candidate is vetoed and repair fails, the pipeline returns no code and the caller substitutes its baseline
- **Input-only consensus (CodeT)**: when 0/K passed and a generated suite exists, candidates run on the generated *inputs* and cluster by agreement on what they printed — the signal is convergence between independently generated programs, not the model's guessed answer key. Hard rules: a candidate joins clustering only with a real answer on *every* probe case (a crash prints a `CRASH` marker the clustering refuses, empty output clusters with nothing, and partial validity is not agreement material), and a cluster needs at least two members — one program agreeing with itself is not evidence
- **Lens Selection** (1+ passing): sort by C(x) energy, lowest wins

**Phase 3: Repair** (if 0/K pass, or every passer was vetoed) — two strategies, sequential with early exit:

- **Failure Analysis**: categorize failures (wrong_algorithm, implementation_bug, edge_case_miss, time_limit, format_error, partial_correct)
- **PR-CoT**: 4 perspectives (logical_consistency, information_completeness, biases, alternative_solutions) x (analysis + repair) = ~8 LLM calls, up to 3 rounds
- **Refinement Loop**: Failure Analysis → Constraint Refinement → Code Gen → Test → Learn. 2 iterations, 120s budget, ~5+ LLM calls each. Cosine distance filtering (>= 0.15) prevents hypothesis repetition. Budget-gated: the orchestrator enters the loop only when the remaining wall-clock (the `ATLAS_V3_TIMEOUT` cap live; the loop's own 120s budget in bench) can afford one iteration (~3 sequential LLM calls at the observed per-call latency) — otherwise it emits `refinement_skip` and goes straight to the fallback

### Module Map

The pipeline stages are 12 Python modules in `services/v3-service/stages/`. `services/v3-service/pipeline.py` orchestrates 11 of them (10 directly; `constraint_refinement` via the refinement loop); `embedding_store` runs only under the offline bench runner (`atlas/bench/v3_runner.py`, which puts the checkout's `services/v3-service/` on its path so both callers share one stage implementation):

```mermaid
graph LR
    Main["pipeline.py"] --> CG["CxGx Gate"]
    Main --> PS["PlanSearch 1A"]
    Main --> DS["DivSampling 1B"]
    Main --> BF["BudgetForcing 1C"]
    Main --> CS["CandidateSelection"]
    Main --> FA["FailureAnalysis 3A"]
    Main --> PRCOT["PR-CoT 3C"]
    Main --> RL["RefinementLoop 3E"]
    Main --> STG["SelfTestGen"]
    Main --> LLM["LLMClient"]
    Bench["v3_runner.py\n(bench only)"] --> ES["EmbeddingStore"]

    RL --> FA
    RL --> CR["ConstraintRefiner 3B"]
    CG -->|"tier table"| BF
    CG -->|"budget helpers"| RL

    style Main fill:#333,color:#fff
    style Bench fill:#333,color:#fff
    style CG fill:#1a3a5c,color:#fff
    style PS fill:#1a3a5c,color:#fff
    style DS fill:#1a3a5c,color:#fff
    style BF fill:#1a3a5c,color:#fff
    style CS fill:#2d5016,color:#fff
    style FA fill:#5c3a1a,color:#fff
    style CR fill:#5c3a1a,color:#fff
    style PRCOT fill:#5c3a1a,color:#fff
    style RL fill:#5c3a1a,color:#fff
    style STG fill:#333,color:#fff
    style LLM fill:#333,color:#fff
    style ES fill:#333,color:#fff
```

Legend: blue = Phase 1 (generation), green = Phase 2 (selection), brown = Phase 3 (repair), gray = utilities. Modules fed by `v3_runner.py` are bench-runner-only; the service does not call them. The service itself is `main.py` (HTTP handler) → `pipeline.py` (orchestrator) → `planning.py` / `scoring.py` / `symbols.py` / `adapters.py` flat siblings.

---

## 5. Geometric Lens

Neural scoring system that evaluates code quality without executing it by analyzing the geometric structure of model embeddings. Runs entirely on CPU. The service surface is internal-only (`/internal/*`): C(x)/G(x) scoring (single-shot and per-step).

#### Why "Geometric Lens"?

The core idea behind the Geometric Lens comes from a simple premise: stop scaling models and start wrapping them in supporting infrastructure. Jose Crespo's ["Everyone's Wrong About AI Programming"](https://www.josecrespophd.org/p/everyones-wrong-about-ai-programming) argues that AI-generated code drifts toward errors because current LLMs operate in flat embedding spaces where correct and incorrect code paths cost the same. The solution is to build an energy landscape around the model where correct code is "downhill" and incorrect code is "uphill."

Anthropic's [Manipulating Manifolds](https://transformer-circuits.pub/2025/linebreaks/index.html) research provides evidence that transformers already create manipulable geometric structures in their embedding space - the raw material is already there. Bar et al.'s [Geometric Unification of Generative AI](https://arxiv.org/html/2510.00666v1) formalizes how distance functions on data manifolds can be learned and used for scoring.

ATLAS implements this with two complementary models. C(x) is a learned energy function (`hidden_dim`→512→128→1 MLP) over the selected model's own embeddings. Each code candidate gets embedded by llama-server, and C(x) scores where it sits in that geometry. Low energy means the candidate clusters with known-correct code. High energy means it clusters with known-incorrect code. No external oracle, no execution required—just the geometry of the selected model's representations.

G(x) is the quality predictor - an XGBoost classifier over PCA-reduced embeddings that predicts pass/fail from where a candidate sits in the reduced space. Where C(x) answers "how good is this candidate?", G(x) answers "is this candidate likely to pass?" It is the only G(x) implementation: the earlier metric-tensor formulation and its correctability endpoint were removed once XGBoost became the deployed path (see git history for the geometry-aware variant).

### Scoring Models

```mermaid
graph LR
    EE["Embedding Extractor\nllama-server /embedding\nmodel hidden dim"] --> CX["C(x) Cost Field\nd→512→128→1\nSiLU + Softplus"]
    EE --> GX["G(x) XGBoost\nPCA(128) + classifier"]
    CX --> SVC["Service Layer\nevaluate_combined()"]
    GX --> SVC
    SVC --> V{"Verdict"}
    V -->|"at/above artifact low"| LC["likely_correct"]
    V -->|"between severe and low"| UN["uncertain"]
    V -->|"below artifact severe"| LI["likely_incorrect"]

    TR["Training Pipeline\ncontrastive ranking loss"] --> CX

    style EE fill:#333,color:#fff
    style CX fill:#2d5016,color:#fff
    style GX fill:#2d5016,color:#fff
    style SVC fill:#333,color:#fff
    style TR fill:#1a3a5c,color:#fff
```

The following figures describe the frozen reference artifacts used for the
published V3 study; they are provenance, not runtime dimensions or defaults:

| Model | Reference architecture | Training Data | Performance |
|-------|-------------|---------------|-------------|
| **C(x)** | 4096→512→128→1 MLP (SiLU, Softplus) | 597 LCB embeddings (504 PASS, 93 FAIL) | Val AUC 0.9467, sep 2.04x |
| **G(x)** | PCA(4096→128) + XGBoost | 13,398 embeddings (4,835 PASS, 8,563 FAIL) | PCA 80.8% variance |

C(x) normalization is `sigmoid(steepness × (energy - midpoint))`. The
selected model's `cx_normalization.json` supplies both values; `atlas lens
build` derives them from that model's labeled PASS/FAIL candidates. G(x)
verdict thresholds likewise come from `gx_thresholds.json`. Without either
calibration, normalized decisions stay neutral/uncalibrated rather than
borrowing the reference artifact's scale.

**Attribution on model-bound calls.** Every request the Lens makes to the
model server (`/embedding`, the `/v1/models` identity probe) goes through one
transport, `geometric_lens/model_transport.py`, which forwards the two
correlation headers the rest of ATLAS already uses: `X-ATLAS-Request-ID` and
`X-ATLAS-V3-Invocation-ID`. Their values come only from the identity the Lens
middleware bound for the current request (the same ContextVars every ATLAS
Python service uses); V3 sends both on its scoring calls. With no bound
identity the headers are absent, a partial pair stays partial, and the
binding is cleared when the request ends, so concurrent requests and
background work cannot exchange or inherit identities. Startup and readiness
work (the boot self-test, a `/ready` re-run) carries an identity only when
`ATLAS_LENS_STARTUP_REQUEST_ID` and `ATLAS_LENS_STARTUP_INVOCATION_ID` are
both set; an acquisition that requires attributed embedding traffic declares
that pair and registers it with its relay, ordinary deployments set neither.
Attribution only: no scoring, selection, authorization or completion logic
reads these headers, and no candidate bytes or user content enter them.

**The embedding capacity boundary.** llama-server processes one `/embedding`
request in a single physical batch (`-ub`, `ATLAS_UBATCH`) and refuses a
longer input; every Lens score is one forward over the whole sequence. The
refusal is a transport limit of the deployment, not a judgment about the
text, and it is kept apart from every score: the answer says `scored:
false` with `null` in every score field and a typed `failure`
(`embed_capacity` with the server's `input_tokens` and `capacity_tokens`,
`model_server_error`, `model_server_unreachable`, `embedding_contract`,
`nonfinite_score` for a NaN or infinite value, `internal`). Nothing is truncated or split in the serving path, because a
split input is not the vector the artifacts were fitted on. v3-service
records the failure on the candidate, ranks it after every scored one and
delivers it only as the last verified candidate standing. The capacity the lens knows (declared
through `LLAMA_EMBED_CAPACITY_TOKENS`, or observed from a refusal) is
reported on `/health` and `/ready`.
Decision record: [ADR 0010](../adr/0010-lens-capacity-boundary-is-typed.md).

Every current Lens bundle also contains `model_identity.json`. The service
requires its model name to match the served-model id reported by
llama-server's `/v1/models` (with `ATLAS_MODEL_NAME` as the fallback when the
probe fails); embedding-width equality alone cannot establish compatibility
between two different models.

> **Note:** Model weights (.pt, .pkl files) are not committed to the repository — they are built during training and baked into the container image or mounted at runtime. When model files are absent, its scoring endpoints answer `enabled: false` (with placeholder numbers: C(x) 0.0, G(x) `gx_score: 0.5`, `verdict: "unavailable"`). V3 treats that answer as a lens that cannot score, and stops the run ([ADR 0011](../adr/0011-the-lens-is-required.md)). A score the Lens attempted and could not compute is answered `scored: false` with a typed `failure` and no number: a failure of the lens or its model server stops the run, and an input the lens declines (too long, empty, non-finite) is reported unscored. Training data and weights are available on [HuggingFace](https://huggingface.co/datasets/itigges22/ATLAS).

> **Nothing is kept between runs.** The lens keeps nothing of the code it scores: it holds no project index and no store of past sessions, so nothing from one run reaches a later one through it. It serves the health and readiness checks and three `/internal/lens/*` scoring calls (`services/geometric-lens/main.py`).

---

## 6. Sandbox

Release 3.x ran a code runner in the service `sandbox` (host port 30820, container port 8020).
The agent loop and the V3 pipeline sent code to it for builds and tests. [#1146](https://github.com/inferstep/ATLAS/issues/1146) removed it from the stack.
Release 4.0 runs no sandbox: the client runs each tool call in its own workspace.
CI still builds and scans the image `atlas-sandbox` for its tests, but no install runs it.

---

## 7. Example VRAM Budget

One measured RTX 5060 Ti 16GB deployment using a 9B Q6 model and 32K context:

| Component | VRAM |
|-----------|------|
| Qwen3.5-9B-Q6_K model weights | ~6.9 GB |
| KV cache (32K context) | ~1.3 GB |
| **Total llama-server** | **~8.2 GB** |
| Geometric Lens (opt-in) | 0 (CPU-only, ~12 MB RAM for models, ~128 MB for PyTorch runtime) |
| v3-service | 0 (CPU-only) |
| atlas-endpoint | 0 (Go program) |
| **Free VRAM** | **~7.8 GB** |

All computation outside of llama-server runs on CPU. The GPU is used exclusively for LLM inference and embedding extraction.

### 7.1 VRAM Budget per Backend

The 8.2 GB / 7.8 GB-free split above is an example, not an ATLAS model default. Actual usage follows the model, quantization, context, and parallel-slot settings selected by `atlas init`. Other backends differ structurally:

| Backend | Reported "VRAM" | Realistic budget under load | Notes |
|---|---|---|---|
| **CUDA** (dedicated VRAM) | Hardware spec (16 GB on the canonical 5060 Ti) | ~95% of spec (driver reserves ~500 MB) | The numbers in the table above apply directly. |
| **ROCm** (dedicated VRAM) | Hardware spec | ~90–95% of spec (HIP runtime slightly heavier than CUDA's) | RX 7900 XTX (24 GB) → comfortably runs 14B Q5 + 32K context with 2 parallel slots. |
| **Metal** (Apple unified) | Total system RAM | **Two thirds** of system RAM | macOS and other programs use the same memory. `atlas tier fit` uses two thirds as the budget: 10.67 GiB on a 16 GB Mac. It estimates 10.6 GiB for Qwen3.5-9B Q6_K with two slots of 32,768 tokens, so the model fits with little headroom. This is an estimate, not a measurement. |
| **Vulkan** (cross-vendor) | Hardware spec | No measured deployment yet (Preview — validated on the lavapipe CPU path only) | Expect ~20–40% below a tuned native backend on the same card. |
| **SYCL** (Intel Arc) | Hardware spec | Roadmap — Intel Arc uses Vulkan today | A770 (16 GB) target is conservative-equivalent to NVIDIA 16 GB. |

---

## 8. Deployment

Service dependency graph of Docker Compose:

```mermaid
graph LR
    LLM["llama-server"] -->|"healthy"| EP["atlas-endpoint"]
    LLM -->|"healthy"| V3["v3-service"]
    LLM -->|"healthy"| GL["geometric-lens"]

    style LLM fill:#5c1a1a,color:#fff
    style GL fill:#2d5016,color:#fff
    style V3 fill:#2d5016,color:#fff
    style EP fill:#1a3a5c,color:#fff
```

`llama-server` starts first. `atlas-endpoint`, `v3-service` and `geometric-lens` each wait only for `llama-server` to be healthy. K3s (preview) deploys `llama-server`, `geometric-lens` and `v3-service`, and no endpoint yet. The same `services/inference/entrypoint-v3.1.sh` drives Docker Compose, bare metal, and K3s, so context size, KV cache quantization, flash attention, and mlock are env-var-controlled and behavior is identical across those modes; the macOS hybrid path launches native llama-server via `scripts/install/atlas-llama-macos.sh`, which mirrors the entrypoint's flags.

Install and per-mode bring-up steps (NVIDIA / ROCm overrides, bare metal, macOS hybrid Metal, K3s manifests) are in [SETUP.md](../guides/SETUP.md); the macOS native path is in [SETUP_MACOS.md](../guides/SETUP_MACOS.md).

---

## 9. Data Flow

### One request with tool calls

```mermaid
sequenceDiagram
    participant U as User
    participant C as Coding client
    participant E as atlas-endpoint :8090
    participant L as llama-server :8080

    U->>C: "Fix the bug in auth.py"
    C->>E: POST /v1/chat/completions (transcript, tools)
    E->>L: Chat completion
    L-->>E: Tool call: read auth.py
    E-->>C: Stream: tool call
    Note over C: The client reads auth.py<br/>in its own workspace
    C->>E: POST /v1/chat/completions (with the tool result)
    E->>L: Chat completion
    L-->>E: Tool call: edit auth.py
    E-->>C: Stream: tool call
    Note over C: The client applies the edit
    C->>E: POST /v1/chat/completions (with the tool result)
    E->>L: Chat completion
    L-->>E: Text: "Fixed the bug"
    E-->>C: Stream: text
    C-->>U: File updated
```

Each request of the client gives one reply. The client keeps the transcript and runs each tool call.
When `ATLAS_CANDIDATES=true`, the endpoint can send a write or edit of a code file to v3-service before it streams the reply (sections 3 and 4).

Existing files over 5 lines are rejected for `write_file` — the model must use `edit_file` (surgical, ≤10 lines) or `structural_edit` (whole-node rewrite: Python, HTML, Go, JavaScript and TypeScript). On `.py`/`.html`/`.htm` files, the per-step grammar gate (BiasBusters #2) actively bans `edit_file`/`write_file` from the tool-name production for the next decision so the model can't relapse to the wrong shortcut.
