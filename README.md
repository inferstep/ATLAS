<h1 align="center">A.T.L.A.S.</h1>
<p align="center"><b>Adaptive Test-time Learning and Autonomous Specialization</b></p>

```mermaid
flowchart LR
    client["Coding client<br/>owns the tools and the workspace"]
    endpoint["ATLAS endpoint<br/>checks each tool call"]
    engine["Engine: llama.cpp<br/>runs the local model"]
    client <-->|"request, reply"| endpoint
    endpoint <-->|"request, reply"| engine
```

<p align="center">
  <img src="https://img.shields.io/badge/version-V3.1.8-blue" alt="Version"/>
  <img src="https://img.shields.io/badge/license-AGPL--3.0-blue" alt="License"/>
  <img src="https://img.shields.io/badge/model-agnostic-green" alt="Model-agnostic"/>
</p>

<p align="center">
  <a href="https://github.com/inferstep/ATLAS/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/inferstep/ATLAS/test.yml?branch=main&label=tests" alt="Tests"/></a>
  <a href="https://github.com/inferstep/ATLAS/actions/workflows/install-test.yml"><img src="https://img.shields.io/github/actions/workflow/status/inferstep/ATLAS/install-test.yml?branch=main&label=install%20matrix" alt="Install matrix"/></a>
  <a href="https://github.com/inferstep/ATLAS/actions/workflows/codeql.yml"><img src="https://img.shields.io/github/actions/workflow/status/inferstep/ATLAS/codeql.yml?branch=main&label=codeql" alt="CodeQL"/></a>
  <a href="https://github.com/inferstep/ATLAS/actions/workflows/container-scan.yml"><img src="https://img.shields.io/github/actions/workflow/status/inferstep/ATLAS/container-scan.yml?label=container%20scan" alt="Container scan"/></a>
  <a href="https://github.com/inferstep/ATLAS/actions/workflows/verify-tags.yml"><img src="https://img.shields.io/github/actions/workflow/status/inferstep/ATLAS/verify-tags.yml?label=release%20signature" alt="Release signature"/></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/inferstep/ATLAS"><img src="https://api.scorecard.dev/projects/github.com/inferstep/ATLAS/badge" alt="OpenSSF Scorecard"/></a>
</p>

<p align="center">
  <a href="docs/lang/zh-CN/README.md"><img src="https://img.shields.io/badge/文档-简体中文-orange" alt="简体中文"/></a>
  <a href="docs/lang/ja/README.md"><img src="https://img.shields.io/badge/ドキュメント-日本語-orange" alt="日本語"/></a>
  <a href="docs/lang/ko/README.md"><img src="https://img.shields.io/badge/문서-한국어-orange" alt="한국어"/></a>
</p>


## 🌎 What is ATLAS?

**ATLAS is a local endpoint for coding clients that brings frontier-style reasoning and verification to compact open models.** It puts more of the work in the system around the model (tool-call checks, repair of invalid calls, context masking and reuse of the prompt cache) so smaller models can tackle real software work entirely on your own hardware, without a hosted API or per-token fees.

## 💡 Why ATLAS?

* **Get more from smaller models.** ATLAS repairs invalid tool calls and shortens old tool results, so that a long session fits the context window of the model.
* **Verify before accepting.** The endpoint checks each tool call of the model against the tool of the client, and it repairs an invalid call. The coding client runs the code and the tests.
* **Reuse finished compute.** With two or more engine slots, each active session keeps its own slot, so the engine can reuse the prompt text that it already processed. A new session can start from a saved engine state.
* **Run your own model.** Use a compatible GGUF model on NVIDIA, AMD, Apple Silicon, Vulkan, or CPU-supported hardware.
* **Keep control local.** ATLAS does not intentionally upload your repository or prompts to a hosted model or ATLAS-operated service. ATLAS runs no code of the model: the coding client runs the commands, with the network access that the client gives.
* **Own the full stack.** ATLAS is open source and self-hosted. It requires no hosted model or third-party model-provider API key; a local per-installation service token authenticates ATLAS services.

---

## 📰 Latest release

