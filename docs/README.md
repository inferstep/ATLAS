# ATLAS Documentation

Task-oriented index for everything under `docs/`. The
[repository map](#repository-map) at the end says what each top-level folder owns.

> 翻訳 / 번역 / 翻译: [简体中文](lang/zh-CN/README.md) ·
> [日本語](lang/ja/README.md) · [한국어](lang/ko/README.md)
> (README, SETUP, ARCHITECTURE and TROUBLESHOOTING are translated, and
> GETTING_STARTED in zh-CN only; everything else is English-only.)

---

## What are you trying to do?

### Install ATLAS

- [GETTING_STARTED.md](guides/GETTING_STARTED.md) — the beginner path: reality-check
  your hardware, install, verify, and run a first task.
- [SETUP.md](guides/SETUP.md) — all install paths: one-shot bootstrap, Docker
  Compose, bare metal, K3s. Start at
  [§ Pick your install path](guides/SETUP.md#pick-your-install-path).
- [SETUP_MACOS.md](guides/SETUP_MACOS.md) — Apple Silicon (native Metal
  llama-server + Docker for the rest).
- Sizing questions before you download anything:
  [SETUP.md § Supported GPUs](guides/SETUP.md#supported-gpus) and
  [TROUBLESHOOTING.md § What fits on my GPU?](guides/TROUBLESHOOTING.md#what-fits-on-my-gpu)
- What is and isn't supported, with evidence:
  [SUPPORT_MATRIX.md](guides/SUPPORT_MATRIX.md)

### Use ATLAS day to day

- [CLI.md](reference/CLI.md) — the TUI and every `atlas` subcommand: panes,
  [slash commands](reference/CLI.md#slash-commands),
  `atlas serve` / `key` / `model` / `tier fit` / `onboard`.
- [USE_WITH_A_CLIENT.md](guides/USE_WITH_A_CLIENT.md) — from the install to the first
  task in a coding client such as OpenCode or Crush, with commands only.
- [CONFIGURATION.md](guides/CONFIGURATION.md) — every environment variable and
  internal constant, per service; includes
  [adding your own model](guides/CONFIGURATION.md#adding-your-own-model-drop-in--unregistered).
- [OPERATIONS.md](guides/OPERATIONS.md) — health, logs, runbooks, upgrade,
  rollback, backup/restore.

### Integrate with ATLAS

- [API.md](reference/API.md) — HTTP reference for atlas-endpoint, v3-service and llama-server, and the typed SSE event envelope.
- [schemas/](reference/schemas/) — machine-readable contracts:
  [error_envelope.schema.json](reference/schemas/error_envelope.schema.json),
  [sse_envelope.schema.json](reference/schemas/sse_envelope.schema.json).

### Fix a problem

1. [TROUBLESHOOTING.md § Quick Diagnostics](guides/TROUBLESHOOTING.md#quick-diagnostics)
   — find which service is unhappy in three commands.
2. [TROUBLESHOOTING.md](guides/TROUBLESHOOTING.md) — issues organized by
   service (Docker/GPU, llama-server, V3, performance),
   with an exact-error index up top.
3. `atlas doctor` for a one-shot health report, and
   `atlas diagnostics collect` for a shareable, redacted support bundle
   (both documented in [CLI.md](reference/CLI.md)).
4. Still stuck? [Open an issue](https://github.com/inferstep/ATLAS/issues)
   — paste the doctor output.

### Understand how it works

- [ARCHITECTURE.md](reference/ARCHITECTURE.md) — the services of release 4.0: the
  endpoint, the engine and the V3 pipeline.
- [architecture/](architecture/README.md) — release 4.0 as planned: one diagram, and the 12 decision records with their requests for comment.
- [SOURCES.md](reference/SOURCES.md) — the research papers behind each component.
- [reports/ablation/README.md](reports/ablation/README.md) — the raw
  per-task traces behind the V3.0 ablation study (LiveCodeBench, 599 tasks),
  whose result is withdrawn.
- [adr/](adr/README.md) — architecture decision records 0001-0027 (the trust
  model, fail-soft V3, the release strategy, harness mechanisms, the
  repository layout and the records of release 4.0). The index also lists
  the records that a later record superseded or retired.

### Contribute

- [../.github/CONTRIBUTING.md](../.github/CONTRIBUTING.md) — from finding an issue and
  `/claim` to review and release; style, tests, and the developer quality
  gate (`scripts/ci/production-readiness.py`).
- [CONTRIBUTING.md § Development workflow](../.github/CONTRIBUTING.md#development-workflow) — dev mode, targeted rebuilds,
  running the proxy on the host against the compose stack.
- [CODE_STYLE.md](project/CODE_STYLE.md) — how ATLAS code should read; what
  `scripts/ci/code_health.py` enforces on new code and refactors.
- [scripts/eval/README.md](../scripts/eval/README.md) — the held-out evaluation
  contract between the evaluation side and the development side.
- [project/gates.md](project/gates.md) — the checks on a pull request,
  which of them are required, how the outside tools are set, and the
  measured baselines.
- [project/baseline-4.0.md](project/baseline-4.0.md) — the test counts, the CI job times and the checks of `dev` before the 4.0 refactor.
- [reports/4.0/repository-quality-audit.md](reports/4.0/repository-quality-audit.md) — the repository quality before the cleanup of 4.0, and the cleanup list.
- [RELEASE.md](project/RELEASE.md) — the release contract, verification levels,
  versioning, and the release and hotfix steps.
- [GOVERNANCE.md § Triage](../.github/GOVERNANCE.md#triage) — how new issues become Ready work.
- [INCIDENT_RESPONSE.md](project/INCIDENT_RESPONSE.md) — what to do when a key
  leaks, a release is bad, or automation misbehaves.
- [CONTAINER_PACKAGING.md](project/CONTAINER_PACKAGING.md) — image accounts,
  writable dirs, dependency pinning.
- [GOVERNANCE.md](../.github/GOVERNANCE.md), [MAINTAINERS.md](project/MAINTAINERS.md),
  [../.github/SECURITY.md](../.github/SECURITY.md),
  [CODE_OF_CONDUCT.md](../.github/CODE_OF_CONDUCT.md), [../LICENSE](../LICENSE)
- [THIRD_PARTY_NOTICES.md](project/THIRD_PARTY_NOTICES.md) — the third-party work
  ATLAS uses and its licenses.
- READMEs beside code are not listed one-by-one here: they live in the tree
  next to what they describe (see the [repository map](#repository-map)).

---

## Shortcuts by situation

**New to ATLAS.** [GETTING_STARTED.md](guides/GETTING_STARTED.md), which walks the
whole first hour; keep [TROUBLESHOOTING.md](guides/TROUBLESHOOTING.md) open in a tab.

**Know what you need.** Use the section index above, or
the [repository map](#repository-map) if you're looking for code rather than docs.

**Something's broken.**
[TROUBLESHOOTING.md § Quick Diagnostics](guides/TROUBLESHOOTING.md#quick-diagnostics)
→ the per-service section for whichever health field is `false` →
`atlas doctor` → open an issue with the output.

**Want to read everything.** Follow the
[start-to-finish reading order](#read-atlas-start-to-finish) below.

---

## Core terms (one line each)

- **Endpoint** — the Go server with the OpenAI Chat Completions interface
  between a coding client and the model. The client runs the tools
  ([ARCHITECTURE.md](reference/ARCHITECTURE.md), [ADR 0013](adr/0013-atlas-is-an-endpoint.md)).
- **V3 pipeline / inner layer** — the repair of non-trivial code files after a
  failed test, and the parse check
  ([ARCHITECTURE.md](reference/ARCHITECTURE.md)).
- **File tier (T1, T2)** — the rule that decides which file writes and edits
  go to the V3 pipeline. Configuration, data, style, text and shell files are
  T1, and so is a file of fewer than 10 lines. Another file is T2 when it has
  a source or markup extension or shows application logic. When
  `ATLAS_EVIDENCE_CHAIN=true`, the endpoint sends a write or edit of a T2 file
  to the pipeline for a repair after a failed test ([ARCHITECTURE.md § 4](reference/ARCHITECTURE.md#4-v3-pipeline-inner-layer)).
- **ASA** — activation-steering control vector nudging tool selection;
  per-model, on only when `ATLAS_CONTROL_VECTOR` names a vector ([SETUP.md](guides/SETUP.md)).
- **Tool-call grammar and form check** — llama-server builds a grammar from
  the tool list of each request. A tool call can then name only a listed
  tool, and its arguments take the shape of the parameter schema of that
  tool. ATLAS adds no grammar of its own. The endpoint checks the form of
  each tool call. When a call fails the check, the endpoint asks the model
  again, at most two times in one turn
  ([ARCHITECTURE.md § 3](reference/ARCHITECTURE.md#3-atlas-endpoint)).

---

## Read ATLAS start to finish

In order, each building on the last:

1. [../README.md](../README.md) — what and why
2. [GETTING_STARTED.md](guides/GETTING_STARTED.md) — the first hour
3. [SETUP.md](guides/SETUP.md) / [SETUP_MACOS.md](guides/SETUP_MACOS.md) — install
4. [CLI.md](reference/CLI.md) — the surface you actually touch
5. [TROUBLESHOOTING.md](guides/TROUBLESHOOTING.md) — failure modes and diagnosis
6. [CONFIGURATION.md](guides/CONFIGURATION.md) — every knob, per service
7. [ARCHITECTURE.md](reference/ARCHITECTURE.md) — how the pieces fit
8. [API.md](reference/API.md) — the full HTTP surface
9. [SOURCES.md](reference/SOURCES.md) — the research it stands on
10. [adr/](adr/README.md) — decisions 0001 through 0024, in order (0007 retired)
11. [SUPPORT_MATRIX.md](guides/SUPPORT_MATRIX.md) — claims and their evidence
12. [OPERATIONS.md](guides/OPERATIONS.md) — running it long-term
13. [../.github/CONTRIBUTING.md](../.github/CONTRIBUTING.md) (its Development workflow),
    [RELEASE.md](project/RELEASE.md),
    [CONTAINER_PACKAGING.md](project/CONTAINER_PACKAGING.md) — working on it
15. [../CHANGELOG.md](../CHANGELOG.md) — how it got here

---

## Repository map

Where things live: what each top-level folder owns. For how the pieces work together see
[ARCHITECTURE.md](reference/ARCHITECTURE.md); for the full API surface see [API.md](reference/API.md).

| Directory | Owns | More |
|---|---|---|
| `services/` | The services of the stack, one folder each. `proxy/` is the Go endpoint (`cmd/atlas-endpoint`): the OpenAI Chat Completions interface, the form gates and the V3 routing, with one package for each subject in `internal/`. `inference/` holds the llama-server Docker builds (CUDA / ROCm / Vulkan) and the model-neutral entrypoints. `sandbox/` is isolated multi-language code execution and shell, with workspace containment. `v3-service/` is the Python HTTP service for the V3 generation pipeline (`stages/` holds the pipeline stage modules, `graph/` the call-graph layer) and the tree-sitter structural tooling | [services/proxy/README.md](../services/proxy/README.md), [scripts/research/steering/README.md](../scripts/research/steering/README.md) |
| `clients/` | The clients of the endpoint in this repository, one folder each. A coding client, for example OpenCode, comes from outside this repository. `tui/` is the Bubbletea terminal interface, an optional debug tool: it shows the stages and the events of the endpoint (`/events`), and it can send one test message. `harness/` is the program that runs the tools of the editor extensions and asks for permission. `extensions/` holds the editor extensions: `extensions/vscode/` for VS Code and `extensions/jetbrains/` for the JetBrains IDEs. Each one has a chat that uses the program in `harness/`. Each one also shows the state of the endpoint in the status bar, shows the saved turns and can send one test message. | [reference/CLI.md § The terminal interface](reference/CLI.md#the-terminal-interface), [clients/harness/README.md](../clients/harness/README.md), [clients/extensions/vscode/README.md](../clients/extensions/vscode/README.md), [clients/extensions/jetbrains/README.md](../clients/extensions/jetbrains/README.md) |
| `atlas/` | Python CLI package: `atlas` subcommand dispatch (init, doctor, tier, model, onboard, compose, upgrade, rollback, diagnostics, config). It is the product's own package and stays at the root, where `pyproject.toml` builds it | — |
| `deploy/` | How the stack is deployed: `compose/` holds the Docker Compose overlays (rocm, vulkan, cpu, macos) layered on the root `docker-compose.yml`, and the dev-mode override example; `k3s/` holds the K3s manifest templates rendered from `atlas.conf` via envsubst | — |
| `scripts/` | Install, deploy, K3s, and CI/release automation; `scripts/eval/` is the maintainers' evaluation | [scripts/eval/README.md](../scripts/eval/README.md) |
| `.github/` | CI workflows, `CODEOWNERS`, `dependabot.yml`, `allowed_signers` for signed release tags, issue templates, and the community files GitHub reads: the contributor guide (`CONTRIBUTING.md`), the governance page (`GOVERNANCE.md`), the code of conduct and the security policy (`SECURITY.md`) | — |
| `tests/` | The Python tests, by the code they test: `atlas/` (the CLI), `v3-service/`, and by subject: `concurrency/`, `contracts/` (doc-link, version and config gates), `e2e/` (the acceptance suite CI runs), `infrastructure/`, `perf/`. Go tests sit beside their code (`*_test.go` in `services/proxy/`, `clients/tui/` and `clients/harness/`), and the extensions' tests in `clients/extensions/vscode/test/` and `clients/extensions/jetbrains/src/test/` | — |
| `docs/` | The pages, listed above by what you are trying to do. `guides/` holds installing, configuring, running and fixing ATLAS, and the support matrix; `reference/` holds the API, the CLI, the architecture and the sources, with the API's machine-readable schemas in `reference/schemas/`; `project/` holds how the project is run, checked and shipped (`gates.md` lists the checks on a pull request), `adr/` the decision records, and `lang/` the ja, ko and zh-CN copies. `reports/` is data: the raw traces of the withdrawn V3.0 ablation result, kept so the withdrawal can be checked. `assets/` holds files the README and the TUI demo read | [adr/README.md](adr/README.md) |

Root also holds the base Compose file `docker-compose.yml`, `atlas.conf.example` (K3s), `pyproject.toml`
(the `atlas` CLI entry point), and the standard `.env.example`. Dependencies are declared in `pyproject.toml` (the `atlas`
package), `.github/requirements/` (the CI locks), a `requirements*.txt` in each Python service, a `go.mod` in `services/proxy/`,
`clients/tui/` and `clients/harness/`, and the extensions' `package.json` and `build.gradle.kts`.
