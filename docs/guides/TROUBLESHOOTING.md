# ATLAS Troubleshooting Guide

Common issues and solutions, organized by service.

---

## Quick Diagnostics

Start with `atlas doctor`, then use Compose status and logs to identify where
the problem is:

```bash
atlas doctor
docker compose ps
docker compose logs --tail 50
```

`atlas doctor` is the preferred first diagnostic because it checks the host,
configuration, and service health together. `docker compose ps` identifies
services that failed to start, and the logs provide the next level of detail.
Use a hardware-specific check only when the first results point to the
inference backend:

| Backend | Diagnostic command or check |
|---|---|
| NVIDIA CUDA | `nvidia-smi` |
| AMD ROCm | Run `rocm-smi` and verify `/dev/kfd` exists. |
| Apple Silicon / Metal | Run `atlas doctor`; if the native server is not listening, start `./scripts/install/atlas-llama-macos.sh` and inspect its foreground launcher output as described in [SETUP_MACOS.md](SETUP_MACOS.md#troubleshooting). |
| Vulkan | Verify `/dev/dri` exists, then run `docker compose -f docker-compose.yml -f deploy/compose/docker-compose.vulkan.yml exec llama-server vulkaninfo --summary`. |
| CPU-only | Confirm the `deploy/compose/docker-compose.vulkan.yml` and `deploy/compose/docker-compose.cpu.yml` overlays are active. `atlas doctor` should warn and exit successfully rather than fail solely because no GPU exists. |

For the per-service health-check curls, see [SETUP.md § Verify Installation](SETUP.md#verify-installation). The endpoint has two checks for triage:

```bash
curl -s http://localhost:8090/health
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8090/ready
```

`/health` answers `{"status":"ok","session_store":"ok"}`. When the session store is off, it answers `{"status":"degraded","session_store":"store_off"}`.
`/ready` answers 200 only when llama-server answers its own health check. Otherwise it answers 503.
`atlas doctor` runs the same checks as `endpoint_ready` and `session_store`.

---

## Find your error

Exact error strings and symptoms, mapped to their entries.

| You're seeing | Go to |
|---|---|
| `no kernel image is available for execution on the device` — NVIDIA GPU | [`no kernel image is available for execution on the device` (CUDA)](#no-kernel-image-is-available-for-execution-on-the-device-cuda) |
| `no kernel image is available for execution on the device` — AMD GPU | [AMD GPU is "unsupported" by ROCm…](#amd-gpu-is-unsupported-by-rocm-but-you-want-to-try-anyway-no-kernel-image-on-rocm) |
| `invalid device function` or `nvcc fatal: unsupported gpu architecture` | [`no kernel image…` (CUDA)](#no-kernel-image-is-available-for-execution-on-the-device-cuda) |
| `libnvidia-ml.so.1: cannot open shared object file` | [libnvidia-ml.so.1 entry](#libnvidia-mlso1-cannot-open-shared-object-file) |
| Container can't see the GPU; model runs on CPU | [GPU Not Detected in Container](#gpu-not-detected-in-container) |
| `/dev/kfd: no such file or directory` | [AMD GPU not detected (ROCm)](#amd-gpu-not-detected-rocm) |
| `Permission denied` on `/dev/kfd` | [AMD GPU detected but Docker can't reach it](#amd-gpu-detected-but-docker-cant-reach-it) |
| `error: AMDGPU target 'gfx1201' is not supported` | [RDNA4 — ROCm 7.x required](#rdna4-rx-9070--9070-xt-gfx1200--gfx1201--rocm-7x-required) |
| ROCm image pull times out / rate-limited | [ROCm container can't pull `rocm/rocm-terminal`](#rocm-container-cant-pull-rocmrocm-terminal) |
| `docker compose build` fails with CUDA errors | [First Build Fails (CUDA Not Found)](#first-build-fails-cuda-not-found) |
| `RPC failed; curl 56` / `early EOF` / `fetch-pack: invalid index-pack output` | [llama.cpp Clone Times Out](#llamacpp-clone-times-out) |
| `error loading model: unknown (model) architecture '…'` | [Rebuilding llama.cpp](#rebuilding-llamacpp-new-model-architecture) |
| Permission denied on mounted volumes / model files (Fedora/RHEL) | [SELinux Blocking Container Access](#selinux-blocking-container-access-fedorarhel) |
| `address already in use` on startup | [Port Conflicts](#port-conflicts) |
| CUDA allocation error after "fitting params to device memory" | [Model + KV cache don't fit on the GPU](#model--kv-cache-dont-fit-on-the-gpu-startup-fails-or-generation-is-5-slow) |
| Generation at ~2 tok/s, llama-server burning CPU cores | [Model + KV cache don't fit on the GPU](#model--kv-cache-dont-fit-on-the-gpu-startup-fails-or-generation-is-5-slow) / [Model Loading on CPU Instead of GPU](#model-loading-on-cpu-instead-of-gpu) |
| Sizing a model before download | [What fits on my GPU?](#what-fits-on-my-gpu) |
| `failed to load model` at startup | [Model File Not Found](#model-file-not-found) |
| llama-server crashes / OOMKilled, VRAM near 100% | [Out of VRAM](#out-of-vram) |
| `unexpected end of JSON` on tool calls | [Context Window Too Small](#context-window-too-small) |
| `_curses.error: addwstr() returned ERR` | [Curses Bottom-Row `addwstr() returned ERR`](#curses-bottom-row-addwstr-returned-err) |
| "No gx_thresholds.json — Lens scores are uncalibrated" | [Lens Uncalibrated](#lens-uncalibrated) |
| Scores plausible but off-scale; `fingerprint_ok: false` / `drifted: true` | [Embedding-convention drift](#scores-look-plausible-but-are-wildly-off-scale-embedding-convention-drift) |
| "embedding extraction failed" in lens logs | [Embedding Extraction Fails](#embedding-extraction-fails) |
| `LIMITED MODE: running N tasks` below `--tasks` | [Bench runs fewer tasks than requested](#bench-runs-fewer-tasks-than-requested-limited-mode-running-n-tasks-with-n-below---tasks) |
| System sluggish, services OOMKilled | [High RAM Usage](#high-ram-usage) |

---

## Docker / Podman Issues

### GPU Not Detected in Container

**Symptom:** llama-server container starts but model loads on CPU (very slow, ~2 tok/s). `nvidia-smi` shows the GPU from the host but the container can't see it.

**Fix:** Install NVIDIA Container Toolkit:

```bash
# RHEL/Fedora
sudo dnf install nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=podman
sudo systemctl restart podman

# Ubuntu/Debian
sudo apt install nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

Verify GPU is visible inside containers:
```bash
# Docker
docker run --rm --gpus all nvidia/cuda:12.0.0-base-ubuntu22.04 nvidia-smi

# Podman
podman run --rm --device nvidia.com/gpu=all nvidia/cuda:12.0.0-base-ubuntu22.04 nvidia-smi
```

### `libnvidia-ml.so.1: cannot open shared object file`

**Symptom:** During `docker compose up`, llama-server fails with:

```
nvidia-container-cli: initialization error: load library failed:
libnvidia-ml.so.1: cannot open shared object file: no such file or directory
```

**What it means:** the host has the NVIDIA *kernel module* (so `nvidia-smi` works) but the *userspace driver libraries* aren't where the container toolkit expects. On RHEL/Rocky/Alma minimal installs the `nvidia-driver-cuda-libs` package isn't pulled in by default; on Debian/Ubuntu the issue is usually a stale `ldconfig` cache after a driver upgrade.

**Fix sequence** — try in order, stop when `docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi` works:

1. **Refresh ldconfig + restart docker:**
   ```bash
   sudo ldconfig
   sudo systemctl restart docker
   ```

2. **RHEL 9 — add CUDA repo + install open-dkms module:**
   ```bash
   # Add NVIDIA's CUDA repo
   sudo dnf config-manager --add-repo \
     https://developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64/cuda-rhel9.repo

   # Enable CodeReady Builder (provides dkms / kernel-devel)
   sudo subscription-manager repos --enable=codeready-builder-for-rhel-9-x86_64-rpms

   # Make sure EPEL is present
   sudo dnf install -y https://dl.fedoraproject.org/pub/epel/epel-release-latest-9.noarch.rpm

   # Install the open driver module (REQUIRED for Blackwell — RTX 50xx)
   sudo dnf module install -y nvidia-driver:open-dkms

   sudo ldconfig && sudo systemctl restart docker
   ```

   **Rocky/Alma/CentOS Stream 9** — same as above, but replace the `subscription-manager` line with:
   ```bash
   sudo dnf config-manager --set-enabled crb
   ```

   > Note: the `nvidia-driver-cuda-libs` package only exists once the NVIDIA CUDA repo is added. RHEL 9's stock `BaseOS`/`AppStream` repos do not ship NVIDIA packages. The `nvidia-driver:open-dkms` module is **required** for Blackwell GPUs (RTX 5060/70/80/90); older GPUs accept either open or proprietary.

   On **RHEL 10 (x86_64)**, the bootstrap uses the release 10 CUDA and CodeReady Builder repositories and Extra Packages for Enterprise Linux (EPEL) 10.
   It installs `nvidia-open`, `kernel-devel-matched`, and `kernel-headers`. On Rocky, AlmaLinux, and CentOS Stream 10, it uses the `crb` repository.
   If an earlier setup enabled the release 9 CUDA repository, use this command before running the bootstrap again.

   ```bash
   sudo dnf config-manager --set-disabled cuda-rhel9-x86_64
   ```

3. **Ubuntu/Debian — install matching userspace libs:**
   ```bash
   DRV_MAJOR=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | cut -d. -f1)
   sudo apt install -y libnvidia-compute-${DRV_MAJOR}
   sudo ldconfig && sudo systemctl restart docker
   ```

4. **Generate a CDI spec:**
   ```bash
   sudo mkdir -p /etc/cdi
   sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml
   docker run --rm --device=nvidia.com/gpu=all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
   ```

The `atlas-bootstrap.sh` script now runs steps 1, 2 (auto-detects RHEL/Rocky/Alma vs subscription path), and 4 automatically. Step 3 is auto-handled on Debian/Ubuntu via `libnvidia-compute-NN` matched to the running driver version.

### AMD GPU not detected (ROCm)

**Symptom:** `atlas tier` says "no GPU detected" on a host that clearly has an AMD GPU, OR `docker compose up` fails with `/dev/kfd: no such file or directory`.

**What it means:** the `amdgpu` kernel driver isn't loaded with compute support (the `kfd` — Kernel Fusion Driver — submodule). Display-only loads of `amdgpu` don't expose `/dev/kfd`.

**Fix sequence:**

1. **Verify the driver is loaded and `/dev/kfd` exists:**
   ```bash
   lsmod | grep amdgpu       # should print amdgpu + amdkfd
   ls -l /dev/kfd            # should print a character-device entry
   ls -l /dev/dri/render*    # should print one or more render nodes
   ```

2. **Install ROCm + kernel driver (if /dev/kfd is missing):**
   - **RHEL 9 / Rocky / Alma:**
     ```bash
     sudo dnf install -y https://repo.radeon.com/amdgpu-install/6.2/rhel/9.4/amdgpu-install-6.2.60200-1.el9.noarch.rpm
     sudo amdgpu-install --usecase=dkms,rocm
     sudo reboot   # required — the kernel module needs a fresh boot
     ```
   - **Ubuntu/Debian:** follow [the official AMD install guide](https://rocm.docs.amd.com/projects/install-on-linux/) for your distro. The typical sequence is `amdgpu-install --usecase=dkms,rocm` after adding the AMDGPU repo.

3. **After reboot, confirm `rocm-smi` sees the GPU:**
   ```bash
   rocm-smi --showproductname --showmeminfo vram
   ```

### AMD GPU detected but Docker can't reach it

**Symptom:** `atlas doctor` reports "AMD GPU detected but Docker can't reach `/dev/kfd`" or the ROCm container fails with `Permission denied` on `/dev/kfd`.

**What it means:** the user running Docker isn't in the `render` and/or `video` groups. ROCm uses those groups to gate access to `/dev/kfd` and `/dev/dri/render*`.

**Fix:**

```bash
# 1. Confirm which groups you're currently in
id -nG | tr ' ' '\n' | grep -E '^(render|video)$'
# Expect both. If either is missing:

# 2. Create the groups if they don't exist (rare; default on most distros)
sudo groupadd -f render
sudo groupadd -f video

# 3. Add your user to both
sudo usermod -aG video,render $USER

# 4. Re-login (or use newgrp for the current shell)
newgrp render
newgrp video

# 5. Re-verify, then re-run `atlas doctor`
id -nG | grep -E 'render.*video|video.*render'
atlas doctor
```

### AMD GPU is "unsupported" by ROCm but you want to try anyway (`no kernel image` on ROCm)

**Symptom:** `rocm-smi` reports your GPU, but `rocminfo` doesn't, or HIP kernels fail with "no kernel image is available for execution on the device." (For the same error on NVIDIA, see [the CUDA entry](#no-kernel-image-is-available-for-execution-on-the-device-cuda).)

**What it means:** llama.cpp's HIP kernels were compiled for `gfx` targets that don't include your GPU. ROCm has a long-standing pattern of dropping older consumer GPUs from official support while still letting them work with the right override.

**Fix:** force a compatible gfx version at runtime via `ATLAS_HSA_OVERRIDE_GFX_VERSION`. Common overrides (for the canonical card→gfx table, see [SETUP.md § AMD GPU Targets](SETUP.md#amd-gpu-targets-dockerfilerocm)):

| Your GPU | Set `ATLAS_HSA_OVERRIDE_GFX_VERSION=` |
|---|---|
| RDNA1 (RX 5700 XT / 5500 XT) | `10.3.0` (makes it look like RDNA2 / gfx1030) |
| Vega 56/64 (gfx900) | `9.0.0` (usually already supported, override rarely needed) |
| Polaris (RX 580/590, gfx803) | `8.0.3` (deep override; mileage varies) |

Set the var in `.env` so it propagates through the compose override into the container env:

```bash
echo "ATLAS_HSA_OVERRIDE_GFX_VERSION=10.3.0" >> .env
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d --force-recreate llama-server
```

If this works for you on a previously-unsupported card, please leave a note on [Hardware reports](https://github.com/inferstep/ATLAS/discussions/categories/hardware-reports) — community-tested overrides feed into the next release's docs.

### RDNA4 (RX 9070 / 9070 XT, gfx1200 / gfx1201) — ROCm 7.x required

**Symptom:** Build fails during `docker compose ... build llama-server` with errors like `error: AMDGPU target 'gfx1201' is not supported`, or the container starts but immediately exits with a HIP initialization error.

**What it means:** The default build omits the gfx1200 and gfx1201 targets. Select the target for your card and a compatible ROCm image. See the [ROCm compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html) for the full supported hardware list.

**Fix:** Set `ATLAS_ROCM_TAG` to a ROCm 7.x tag before building:

```env
# Add to your .env
ATLAS_ROCM_TAG=7.2.3-complete
ATLAS_GFX_TARGET=gfx1201   # gfx1201 for RX 9070 / 9070 XT, gfx1200 for RX 9060 XT
```

Then rebuild and bring up the stack:

```bash
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml up -d
```

**Important: do NOT set `ATLAS_HSA_OVERRIDE_GFX_VERSION` for gfx1200/gfx1201.** ROCm 7.0+ supports these targets natively; overriding the GFX version inside Docker causes a mismatch between the compiled kernels and the runtime target, which results in crashes. Leave `ATLAS_HSA_OVERRIDE_GFX_VERSION` unset (the default).

### ROCm container can't pull `rocm/rocm-terminal`

**Symptom:** `atlas doctor` ROCm check times out at the image pull, or `docker compose -f ... -f deploy/compose/docker-compose.rocm.yml build llama-server` stalls fetching its `rocm/dev-ubuntu-*` base. (`docker compose pull` never touches llama-server on this overlay — it is a local build, `pull_policy: build`.)

**What it means:** ROCm images are large (~2 GB) and Docker Hub rate-limits anonymous pulls.

**Fix:** authenticate (a free Docker Hub account allows higher rate limits) and pre-pull the doctor's check image, or retry during off-peak hours:

```bash
docker login
docker pull rocm/rocm-terminal:latest
```

The doctor's ROCm check always uses `rocm/rocm-terminal:latest`. `ATLAS_ROCM_TAG` pins the *build base* image for the llama-server ROCm build (`rocm/dev-ubuntu-*`), not the doctor's check image:

```bash
ATLAS_ROCM_TAG=6.4.4-complete docker compose -f docker-compose.yml -f deploy/compose/docker-compose.rocm.yml build llama-server
```

### First Build Fails (CUDA Not Found)

**Symptom:** `docker compose build` fails with CUDA-related errors during llama-server compilation.

**Fix:** The llama-server Dockerfile builds llama.cpp inside a `nvidia/cuda:12.9.0-devel` base image (digest-pinned in `services/inference/Dockerfile.v31`), so CUDA headers are available during build without host GPU access. Common causes of build failure:
1. Insufficient disk space (~5GB needed for build artifacts)
2. Network issues downloading the CUDA base image or cloning llama.cpp
3. Podman rootless builds may fail with permission issues — try `podman-compose build` with `--podman-build-args="--format docker"`

### llama.cpp Clone Times Out

**Symptom:** Build hangs in the `llama-server builder 3/3` stage and eventually fails with:

```
error: RPC failed; curl 56 OpenSSL SSL_read: Connection timed out, errno 110
fatal: early EOF
fatal: fetch-pack: invalid index-pack output
```

**Cause:** The full llama.cpp git history is large (~1 GB) and the fetch is sensitive to flaky/slow connections. A momentary stall causes the SSL read to time out and the whole transfer to abort.

**Fix:** `services/inference/Dockerfile.v31` uses `git init` + a `--depth 1` fetch of the single pinned revision (`LLAMA_CPP_REV`), which avoids the ~1 GB full-history transfer, with `http.postBuffer=524288000` and `http.lowSpeedLimit/Time` to fail-fast on dead connections. If the issue recurs:

1. Retry the build — transient network blips happen, especially on residential connections.
2. If retries keep failing, pre-fetch the pinned revision on the host and adjust the Dockerfile to COPY it. Quick recipe:
   ```bash
   REV=$(grep -m1 'ARG LLAMA_CPP_REV=' services/inference/Dockerfile.v31 | cut -d= -f2)
   git init /tmp/llama.cpp && cd /tmp/llama.cpp
   git remote add origin https://github.com/ggml-org/llama.cpp
   git fetch --depth 1 origin "$REV" && git checkout FETCH_HEAD
   # then edit Dockerfile.v31 to COPY from /tmp/llama.cpp instead of fetching
   ```
3. Prebuilt llama-server images on GHCR skip this step entirely — pull instead of building.

### Rebuilding llama.cpp (new model architecture)

A dropped-in model fails to load with `error loading model: unknown (model) architecture 'gemma4'`. The pinned llama.cpp is older than that architecture.

The `atlas-llama` image pins llama.cpp with `LLAMA_CPP_REV` in the three Dockerfiles that the compose files build from (`Dockerfile.v31`, `Dockerfile.rocm`, `Dockerfile.vulkan`). The image builds stock llama.cpp: the build does not edit the source. To get a new architecture, build with a llama.cpp commit that has it:

```bash
docker compose build --build-arg LLAMA_CPP_REV=<sha> llama-server
docker compose up -d llama-server --no-deps
```

The prebuilt GHCR images need no local build. Build only when you need an architecture that is newer than the published image. A newer llama.cpp can remove a flag that the start script gives; if the server does not start, read `docker compose logs llama-server`. The start script gives `--load-mode mmap+mlock`, the flag that replaced `--mlock` in llama.cpp v1.1.1. A llama.cpp commit that does not know `--load-mode` does not start with this script.

To change the pin in the repository, change `LLAMA_CPP_REV` in the three Dockerfiles to the same SHA. The CI job `llama.cpp patches apply to pinned SHA` checks that they agree. Before the pull request merges, it must also pass the live client check with the real engine and model on the development server: see [gates.md § The live client check](../project/gates.md#the-live-client-check).

After the rebuild loads the model, the Geometric Lens still needs retraining for the new model — see [CONFIGURATION.md § Adding your own model](CONFIGURATION.md#adding-your-own-model-drop-in--unregistered).

**Research build (maintainers).** `services/inference/patches/expose-hidden-states.patch` adds per-layer hidden states to `/embedding`. Only `atlas asa build` and the `layer` option of `/internal/lens/score-per-step` need it. The default image does not have it. Build the research image for NVIDIA with:

```bash
docker build -f services/inference/Dockerfile.v31 --build-arg HIDDEN_STATES_PATCH=1 -t atlas-llama:research services/inference
```

The patch applies only at the pinned SHA, and the same CI job checks that. When you move the pin, make the patch again: `git apply --reject` the patch on the new source, put each `*.rej` hunk at its moved location, then `git diff > services/inference/patches/expose-hidden-states.patch`.

### SELinux Blocking Container Access (Fedora/RHEL)

**Symptom:** Containers can't read mounted volumes, permission denied on model files.

**Fix:**
```bash
# Allow container access to model directory
chcon -Rt svirt_sandbox_file_t ~/models/

# Or add :Z flag to volume mounts (Docker Compose handles this)
```

### Port Conflicts

**Symptom:** `docker compose up` fails with "address already in use" on a port.

**Fix:** Check what's using the port and either stop it or change ATLAS ports in `.env`:
```bash
# Find what's using port 8080
lsof -i :8080

# Change port in .env
ATLAS_LLAMA_PORT=8081    # Different port for llama-server
```

All ports are configurable via `.env`. See [CONFIGURATION.md](CONFIGURATION.md).

---

## llama-server Issues

### `no kernel image is available for execution on the device` (CUDA)

**Applies to:** NVIDIA GPUs older than Blackwell — RTX 40xx (Ada), RTX 30xx
(Ampere), RTX 20xx / T4 (Turing), GTX 10xx (Pascal), V100/A100/H100/L4 —
running the prebuilt `ghcr.io/inferstep/atlas-llama` image. The sibling
errors `invalid device function` (runtime) and
`nvcc fatal: unsupported gpu architecture` (local build) have the same cause.
(For the same error on AMD, see [the ROCm entry](#amd-gpu-is-unsupported-by-rocm-but-you-want-to-try-anyway-no-kernel-image-on-rocm).)

**What it means:** the published CUDA image is compiled for compute
capability `120;121` (Blackwell only). The llama-server binary contains no
GPU kernels for earlier architectures, and its embedded PTX (`compute_121`)
cannot be JIT-compiled downward, so the first CUDA kernel launch fails.
This is an image/GPU mismatch, not a driver or VRAM problem.

**Check first:**
```bash
# Your GPU's compute capability (8.9 = Ada, 8.6 = Ampere, 7.5 = Turing, 12.0 = Blackwell)
nvidia-smi --query-gpu=name,compute_cap --format=csv
# What the image was built for (Blackwell-only image prints sm_120/sm_121)
docker run --rm --entrypoint bash ghcr.io/inferstep/atlas-llama:latest \
  -c 'grep -ao "sm_[0-9]*" /usr/local/bin/llama-server | sort -u'
```
If your compute capability is below 12.0 and the image only lists
`sm_120`/`sm_121`, this entry applies.

**Fix — rebuild the inference image for your architecture** (one-time,
~30-75 min; only llama-server is rebuilt, other services keep using GHCR
images). Drop the dot from your compute capability (`8.6` -> `86`):
```bash
docker compose build --build-arg CUDA_ARCH=86 llama-server
docker compose up -d --no-deps llama-server
```
Multiple GPUs / portability: pass a semicolon list, e.g.
`--build-arg CUDA_ARCH="75;86;89"`. Full arch table:
[SETUP.md § CUDA Compute Capability](SETUP.md#cuda-compute-capability-dockerfilev31).

**Verify:**
```bash
docker compose logs llama-server | tail -20   # model loads, no CUDA errors
curl -s localhost:8080/health                  # {"status":"ok"}
```

**Still failing:** confirm the container is actually running your rebuilt
image (`docker compose images llama-server` — a `docker compose pull` may
have overwritten it; pin `ATLAS_IMAGE_TAG` or re-run the build). Pascal
(`60`/`61`) and older are limited by upstream llama.cpp CUDA support — the
Vulkan image (`deploy/compose/docker-compose.vulkan.yml`) is the fallback. Otherwise file
an issue with `nvidia-smi` output and the first 50 llama-server log lines.

### Model Loading on CPU Instead of GPU

**Symptom:** Generation at ~2 tok/s. `nvidia-smi` doesn't show llama-server using the GPU.

**Fix:** Ensure `-ngl 99` (`--n-gpu-layers`) is set (offloads all layers to GPU). In Docker Compose the entrypoint sets it by default. For bare metal, check the command:
```bash
ps aux | grep llama-server | grep -e '-ngl' -e 'n-gpu-layers'
```

If using Docker, ensure the NVIDIA container runtime is configured (see GPU section above).

**Expected performance:** throughput depends on the model, quantization and grammar mode.

### Model + KV cache don't fit on the GPU (startup fails, or generation is 5× slow)

**Symptom (current entrypoint):** llama-server exits at startup with a CUDA
allocation error right after "fitting params to device memory".

**Symptom (older entrypoints without `--fit off`):** the server *starts* and
`nvidia-smi` shows the model loaded, but generation runs at a fraction of the
expected speed, the llama-server process burns several CPU cores
(`top` shows 400–800%), and its host RSS holds gigabytes of model weights —
llama.cpp's memory auto-fitter silently moved layers to the CPU.

**Cause:** the model's weights plus the KV cache (`ATLAS_CTX_SIZE` ×
`PARALLEL` slots × per-layer KV dims) plus the compute buffer
(~`ATLAS_UBATCH` × hidden-dim × 280 bytes) exceed VRAM. These budgets are
per-model — a config tuned for one model can overflow on another with
different KV geometry.

**Fix:** size the runtime for this model + GPU and recreate the container:
```bash
atlas tier fit --write
atlas compose up -d llama-server --no-deps --force-recreate
```
`atlas tier fit` reads the GGUF header and your GPU's VRAM and solves for the
largest fully-on-GPU configuration (see [CLI.md § atlas tier fit](../reference/CLI.md#atlas-tier-fit)).
ATLAS runs llama-server with `--fit off` so a config that doesn't fit fails
loudly at startup instead of silently running partly on the CPU.

If `atlas tier fit` reports **DOES NOT FIT**, the model itself is too large
for the card — the output names the largest quant file size that *would* fit.
In order of preference:

1. **Use a smaller quant of the same model** (e.g. Q4_K_M instead of Q6_K —
   usually the best quality-per-GiB trade below 16 GB VRAM).
2. **Reduce parallel slots**: `atlas tier fit --slots 1 --write` frees the
   per-slot KV minimum (drops `/demo` split-pane and V3 parallel candidates,
   single-stream use still works).
3. **Pick a smaller model.** See the sizing table below.

### What fits on my GPU?

Approximate rule before you download anything: at 4 slots, a GGUF
fits comfortably when

```
file size  ≤  VRAM − ~4.5 GiB
```

(the ~4.5 GiB covers the minimum KV cache at 4 × 8k context, compute buffers,
and the ~1.9 GiB fixed CUDA overhead). With `--slots 1` the margin shrinks to
roughly `VRAM − 3 GiB`. The default of 2 slots lies between them.
Sliding-window models (Gemma-style) and hybrid models (such as Qwen3.5, where only
some layers have a KV cache) need less than this; the rule is sized for
full-attention models.

On a Mac, put two thirds of the memory in place of the VRAM: about 10.7 GiB on a
16 GB Mac.

| VRAM | GGUF file size (4 slots) | GGUF file size (1 slot) | Typical models |
|------|--------------------------|--------------------------|----------------|
| 8 GB | ≤ ~3 GiB | ≤ ~4.5 GiB | 3–4B Q4–Q6, 7–8B Q2–Q3 |
| 12 GB | ≤ ~7 GiB | ≤ ~8.5 GiB | 7–9B Q4–Q6, 12B Q3–Q4 |
| 16 GB | ≤ ~11 GiB | ≤ ~12.5 GiB | 9B Q6–Q8, 12–14B Q4–Q6 |
| 24 GB | ≤ ~19 GiB | ≤ ~20.5 GiB | 14B Q8, 27–32B Q4 |

HuggingFace model pages list the file size per quant — check it against this
table before downloading. The table is a pre-download estimate only; once the
file is on disk, `atlas tier fit /path/to/model.gguf` is authoritative (it
reads the model's real KV geometry, which can swing the budget by gigabytes
in either direction), and `atlas onboard` prints the same fit automatically.

### Model File Not Found

**Symptom:** llama-server exits immediately with "failed to load model" or similar.

**Fix:** Check the model path:
```bash
# Docker Compose — model must be in ATLAS_MODELS_DIR (default: ./models/)
ls -la "models/$ATLAS_MODEL_FILE"

# Bare metal — check ATLAS_MODELS_DIR + ATLAS_MODEL_FILE
ls -la "$ATLAS_MODELS_DIR/$ATLAS_MODEL_FILE"
```

The filename must match the required `ATLAS_MODEL_FILE` selection in `.env`.

### Out of VRAM

**Symptom:** llama-server crashes or gets OOMKilled shortly after starting. `nvidia-smi` shows VRAM near 100%.

**Fix:** Ensure:
1. No other GPU processes are running (`nvidia-smi` — check for other CUDA processes)
2. You have 16GB+ VRAM
3. The runtime is sized for your model + GPU: `atlas tier fit --write` (don't raise `ATLAS_CTX_SIZE` past what it recommends)

```bash
# Kill other GPU processes if needed
nvidia-smi --query-compute-apps=pid --format=csv,noheader | xargs -I{} kill {}
```

### Context Window Too Small

**Symptom:** Tool call arguments get truncated.

**Fix:** Per-slot context (`ATLAS_CTX_SIZE` ÷ `ATLAS_PARALLEL_SLOTS`; compose default 65536 ÷ 2 = 32k per slot) may be too small for the task. `atlas tier fit` shows the largest budget your GPU supports. Check:
```bash
# Docker Compose
grep CTX_SIZE .env

# Bare metal
ps aux | grep llama-server | grep ctx-size
```

---

## Removed 3.x Services

Release 3.x ran an agent loop in the service `atlas-proxy` and a code runner in the service `sandbox`.
[#1146](https://github.com/inferstep/ATLAS/issues/1146) removed both from the stack.
In release 4.0, the coding client runs each tool call in its own workspace, and the stack has no `/workspace` mount.
This guide has no entries for the 3.x agent loop, its tools or the sandbox.
To go back to release 3.1.x, see [OPERATIONS.md § An upgrade from 3.1.x](OPERATIONS.md#an-upgrade-from-31x).

---

## V3 Candidate Issues

This entry applies only when `ATLAS_CANDIDATES=true`.

### Curses Bottom-Row `addwstr() returned ERR`

**Symptom:** Your curses program crashes at runtime with `_curses.error: addwstr() returned ERR`, but ATLAS reported the edit passed V3 verification.

**What's happening:** Writing to the last cell of a curses window (row=LINES-1 or column=COLS-1) returns ERR by documented curses behavior. `interactive_lint` rejects candidates that write there without a `try/except curses.error` wrap, so V3 has to find a wrapped variant before certifying. The idiomatic fix:
```python
try:
    stdscr.addstr(curses.LINES - 1, 0, border)
except curses.error:
    pass  # writing the bottom-right cell errors; benign
```

**What to do:** If V3 can't synthesize the wrap on its own, tell the model explicitly: *"wrap the addstr call at line N in `try: ... except curses.error: pass`."* Check `docker compose logs v3-service | grep interactive_lint` to confirm the lint gate fired.

---

## Geometric Lens Issues

### Lens Uncalibrated

**Symptom:** The lens logs `No gx_thresholds.json — Lens scores are uncalibrated; threshold interventions disabled` at startup.

**Impact:** Requests run. The lens scores raw C(x) energies and G(x) probabilities; the calibrated uses (normalized routing, veto and correction thresholds) stay off until the model's calibration files exist.

**Fix:** `atlas lens build` calibrates the thresholds and writes `cx_normalization.json` and `gx_thresholds.json` into the bundle. See [CLI.md § atlas lens](../reference/CLI.md#atlas-lens).

### Scores Look Plausible but Are Wildly Off-Scale (embedding-convention drift)

**Symptom:** Everything reports healthy — pods `Ready`, `/health` 200, `gx-score` returns in-range-looking `gx_score` with a `likely_correct` verdict — but `cx_energy` is orders of magnitude off its calibrated range (e.g. ~600 when the model's pass/fail means are ~20-30). A gated benchmark launched in this state produces a complete, plausible, entirely invalid result.

**Cause:** The embed server is serving a different `/embedding` convention than the one the Geometric Lens `C(x)`/`G(x)` artifacts were trained on — a vector pooled another way, or L2-normalized instead of raw (‖v‖≈1 instead of ≈137). Same dimensionality, wrong distribution; the cost-field MLP extrapolates to a huge energy and `cx_normalized` saturates. This happens after the serving stack's convention changes: `ATLAS_EMBED_POOLING` set to a pooling other than `none` (the default) or `mean`, such as `cls` or `last`; or a server that pools and normalizes despite `embd_normalize: -1`, which returns a flat vector with ‖v‖≈1 (per-token rows that come back normalized are refused by the lens with an error instead). llama-server has no `--embd-normalize` server flag; the lens asks for raw vectors per call, `embd_normalize: -1` in the `/embedding` body, and mean-pools per-token rows itself.

**Verify:** where a `drift_fingerprint.json` sits next to the artifacts (see step 3 below), the lens re-scores it in its self-test (at boot, and again from `/ready` after a retryable failure). Check `/ready` and `/health`:
```bash
curl -s http://localhost:8099/health | python3 -m json.tool | grep -A2 fingerprint
```
`fingerprint_ok: false` with a `fingerprint_error` naming expected-vs-observed energy is the drift signal — `/ready` returns 503, and scored responses carry `"drifted": true` with all `calibrated` flags forced false and no thresholds, so nothing downstream can mistake them for trustworthy or act on them.

**Fix:**
1. Confirm the embed server's convention. A pooled+normalized server returns a flat vector with ‖v‖≈1:
   ```bash
   curl -s -X POST http://localhost:8080/embedding -H "Authorization: Bearer $(cat secrets/service-token)" -H 'Content-Type: application/json' \
     -d '{"content":"def add(a, b): return a + b","embd_normalize":-1}' | python3 -c "import sys,json,math; e=json.load(sys.stdin)[0]['embedding']; v=e if not isinstance(e[0],list) else [sum(c)/len(e) for c in zip(*e)]; print('shape', 'per_token' if isinstance(e[0],list) else 'flat', 'norm', round(math.sqrt(sum(x*x for x in v)),3))"
   ```
   The pooled norm should land in the low hundreds (~100-150 for the
   shipped Gemma artifacts). A norm of exactly `1.0` means the server
   normalized the vector despite `embd_normalize: -1`, and C(x) will read
   a flat ~0.8 for every input — scores that look healthy but separate
   nothing. Compare against `pass_energy_mean` in `cx_normalization.json`:
   served energies should span that band, not sit on one value.
2. Set `ATLAS_EMBED_POOLING=none` (the default; see [CONFIGURATION.md](CONFIGURATION.md)) and recreate the llama-server container so the entrypoint pins the flags. `--pooling` is server-global, and only `none` serves both the whole-text and per-step paths; pooling and scale are handled client-side.
3. After the server serves the correct convention, the boot self-test passes and `/ready` returns 200. A rebuild (`atlas lens build`) stamps the `embedding_contract` into `model_identity.json` and writes `drift_fingerprint.json` into the artifact dir, so the boot self-test re-checks the convention. When the reference texts cannot be scored, it skips the fingerprint with a warning, and the drift check then enforces nothing for that bundle.

### Embedding Extraction Fails

**Symptom:** Lens logs show errors like "embedding extraction failed" or timeouts.

**Cause:** Lens calls llama-server's native `/embedding` endpoint. If llama-server is overloaded or embeddings aren't enabled, this fails.

**Fix:**
```bash
# Test the native embedding endpoint directly
curl -s http://localhost:8080/embedding \
  -H "Authorization: Bearer $(cat secrets/service-token)" \
  -H "Content-Type: application/json" \
  -d '{"content": "test"}' | python3 -m json.tool
```

The `--embeddings` flag is set by the llama-server entrypoint in every deployment mode (Compose, bare metal, K3s) — self-embeddings are always on because the Geometric Lens depends on them. In the research build only, the native `/embedding` path (not `/v1/embeddings`) also carries the per-layer hidden-states extension.

### Candidate Reported `unscored` (input exceeds the physical batch)

**Symptom:** The lens log shows `unscored: the input of 2055 tokens exceeds the /embedding physical batch of 2048 tokens`, v3-service emits `lens_unscored` for a candidate (`kind: embed_capacity`, `input_tokens`, `capacity_tokens`).

**Cause:** llama-server processes one embedding request in a single physical batch (`-ub`, `ATLAS_UBATCH`) and refuses any longer input with HTTP 500. A Lens score is one forward over the whole sequence, so the lens reports the candidate as unscored rather than truncating or splitting it: a split input embeds later pieces without the context of earlier ones and is not the vector the artifacts were calibrated on. The generation budgets that produce candidates (4,096-token PlanSearch code) are larger than the largest micro-batch `atlas tier fit` chooses (2,048), so this is expected for long candidates on a default deployment.

**Impact:** The candidate is ranked after every scored candidate; it is delivered only when no scored candidate passed, and the `selected` event says so. Nothing is scored 0.0 or 0.5 in its place.

**Verify:**
```bash
curl -s http://localhost:8099/health | python3 -c "import sys,json; l=json.load(sys.stdin)['subsystems']['lens']; print({k:v for k,v in l.items() if k.startswith('embed_capacity')})"
```
`embed_capacity_tokens` is the longest input the lens can score; `embed_capacity_source` is `declared` (from `ATLAS_UBATCH`) or `observed` (from a refusal, authoritative).

**Fix:** Raising `ATLAS_UBATCH` raises the capacity, at a VRAM cost of roughly `ubatch × n_embd × 280` bytes for the compute buffer (about 4.4 GB at 4,096 on a 3,840-dim model): size it with `atlas tier fit`, recreate llama-server, and confirm it starts under `--fit off`. This does not make a split input scorable; scoring past the physical batch needs the calibration work described in [ADR 0010](../adr/0010-lens-capacity-boundary-is-typed.md).

---

## Benchmark Issues

### Bench runs fewer tasks than requested (`LIMITED MODE: running N tasks` with N below `--tasks`)

**Symptom:** `atlas bench --tasks 200` reports `LIMITED MODE: running 100
tasks` (or any count below what you asked for), or a resumed run prints
`Resuming: {done}/{total} complete, {n} remaining` and exits immediately.

**Cause:** the LiveCodeBench dataset cache
(`benchmark/datasets/.cache/livecodebench_v5.jsonl`) holds a partial
download. The HuggingFace rows API can fail mid-pagination; older versions
cached whatever they had and trusted the file forever. The full release_v5
set is ~880 tasks.

**Fix:** flag the cache as partial and re-run — the loader retries the full
fetch (falling back to the existing copy only if every source fails):
```bash
touch benchmark/datasets/.cache/livecodebench_v5.jsonl.partial
atlas bench --run-id <your-run-id> --tasks 200
```
Completed tasks are never lost: results live one-JSON-per-task under
`benchmark/results/<run-id>/v3_lcb/per_task/` and the runner resumes by
skipping any task whose result file exists. A run interrupted for any
reason (OOM, reboot, closed session) resumes the same way — just re-run
the identical `atlas bench` command.

## Performance

### V3 Pipeline Takes Several Minutes

When `ATLAS_CANDIDATES=true`, this is normal for T2 files. The V3 pipeline makes multiple LLM calls:
- **Probe only (best case):** ~10-15 seconds (1 generation + 1 score + 1 test)
- **Phase 1 generation:** ~1-2 minutes (PlanSearch + DivSampling + scoring)
- **Phase 3 repair:** ~2-5 minutes (PR-CoT + Refinement, if needed)

To get faster (but lower quality) results:
- Keep files under 10 lines (stays T1, no V3) — recognized code extensions at 10+ lines go T2 regardless of complexity
- Reduce logic complexity (fewer functions, control flow)
- V3 only fires when truly needed — simple files are written instantly

### High RAM Usage

**Symptom:** System becomes sluggish or services get OOMKilled.

**Expected RAM usage:**
- llama-server: 2.5 to 3.8 GiB after the model load, and 7.0 GiB for a short time during the load. Measured with two slots of 32,768 tokens
  ([host prompt cache](../reports/4.0/host-prompt-cache-memory.md), [checkpoints](../reports/4.0/prompt-cache-replay.md#eight-checkpoints-in-a-host-memory-budget)).
  Four slots and a Mac are not measured.
- geometric-lens (opt-in): ~200 MB (PyTorch runtime + models)
- v3-service: ~150 MB (no PyTorch: it parses and orchestrates)
- atlas-endpoint: a Go program; its Compose memory limit is 256 MiB (`ATLAS_PROXY_MEM`)

**Total:** about 3 to 4.3 GiB of RAM after the model load and about 7.5 GiB during the load, plus 8.2 GB of VRAM.
If you set `LLAMA_ARG_CACHE_RAM`, add its value: the launchers ship `0`, which turns the host prompt cache off. If you have less than 14 GB system RAM, other services may compete for memory.

---

## Getting Help

If your issue isn't listed here:
1. Check service logs: `docker compose logs <service-name>`
2. Check the endpoint health: `curl http://localhost:8090/health`
3. See [CONFIGURATION.md](CONFIGURATION.md) for all environment variables
4. Open an issue on [GitHub](https://github.com/inferstep/ATLAS/issues)
