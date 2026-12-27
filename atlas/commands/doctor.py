"""atlas doctor — install diagnostic (PC-053).

Checks the host (docker, compose, the CPU architecture, the GPU runtime),
then the install that `atlas serve` started: the checks of
atlas/commands/doctor_endpoint.py. Designed to be the answer to "is it
really working?" — both for humans (pretty terminal output) and for
scripts (--json).

Invoke:
    atlas doctor                 # full check
    atlas doctor --quick         # the same checks; kept for older scripts
    atlas doctor --live          # only one test chat against the endpoint
    atlas doctor --json          # machine output (for bootstrap, CI)
    atlas doctor -v              # show detail for each check
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Sequence, Tuple

from atlas import compose as compose_config
from atlas.commands import tier

# Shared ANSI colors + unicode-safe output primitives.
from atlas.display import (
    RESET, BOLD, DIM, RED, GREEN, YELLOW as YELL,
    UNICODE_OK, DASH, safe_print as _safe_print,
)

# Env-derived defaults live in atlas.env (shared with fit);
# re-imported here so doctor.MODEL_FILE-style access keeps
# working. Monkeypatching doctor.<NAME> steers doctor's own checks only —
# fit reads atlas.env directly, so patch that module to
# steer it. doctor_endpoint reads LLAMA_URL from here.
from atlas.env import (
    _ENV, LLAMA_URL, MODEL_DIR, MODEL_FILE, LLAMA_PORT,
    atlas_root as _find_atlas_root,
)

@dataclass
class CheckResult:
    name: str
    status: str  # pass | warn | fail | skip
    message: str
    detail: Optional[str] = None


# ---------------------------------------------------------------------------
# Subprocess + HTTP helpers
# ---------------------------------------------------------------------------

def _run(cmd: List[str], timeout: int = 30,
         cwd: Optional[str] = None) -> Tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout, p.stderr
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return 1, "", str(e)


def _http_get(url: str, timeout: int = 5) -> Tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return True, resp.read().decode()
    except Exception as e:
        return False, str(e)


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_docker() -> CheckResult:
    rc, out, err = _run(["docker", "info", "--format", "{{.ServerVersion}}"])
    if rc != 0:
        return CheckResult("docker",  "fail",
            "daemon not reachable",
            (err or out).strip()[:200])
    return CheckResult("docker", "pass", f"daemon reachable (v{out.strip()})")


def check_compose() -> CheckResult:
    rc, out, err = _run(["docker", "compose", "version", "--short"])
    if rc != 0:
        return CheckResult("compose", "fail",
            "docker compose v2 not installed",
            (err or out).strip()[:200])
    return CheckResult("compose", "pass", f"v{out.strip()}")


def _port_listening(host: str, port: int, timeout: float = 2.0) -> bool:
    """True if a TCP server is accepting connections at host:port.
    Portable replacement for `nc -z` which has different flag conventions
    across GNU netcat / BSD nc / nmap-ncat / busybox nc — and may not be
    on PATH at all (notably alpine/socat doesn't ship it).
    """
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, socket.timeout):
        return False


def _resolve_backend(atlas_root: Optional[str] = None) -> Optional[str]:
    """Resolve which ATLAS_BACKEND the user has configured. Reads the
    shell env first (canonical), then falls back to .env in atlas_root.

    The shell-env-only check in main() missed the macOS hybrid case
    (#32): atlas init writes ATLAS_BACKEND=metal into .env but the user
    rarely sources .env before running atlas doctor, so the env-var
    check returns None and check_metal_native is skipped — leaving Mac
    users wondering why the metal-native diagnostic never appears.

    Returns the backend id string ('cuda' | 'rocm' | 'vulkan' | 'metal')
    or None if no backend is configured anywhere.
    """
    if not atlas_root:
        val = os.environ.get("ATLAS_BACKEND")
        return val.strip().lower() if val else None
    return compose_config.resolve_backend(atlas_root)


def check_arch() -> CheckResult:
    """Surface the host CPU architecture so users see why a given backend
    is or isn't available. Pass-status on x86_64 (default ATLAS target);
    warn on aarch64 Linux with a hint about the arm64 backend matrix;
    pass on Apple Silicon (the macOS hybrid Metal path is shipped, #32).

    See #115 for the multi-arch Docker build status.
    """
    arch = tier.arch_detect()
    if arch == "x86_64":
        return CheckResult("arch", "pass", "x86_64")
    if arch == "aarch64":
        # Apple Silicon gets a different message from arm64 Linux. On
        # macOS the path is native Metal (#32 hybrid), not vulkan-or-
        # cuda-sbsa-l4t. The Linux arm64 matrix doesn't apply here.
        if sys.platform == "darwin":
            return CheckResult("arch", "pass",
                "aarch64 (Apple Silicon) — Metal hybrid path supported (#32)")
        return CheckResult("arch", "warn",
            "aarch64 — vulkan + cuda (sbsa/l4t) only, no rocm",
            "AMD ROCm has no arm64 release. Use ATLAS_BACKEND=vulkan for "
            "AMD GPUs on arm64. NVIDIA CUDA needs the sbsa (DGX Spark) or "
            "l4t (Jetson) base image swap, see docs/guides/SETUP.md#arm64.")
    return CheckResult("arch", "warn",
        f"unsupported arch '{arch}'",
        "ATLAS officially supports x86_64 and aarch64. Other arches may "
        "work via vulkan + lavapipe but are untested. See #115.")


def check_gpu() -> CheckResult:
    """Dispatcher: pick the right vendor-specific GPU check or warn if no
    GPU is detected. NVIDIA + AMD supported; Metal/SYCL not yet packaged.

    #115 addition: AMD GPU on aarch64 -> warn rather than dispatch to the
    rocm container check, since rocm has no arm64 release. The check would
    just fail with a confusing image-pull error otherwise.
    """
    gpus = tier.detect_gpu()
    if not gpus:
        return CheckResult("gpu", "warn",
            "no GPU detected (CPU-only mode — inference will be very slow)",
            "")
    primary = tier.primary_gpu(gpus)
    if primary is None:
        return CheckResult("gpu", "warn",
            "GPUs detected but none selectable",
            "tier.primary_gpu returned None")
    arch = tier.arch_detect()
    if primary.vendor == "nvidia":
        return _check_nvidia_via_docker()
    if primary.vendor == "amd":
        if arch != "x86_64":
            return CheckResult("gpu", "warn",
                f"AMD GPU on {arch}: ROCm has no {arch} release, use "
                f"ATLAS_BACKEND=vulkan instead (#115)",
                f"primary GPU: {primary.name}")
        return _check_amd_via_docker()
    # #32: Apple Silicon ships the Metal hybrid path. Defer the deeper
    # validation to check_metal_native (which fires when ATLAS_BACKEND
    # is metal) — at the gpu-dispatcher level just acknowledge that
    # Apple GPUs ARE supported now, the install just happens to live
    # outside Docker. Don't emit the old "not yet supported" warning.
    if primary.vendor == "apple":
        return CheckResult("gpu", "pass",
            f"[apple] {primary.name} ({primary.vram_gb:.1f} GB unified) "
            f"— Metal hybrid path supported (#32). "
            f"See metal-native check for native llama-server status.")
    return CheckResult("gpu", "warn",
        f"vendor '{primary.vendor}' detected but Docker integration not yet supported "
        f"(SYCL -> roadmap)",
        f"primary GPU: {primary.name}")


def _check_nvidia_via_docker() -> CheckResult:
    """Verify nvidia-container-toolkit by running nvidia-smi inside Docker."""
    # Use the smallest CUDA base image available to keep the check fast.
    rc, out, err = _run([
        "docker", "run", "--rm", "--gpus", "all",
        ("nvidia/cuda:12.0.0-base-ubuntu22.04"
         "@sha256:4e9da312e1f5affc0ab1b2cb3f1141e163849dcd850d66fe315138e82e85427d"),
        "nvidia-smi", "--query-gpu=name", "--format=csv,noheader",
    ], timeout=120)
    if rc != 0:
        # Distinguish "no GPU" from "toolkit broken"
        joined = (err + out).lower()
        if "could not select device driver" in joined or "nvidia-container" in joined:
            return CheckResult("gpu", "fail",
                "nvidia-container-toolkit not configured",
                (err or out).strip()[:300])
        if "no nvidia gpu" in joined or "no devices" in joined:
            return CheckResult("gpu", "warn",
                "no NVIDIA GPU visible to Docker (CPU-only mode)",
                (err or out).strip()[:300])
        return CheckResult("gpu", "fail",
            "nvidia-smi failed inside Docker",
            (err or out).strip()[:300])
    gpus = [g.strip() for g in out.strip().split("\n") if g.strip()]
    return CheckResult("gpu", "pass",
        f"[nvidia] {len(gpus)} GPU(s): {', '.join(gpus)}")


def _check_amd_via_docker() -> CheckResult:
    """Verify ROCm Docker passthrough by running rocm-smi inside a ROCm
    container. Unlike NVIDIA, ROCm doesn't need a separate container
    runtime — just /dev/kfd + /dev/dri device passthrough with the
    video + render groups. This check validates that whole chain.
    """
    rc, out, err = _run([
        "docker", "run", "--rm",
        "--device=/dev/kfd", "--device=/dev/dri",
        "--group-add", "video", "--group-add", "render",
        ("rocm/rocm-terminal:6.4"
         "@sha256:72b323c5d56c511ea75f7353d0fee04e637390dd4874d414020284627a658014"),
        "rocm-smi", "--showproductname",
    ], timeout=180)  # +60s headroom for the first-time image pull (~2 GB)
    if rc != 0:
        joined = (err + out).lower()
        if "permission denied" in joined or "no such device" in joined:
            return CheckResult("gpu", "fail",
                "AMD GPU detected but Docker can't reach /dev/kfd — "
                "check amdgpu kernel driver + render/video group membership",
                (err or out).strip()[:300])
        if "no gpus found" in joined or "no rocm devices" in joined:
            return CheckResult("gpu", "warn",
                "no AMD GPU visible to Docker (CPU-only mode)",
                (err or out).strip()[:300])
        return CheckResult("gpu", "fail",
            "rocm-smi failed inside Docker",
            (err or out).strip()[:300])
    # rocm-smi product output is wide; count lines starting with "GPU[" or
    # "card" as a GPU entry (output format varies across ROCm versions).
    gpus = [ln.strip() for ln in out.strip().splitlines()
            if ln.strip() and not ln.startswith(("=", "-"))]
    summary = "; ".join(g[:80] for g in gpus[:3]) if gpus else "rocm-smi succeeded"
    return CheckResult("gpu", "pass", f"[amd] {summary}")


def _check_vulkan_via_docker() -> CheckResult:
    """Verify Vulkan device passthrough by running vulkaninfo inside a
    minimal Mesa-Vulkan container (PC-114, #114).

    Unlike CUDA / ROCm this doesn't require a vendor-specific runtime
    or kernel driver — just /dev/dri passthrough so the Mesa ICDs
    (RADV/ANV/lavapipe) inside the image can find a device. NVIDIA
    users on Vulkan still need the toolkit (same as CUDA path) but
    that's caught by `check_gpu` separately.

    We use the same ubuntu+mesa stack the production Dockerfile.vulkan
    builds on so this validates the exact compat surface the runtime
    image will see. The throwaway container is ~150 MB after first
    pull — bigger than the ROCm check's terminal image but still
    bounded.
    """
    # /dev/dri may not exist on hosts with no GPU at all (or macOS Docker
    # Desktop). Short-circuit before touching docker — produces a clean
    # "no GPU passthrough" message instead of a confusing docker error.
    if not os.path.exists("/dev/dri"):
        return CheckResult("vulkan", "warn",
            "no /dev/dri on host — Vulkan container would only see "
            "the CPU lavapipe ICD (very slow)",
            "On Linux: install kernel modules for your GPU + ensure "
            "the render-node devices exist. On a Mac: Docker cannot use "
            "the GPU; run `atlas init --reconfigure` for the Metal setup.")
    # The digest fixes the image, but not the packages that apt installs in it.
    notice = " (this check tries to install Vulkan packages when it runs)"
    rc, out, err = _run([
        "docker", "run", "--rm",
        "--device=/dev/dri",
        "--group-add", "video", "--group-add", "render",
        ("ubuntu:22.04"
         "@sha256:f8094bc50f643efc04935a4bc01e4050c7e117cfaefc6653c8215aa876f7762f"),
        "bash", "-c",
        # apt-install Mesa Vulkan stack + run vulkaninfo summary. Cap
        # output so a verbose ICD enum doesn't blow our 300-char detail
        # budget.
        ("apt-get update -qq >/dev/null && "
         + "apt-get install -y -qq libvulkan1 mesa-vulkan-drivers vulkan-tools "
         + ">/dev/null 2>&1 && "
         + "vulkaninfo --summary 2>&1 | head -40"),
    ], timeout=300)  # apt + image pull on cold cache
    if rc != 0:
        joined = (err + out).lower()
        if "permission denied" in joined or "no such device" in joined:
            return CheckResult("vulkan", "fail",
                "Vulkan device passthrough failed — check render/video "
                "group membership on the host" + notice,
                (err or out).strip()[:300])
        if "could not find any vulkan" in joined:
            return CheckResult("vulkan", "warn",
                "Vulkan loader found no ICDs (no GPU drivers visible to "
                "the container; lavapipe CPU fallback would still work)" + notice,
                (err or out).strip()[:300])
        return CheckResult("vulkan", "fail",
            "vulkaninfo failed inside the test container" + notice,
            (err or out).strip()[:300])
    # Pull a one-line summary out of vulkaninfo's `deviceName = ...` rows.
    devices = [ln.split("=")[-1].strip() for ln in out.splitlines()
               if "deviceName" in ln]
    if not devices:
        return CheckResult("vulkan", "warn",
            "vulkaninfo ran but no deviceName lines — Vulkan stack is "
            "responsive but couldn't enumerate physical devices" + notice,
            out.strip()[:200])
    summary = "; ".join(d[:60] for d in devices[:3])
    return CheckResult("vulkan", "pass", f"[vulkan] {len(devices)} ICD(s): {summary}" + notice)


def _check_metal_native(atlas_root: Optional[str] = None) -> CheckResult:
    """Verify the macOS hybrid path (#32) is wired correctly: the native
    llama-server binary exists where the setup script puts it, and the
    docker stack is configured to forward to it via host.docker.internal.

    Three failure modes we surface here:
      1. Setup script never ran   -> binary missing at $HOME/.atlas/macos/bin/
      2. Setup ran but binary won't execute (corrupt download, wrong arch)
      3. The macos compose overlay isn't applied (so docker is trying to
         pull/build a normal llama-server image that won't work on Mac)

    Only fires when ATLAS_BACKEND=metal. On Linux + Windows this would
    just be noise. NOT a Docker check (the binary lives on the host),
    so it's cheap (~1ms) and runs unconditionally for Mac users.
    """
    if sys.platform != "darwin":
        return CheckResult("metal-native", "skip",
            "not on macOS — metal hybrid path doesn't apply", "")

    # Expected setup-script output location. Keep aligned with
    # scripts/install/atlas-setup-macos.sh DEFAULT_PREFIX.
    values = compose_config.read_env_file(atlas_root) if atlas_root else _ENV
    prefix = (os.environ.get("ATLAS_MACOS_PREFIX")
              or values.get("ATLAS_MACOS_PREFIX")
              or "~/.atlas/macos")
    prefix = os.path.expanduser(prefix)
    binary = os.path.join(prefix, "bin", "llama-server-metal")

    if not os.path.isfile(binary):
        return CheckResult("metal-native", "fail",
            "native llama-server not found — run scripts/install/atlas-setup-macos.sh",
            f"expected at {binary}. See docs/guides/SETUP_MACOS.md.")

    if not os.access(binary, os.X_OK):
        return CheckResult("metal-native", "fail",
            "native llama-server is not executable — re-run "
            "scripts/install/atlas-setup-macos.sh --rebuild",
            f"{binary} exists but lacks +x. Likely a botched copy or "
            f"transferred over a filesystem that strips perms (smb/nfs).")

    # Sanity-check the binary at least loads. Exit code alone isn't
    # reliable: llama-server treats `--help` as a parse failure (prints
    # usage, exits 1) by convention. Instead look for usage markers in
    # the combined output — anything matching means the binary's main
    # ran and printed the help text. No usage markers + nonzero exit =
    # the binary never reached main (dyld failure, missing dylib,
    # corrupt build from an interrupted cmake).
    rc, out, err = _run([binary, "--help"], timeout=5)
    combined = (out + err).lower()
    usage_markers = ("usage", "options", "--ctx-size", "llama-server")
    looks_like_usage = any(m in combined for m in usage_markers)
    if rc != 0 and not looks_like_usage:
        return CheckResult("metal-native", "fail",
            "native llama-server exists but won't run "
            f"(exit {rc}, no usage output) — try --rebuild",
            (err or out).strip()[:300] or "binary produced no output")

    # Confirm the host port is listening. If the user ran setup but
    # hasn't started atlas-llama-macos.sh yet, surface that as a warn
    # (not fail) — they may just not be ready yet. Use a small Python
    # socket probe instead of `nc` since macOS / BSD nc has different
    # flags than GNU nc and may not be on PATH at all.
    if not _port_listening("127.0.0.1", LLAMA_PORT, timeout=2):
        return CheckResult("metal-native", "warn",
            f"native llama-server installed at {binary} but nothing "
            f"listening on :{LLAMA_PORT} — start it with scripts/install/atlas-llama-macos.sh",
            "Open a separate terminal and run the launcher; this check "
            "will turn green once the server is up and serving.")

    return CheckResult("metal-native", "pass",
        f"native llama-server up at {binary}, listening on :{LLAMA_PORT}")


def _compose_ps(project_dir: str) -> List[Dict]:
    """Run `docker compose ps --format json` and parse (handles both NDJSON and array forms).

    Must run from `project_dir` — that's where docker-compose.yml lives.
    Without this, `atlas doctor` invoked from outside the repo sees
    "no containers" even when the stack is fully healthy.
    """
    try:
        cmd = compose_config.command(
            project_dir, ["ps", "--all", "--format", "json"])
    except FileNotFoundError:
        return []
    rc, out, err = _run(cmd, cwd=project_dir)
    if rc != 0 or not out.strip():
        return []
    services: List[Dict] = []
    # Newer compose: NDJSON (one object per line)
    for line in out.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, list):
                services.extend(obj)
            else:
                services.append(obj)
        except json.JSONDecodeError:
            continue
    return services


def check_containers(services: List[Dict], start_hint: str, expected: Sequence[str]) -> List[CheckResult]:
    if not services:
        return [CheckResult("containers", "fail",
            f"no containers found — run `{start_hint}` first",
            "compose ps returned empty")]

    found = {s.get("Service", s.get("Name", "")): s for s in services}
    results: List[CheckResult] = []
    for name in expected:
        svc = found.get(name)
        if svc is None:
            results.append(CheckResult(f"container/{name}", "fail",
                "not running",
                "service not in `docker compose ps` output"))
            continue
        state = svc.get("State", "?")
        health = svc.get("Health", "")
        status_str = svc.get("Status", "")
        if state == "running" and health in ("healthy", ""):
            results.append(CheckResult(f"container/{name}", "pass", state))
        elif state == "running" and health == "starting":
            results.append(CheckResult(f"container/{name}", "warn",
                f"{state}/starting", "still warming up — re-run doctor in 30s"))
        else:
            results.append(CheckResult(f"container/{name}", "fail",
                f"{state}/{health or '-'}", status_str))
    return results


def check_model_file(atlas_root: str) -> CheckResult:
    if not MODEL_FILE:
        return CheckResult("model_file", "fail",
            "ATLAS_MODEL_FILE is not configured",
            "Run `atlas init` to select a registry model, or set "
            "ATLAS_MODEL_FILE + ATLAS_MODEL_NAME in .env for a BYO GGUF.")
    # MODEL_DIR is typically `./models` (relative to the compose cwd).
    # Resolve relative paths against atlas_root, not the doctor's cwd.
    base = MODEL_DIR if os.path.isabs(MODEL_DIR) else os.path.join(atlas_root, MODEL_DIR)
    path = os.path.normpath(os.path.join(base, MODEL_FILE))
    if not os.path.exists(path):
        return CheckResult("model_file", "fail",
            f"missing: {path}",
            "Registry model? run `atlas model install <name>`. "
            "BYO model? place the .gguf in ATLAS_MODELS_DIR "
            f"({MODEL_DIR}) and set ATLAS_MODEL_FILE + ATLAS_MODEL_NAME in "
            ".env — see docs/guides/CONFIGURATION.md \"Adding your own model\", "
            "or run `atlas model install --url <hf-url>` / `atlas onboard`.")
    size = os.path.getsize(path)
    if size < 100 * 1024 * 1024:  # < 100 MB
        return CheckResult("model_file", "warn",
            f"{path} exists but only {size} bytes — likely truncated",
            "expected > 1 GB for a typical GGUF; re-download the selected "
            f"registry model or re-fetch your own .gguf into {MODEL_DIR}.")
    gb = size / (1024 * 1024 * 1024)
    return CheckResult("model_file", "pass", f"{MODEL_FILE} ({gb:.1f} GB)")


def check_image_skew(services: List[Dict]) -> CheckResult:
    """PC-052 follow-up: warn if the atlas-* images aren't on the same tag."""
    atlas_imgs = [s.get("Image", "") for s in services
                  if "atlas-" in s.get("Image", "")]
    if not atlas_imgs:
        return CheckResult("image_skew", "skip",
            "no atlas-* images found in compose ps")
    tags = set()
    for img in atlas_imgs:
        if ":" in img:
            tags.add(img.rsplit(":", 1)[1])
        else:
            tags.add("<no-tag>")
    if len(tags) > 1:
        return CheckResult("image_skew", "warn",
            f"mixed tags across atlas-* services: {', '.join(sorted(tags))}",
            "Pin ATLAS_IMAGE_TAG in .env to align the ATLAS services. "
            "Mixing major versions can break inter-service contracts.")
    return CheckResult("image_skew", "pass",
        f"all atlas-* images on tag :{next(iter(tags))}")


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def _icon(status: str, color: bool) -> str:
    # Without color OR without unicode support, fall back to ASCII brackets.
    # This covers --no-color, non-TTY stdout, AND TTYs with ASCII-only encoding.
    if not color or not UNICODE_OK:
        return {"pass": "[OK]  ", "warn": "[WARN]",
                "fail": "[FAIL]", "skip": "[SKIP]"}[status]
    return {"pass": f"{GREEN}✓{RESET}", "warn": f"{YELL}⚠{RESET}",
            "fail": f"{RED}✗{RESET}", "skip": f"{DIM}-{RESET}"}[status]


def _print_result(r: CheckResult, verbose: bool, color: bool) -> None:
    name = f"{BOLD}{r.name}{RESET}" if color else r.name
    pad = " " * max(0, 32 - len(r.name))
    _safe_print(f"  {_icon(r.status, color)} {name}{pad}  {r.message}")
    # Show the remediation/detail by default for actionable problems (fail/warn)
    # — a failure with no visible fix-it hint is a dead end. `pass` details stay
    # behind --verbose to keep a healthy run terse.
    if (verbose or r.status in ("fail", "warn")) and r.detail:
        for line in r.detail.splitlines():
            _safe_print(f"      {DIM if color else ''}{line}{RESET if color else ''}")


def _emit(results: List[CheckResult], args: argparse.Namespace, color: bool,
          already_printed: bool = False) -> int:
    n_pass = sum(1 for r in results if r.status == "pass")
    n_warn = sum(1 for r in results if r.status == "warn")
    n_fail = sum(1 for r in results if r.status == "fail")
    n_skip = sum(1 for r in results if r.status == "skip")

    if args.json:
        _print_json({
            "summary": {"pass": n_pass, "warn": n_warn,
                        "fail": n_fail, "skip": n_skip},
            "checks": [asdict(r) for r in results],
        })
        return 1 if n_fail else 0

    if not already_printed:
        for r in results:
            _print_result(r, args.verbose, color)
    _safe_print()
    _safe_print("  " + _summary_line(n_pass, n_warn, n_fail, n_skip, color))
    _safe_print("  " + _verdict(n_warn, n_fail, color))
    return 1 if n_fail else 0


def _print_json(out: dict) -> None:
    """Print doctor's JSON report."""
    # ensure_ascii=False keeps unicode in detail fields readable; if
    # stdout truly can't encode it, write bytes directly with
    # backslash-escape so we don't crash on the way out.
    body = json.dumps(out, indent=2, ensure_ascii=not UNICODE_OK)
    try:
        print(body)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(body.encode("ascii", errors="backslashreplace"))
        sys.stdout.buffer.write(b"\n")


def _summary_line(n_pass: int, n_warn: int, n_fail: int, n_skip: int,
                  color: bool) -> str:
    """doctor's count line: what passed, then any warnings, failures and
    skips."""
    yell, red, reset = (YELL, RED, RESET) if color else ("", "", "")
    parts = [f"{n_pass} passed"]
    if n_warn:
        parts.append(f"{yell}{n_warn} warnings{reset}")
    if n_fail:
        parts.append(f"{red}{n_fail} failed{reset}")
    if n_skip:
        parts.append(f"{n_skip} skipped")
    return ", ".join(parts)


def _verdict(n_warn: int, n_fail: int, color: bool) -> str:
    """doctor's last line: healthy, functional with warnings, or failures."""
    green, yell, red, reset = (GREEN, YELL, RED, RESET) if color else ("", "", "", "")
    if n_fail == 0 and n_warn == 0:
        return f"{green}ATLAS install is healthy.{reset}"
    if n_fail == 0:
        return f"{yell}ATLAS install is functional with warnings.{reset}"
    return f"{red}ATLAS install has failures {DASH} re-run with -v for detail.{reset}"


def _check_host_runtime(_add, atlas_root: str) -> None:
    """Checks 2 to 3.6: compose, the CPU architecture, the GPU runtime, and the
    Vulkan or Metal path when the backend asks for it. _add records a result."""
    # 2. Docker compose v2
    _add(check_compose())

    # 2.5. CPU architecture (#115) — surface aarch64 + the backend
    # availability matrix for arm64 hosts before the GPU check, so
    # users see why rocm gets steered to vulkan on DGX Spark / Snapdragon
    # X Elite / Apple Silicon / Jetson / Pi 5.
    _add(check_arch())

    # 3. GPU runtime — vendor-aware (NVIDIA: nvidia-container-toolkit;
    # AMD: /dev/kfd passthrough). Slow on first run since each vendor
    # branch pulls a small base image (~500 MB CUDA, ~2 GB ROCm).
    _add(check_gpu())

    # Resolve which backend the user has configured. Reads shell env
    # first, then .env in atlas_root. Without the .env fallback, the
    # macOS hybrid case (#32) misses the metal-native check because
    # atlas init writes ATLAS_BACKEND into .env and users rarely
    # source it before running doctor.
    backend = _resolve_backend(atlas_root)

    # 3.5. Vulkan ICD passthrough (PC-114) — only fires when the user
    # has explicitly opted into the Vulkan backend. Skipping by default
    # keeps doctor cheap on CUDA/ROCm hosts where the apt-install-
    # vulkan-tools step inside the check container would add ~30s for
    # no signal.
    if backend == "vulkan":
        _add(_check_vulkan_via_docker())

    # 3.6. macOS hybrid path (#32) — verify native llama-server binary
    # exists at the setup-script's install prefix, is executable, and
    # is listening on ATLAS_LLAMA_PORT (so the socat compose forward
    # will succeed).
    # Only fires when backend == metal so it's noise-free on
    # cuda/rocm/vulkan hosts.
    if backend == "metal":
        _add(_check_metal_native(atlas_root))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="atlas doctor",
        description="Diagnose ATLAS install health (PC-053)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quick", action="store_true",
        help="the same checks as with no flag; kept for older scripts")
    mode.add_argument("--live", action="store_true",
        help="only send one test chat to the endpoint and check its saved turn")
    parser.add_argument("--json", action="store_true",
        help="emit JSON output (for bootstrap, CI, scripts)")
    parser.add_argument("--verbose", "-v", action="store_true",
        help="show detail for each check")
    parser.add_argument("--no-color", action="store_true",
        help="disable ANSI color in human output")
    args = parser.parse_args(argv)

    color = sys.stdout.isatty() and not args.no_color and not args.json
    if args.live:
        # doctor_live uses this module's output, so it is imported only here.
        from atlas.commands import doctor_live
        return doctor_live.main(args, color)
    atlas_root = _find_atlas_root()

    if not args.json:
        hdr = f"{BOLD}ATLAS doctor{RESET}" if color else "ATLAS doctor"
        _safe_print(f"{hdr} {DASH} checking install health (root: {atlas_root})")
        _safe_print()

    results: List[CheckResult] = []

    def _add(r: CheckResult) -> None:
        """Record a result and, in human mode, print it immediately so a
        long run (GPU image pulls, e2e smoke) shows progress as it goes.
        JSON mode keeps buffering for one machine-readable document."""
        results.append(r)
        if not args.json:
            _print_result(r, args.verbose, color)

    # 1. Docker
    docker = check_docker()
    _add(docker)
    if docker.status == "fail":
        # Without docker, every subsequent check is meaningless.
        _add(CheckResult("compose", "skip",
            "skipped (docker unreachable)"))
        return _emit(results, args, color, already_printed=not args.json)

    _check_host_runtime(_add, atlas_root)

    # 4. Compose stack — pass atlas_root as cwd so compose finds
    # docker-compose.yml even when doctor is invoked from elsewhere
    # on the filesystem.
    services = _compose_ps(atlas_root)

    # doctor_endpoint uses this module, so it is imported only here.
    from atlas.commands import doctor_endpoint
    doctor_endpoint.run_checks(_add, atlas_root, services)
    return _emit(results, args, color, already_printed=not args.json)


if __name__ == "__main__":
    sys.exit(main())