**[V3.1.8 "Maia"](https://github.com/inferstep/ATLAS/releases/tag/v3.1.8)** is the current release. Its notes are on that release page and in the [CHANGELOG](CHANGELOG.md).

## ⭐ Star History

<!-- Self-hosted chart: rendered weekly by .github/workflows/star-chart.yml
     onto the `star-history` asset branch (scripts/star-history-chart.py).
     Replaces the star-history.com embed, whose shared token pool
     rate-limits unpredictably. -->
<a href="https://github.com/inferstep/ATLAS/stargazers">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/inferstep/ATLAS/star-history/star-history-dark.svg" />
   <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/inferstep/ATLAS/star-history/star-history-light.svg" />
   <img alt="Star history chart" src="https://raw.githubusercontent.com/inferstep/ATLAS/star-history/star-history-light.svg" width="100%" />
 </picture>
</a>

<sub>Updated weekly (Mondays, via GitHub Actions).</sub>

---

## 🧱 What ATLAS Does

1. **[atlas-tui](docs/reference/CLI.md)** - optional Bubbletea debug tool of the endpoint. It shows the stages and the events, and it can send one test message with `/chat` ([CLI.md § Send a test message in the terminal interface](docs/reference/CLI.md#send-a-test-message-in-the-terminal-interface)). Build it and start it by hand ([CLI.md § The terminal interface](docs/reference/CLI.md#the-terminal-interface)).
   - [Live pipeline view](docs/reference/CLI.md#panes) - watch the stages of the endpoint stream in a pane
   - [Slash commands](docs/reference/CLI.md#slash-commands) - `/hide`, `/show`, `/copy`, and `/demo` for one raw model request

2. **[atlas-endpoint](docs/guides/USE_WITH_A_CLIENT.md)** - Go server with the OpenAI Chat Completions interface between a coding client and the local model. The client owns the tools and the workspace. `atlas serve` starts it and prints the connection data.
   - [Tool-call checks](docs/adr/0025-the-proxy-checks-tool-arguments-with-jsonschema.md) - checks the arguments of each tool call against the schema of the client's tool, and repairs an invalid call
   - Context masking - fits a request that is too long into the context window of the engine
   - Session slots - each session keeps an engine slot of its own
   - Release 3.x also ran atlas-proxy, a Go agent loop, and a sandbox that ran the code of the model. Release 4.0 removes them ([ADR 0015](docs/adr/0015-the-agent-loop-is-deleted.md), [ADR 0026](docs/adr/0026-atlas-runs-no-code-of-the-model.md)).

3. **[V3 service](docs/reference/ARCHITECTURE.md#4-v3-service)** - a service that makes a step-by-step plan and checks code with a parser. No chat request of release 4.0 uses it ([ADR 0031](docs/adr/0031-the-evidence-chain-leaves-release-4-0.md)). Its repair stages left release 4.0 ([ADR 0032](docs/adr/0032-the-repair-stages-leave-release-4-0.md)).

4. **[llama-server](docs/guides/CONFIGURATION.md#6-llama-server)** - local LLM inference on one consumer GPU.
   - GPU-accelerated quantized inference (Q6_K / Q4_K_M) - NVIDIA CUDA, AMD ROCm, Apple Metal (macOS hybrid), and Vulkan; Intel SYCL on the roadmap
   - [Tool-call grammar](docs/reference/ARCHITECTURE.md#one-request-with-tool-calls) - when a request has tools, each tool call names a listed tool, and its arguments take the shape of the parameter schema of that tool. ATLAS adds no grammar of its own.

Full documentation (setup, architecture, configuration, troubleshooting, and the [research behind each component](docs/reference/SOURCES.md)) lives in the [docs/](docs/) directory.

---

## 🚀 Get Started

Read the requirements at the end of this section first. The script uses `sudo`, so it can ask for your password. It installs Docker when Docker is missing.

One-shot install of the newest commit of `main`:
```bash
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh | bash
```

Prefer not to pipe a moving script into bash? Same installer, two more careful ways to run it:
```bash
# Pinned to a release: script, checkout, and images all at the signed tag
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/v3.1.8/scripts/atlas-bootstrap.sh \
  | ATLAS_BOOTSTRAP_REF=v3.1.8 bash
```

```bash
# Review before running
curl -fsSL -o atlas-bootstrap.sh https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh
less atlas-bootstrap.sh
bash atlas-bootstrap.sh
```

The script detects your distro (Ubuntu, Debian, RHEL, Fedora, Rocky, Alma) and your GPU vendor (NVIDIA → nvidia-container-toolkit; AMD → ROCm device passthrough), installs the appropriate runtime, downloads the model weights, and starts the stack. Expect 10-30 minutes; the model download is the bottleneck. If the script stops with an error, correct the cause that it prints, then run it again.

The install is in `/opt/atlas`. Log out and log in again, so that your shell finds `atlas` and can use Docker. Then run `atlas`. It prints the endpoint state and the command list.

To connect a coding client, for example [OpenCode](https://opencode.ai/), install the client first. The commands below are in release 4.0.0 and later. Run them in the install folder:

```bash
cd /opt/atlas
atlas key --new                 # one time: makes the key file that the client reads, and prints the key. A new key replaces the old one
atlas connect opencode --write  # shows each change to the settings of OpenCode, and asks you to type yes
```

The second command needs an endpoint that runs. The script starts it. If `atlas` does not show the state `ready`, run `atlas serve --detach`.

[Use ATLAS with a client](docs/guides/USE_WITH_A_CLIENT.md) continues with the first task. It also covers Crush and other clients.

**Requirements**

| | |
|---|---|
| GPU | 16 GB+ VRAM. NVIDIA (CUDA, Supported), AMD (ROCm, Community-tested), or Apple Silicon (Metal, macOS hybrid, Supported); Vulkan (Preview) covers most other GPUs. The prebuilt CUDA image targets Blackwell (RTX 50xx); older NVIDIA GPUs need a one-time local rebuild (see [SETUP.md § CUDA Compute Capability](docs/guides/SETUP.md#cuda-compute-capability-dockerfilev31)). Levels: [SUPPORT_MATRIX.md](docs/guides/SUPPORT_MATRIX.md); GPU list: [SETUP.md § Supported GPUs](docs/guides/SETUP.md#supported-gpus). To size a specific model to your card, see [What fits on my GPU?](docs/guides/TROUBLESHOOTING.md#what-fits-on-my-gpu). |
| Runtime | Docker (NVIDIA: + nvidia-container-toolkit; AMD: standalone Docker is enough) |
| Python | 3.9+ |
| Disk | ~20 GB CUDA / ~22 GB ROCm (model weights + container images) |

Apple Silicon runs natively through the macOS hybrid Metal path (native llama-server + Docker for the rest - see **[SETUP_MACOS.md](docs/guides/SETUP_MACOS.md)**); Intel Arc (SYCL) is on the roadmap. For the manual install path (Docker Compose, bare-metal, K3s) and the full set of bootstrap flags, see **[SETUP.md](docs/guides/SETUP.md)**.

---

## ⚠️ Known Limitations

- **Linux Docker stack, plus a native macOS path.** NVIDIA (Supported), AMD ROCm (Community-tested), and Vulkan (Preview) Docker paths exist today; Apple Silicon (Supported) runs via the native macOS hybrid Metal path ([#32](https://github.com/inferstep/ATLAS/issues/32)). Intel Arc / SYCL is Roadmap. Level definitions: [SUPPORT_MATRIX.md](docs/guides/SUPPORT_MATRIX.md).
- **ATLAS has no current benchmark result.** The V3.0 LiveCodeBench figure is withdrawn (see the [CHANGELOG](CHANGELOG.md#withdrawn-the-v30-livecodebench-result-746)), and no capability or reliability figure has been measured for the current release. Numbers will be published only after a re-measurement on held-out tasks; model-specific results are tracked in [#28](https://github.com/inferstep/ATLAS/issues/28). The [evaluation classes](docs/reports/README.md#evaluation-classes) explain what each study can show.

---

## 🗺️ Roadmap

What is planned and in progress lives on the [ATLAS Roadmap board](https://github.com/orgs/inferstep/projects/1).

---

## ❤️ Support ATLAS

ATLAS is built by a single college student in his free time on a single consumer GPU. If the project has been useful to you and you want to help keep it sustainable, please consider **[sponsoring on GitHub](https://github.com/sponsors/itigges22)**.

Sponsorship directly funds:

- **Compute & hardware** - more GPUs for faster benchmark iteration, access to architectures the maintainer can't afford (AMD ROCm, higher VRAM cards, cloud rentals for larger-model experiments).
- **Contributor bounties** - meaningful compensation for external contributors who put real time into substantive PRs, so ATLAS can grow faster than a single-person pace allows.
- **Research** - continued academic engagement around the architecture, from future workshop and conference submissions to paper writing and collaborations that validate and extend the approach.
- **Community** - continued support for the community and platforms ATLAS runs on, including documentation, user-facing channels, and educational content that help ATLAS reach more developers and better serve the ones already using it.

Every sponsor is credited in the release notes of the version they helped fund.

---

## 🤝 Contributing

ATLAS is developed in the open and welcomes contributors and core maintainers. Bug fixes, accelerator support, and larger subsystem work are all welcome.

Found a bug or hit a wall? **[Open an issue](https://github.com/inferstep/ATLAS/issues)** - you don't need to submit a fix. Bug reports and feedback help just as much as code.

See **[CONTRIBUTING.md](.github/CONTRIBUTING.md)** for guidelines and the [repository map](docs/README.md#repository-map) for an overview of the codebase layout.

---

## 📄 License

Licensed under the [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE).
