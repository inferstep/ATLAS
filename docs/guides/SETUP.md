# ATLAS Setup Guide

Four deployment methods: **one-shot bootstrap** (recommended for new installs), Docker Compose (manual), bare-metal, or K3s.

---

## Pick your install path

The install steps depend on your hardware + OS. Find the row that matches your setup, then jump to the linked section.

| Your hardware | OS | Recommended path | Support level ([matrix](SUPPORT_MATRIX.md)) |
|---|---|---|---|
| NVIDIA RTX 50-series / Blackwell (GB10) | Linux | [Method 0: bootstrap](#method-0-one-shot-bootstrap) or [Method 1: Docker](#method-1-docker-compose-recommended) | Supported — published CUDA image targets Blackwell |
| NVIDIA RTX 20/30/40, GTX 10xx, datacenter (V100/A100/H100/T4/L4) | Linux | [Method 1: Docker](#method-1-docker-compose-recommended) + one-time [local rebuild](#cuda-compute-capability-dockerfilev31) | Preview — local rebuild required |
| NVIDIA GPU | Windows (WSL2) | [Method 1: Docker — NVIDIA section](#method-1-docker-compose-recommended) | Unsupported — untested, no claims made; reports welcome |
| AMD GPU (RX 6000/7000, MI200+) | Linux | [Method 1: Docker — AMD ROCm](#amd-rocm--whats-different) | Community-tested ([GH #26](https://github.com/inferstep/ATLAS/issues/26)) |
| **Apple Silicon (M1/M2/M3/M4)** | **macOS** | **[SETUP_MACOS.md](SETUP_MACOS.md)** (dedicated guide — hybrid native Metal + Docker) | Supported (maintainer-verified, M2 Pro) |
| Intel Arc / Iris Xe | Linux | [Method 1: Docker — Vulkan](#vulkan--cross-vendor-fallback) | Preview — Vulkan is smoke-tested on lavapipe only; no real-GPU validation yet |
| Snapdragon X Elite (laptops) | Linux | [Vulkan](#vulkan--cross-vendor-fallback) + [arm64 section](#arm64) | Preview (Linux arm64). Windows on ARM is Unsupported |
| Older AMD GPU (Vega, RDNA1, no ROCm 6.x) | Linux | [Method 1: Docker — Vulkan](#vulkan--cross-vendor-fallback) | Preview |
| NVIDIA on ARM64 (DGX Spark, Jetson) | Linux | [arm64 section](#arm64) (CUDA via sbsa/l4t base swap) | Preview — build recipes provided, no device validated end-to-end yet (#115) |
| Raspberry Pi 5 | Linux | [Vulkan + arm64](#arm64) | Preview — expect CPU-tier perf |
| Intel Mac | macOS | None | Unsupported — Metal is Apple-Silicon-only, and Docker on macOS cannot use the GPU |
| CPU only, no GPU | any | [CPU-only install](#cpu-only) | Preview — smoke-test only, very slow |
| Kubernetes cluster | Linux | [Method 3: K3s](#method-3-k3s) | Preview. CI checks the templates and the K3s and Helm install. |
| Bare-metal / development | Linux | [Method 2: Bare Metal](#method-2-bare-metal) | Preview — manual validation only |

Don't see your setup? File an issue with `uname -a` output and `lspci | grep -i vga` (Linux) / `system_profiler SPDisplaysDataType` (Mac) and we'll add a row.

---

## Method 0: One-shot bootstrap

Single curl command that detects your distro, installs Docker + nvidia-container-toolkit, downloads model weights, and brings the stack up. Idempotent — safe to re-run.

> **NVIDIA pre-Blackwell GPUs (RTX 20/30/40-series, GTX 10xx, V100/A100/T4/L4/H100): read this first.**
> The published `atlas-llama` CUDA image is compiled for compute capability
> `120;121` (Blackwell — RTX 50xx, GB10) **only**. On older NVIDIA GPUs
> llama-server will fail at startup with
> `no kernel image is available for execution on the device`.
> Rebuild the inference image once for your GPU's architecture:
>
> ```bash
> # find your arch (drop the dot: 8.6 -> 86)
> nvidia-smi --query-gpu=compute_cap --format=csv,noheader
> docker compose build --build-arg CUDA_ARCH=86 llama-server   # example: RTX 30xx
> docker compose up -d --no-deps llama-server
> ```
> Full arch table: [CUDA Compute Capability](#cuda-compute-capability-dockerfilev31).

```bash
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh | bash
```

Or, from a checkout:
```bash
./scripts/atlas-bootstrap.sh
```

**Distributions the bootstrap accepts** (CI tests Ubuntu 22.04/24.04, Debian 12 and Rocky 9 — see the [support matrix](SUPPORT_MATRIX.md)):

| Family | Distros |
|---|---|
| Debian (apt-get) | Ubuntu 20.04+, Debian 11+ |
| RHEL (dnf) | RHEL 9+, Rocky 9+, AlmaLinux 9+, CentOS Stream 9+, Oracle Linux 9+ |
| Fedora (dnf) | Fedora 38+ |

Other distros with `ID_LIKE` matching one of the above (e.g. Linux Mint, Pop!_OS) are accepted with a warning. Distros not in this list — Arch, openSUSE, Alpine, NixOS — aren't tested and the script will refuse to run on them.

The bootstrap works around EPEL, the missing-libnvidia-ml.so.1 case (RHEL minimal installs), and the "user added to docker group but current shell doesn't see it yet" race; on RHEL-family hosts it warns when nouveau is loaded and prints the steps to blacklist it.

**Docker group security:** The bootstrap may add your user to the `docker`
group so Docker commands can run without `sudo`. Membership in the `docker`
group grants root-level privileges on the host. Only grant this access to
trusted users. To manage Docker installation and group membership yourself,
set `ATLAS_BOOTSTRAP_SKIP_DOCKER=1` before running the bootstrap.


**Model selection:** `.env.example` ships with no model selected. When the bootstrap creates `.env` and `ATLAS_MODEL_FILE` is empty, it writes the registry's default recommended model into `.env` (logged as it happens) so the one-shot flow completes without a wizard. Change the selection any time by editing `.env` or running `atlas init`. An existing non-empty selection is respected.

The install stops before the download when the selected registry model does not fit the graphics memory by estimate. The default model needs about 9.6 GiB by estimate, so the install stops on an 8 GB card. This figure is an estimate, not a measurement. You can then do one of these steps and run the install again:

- For a smaller model of your own, set `ATLAS_MODEL_URL`, `ATLAS_MODEL_FILE` and `ATLAS_MODEL_NAME` in `.env`.
- To use the selected model anyway, download its file by hand: `atlas model install <name> --no-lens`.

<a id="cpu-only"></a>
**Internal auth:** the bootstrap writes `secrets/service-token`, readable by the installing user only, and records that user's ids in `.env` as `ATLAS_PROXY_UID` and `ATLAS_PROXY_GID`, unless they are already set. When `ATLAS_SECRETS_DIR` names another folder, the bootstrap writes `service-token` in that folder instead, and it does not change the owner or the mode of that folder. If it cannot write the token there, it stops before the services start. A re-run keeps an existing token. On an older install it adds one, takes over a `secrets/` that Docker made as root, and recreates the services so they read it. Direct calls to a service then need the header `Authorization: Bearer <token>`; a call without it gets 401. `atlas` sends it for the installing user. Another user on the box cannot read the token, so their calls are refused.

**CPU-only / no-GPU hosts (Preview — smoke-test only).** ATLAS boots without a
GPU via the Vulkan image's lavapipe CPU rasterizer, but inference is very
slow; use this to verify the stack works, not for real coding sessions.

1. **The bootstrap refuses no-GPU hosts unless you opt in:**
   `ATLAS_BOOTSTRAP_SKIP_GPU=1 ./scripts/atlas-bootstrap.sh`
   It layers `deploy/compose/docker-compose.vulkan.yml` (+ `deploy/compose/docker-compose.cpu.yml` when
   `/dev/dri` is absent), writes the model selection and
   `ATLAS_BACKEND=vulkan|cpu` into `.env` itself, and skips the ASA build.
2. **Do not run `atlas init` on a GPU-less host** — the wizard intentionally
   refuses (exit 1) rather than write a `.env` it can't size. The bootstrap
   handles model selection; change models later via `atlas model install`.

Manual equivalent:

```bash
cp .env.example .env    # set ATLAS_MODEL_FILE and ATLAS_MODEL_NAME
atlas model install gemma-4-12b-it-Q4_K_M
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml -f deploy/compose/docker-compose.cpu.yml up -d
atlas doctor            # gpu check WARNS ("CPU-only mode — very slow"); warns exit 0
```

A `.env` made by hand gets no service token, so internal auth stays off there.
The bootstrap and `atlas init` write one.

**Firewall:** the Compose stack publishes every service on `127.0.0.1` only, so local use needs no firewall change and the bootstrap leaves firewalld alone by default. Set `ATLAS_BOOTSTRAP_OPEN_FIREWALL=1` to open the service ports (8090, 8099, 8070) for deployments that rebind services to a routable interface.

**Run modes — both work:**

```bash
# Run as your normal user; sudo elevates as needed (Docker install, etc).
# Install ends up owned by you.
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh | bash

# Run via sudo. SUDO_USER is detected, install still ends up owned by you.
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh | sudo bash

# Real root login (no sudo) — install owned by root. Only do this if there's
# no human user on the box (CI runner, container, etc).
```

**Cautious-install variants** (same script; for anyone who'd rather not
pipe a moving `main` script into bash):

```bash
# Pinned to a release: fetch the script AT the tag and install that tag.
# The checkout is pinned to the (SSH-signed) tag and ATLAS_IMAGE_TAG is
# pinned to the matching cosign-signed images.
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/v3.1.8/scripts/atlas-bootstrap.sh \
  | ATLAS_BOOTSTRAP_REF=v3.1.8 bash

# Review before running: download, read, then execute the same bytes.
curl -fsSL -o atlas-bootstrap.sh https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh
less atlas-bootstrap.sh
bash atlas-bootstrap.sh
```

**Configuration env vars:**

| Flag | Effect |
|---|---|
| `ATLAS_BOOTSTRAP_SKIP_DOCKER=1` | Don't install Docker (already managed) |
| `ATLAS_BOOTSTRAP_SKIP_GPU=1` | Skip the GPU runtime install (NVIDIA toolkit or ROCm setup). |
| `ATLAS_BOOTSTRAP_SKIP_MODELS=1` | Don't download model weights |
| `ATLAS_BOOTSTRAP_SKIP_COMPOSE=1` | Don't run `docker compose up` |
| `ATLAS_BOOTSTRAP_SKIP_ASA=1` | Skip the ASA steering-vector build (default: built after the services come up; skipped automatically when no GPU is available) |
| `ATLAS_BOOTSTRAP_OPEN_FIREWALL=1` | Open the service ports in firewalld (default: off — services bind loopback) |
| `ATLAS_BOOTSTRAP_NO_SUDO=1` | Fail instead of attempting sudo |
| `ATLAS_BOOTSTRAP_REF=vX.Y.Z` | Pin the install to a git tag/sha instead of tracking `main`; a `vX.Y.Z` value also pins `ATLAS_IMAGE_TAG` to the matching images |
| `ATLAS_INSTALL_DIR=/path` | Where to clone (default `/opt/atlas` — see below) |
| `ATLAS_REPO_URL=https://...` | Alternate repo URL |
| `ATLAS_DOWNLOAD_TRIES=3` | How often a download that fails is tried before the install stops (the pip downloads) |
| `ATLAS_DOWNLOAD_WAIT_SECONDS=5` | The wait between two tries of a download |

Set every other setting, for example `ATLAS_MODELS_DIR`, in `.env` and not in the shell: when the installer runs Docker through `sudo`, Compose does not get the values of the shell. The installer writes `~/` and `$HOME/` in `.env` out as the full path of your home folder.

**Downloads and logs.** The installer keeps its downloads and logs in a private temporary folder that it makes for the run. An install that passed removes the folder at the end. When the install failed, or a step warned and named its log, the folder is kept, and the last line of the output gives its path.

**NVIDIA downloads.** On Debian and Ubuntu, the installer checks the NVIDIA Container Toolkit signing key and sources list before it installs either file.
On the RHEL family, it checks each toolkit or CUDA repository file it downloads.
The script compares the SHA-256 checksum of each file with the value recorded in the script.
If a check fails, check your connection and run the installer again.
If it still fails, include the checksum name from the message in an [ATLAS issue](https://github.com/inferstep/ATLAS/issues).
Use an ATLAS release with an updated checksum if NVIDIA has changed the file.

**Why `/opt/atlas`?** It's the standard FHS prefix for system-wide third-party software, and it survives `$HOME` cleanup. One user owns the install: the service token is theirs alone. If you'd rather it land in your home dir:

```bash
curl -fsSL https://raw.githubusercontent.com/inferstep/ATLAS/main/scripts/atlas-bootstrap.sh \
  | ATLAS_INSTALL_DIR=$HOME/atlas bash
```

When complete, prints a green "ATLAS ready" banner with quick-start commands.

If you'd rather do each step manually, use Method 1 below.

---

## Prerequisites (All Methods)

| Requirement | Details |
|-------------|---------|
| **GPU** | 10 GB+ VRAM for the models with a lens bundle (by estimate; an 8 GB card needs a smaller model of your own; 16 GB recommended). NVIDIA (CUDA, Supported — the published image targets Blackwell; older cards need a one-time [local rebuild](#cuda-compute-capability-dockerfilev31)); AMD (ROCm, Community-tested); Apple Silicon (Metal, macOS hybrid, Supported — see [SETUP_MACOS.md](SETUP_MACOS.md)); Vulkan (Preview) is the cross-vendor fallback; Intel Arc (SYCL) is Roadmap. See [§ Supported GPUs](#supported-gpus). |
| **GPU drivers** | NVIDIA: proprietary drivers (`nvidia-smi` should show your GPU). AMD: `amdgpu-dkms` kernel driver (`/dev/kfd` must exist; `rocm-smi` should show your GPU). |
| **Python 3.9+** | With pip, for the CLI. Method 2 runs the services on the host: Python 3.12+ |
| **curl** | For downloading model weights |
| **Model weights** | A registry or BYO GGUF that fits the host. `atlas init` recommends one and writes the selection to `.env`. |

### Verify GPU

**NVIDIA:**

```bash
nvidia-smi
# Should show your GPU with driver version and VRAM
# If this fails, install NVIDIA proprietary drivers first
```

**AMD:**

```bash
rocm-smi --showproductname --showmeminfo vram
# Should show your GPU model and total VRAM
# If rocm-smi is missing or /dev/kfd doesn't exist, install ROCm:
#   RHEL 9: sudo dnf install -y https://repo.radeon.com/amdgpu-install/6.2/rhel/9.4/amdgpu-install-6.2.60200-1.el9.noarch.rpm
#           sudo amdgpu-install --usecase=dkms,rocm
#   Ubuntu: Follow https://rocm.docs.amd.com/projects/install-on-linux/
# Then REBOOT.
```

**Autodetect** — let `atlas tier` autodetect across vendors and tell you what it found:

```bash
pip install -e .
atlas tier              # prints detected GPU, tier classification, recommended settings
atlas tier --json       # machine-readable (for scripts)
```

---

## Method 1: Docker Compose (Recommended)

This is the most heavily exercised deployment method: CI validates the compose files and drives the full control plane deterministically (fake inference), and releases are smoke-tested under Compose on real hardware. Real GPU inference behavior is validated on the cards listed in the hardware table below, not in GitHub-hosted CI.

### Additional Prerequisites

**NVIDIA (CUDA):**
- **Docker** with [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), **or Podman** with the same toolkit
- ~20 GB disk space (model weights + container images)

**AMD (ROCm):**
- **Docker** alone — ROCm doesn't need a separate container runtime; passthrough via `--device=/dev/kfd --device=/dev/dri` is enough
- Your user must be in the `video` and `render` groups: `sudo usermod -aG video,render $USER` (then re-login)
- The first `up` compiles the ROCm llama-server image on your machine rather than pulling it (see [AMD ROCm — what's different](#amd-rocm--whats-different))

### Setup

```bash
# 1. Clone
git clone https://github.com/inferstep/ATLAS.git
cd ATLAS

# 2. Install the ATLAS CLI (puts `atlas` in ~/.local/bin)
pip install --user -e .

# Make sure ~/.local/bin is on your PATH so `atlas` resolves:
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *)
   echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
   source ~/.bashrc
;; esac

# 3. Select/install a model and write model-aware runtime sizing
atlas init

# 4. Optional: build the terminal interface, atlas-tui, by hand. See
#    docs/reference/CLI.md, "The terminal interface".

# 5. Review the environment generated by `atlas init`
#    ATLAS_MODEL_FILE and ATLAS_MODEL_NAME identify this installation's
#    selected model; they are intentionally not project-wide defaults.
${EDITOR:-vi} .env

# 6. Start the engine and the endpoint. The first run pulls the container
#    images, and this takes a few minutes. On ROCm, it builds llama-server.
#    When the endpoint is ready, the command prints the base URL, the API key
#    and the model name. It then stays in the foreground.
atlas serve

# 7. In a second terminal, connect a coding client, for example OpenCode
atlas connect opencode --write
```

`atlas serve` selects the Compose files of your backend, so the command is the same on NVIDIA, AMD ROCm and Vulkan hosts. To get the prompt back, run `atlas serve --detach`. For the other clients, see [Use ATLAS with a client](USE_WITH_A_CLIENT.md).

#### AMD ROCm — what's different

The ROCm path is identical to NVIDIA *except* for these four points:

1. **Bring up with both compose files** (`atlas init` writes this command into `.env`):
   ```bash
   docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d
   ```
   The override switches the llama-server image to the ROCm build, swaps the NVIDIA driver request for `/dev/kfd` + `/dev/dri` passthrough, and forces `ATLAS_BACKEND=rocm` so the entrypoint takes the HIP-tuning branch.

2. **The llama-server image is built on your machine, not pulled.** GHCR carries prebuilt CUDA and Vulkan llama images; there is no published `atlas-llama-rocm`, because CI has no AMD GPU to test one on (ROCm is Community-tested — see [SUPPORT_MATRIX.md](SUPPORT_MATRIX.md)). The override declares `pull_policy: build`, so `docker compose pull` skips llama-server and the `up` above compiles it from `services/inference/Dockerfile.rocm`; later builds reuse the layer cache. Every other ATLAS service still pulls its prebuilt image as usual. To build it ahead of time:
   ```bash
   docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
   ```

3. **No `nvidia-container-toolkit`** — ROCm doesn't need a separate container runtime, just kernel-level device access. Confirm your user is in the right groups:
   ```bash
   id -nG | tr ' ' '\n' | grep -E '^(render|video)$'
   # Should print both. If not:
   sudo usermod -aG video,render $USER
   # Then log out + back in (or: newgrp render)
   ```

4. **GPU compute target.** The default `Dockerfile.rocm` build is a "fat" image covering RDNA3 (7000 series), RDNA2 (6000 series), and CDNA2 (MI200) — `gfx1100;gfx1101;gfx1102;gfx1030;gfx90a`. For a smaller image targeted at your specific GPU, set `ATLAS_GFX_TARGET` before building:
   ```bash
   # Example: only build for RX 7900 XT/XTX
   ATLAS_GFX_TARGET=gfx1100 docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
   ```
   See [LLVM AMDGPU processor table](https://llvm.org/docs/AMDGPUUsage.html) for the gfx target of your card.

For "I have an unsupported GPU but ROCm sort-of works on it" cases (older Vega, RDNA1), see [TROUBLESHOOTING.md § AMD GPU is "unsupported" by ROCm](TROUBLESHOOTING.md#amd-gpu-is-unsupported-by-rocm-but-you-want-to-try-anyway-no-kernel-image-on-rocm) for the `ATLAS_HSA_OVERRIDE_GFX_VERSION` workaround.

#### Vulkan — cross-vendor fallback

When the native vendor backend isn't packaged for your hardware (Intel Arc, Snapdragon Adreno, older AMD without ROCm 6.x), Vulkan is the fallback. One Dockerfile covers AMD (Mesa RADV), Intel (Mesa ANV), NVIDIA (nvidia-container-toolkit), Snapdragon (Adreno), and CPU (Mesa lavapipe). It does not cover a Mac: Docker on macOS cannot use the GPU.

Use it when CUDA/ROCm isn't an option, or to smoke-test whether ATLAS boots on unusual hardware.

```bash
# Option A — let atlas init pick it for you
# (the wizard offers Vulkan when your GPU vendor's native backend isn't packaged,
#  or run with --backend vulkan to force it regardless of vendor):
atlas init --backend vulkan
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml up -d

# Option B — already-installed deployment, just switch the override file:
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml up -d
# (the entrypoint dispatches on ATLAS_BACKEND, which the compose overlay
#  sets to vulkan; .env's value is ignored when the overlay is in play)
```

What's different from CUDA/ROCm:

1. **No vendor-specific kernel driver requirement.** Vulkan ICDs live inside the image (`mesa-vulkan-drivers` covers AMD/Intel/CPU; NVIDIA's ICD comes from the nvidia-container-toolkit mount).
2. **`/dev/dri` passthrough only** — no `/dev/kfd`, no `--gpus all` (unless you're routing through the NVIDIA toolkit, in which case both still work).
3. **Per-GPU selection via `ATLAS_VK_DEVICE_SELECT`** instead of `CUDA_VISIBLE_DEVICES` / `HIP_VISIBLE_DEVICES`. Format is Mesa-standard: `"vendorID:deviceID"` (hex) or a substring of the device name. `ATLAS_GPU_INDEX` (numeric index, which the entrypoint passes on as `GGML_VK_VISIBLE_DEVICES`) also works.
4. **`atlas doctor`** runs a `_check_vulkan_via_docker` probe — but only when `ATLAS_BACKEND=vulkan` is set (otherwise it skips to keep CUDA/ROCm runs fast).

If you hit `vulkaninfo` showing only the `llvmpipe` CPU device when you expected a GPU, the kernel-side device passthrough failed — verify `/dev/dri/renderD*` exists on the host and your user is in the `video` + `render` groups (same as the ROCm requirement above).

<a id="arm64"></a>
#### arm64 hosts (#115)

ATLAS targets two CPU architectures: `x86_64` (default, all backends available) and `aarch64` (a subset of backends). Verify with `atlas doctor` — the `arch` check surfaces your architecture and which backends are available before the GPU check fires.

**Backend availability by architecture:**

| Backend | x86_64 | aarch64 | Notes |
|---|---|---|---|
| CUDA | yes (rockylinux9 base) | yes (sbsa or l4t base, build-arg swap) | DGX Spark = sbsa, Jetson = l4t |
| ROCm | yes | **no** | AMD has no arm64 ROCm release. Use Vulkan instead. |
| Vulkan | yes | yes (Mesa is multi-arch) | Universal fallback for all arm64 GPUs |
| CPU (lavapipe) | yes | yes | Slow but always works |

**Targeted arm64 devices:**

- **NVIDIA DGX Spark** (Grace-Blackwell GB10) — CUDA via sbsa base image, compute cap 12.0/12.1
- **NVIDIA Jetson Orin / AGX / Nano** — CUDA via l4t base image, compute cap 8.7
- **Apple Silicon (M1/M2/M3/M4)** — the native hybrid Metal install only; see [SETUP_MACOS.md](SETUP_MACOS.md)
- **Snapdragon X Elite** (Windows on ARM laptops) — Vulkan via the Adreno driver
- **Raspberry Pi 5** — Vulkan via Mesa V3D driver, expect CPU-tier performance
- **Ampere Altra / AWS Graviton workstations** — Vulkan via lavapipe (CPU fallback, since no consumer arm64 dGPU yet)

**Building the Vulkan image for arm64:**

```bash
# Multi-arch build that produces a single image manifest covering both archs:
docker buildx build --platform linux/amd64,linux/arm64 \
  -t atlas-llama-server:vulkan \
  -f services/inference/Dockerfile.vulkan services/inference/
```

**Building the CUDA image for arm64** (DGX Spark example):

```bash
# Swap to the sbsa-capable ubuntu base, build with --platform linux/arm64:
docker buildx build --platform linux/arm64 \
  --build-arg BUILDER_IMAGE=nvidia/cuda:12.9.0-devel-ubuntu22.04 \
  --build-arg RUNTIME_IMAGE=nvidia/cuda:12.9.0-runtime-ubuntu22.04 \
  -t atlas-llama-server:cuda-arm64 \
  -f services/inference/Dockerfile.v31 services/inference/
```

For Jetson, swap to `nvcr.io/nvidia/l4t-jetpack:r36.3.0` in both build args (l4t ships JetPack + CUDA + cuDNN as one image).

**Known gaps (#115 tracks these):**

- Only `atlas-llama-vulkan` is published for arm64 (on release tags); the CUDA llama image and the proxy, V3 and lens images are amd64 only, so arm64 users build those locally with the recipes above.
- The bootstrap installer is not tested on arm64 (its CI test runs on amd64 only).
- Reports from any of these devices are welcome: drop your `atlas doctor` output and `vulkaninfo --summary` on [#115](https://github.com/inferstep/ATLAS/issues/115).

### What Happens on First Run

1. Docker pulls the prebuilt container images from
   `ghcr.io/inferstep/atlas-{proxy,v3,lens,llama}`. The `atlas-proxy` image
   holds the endpoint program, `atlas-endpoint`. To build from
   source instead (the dev path), run
   `docker compose build` before the `up` step — see "Image source"
   below.
2. llama-server loads the 7GB model into GPU VRAM
3. All services start health checks
4. When llama-server and atlas-endpoint report healthy, `atlas serve` prints the connection data. With `ATLAS_CANDIDATES=true`, it also starts v3-service. The geometric-lens service starts only with the profile `lens`.

Subsequent `docker compose up -d` starts are fast (seconds) since images are cached.

### Image source: prebuilt vs from-source

`docker-compose.yml` declares both `image:` (GHCR) and `build:` (local
Dockerfile) for every service. Compose's default behavior:

| Command | What it does |
|---------|--------------|
| `docker compose up -d`            | Pull `image:` if not in local cache, else reuse local |
| `docker compose pull`             | Force pull latest tag from GHCR (overwrite local cache) |
| `docker compose build`            | Build from `Dockerfile` (overrides GHCR image) |
| `docker compose up -d --build`    | Always rebuild from source then start |

**Tag pinning.** The tag defaults to `latest`. To pin to a specific
version (recommended for production), set `ATLAS_IMAGE_TAG` in `.env`:

```env
ATLAS_IMAGE_TAG=3.1.3       # semver tag from a git release
ATLAS_IMAGE_TAG=sha-abc1234  # exact commit
ATLAS_IMAGE_TAG=dev          # bleeding edge from dev branch
```

Available tags are listed at <https://github.com/inferstep/ATLAS/pkgs/container/atlas-proxy>
(swap `atlas-proxy` for the other image names: `atlas-v3`,
`atlas-lens`, `atlas-llama`).

Edge cases: `compose pull` fails with `unauthorized` on a package still
private to GHCR — authenticate with a `read:packages` token or build from
source instead. `compose pull` also overwrites a locally-built image sharing
the same tag; while iterating on a service, skip the pull or set
`ATLAS_IMAGE_TAG=dev-local` so local and registry images live under
different tags. To pull a fork's images, set `ATLAS_GHCR_OWNER=<your-username>`
in `.env`.

### Verify Installation

The fastest way is **`atlas doctor`**. It checks the host (Docker, Compose,
CPU architecture, GPU) and then the services that `atlas serve` starts: the
containers, the engine, the endpoint, the endpoint key, the session store,
the model file and the image tags. It prints each result when the check is
complete. The exit code is 0 when no check fails, and 1 when a check fails.
`atlas-bootstrap.sh` runs it at the end of the install.

```bash
atlas doctor              # all checks; sends no chat request
atlas doctor --live       # only send one test chat to the endpoint and check its saved turn
atlas doctor --json       # machine output, for scripts/CI (buffered, one JSON document)
atlas doctor -v           # verbose: show detail for each check
```

`atlas doctor --quick` does the same checks as `atlas doctor`. It stays for
older scripts. For each check and its fix, see
[CLI.md § Check the install](../reference/CLI.md#check-the-install).

If you'd rather check by hand:

```bash
# Hit each health endpoint
curl -s http://localhost:8080/health | python3 -m json.tool   # llama-server
curl -s http://localhost:8090/health | python3 -m json.tool   # atlas-endpoint
# Only when ATLAS_CANDIDATES=true:
curl -s http://localhost:8070/health | python3 -m json.tool   # v3-service
# Only with the profile lens:
curl -s http://localhost:8099/health | python3 -m json.tool   # geometric-lens
```

Each health endpoint returns `"status": "ok"` or `"status": "healthy"`.
The endpoint also gives `"session_store": "ok"`. When it cannot save
conversations, it gives `"status": "degraded"` and `"session_store": "store_off"`.

> **Note:** Bare `atlas` prints the endpoint state and the command list. It needs no terminal. To use the terminal interface, build and start `atlas-tui` by hand ([CLI.md § The terminal interface](../reference/CLI.md#the-terminal-interface)).

### Stopping

```bash
docker compose down          # Stop all services (preserves images)
docker compose down --rmi all  # Stop and remove images (next start pulls them again)
```

### Logs and updates

Follow a service's logs: [OPERATIONS.md § Logs](OPERATIONS.md#logs). Update an install: [OPERATIONS.md § Standard upgrade](OPERATIONS.md#standard-upgrade).

### Uninstalling

```bash
# Stop and remove the containers, network, and named volumes
docker compose down -v

# Remove the published images
docker images "ghcr.io/*/atlas-*" -q | xargs -r docker rmi

# Remove the CLI, and atlas-tui if you built it
pip uninstall atlas
rm -f ~/.local/bin/atlas-tui
rm -rf ~/.cache/atlas-tui          # the sessions of an earlier atlas-tui

# The repo checkout, .env, and downloaded models live wherever you put
# them — delete the checkout and its models/ directory to reclaim the
# disk (models are the multi-GB part).
```

K3s installs use `scripts/install/uninstall.sh` instead, which tears down the
manifests and (optionally) the K3s node itself. With `--data` it also
removes the data folder and the projects folder, where your own projects
are; with `--models`, the model files. Before it asks, it lists each folder
that it will remove, with its path.

---

## Method 2: Bare Metal

Run the engine and the endpoint as local processes without containers. Useful for development or systems where Docker isn't available.

This walk-through starts only llama-server and atlas-endpoint. The candidates of the V3 service are off by default, and the endpoint does not use the Geometric Lens, so the walk-through does not start them. ATLAS runs no code of the model: the coding client runs its tools in its own workspace.

### Additional Prerequisites

| Requirement | Details |
|-------------|---------|
| **Go 1.26.12+** | For building atlas-endpoint and the atlas-tui client (older Go toolchains auto-fetch it) |
| **llama.cpp** | Built from source with CUDA (see [llama.cpp build instructions](https://github.com/ggml-org/llama.cpp?tab=readme-ov-file#build)) |

### Build

```bash
# 1. Clone and install Python CLI
git clone https://github.com/inferstep/ATLAS.git
cd ATLAS
pip install -e .

# 2. Select and install a registry model (or place a BYO GGUF in models/)
atlas model recommend
atlas model install <registry-name>

# 3. Build the endpoint
cd services/proxy
go build -o ~/.local/bin/atlas-endpoint ./cmd/atlas-endpoint
cd ../..

# 4. Make the client key in secrets/endpoint-key
atlas key --new
```

### Start Services

Start each service in a separate terminal (or use `&` and redirect to log files):

```bash
# Terminal 1: llama-server (GPU)
llama-server \
  --model "models/$ATLAS_MODEL_FILE" \
  --host 127.0.0.1 --port 8080 \
  --ctx-size 32768 --n-gpu-layers 99 --no-mmap \
  --flash-attn on --fit off --jinja

# Terminal 2: atlas-endpoint (from the ATLAS folder)
ATLAS_ENDPOINT_KEY_FILE="$PWD/secrets/endpoint-key" \
atlas-endpoint
```

The endpoint listens on `127.0.0.1:8090` and sends its requests to the engine at `http://localhost:8080`.
To change these values, set `ATLAS_PROXY_HOST`, `ATLAS_PROXY_PORT` and `ATLAS_INFERENCE_URL`.

### Check the endpoint

```bash
curl -s http://localhost:8090/health    # gives "status": "ok"
atlas key                               # prints the client key for your coding client
```

The base URL for a coding client is `http://127.0.0.1:8090/v1`. See [Use ATLAS with a client](USE_WITH_A_CLIENT.md).
`atlas serve` and `atlas doctor` read the Docker Compose stack, so they do not apply to this method.

---

## Method 3: K3s

Kubernetes deployment with GPU scheduling, health probes, and resource limits. This method is in preview.
The K3s preview deploys the engine, the lens, the V3 service and the endpoint.
CI renders the templates, installs K3s and Helm, and checks that a node is Ready.
Then CI deploys the endpoint with a fake engine and checks the client key through the endpoint NodePort.
The GPU Operator and the deployment of the engine on a GPU remain outside this test.

> **Network exposure.** This method publishes the three services and the endpoint as NodePorts (defaults `32735`, `31144`, `30070`, and `30080` for the endpoint). A NodePort answers on every network address of the node, not only on `127.0.0.1`, so other machines on the same network can reach the services. The endpoint checks the client key, and the services check the service token. Use this method only on a network you trust, or close these ports to other machines with the host firewall. The Docker Compose method binds every published port to `127.0.0.1`.

### Additional Prerequisites

| Requirement | Details |
|-------------|---------|
| **K3s** | Single-node or multi-node cluster |
| **NVIDIA GPU Operator** or **device plugin** | GPU must be visible as `nvidia.com/gpu` resource |
| **Helm** | For GPU Operator installation |
| **Podman or Docker** | For building container images |

### Automated Install

The install script handles the complete setup — K3s installation, GPU Operator, container builds, and deployment:

```bash
# 1. Configure
cp atlas.conf.example atlas.conf
# Edit atlas.conf: model paths, context size, NodePorts

# 2. Run the installer (requires root)
sudo scripts/install/install.sh
```

The installer will:
1. Check prerequisites (NVIDIA drivers, GPU VRAM, system RAM)
2. Install K3s if not already running
3. Install the checked NVIDIA GPU Operator chart with Helm if the cluster cannot see the GPU
4. Make the Secret `atlas-secrets` with the client key (`endpoint-key`) and the service token (`service-token`). An existing Secret gets only the keys that it does not have.
5. Build container images and import to K3s containerd
6. Make the session folder of the endpoint, `$ATLAS_DATA_DIR/endpoint`
7. Generate manifests from `atlas.conf` via envsubst
8. Deploy to the `atlas` namespace
9. Wait for all services to be healthy

The installer also deletes the Deployments and Services of the 3.x services that an earlier install made, so that the endpoint can take the node port `30080`.

At the end, the installer prints the base URL of the endpoint and the command that prints the client key. Give both to your coding client:

```bash
# Base URL: http://<node address>:30080/v1
kubectl get secret atlas-secrets -n atlas -o jsonpath='{.data.endpoint-key}' | base64 -d
```

The installer checks the SHA-256 checksum of the chart before it calls Helm.
If the chart check fails again after you retry, report `GPU_OPERATOR_CHART_SHA256` in an [ATLAS issue](https://github.com/inferstep/ATLAS/issues).
Use an ATLAS release with an updated checksum if NVIDIA has changed the chart.

### Manual Deploy

If K3s is already running with GPU support:

```bash
# 1. Configure
cp atlas.conf.example atlas.conf
# Edit atlas.conf

# 2. Build and import images
scripts/install/build-containers.sh

# 3. Generate manifests from atlas.conf
scripts/install/generate-manifests.sh

# 4. On a new install, make the namespace, the Secret with the client key and the service token,
#    and the session folder of the endpoint ($ATLAS_DATA_DIR/endpoint)
kubectl create namespace atlas
( umask 077; keys=$(mktemp -d)
  openssl rand -hex 32 > "$keys/endpoint-key"
  openssl rand -hex 32 > "$keys/service-token"
  kubectl create secret generic atlas-secrets -n atlas \
    --from-file="$keys/endpoint-key" --from-file="$keys/service-token"
  rm -rf "$keys" )
sudo install -d -o 1001 -g 1001 -m 0700 /opt/atlas/data/endpoint

# 5. Remove the 3.x services of an earlier install, if any. The endpoint takes their node port 30080.
kubectl delete -n atlas deployment,service atlas-proxy sandbox --ignore-not-found

# 6. Deploy
kubectl apply -n atlas -f manifests/

# 7. Verify
scripts/install/verify-install.sh
```

### K3s-Specific Configuration

K3s uses `atlas.conf` (not `.env`) for configuration. The HTTP contracts are the same as Docker Compose. Besides the deployment plumbing below, two runtime settings differ: K3s runs llama-server with `ATLAS_EMBED_POOLING=mean` (Compose: `none`), and each pod reads its keys from the Secret `atlas-secrets`:

| Setting | Docker Compose | K3s |
|---------|---------------|-----|
| Config file | `.env` | `atlas.conf` |
| Service exposure | Host ports (`8080`, `8099`, `8070`, and `8090` for the endpoint) | NodePorts (`32735`, `31144`, `30070`, and `30080` for the endpoint) |
| Model files | Bind mount (`ATLAS_MODELS_DIR` → `/models:ro`) | `hostPath` on the GPU node (`ATLAS_MODELS_DIR`, `Directory`, ro) |
| Stateful storage | Named volume (`v3-telemetry`) | `hostPath` session folder of the endpoint (`ATLAS_DATA_DIR/endpoint`) |
| Keys | Files in `secrets/` | Secret `atlas-secrets` (`endpoint-key`, `service-token`) |
| GPU allocation | `deploy.resources.reservations.devices` (nvidia) | `resources.limits.nvidia.com/gpu: 1` (requires GPU Operator or device plugin) |

Model + runtime parameters use different keys in the two modes: Compose reads `ATLAS_MODEL_FILE`, `ATLAS_CTX_SIZE`, `ATLAS_PARALLEL_SLOTS` and `ATLAS_KV_TYPE_K`/`_V` from `.env`; K3s reads `ATLAS_MAIN_MODEL`, `ATLAS_CONTEXT_LENGTH` and `ATLAS_PARALLEL_SLOTS` from `atlas.conf`. Flash attention and `--embeddings` are always on (set by the llama-server entrypoint) — see `atlas.conf.example` and `.env.example`.

See [CONFIGURATION.md](CONFIGURATION.md) for the full `atlas.conf` reference.

### Verify K3s Deployment

```bash
# Check pods
kubectl get pods -n atlas

# Check GPU allocation
kubectl describe nodes | grep nvidia.com/gpu

# Run verification suite
scripts/install/verify-install.sh
```

> **Note:** Docker Compose is the most heavily-exercised deployment method (CI runs against it; every release is smoke-tested under Compose). K3s manifests are generated from `deploy/k3s/*.yaml.tmpl` at deploy time via `scripts/install/generate-manifests.sh` (or `install.sh`'s `process_templates` step). Templates consume the model selected in `atlas.conf`; benchmark numbers in CHANGELOG record their own frozen model/configuration.

---

## Hardware Sizing

ATLAS classifies GPUs into 5 tiers and recommends a registry model + context
size + parallel-slots configuration per tier. These are current registry
recommendations, not hard-coded runtime requirements. Run `atlas tier` to see
which tier your hardware lands in and the exact `.env` values to use.

| Tier | VRAM | Recommended model | Context | Slots | Example GPUs |
|------|------|-------------------|--------:|------:|--------------|
| **cpu** | n/a | [CPU-only install](#cpu-only) — Preview, smoke-test only | n/a | n/a | (no GPU) |
| **small** | 8–12 GB | Qwen3.5 7B Q4_K_M (4.4 GB) | 8K | 1 | RTX 3060/4060 8GB, T4 |
| **medium** | 12–20 GB | Gemma 4 12B Q4_K_M (6.6 GB) | 64K | 2 | RTX 4060/5060 Ti 16GB, 3080 Ti, 4070 Ti Super |
| **large** | 20–32 GB | Qwen3.5 14B Q5_K_M (10.5 GB) | 64K | 2 | RTX 3090, 4090, 5090 24GB |
| **xlarge** | 32 GB+ | Qwen3.5 32B Q5_K_M (23 GB) | 64K | 2 | RTX 5090 32GB, A6000, A100, H100 |

The context is the total of all slots: 64K with 2 slots gives each slot 32K.

The small, large and xlarge models have no download source and no lens bundle yet, so `atlas init` picks Gemma 4 12B Q4_K_M instead. To run one of them, install your own GGUF (`atlas model install --url`) and build its bundle (`atlas bench`, then `atlas lens build --from-results`): requests are refused until it has one.

The models with a lens bundle, Gemma 4 12B Q4_K_M and Qwen3.5-9B-Q6_K, need about 10 GB of graphics memory by estimate. An 8 GB card needs a smaller model of your own. When the model that `atlas init` offers does not fit by the estimate, `atlas init` prints a warning before the download and asks you to confirm. The default answer is No. `atlas init --yes` stops with exit code 1 and downloads nothing. `atlas init --skip-download` defaults to Yes, and it writes the settings for a model file of your own.

```bash
atlas tier              # classify this host + show recommendations
atlas tier list         # show all 5 tier definitions
atlas tier fit          # size the runtime for the CONFIGURED model + GPU
atlas tier --json       # machine output (for scripts)
atlas tier --raw        # just the probe (no classification)
```

The tier table gives per-VRAM-band starting points; **`atlas tier fit`**
refines them for the *specific* model you run — it reads the GGUF's KV
geometry plus your GPU's VRAM and solves for the largest context that
stays fully on-GPU (`atlas tier fit --write` applies the result to
`.env`). Run it whenever you change `ATLAS_MODEL_FILE` or the GPU. See
[CLI.md § atlas tier fit](../reference/CLI.md#atlas-tier-fit), and
[TROUBLESHOOTING.md § What fits on my GPU?](TROUBLESHOOTING.md#what-fits-on-my-gpu)
for pre-download sizing guidance.

The medium tier is the ATLAS development target — `atlas-bootstrap.sh`
defaults to its model. When `.env` has the default layout (`ATLAS_CTX_SIZE=65536` and no slot, cache or batch setting), the install sizes the engine for your model and graphics card before it starts the containers. A layout that you set in `.env` stays. When no graphics memory is found or nothing fits, the install prints a warning and keeps the default layout: 65536 tokens of context and 2 slots. For other tiers, run
**`atlas init`** (the first-run wizard) after the bootstrap
completes. It probes hardware via `atlas tier`, picks the right model
from the registry, downloads it with SHA verification, and rewrites
`.env`. Re-run with `atlas init --reconfigure` whenever your hardware
or model registry default changes; after a wizard run, `atlas tier fit
--write` tightens the wizard's tier-level defaults to the chosen model.

`--reconfigure` keeps the model folder and the key folder
(`ATLAS_MODELS_DIR` and `ATLAS_SECRETS_DIR`). It writes the other settings
again from the defaults. The old file stays in `.env.bak`.

| Resource | Minimum | Recommended | Notes |
|----------|---------|-------------|-------|
| GPU VRAM | 10 GB by estimate for the models with a lens bundle (8 GB needs a smaller model of your own) | 16 GB | See tier table above |
| System RAM | 12 GB | 16 GB+ | PyTorch runtime + container overhead |
| Disk | 20 GB | 25 GB | Model (4.4–23 GB depending on tier) + container images (5–8 GB) + working space |
| CPU | 4 cores | 8+ cores | V3 pipeline is CPU-intensive during repair phases |

### Supported GPUs

Any GPU with 8 GB+ VRAM and a llama.cpp-supported backend:

| Vendor | Backend | Status | Build path | Tested cards |
|---|---|---|---|---|
| NVIDIA (Blackwell — RTX 50xx, GB10) | CUDA | Supported (published image) | `services/inference/Dockerfile.v31` | RTX 5060 Ti 16GB (primary dev) |
| NVIDIA (pre-Blackwell — RTX 20xx–40xx, GTX 10xx, V100/A100/H100/T4/L4) | CUDA | Preview — one-time [local rebuild required](#cuda-compute-capability-dockerfilev31) | `services/inference/Dockerfile.v31` + `--build-arg CUDA_ARCH=<cc>` | — (upstream llama.cpp supports these; no maintainer validation on ATLAS) |
| AMD | ROCm / HIP | Community-tested | `services/inference/Dockerfile.rocm` | RX 7900 XTX (community smoke-test, [GH #26](https://github.com/inferstep/ATLAS/issues/26)) |
| Apple Silicon | Metal | Supported (macOS hybrid: native llama-server + Docker, [#32](https://github.com/inferstep/ATLAS/issues/32)) | `scripts/install/atlas-setup-macos.sh` + `deploy/compose/docker-compose.macos.yml` | M2 Pro 32GB (verified); M3/M4 (target) |
| Any (cross-vendor fallback) | Vulkan | Preview | `services/inference/Dockerfile.vulkan` | lavapipe (CPU ICD) smoke-tested; no real-GPU validation yet |
| Intel Arc | SYCL | Roadmap — Intel Arc uses Vulkan today | TBD | Arc A770 16GB (target) |

`atlas tier` auto-detects across vendors and picks the largest-VRAM GPU. Override with `ATLAS_GPU_VENDOR=amd` or `ATLAS_GPU_INDEX=1` if you have multiple GPUs and want a specific one.

#### CUDA Compute Capability (Dockerfile.v31)

`services/inference/Dockerfile.v31` compiles llama.cpp for a specific CUDA compute capability. The default — and what the published `atlas-llama` image on GHCR is built with — is `120;121` (Blackwell: RTX 50xx, GB10) **only**. The published image contains no kernels for earlier GPUs, and its embedded PTX cannot be JIT-compiled downward, so on RTX 20/30/40-series, GTX 10xx, and pre-Blackwell datacenter cards (V100/A100/H100/T4/L4) llama-server fails at startup with `no kernel image is available for execution on the device`. You must rebuild the inference image once for your architecture. (A local build with the wrong arch value fails earlier, with `nvcc fatal: unsupported gpu architecture`.)

Find your GPU's arch, then rebuild with `--build-arg CUDA_ARCH=<value>`:

```bash
# Your GPU's compute capability (drop the dot: 8.9 -> 89)
nvidia-smi --query-gpu=compute_cap --format=csv,noheader

# Compose-native rebuild — only llama-server is rebuilt, the other
# services keep using the GHCR images:
docker compose build --build-arg CUDA_ARCH=89 llama-server
docker compose up -d --no-deps llama-server

# Or build the image directly:
podman build --build-arg CUDA_ARCH=89 -f services/inference/Dockerfile.v31 -t llama-server:local services/inference/

# Multiple archs (semicolon-separated) — build a fat binary for Ampere + Ada + Hopper
docker compose build --build-arg CUDA_ARCH="86;89;90" llama-server
```

Common values:

| Arch | Architecture | Cards |
|------|--------------|-------|
| `60`, `61` | Pascal | GTX 10xx, Tesla P4/P40 |
| `70` | Volta | V100 |
| `75` | Turing | RTX 20xx, T4 |
| `80`, `86` | Ampere | A100, RTX 30xx |
| `89` | Ada Lovelace | RTX 40xx, L4 |
| `90` | Hopper | H100 |
| `100`, `120`, `121` | Blackwell | B100, RTX 50xx |

#### AMD GPU Targets (Dockerfile.rocm)

`services/inference/Dockerfile.rocm` compiles llama.cpp's HIP backend for one or more `gfx` targets. The default is a fat build covering the most common consumer + datacenter AMD GPUs: `gfx1100;gfx1101;gfx1102;gfx1030;gfx90a`.

Override at build time with `--build-arg GFX_TARGET=<value>` (or via `ATLAS_GFX_TARGET` env var, which the compose override forwards):

```bash
# Single target — RX 7900 XT/XTX only (smaller image)
ATLAS_GFX_TARGET=gfx1100 docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server

# Two targets for RDNA3 + RDNA2 mixed-fleet
docker build --build-arg GFX_TARGET="gfx1100;gfx1030" -f services/inference/Dockerfile.rocm -t atlas-llama-rocm:custom services/inference/
```

Common values:

| Target | Architecture | Cards |
|--------|--------------|-------|
| `gfx1100` | RDNA3 (Navi 31) | RX 7900 XT, 7900 XTX, 7900 GRE |
| `gfx1101` | RDNA3 (Navi 32) | RX 7800 XT, 7700 XT |
| `gfx1102` | RDNA3 (Navi 33) | RX 7600, 7600 XT |
| `gfx1030` | RDNA2 (Navi 21) | RX 6800, 6800 XT, 6900 XT, 6950 XT |
| `gfx1031` | RDNA2 (Navi 22) | RX 6700 XT, 6750 XT |
| `gfx1032` | RDNA2 (Navi 23) | RX 6600, 6600 XT, 6650 XT |
| `gfx90a` | CDNA2 | MI210, MI250, MI250X |
| `gfx942` | CDNA3 | MI300X |
| `gfx900` | Vega | Vega 56/64 (may need HSA override — see TROUBLESHOOTING.md) |
| `gfx1200` | RDNA4 (Navi 44) | RX 9060 XT |
| `gfx1201` | RDNA4 (Navi 48) | RX 9070, 9070 XT |

> **RDNA4 (gfx1200/gfx1201) users:** set `ATLAS_ROCM_TAG=7.2.3-complete` and set `ATLAS_GFX_TARGET` to your card’s target. The default build omits both RDNA4 targets. ROCm 7.0+ supports these targets natively; do not set `ATLAS_HSA_OVERRIDE_GFX_VERSION`. See [TROUBLESHOOTING.md § RDNA4](TROUBLESHOOTING.md) for details.

Your GPU's gfx target: `rocminfo | grep -i gfx | head -1` (or look it up in the [LLVM AMDGPU processor table](https://llvm.org/docs/AMDGPUUsage.html)).

---

## Geometric Lens Weights (Optional)

The endpoint does not use the Geometric Lens ([ADR 0014](../adr/0014-the-lens-is-removed.md)). The lens service starts only with the profile `lens`: set `COMPOSE_PROFILES=endpoint,lens` in `.env`. Release 3.x needed the lens for each request ([ADR 0011](../adr/0011-the-lens-is-required.md)). The lens needs C(x) and G(x) weights for the served model. A lens that has weights but no calibration yet is accepted: it scores, and its threshold interventions wait for calibration.

Models listed with lens artifacts in [SUPPORT_MATRIX.md](SUPPORT_MATRIX.md) get them from `atlas model install-artifacts`. Pre-trained weights and training data are also available on HuggingFace:

**[ATLAS Dataset on HuggingFace](https://huggingface.co/datasets/itigges22/ATLAS)** — includes embeddings, training data, and weight files.

Place weight files in `services/geometric-lens/geometric_lens/models/` (or mount via `ATLAS_LENS_MODELS` in Docker Compose). The service loads them automatically on startup.

For a model with no weights, build them from your own benchmark data. `atlas bench` runs the model on the benchmark tasks directly (baseline mode: V3 stages off, one candidate per task), so it works before the lens has weights. The whole loop is CLI-driven:

```bash
atlas bench --run-id mymodel_lens --tasks 200    # generate + self-label one candidate per task
atlas lens build --force --from-results benchmark/results/mymodel_lens/v3_lcb/per_task
```

`atlas lens build` trains both lens halves, calibrates the thresholds, and writes a `provenance.json` manifest into the activated bundle. See [CLI.md § atlas lens](../reference/CLI.md#atlas-lens).

### Bringing your own llama-server

To run inference yourself — a host-native build, a remote box, or llama.cpp in
router mode — point the three consuming services at it and stub the bundled
container. Create `docker-compose.override.yml`:

```yaml
services:
  llama-server:                      # stub the bundled one out
    command: ["sleep", "infinity"]
    entrypoint: []
    healthcheck:
      test: ["CMD", "true"]
    deploy:
      resources:
        reservations:
          devices: !reset []         # drop the base file's GPU reservation
  geometric-lens:
    environment:
      LLAMA_URL: http://host.docker.internal:8080
      LLAMA_EMBED_URL: http://host.docker.internal:8080
  v3-service:
    environment:
      ATLAS_INFERENCE_URL: http://host.docker.internal:8080
  atlas-endpoint:
    environment:
      ATLAS_INFERENCE_URL: http://host.docker.internal:8080
```

`host.docker.internal` resolves on Linux as well as macOS: the compose file
maps it via `extra_hosts: host.docker.internal:host-gateway` on every service
that needs it. You do not need the docker0 gateway address (`172.17.0.1`)
directly, though it is what that mapping resolves to.

**Router mode.** `llama-server --models-preset` rejects any request without a
`model` field (`model name is missing from the request`). Set `ATLAS_MODEL_NAME`
in `.env` to the served model's name. `atlas connect` writes this name into the
client configuration, and the endpoint sends the model name of the client to the
engine. Single-model servers ignore it.

Without a secrets directory, internal service auth is off. `atlas init` creates
it and the token.

### Bringing your own model

To swap in a non-default GGUF, see [CONFIGURATION.md § Adding your own model](CONFIGURATION.md#adding-your-own-model-drop-in--unregistered) and [CLI.md § atlas lens](../reference/CLI.md#atlas-lens).

---

## ASA Steering Vector (Auto-Built)

A residual-stream steering vector that biases the model toward
`structural_edit` over `edit_file` for whole-function / class / element
rewrites, applied **before** the grammar gate has a chance to reject
anything. Strictly optional — ATLAS continues to work
without it, just with an unsteered tool-selection bias.

`atlas-bootstrap.sh` builds it automatically after the services come
up. The pipeline is:

1. `build_cvector_prompts.py` turns
   `services/geometric-lens/asa_calibration/contrast_pairs.jsonl` (1000 pairs,
   generated on demand by `generate_pairs.py`) into positive / negative
   prompt files.
2. The bootstrap stops `llama-server` briefly, runs
   `llama-cvector-generator` as a one-shot container with `--method mean
   -ngl 99`, writes `models/ast_edit_steering.gguf` plus a
   `models/ast_edit_steering.gguf.model` sidecar marker recording which
   model the vector was built against, then restarts `llama-server`.
3. `services/inference/entrypoint-v3.1.sh` sees the file on the next start,
   checks that the `.model` sidecar marker matches the selected model,
   and appends `--control-vector-scaled
   /models/ast_edit_steering.gguf:0.5` to the `llama-server` command
   line. A vector whose marker is missing or names a different model
   stays **disabled** (the startup banner reports why) — vectors are
   residual-space artifacts tied to one model.

The build runs on the same hardware the model lives on; the resulting
vector is model-specific (do not move an `ast_edit_steering.gguf` built
against one model's artifacts to a host running a different base model).

> The `ast_edit_steering` filename is intentional and stable: the registry
> SHA-pins it and the `.model` marker sits beside it, so it keeps the name
> even though the tool it steers is now called `structural_edit`.

**Override behavior** (set in `.env` if you want to tune):

| Env var | Default | Effect |
|---|---|---|
| `ATLAS_CONTROL_VECTOR` | `/models/ast_edit_steering.gguf` | Override path |
| `ATLAS_CONTROL_VECTOR_SCALE` | `0.5` | Conservative. Bump to 1.0–1.5 if the bias is too subtle, drop toward 0.2 if non-tool tasks degrade. |
| `ATLAS_CONTROL_VECTOR_LAYER_RANGE` | (all layers) | Pass two integers, e.g. `"24 30"`, to scope to a layer band. Narrower = safer but weaker. |
| `ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED` | `0` | Set to `1` to apply a vector even when its `.model` sidecar marker is missing or doesn't match the selected model. Only for vectors you built yourself and know match. |

**If the local build fails** (e.g. cvector-generator missing in an
older `atlas-llama` image, GPU OOM, network hiccup pulling the
runtime), the install completes with a warning and ATLAS runs without
steering; it does not apply a vector built for another model.

To skip the build entirely, set `ATLAS_BOOTSTRAP_SKIP_ASA=1` before
running the installer.

To rebuild manually (re-curated pairs, different `--method`, different
base model), see
[`services/geometric-lens/asa_calibration/README.md`](../../services/geometric-lens/asa_calibration/README.md).

---

## Next Steps

- [CLI.md](../reference/CLI.md) — How to use ATLAS once it's running
- [CONFIGURATION.md](CONFIGURATION.md) — All environment variables and tuning options
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — Common issues and solutions
- [ARCHITECTURE.md](../reference/ARCHITECTURE.md) — How the system works internally
