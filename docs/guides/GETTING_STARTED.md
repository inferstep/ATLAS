# Getting Started with ATLAS

The first hour, start to finish: check that your machine can run ATLAS,
install it, verify the install, and complete a first task. This page links
into the detailed guides rather than repeating them — when a step needs more
depth, follow the link.

## Before you install

### What ATLAS is (and is not)

ATLAS is a local endpoint for coding clients: a model running on your own GPU,
wrapped in machinery that checks the replies of the model and repairs what
fails. A coding client, such as OpenCode, sends its requests to ATLAS. The
client owns the tools and the workspace. ATLAS runs locally and does not require a hosted model
or third-party model-provider API key. It creates a local per-installation
service token for communication between ATLAS services, and nothing is billed
per token.

One expectation to set: a compact local model with checked replies is a
different experience from a frontier hosted model. It shines on bounded,
well-described tasks and earns trust incrementally; it is not magic on
sprawling underspecified ones.

### Hardware reality check

Do this before downloading anything:

1. Find your GPU row in
   [SETUP.md § Pick your install path](SETUP.md#pick-your-install-path) —
   it names the recommended method **and the support level** for your
   hardware. Preview and Unsupported rows mean what they say.
2. Check what model fits your VRAM:
   [TROUBLESHOOTING.md § What fits on my GPU?](TROUBLESHOOTING.md#what-fits-on-my-gpu)
   (16 GB VRAM runs the reference models comfortably).
3. NVIDIA users on cards older than the RTX 50-series: read the CUDA
   compute-capability note in
   [SETUP.md](SETUP.md#cuda-compute-capability-dockerfilev31) first —
   the published image targets Blackwell GPUs and older cards need a
   one-time local rebuild.

### What the install actually does

The one-shot bootstrap installs Docker and your GPU runtime (via your distro
package manager, with sudo), clones the repo to `/opt/atlas`, downloads model
weights (~7 GB, hash-verified — this is the slow part), writes a `.env`, and
starts the containers of the engine, the V3 service and the endpoint, bound
to localhost only. Expect 10-30 minutes and
roughly 20 GB of disk. Everything it changes is listed in
[SETUP.md § Method 0](SETUP.md#method-0-one-shot-bootstrap), including the
pinned-release and review-before-running variants if you'd rather not pipe a
script into bash.

One security fact worth knowing before your first task: ATLAS does not
intentionally upload your repository or prompts to a hosted model or
ATLAS-operated service. ATLAS runs no code of the model. The coding client
runs the commands of the model on your machine, with the permissions and the
network access that the client gives. Review generated code, commands, and
diffs before you commit them.

## Install

Follow [SETUP.md](SETUP.md) (Linux) or [SETUP_MACOS.md](SETUP_MACOS.md)
(Apple Silicon). For most Linux + GPU machines it is one command:

```bash
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh | bash
```

## First launch

### Verify with atlas doctor

```bash
atlas doctor
```

Green checks mean the containers, the engine, the endpoint, the endpoint key
and the model file are ready. Warnings are explained inline; failures print the exact fix. Don't
proceed on failures — the error index in
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) covers every common one.

### The TUI at a glance

`atlas-tui` is an optional debug tool. It shows the stages and the events of
the endpoint while a client works. It can send one test message with `/chat`
([CLI.md § Send a test message in the terminal interface](../reference/CLI.md#send-a-test-message-in-the-terminal-interface)).
To build it and start it, see
[CLI.md § The terminal interface](../reference/CLI.md#the-terminal-interface).
The panes and the keys are in [CLI.md](../reference/CLI.md#panes).

## Your first task

Pick a small, bounded task in a **version-controlled** repository (or clone a
scratch one). Good first prompts describe one concrete change: "add a
`--verbose` flag to cli.py that prints timing per step" beats "improve the
CLI". Avoid running your first attempt in a repo with uncommitted work — not
because ATLAS is reckless, but because `git diff` is how you review it.

Give the task to a coding client such as OpenCode or Crush. `atlas connect`
connects the client to the endpoint; [USE_WITH_A_CLIENT.md](USE_WITH_A_CLIENT.md)
gives each step. Afterwards, review the change with `git diff`, run your
tests, and commit if you are satisfied.

## Bring your own model

Running a model that isn't in the registry? `atlas onboard` walks the
bring-your-own-GGUF flow ([CLI.md](../reference/CLI.md)).

## Where to go next

- [CLI.md](../reference/CLI.md) — everything the TUI and `atlas` subcommands can do
- [OPERATIONS.md](OPERATIONS.md) — day-2: upgrades, backups, runbooks
- [ARCHITECTURE.md](../reference/ARCHITECTURE.md) — how the pieces fit together
- [docs/README.md](../README.md) — the full documentation index
