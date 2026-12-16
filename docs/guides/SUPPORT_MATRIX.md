# ATLAS Support Matrix

Applies to: **V3.1.8 and the current `dev` branch.** This document is
versioned with the repo — the matrix for a release is the file at that
release's tag.

Support levels used throughout:

| Level | Meaning |
|---|---|
| **Supported** | Validated on real hardware or in CI; regressions are release blockers; bugs are triaged first. |
| **Preview** | Wired and tested in CI, but real-hardware/quality evidence is incomplete; behavior may change. |
| **Experimental** | Complete and intentionally optional; off by default; enable-at-your-own-risk. |
| **Community-tested** | Works per a community report we link to; not on maintainer hardware. |
| **Research-only** | Exists for the benchmark/ablation pipeline; not part of the product runtime. |
| **Unsupported** | Not wired, not tested, or explicitly rejected; failure is expected and should be clear. |
| **Roadmap** | Planned but not wired; tracked in an issue. No support claims until it ships. |

**Internal** marks *audience* (a surface meant for the stack itself,
not end users), not maturity — it composes with a level, e.g.
"Experimental (Internal)".

Nothing below is marked Supported solely because code exists — each
Supported row cites its validation.

## Operating systems

| OS | Arch | Level | Validation |
|---|---|---|---|
| Ubuntu 22.04 / 24.04 | amd64 | Supported | CI install matrix (bootstrap ×2 runs, artifact checks) + maintainer hardware |
| Debian 12 | amd64 | Supported | CI install matrix |
| Rocky Linux 9 (RHEL-like) | amd64 | Supported | CI install matrix; maintainer dev box is EL9 |
| Linux Mint / Pop!_OS (ID_LIKE ubuntu) | amd64 | Preview | Accepted by bootstrap with a warning; not separately tested |
| macOS 14+ (Apple Silicon) | arm64 | Supported | 3.x services maintainer-verified on M2 Pro 32GB (hybrid Metal deployment). Endpoint run on 2026-12-14, dev `c7382476`, MacBook Air M2 (Mac14,2) 16 GB, macOS 15.5, Docker engine of OrbStack: the setup script, the native engine, `atlas serve`, `atlas connect opencode` and `atlas doctor` (12 passed, 1 warning: the endpoint container was still starting) passed. On 2026-12-15, at the same commit and on the same Mac, OpenCode 2.5.1 did one client task through ATLAS: `opencode run --standalone --model atlas/Qwen3.5-9B-Q6_K` ended with exit 0. The proof is the endpoint log: `POST /v1/chat/completions` with status 200 |
| Linux | arm64 | Preview | llama-vulkan image is built multi-arch on releases; no end-to-end arm64 device validation yet (see [SETUP.md, arm64 hosts](SETUP.md#arm64-hosts-115)) |
| Arch / openSUSE / Alpine / NixOS | any | Unsupported | Bootstrap refuses with a clear message |
| Windows (incl. WSL) | any | Unsupported | Untested; no claims made |

## Inference backends

| Backend | Level | Tested device | Validation |
|---|---|---|---|
| CUDA (NVIDIA, Blackwell — RTX 50xx / B100 / GB10) | Supported | RTX 5060 Ti 16GB | Primary dev hardware; release smoke tests. Published image is compiled for compute capability 12.0/12.1 only |
| CUDA (NVIDIA, pre-Blackwell — RTX 20xx–40xx, GTX 10xx, T4/L4/V100/A100/H100) | Preview (local rebuild required) | — | Published image fails with `no kernel image`; rebuild with `--build-arg CUDA_ARCH=<cc>` per SETUP.md. Upstream llama.cpp supports these; no maintainer validation on ATLAS |
| ROCm (AMD, x86_64) | Community-tested | RX 7900 XTX | [GH #26](https://github.com/inferstep/ATLAS/issues/26) |
| Metal (Apple Silicon hybrid) | Supported | M2 Pro 32GB; MacBook Air M2 16GB | 3.x services maintainer-verified on M2 Pro. Endpoint run on 2026-12-14, dev `c7382476`, MacBook Air M2 (Mac14,2) 16 GB, macOS 15.5: the setup script built the native Metal llama-server, which loaded Qwen3.5-9B-Q6_K with a 32768-token context; `atlas doctor` passed metal-native and health/llama. On 2026-12-15, at the same commit and on the same Mac, OpenCode 2.5.1 did one client task through ATLAS: `opencode run --standalone --model atlas/Qwen3.5-9B-Q6_K` ended with exit 0, and the endpoint log shows `POST /v1/chat/completions` with status 200 |
| Vulkan (universal) | Preview | lavapipe (CPU ICD) boot path | Smoke-tested; the designated fallback for Intel/others |
| CPU (lavapipe via Vulkan image) | Preview | CI-adjacent smoke | Functional but slow by design |
| Intel SYCL | Roadmap | — | Vulkan is the Intel path today |
| Multi-GPU | Unsupported | — | `ATLAS_GPU_INDEX` selects ONE GPU; splitting across GPUs is untested (GH #34 is roadmap) |

The published model-server images for amd64 need a processor with AVX2 (and with it FMA, F16C and BMI2). A virtual machine must pass AVX2 on to its guest; some default processor models do not.

## Models (registry)

`lens=supported` means published weights exist; **calibrated** requires
per-model `cx_normalization.json` + `gx_thresholds.json` (see
`atlas lens check`). Quality-validation status is what `atlas doctor`
and `atlas lens check` report against the installed bundle.

| Registry ID | Level | Lens | ASA | Notes |
|---|---|---|---|---|
| Qwen3.5-9B-Q6_K | Supported | supported (uncalibrated legacy bundle) | supported (A/B-validated May 2026) | Reference model; hash-pinned public download |
| gemma-4-12b-it-Q4_K_M | Preview | supported, uncalibrated: the published bundle is the legacy uncalibrated one (`lens_status` and `lens_calibrated` in [atlas/commands/model_registry.py](../../atlas/commands/model_registry.py)); re-publishing a calibrated bundle is a maintainer decision | Unverified (`asa_status` in [atlas/commands/model_registry.py](../../atlas/commands/model_registry.py)) — vector built, published, hash-pinned, and **on**: steering is always on, so `atlas model install-artifacts` writes its `.model` marker. Built from prompts that named the tool `ast_edit` (now `structural_edit`; [build_cvector_prompts.py](../../services/geometric-lens/asa_calibration/build_cvector_prompts.py)). Not Supported: no benefit is measured (see § Feature paths — ASA steering) | Default of the medium tier (`atlas init` and the one-command install). Hash-pinned public download; artifacts hash-pinned |
| Qwen3.5-9B-Q4_K_M / Q8_0 | Preview | no-artifacts: the lens loads a bundle only for the exact model, so each quant needs its own (`atlas bench`, then `atlas lens build --from-results`) | unverified (the Q6_K vector) | Hash-pinned public downloads |
| Qwen3.5-7B / 14B / 32B | Preview | no-artifacts | no-artifacts | No download source: unsloth has no public GGUF repo of these sizes; a file of your own installs with `atlas model install --url`. Requests are refused until a lens bundle exists (`atlas lens build`): the lens is required (ADR 0011) |
| Bring-your-own GGUF | Preview | Requires `atlas lens build` (per-model bundle) | Requires `atlas asa build`, which needs the research build of llama-server (NVIDIA only; `--build-arg HIDDEN_STATES_PATCH=1`) | Requests are refused until the model has its lens bundle (ADR 0011); `atlas bench` runs without one, to build it — see § Model contract |
| Frozen Qwen3-14B (V3.0 benchmark model; its 74.6% LCB result is withdrawn) | Research-only | frozen reference | — | Historical benchmark reference only; not a runtime registry entry |

### Reference-model status dimensions

"The lens works" is ambiguous — it can mean the model is served, or raw
scoring is available, or per-model calibration is loaded, or automatic
interventions are firing. These are **separate** dimensions and every
status surface (the proxy `/v1/calibration/status` endpoint, the TUI
badge, `atlas doctor`, `atlas lens check`) reports the same seven so
they cannot disagree — the CLI/TUI/doctor all read the endpoint, which
computes them in one place (`services/proxy/internal/app/lens.go`).

| Dimension | Meaning | Statuses |
|---|---|---|
| `model_runtime` | Is the model served and reachable, as the lens sees it | supported / unreachable / unknown (the lens is unreachable) |
| `direct_agent` | The agent loop (tools, permissions, sandbox verify) | supported / **blocked** — blocked while the lens cannot score, because every request needs it (ADR 0011). An uncalibrated lens can score |
| `lens_identity` | Cost field matches the served model (identity + dimension) | supported / no-artifacts / dim-mismatch |
| `lens_scoring` | Raw C(x)+G(x) scoring available | supported / partial (G(x) missing, which blocks `direct_agent`; or the embed capacity is below the generation ceiling so the longest writes come back unscored) / disabled |
| `lens_calibration` | Per-model normalization + thresholds loaded | calibrated / uncalibrated / disabled |
| `lens_intervention` | Automatic corrective behavior | active *(only when calibrated)* / neutral / disabled |
| `asa` | Activation-steering vector for the served model | active (marked for the served model; whether its effect was measured is the registry's `asa_status`) / unverified (no matching marker) / incompatible / missing |

**Automatic intervention stays neutral or disabled whenever calibration
is absent** — this is enforced in the runtime, not just displayed: the
agent applies thresholds only when `calibratedThresholds()` succeeds
(`services/proxy/internal/app/loop_results.go`), so an uncalibrated or mismatched lens produces
telemetry but never steers with another model's cutoffs.

Reference model (Qwen3.5-9B-Q6_K), current: `model_runtime` supported,
`direct_agent` supported, `lens_identity` supported, `lens_scoring`
supported, `lens_calibration` **uncalibrated** (legacy bundle predates
the calibration files), `lens_intervention` **neutral**, `asa`
active (A/B-validated in May 2026, before the `ast_edit` → `structural_edit`
rename; not re-measured since). The gemma reference install additionally
has `lens_calibration` calibrated (derived + verified locally) with
`lens_intervention` active and `asa` active (registry status unverified:
no benefit is measured).

### Lens bundle provenance

Every bundle activated by `atlas lens build` auto-writes `provenance.json`:
backbone + dim + quant + layer, dataset, training commit,
hyperparameters, seed, train/val split, validation metrics,
normalization + thresholds, creation time, and SHA-256 of every artifact
file. The gemma reference bundle
carries a complete manifest (val AUC 0.73, all seven files hashed).

### Model contract

ATLAS is **model-agnostic in its agent loop, per-model-bundle for
Lens/ASA**: the agent loop (grammar constraints, tools, sandbox
verification) makes no model-family assumptions — behavior keys off
GGUF metadata and stream shape, never model names. Every request also
needs the model's own Lens bundle (identity-checked, dimension-checked
at load; mismatched bundles are rejected and the lens reports itself
disabled), because the lens is required (ADR 0011): without it the
proxy refuses the request and says why. The ASA vector is
marker-gated at llama-server startup. A model is therefore usable once
it has a registry entry with published artifacts or a locally built
bundle (`atlas bench`, then `atlas lens build`).

## Deployment modes

| Mode | Level | Validation |
|---|---|---|
| Docker Compose (base + backend overlay) | Supported | CI compose validation on every overlay; releases smoke-tested; the deterministic E2E drives the control plane |
| macOS hybrid (native llama + compose) | Supported | 3.x services maintainer-verified (M2 Pro). Endpoint run on 2026-12-14, dev `c7382476`, MacBook Air M2 (Mac14,2) 16 GB, macOS 15.5: `atlas serve` started the `llama-server` port forward and `atlas-endpoint` and printed the connection data. Docker built the `atlas-endpoint` image on the Mac from the clone (linux/arm64); it did not use a published image. On 2026-12-15, at the same commit and on the same Mac, OpenCode 2.5.1 did one client task through ATLAS: `opencode run --standalone --model atlas/Qwen3.5-9B-Q6_K` ended with exit 0, and the endpoint log shows `POST /v1/chat/completions` with status 200 |
| K3s (generated manifests) | Preview | CI renders the templates and tests the K3s and Helm install. Deployment of the manifests to a live cluster remains untested in CI. Publishes the services on the node's network addresses with no token check: trusted networks only (SETUP.md, Method 3) |
| Bare metal | Preview | Documented (SETUP.md Method 2); manual validation only |
| Offline / air-gapped | Unsupported | Model + artifact downloads require network; no offline bundle exists |
| Rootless Docker / Docker Desktop (Linux) | Unsupported | Untested; no claims made. (Docker **on macOS** is part of the Supported hybrid path: it runs the two services that `atlas serve` starts, the `llama-server` port forward and `atlas-endpoint`. The guide names Docker Desktop; the 2026-12-14 run used OrbStack) |

## Sandbox languages

Verification depth: **executed** = code runs via `/execute` with
timeouts/output caps; **syntax** = compile/parse check only.

| Language | Depth | Level |
|---|---|---|
| Python 3 | executed + self-tests | Supported |
| JavaScript / TypeScript (node, tsx) | executed | Supported |
| Go | executed by `run_command` in the project; V3 checks syntax, and `/execute` only compiles ([#163](https://github.com/inferstep/ATLAS/issues/163)) | Supported |
| Rust | executed by `run_command` in the project; V3 checks syntax, and `/execute` only compiles ([#163](https://github.com/inferstep/ATLAS/issues/163)) | Supported |
| C / C++ | executed (gcc/g++) by `run_command` in the project; V3 checks syntax, and `/execute` only compiles ([#163](https://github.com/inferstep/ATLAS/issues/163)) | Supported |
| Bash / sh | executed | Supported |
| HTML / XML / JSON / YAML | syntax | Supported |
| Java | executed | Preview (installed in default sandbox; CI smoke test containerized; host-runner tests skipif-gated) |
| Kotlin | executed | Preview (installed in default sandbox; CI smoke test containerized; host-runner tests skipif-gated) |
| Ruby | executed | Preview (installed in default sandbox; CI smoke test containerized; host-runner tests skipif-gated) |
| PHP | executed | Preview (installed in default sandbox; CI smoke test containerized; host-runner tests skipif-gated) |

## Feature paths

| Path | Level | Validation |
|---|---|---|
| Direct agent (tools, permissions, sandbox verify) | Supported | Deterministic E2E in CI + unit/contract suites |
| V3 pipeline (probe → candidates → selection) | Supported (control plane) / Preview (per-model quality) | Deterministic V3/Lens E2E in CI; real-model quality validated on the reference model only |
| Lens C(x)/G(x) scoring | Supported (contract) / per-model calibration required for interventions | Identity + dim checks enforced; calibration status surfaced everywhere |
| ASA steering | Always on wherever a vector is installed for the served model ([services/inference/entrypoint-v3.1.sh](../../services/inference/entrypoint-v3.1.sh) applies it at start). Supported on Qwen3.5-9B-Q6_K; unverified on gemma | Each model's status is its `asa_status` in [atlas/commands/model_registry.py](../../atlas/commands/model_registry.py). On gemma, no benefit is measured, and whole-task outcomes were not measured |
| Call-graph reasoning (#39) | Preview | Always on, Python files only (the veto, repair context and read/outline edges); hermetic tests; effect on task outcomes not yet measured |
| Host verification (`ATLAS_VERIFY_IN=host`) | Experimental | Explicit opt-in; removes the container backstop |
| Benchmark/ablation stack (`ATLAS_V3_*`, lens feedback) | Research-only | Never read by the product runtime (contract-tested) |
| IDE integration | Preview on `dev`, not in 3.1.7 (VS Code and JetBrains) | VS Code: type-check, lint, unit suite and production bundle in `vscode-extension.yml`; no on-screen acceptance run against a live proxy. JetBrains: Plugin Verifier on IDEA, PyCharm, WebStorm and GoLand (2026.1.5 and 2026.2.3); no on-screen acceptance run against a live proxy yet |

## Context lengths

Sized per model + hardware by `atlas tier fit` (KV-cache-aware). The
compose default is 65536 total across 2 slots on a 16 GB card. On a
Mac, the native launcher uses the values that `atlas init` writes to
`.env`. Without them, it starts with 32768 total and 1 slot. Any
context a model + VRAM combination can hold is in scope; exceeding VRAM
fails fast at llama-server startup (fit is off).

## Installation methods

| Method | Level |
|---|---|
| `curl \| bash` bootstrap (`scripts/atlas-bootstrap.sh`) | Supported (CI-tested on 4 distros, idempotent, sudo/non-root paths) |
| Manual compose (`cp .env.example .env` + `atlas init`) | Supported |
| `pip install -e .` CLI from checkout | Supported (the only packaged distribution today; no PyPI release) |
| K3s `scripts/install/install.sh` | Preview; see the network note in SETUP.md, Method 3 |

## Version compatibility policy

- **Supported versions:** the latest release (N) fully; N−1 receives
  security fixes and critical-bug fixes for 90 days after N ships.
- **Registry / artifact bundle schemas:** additive changes only within
  a minor release; consumers ignore unknown fields; identity
  (`model_identity.json`) is mandatory in every bundle from V3.1.2 on.
- **HTTP/SSE protocol:** additive event types are non-breaking (clients
  drop unknown types — the TUI does); field removals or renames require
  a major version and one release of deprecation notice.
- **Python:** ≥3.9 (CLI), 3.13 (sandbox, V3 and lens containers). CI runs the tests of each container on that container's Python, and the other tests on 3.12. The proxy is Go.
  **Go:** proxy 1.24+, TUI 1.26+ (GOTOOLCHAIN auto-fetch).
- **Docker:** Engine 24+ with Compose v2. **llama.cpp:** pinned by
  revision in all inference Dockerfiles; bumps go through the CI
  patch-apply gate and a hardware smoke before release.
- **Deprecations:** announced in the changelog one minor release before
  removal; removed config keys are listed in CONFIGURATION.md § removed
  variables and ignored (never fatal) when present in old configs.
