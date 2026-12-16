"""`atlas init` — first-run install wizard (PC-054).

Composes existing primitives (no new install/probe/registry logic):

  * tier.classify(probe())                  → TierProfile
  * model_registry.for_tier()               → suggested Model
  * model_registry.supported_models()[0]    → fallback when tier default is no-artifacts
  * model.main(["install", ...])            → download + SHA verify (inherits PC-056.1/.2 gates)

Then writes:
  * <atlas_root>/.env                       — Compose configuration
  * <atlas_root>/secrets/api-keys.json      — bearer-token auth (mode 0600, parent 0700)
  * <key folder>/service-token              — internal service auth (mode 0600)
  * <key folder>/endpoint-key               — raw client key (mode 0600)
The key folder is ATLAS_SECRETS_DIR, or <atlas_root>/secrets.

Flags:
  --yes              non-interactive, accept all defaults
  --skip-download    write .env + api-keys but skip model.install
  --reconfigure      back up existing .env → .env.bak before writing
  --dry-run          print proposed writes; touch nothing
  --json             machine-readable summary
  --models-dir PATH  model folder (default: ATLAS_MODELS_DIR, then <atlas_root>/models)
  --image-tag TAG    non-interactive image-source choice (default: latest)
  --no-color
"""

from __future__ import annotations

import argparse
import contextlib
import json as jsonlib
import os
import secrets as secrets_mod
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from atlas import compose, endpoint_key
from atlas.commands import fit, model, model_registry, tier
from atlas.env import checkout_root


# ---------------------------------------------------------------------------
# Output helpers (mirror tier.py / model.py — same conventions)
# ---------------------------------------------------------------------------

# Shared ANSI colors + unicode-safe output primitives.
from atlas.display import (
    RESET, BOLD, RED, GREEN, YELLOW,
    safe_print as _safe_print,
)


# ---------------------------------------------------------------------------
# Prompt helpers (PC-054 audit fix — wizard is now actually interactive
# unless --yes is passed or stdin isn't a TTY).
# ---------------------------------------------------------------------------

def _is_interactive(args: argparse.Namespace) -> bool:
    """True when the wizard should prompt the user for confirmations.
    --yes or a non-TTY stdin both force non-interactive mode."""
    if args.yes:
        return False
    try:
        return sys.stdin.isatty()
    except (AttributeError, ValueError):
        return False


def _confirm(prompt: str, default_yes: bool, args: argparse.Namespace) -> bool:
    """Yes/no prompt. Non-interactive (--yes or non-TTY) returns the default."""
    if not _is_interactive(args):
        return default_yes
    suffix = "[Y/n]" if default_yes else "[y/N]"
    while True:
        try:
            ans = input(f"  {prompt} {suffix} ").strip().lower()
        except EOFError:
            return default_yes
        if ans == "":
            return default_yes
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        _safe_print("  Please answer 'y' or 'n'.")


def _choose(prompt: str, choices: List[str], default: str,
             args: argparse.Namespace) -> str:
    """Multiple-choice prompt. Non-interactive returns the default."""
    if not _is_interactive(args):
        return default
    suffix = "/".join(c if c != default else c.upper() for c in choices)
    while True:
        try:
            ans = input(f"  {prompt} [{suffix}] ").strip().lower()
        except EOFError:
            return default
        if ans == "":
            return default
        for c in choices:
            if ans == c.lower() or ans == c.lower()[0]:
                return c
        _safe_print(f"  Please pick one of: {', '.join(choices)}.")


# ---------------------------------------------------------------------------
# The bearer-token file that setup writes into the secrets folder.
_API_KEYS_FILE = "api-keys.json"

# Backend mapping — vendor → llama.cpp backend → docker image tag suffix
# ---------------------------------------------------------------------------

# Single source of truth for vendor → backend mapping. Used by the wizard
# (label rendering) and by .env writing (ATLAS_BACKEND). Keep aligned
# with the Dockerfile suffixes in /services/inference/.
_BACKEND_BY_VENDOR = {
    "nvidia": ("cuda",  "CUDA",          True),   # supported in V3.1.0
    "amd":    ("rocm",  "ROCm",          True),   # supported in V3.1.1
    "apple":  ("metal", "Metal",         True),   # supported (hybrid: native llama-server + docker for the rest, #32)
    "intel":  ("sycl",  "SYCL",          False),  # roadmap
}


def _backend_for(vendor: Optional[str]) -> Tuple[str, str, bool]:
    """Return (backend_id, display_name, supported) for a vendor.
    Unknown vendor falls through to ('unknown', 'unknown', False)."""
    if vendor and vendor in _BACKEND_BY_VENDOR:
        return _BACKEND_BY_VENDOR[vendor]
    return ("unknown", "unknown", False)


def _gpu_label(pos: int, g: "tier.GPUInfo") -> str:
    """One-line human label: '[0] NVIDIA RTX 4090 (24.0 GB) [nvidia/CUDA]'.
    pos is the wizard-local position (1..N) for selection; g.index is the
    vendor-local index passed to {CUDA,HIP}_VISIBLE_DEVICES."""
    _, backend_name, supported = _backend_for(g.vendor)
    tag = f"{g.vendor}/{backend_name}" if supported else \
          f"{g.vendor}/{backend_name} — NOT YET SUPPORTED"
    return f"[{pos}] {g.name} ({g.vram_gb:.1f} GB VRAM) "\
           f"[{tag} | vendor-idx={g.index}]"


def _pick_gpu(probe: "tier.Probe", args: argparse.Namespace,
              color: bool) -> Optional["tier.GPUInfo"]:
    """Pick which GPU ATLAS will use. Honors ATLAS_GPU_VENDOR /
    ATLAS_GPU_INDEX env if set; otherwise auto-picks largest VRAM.
    When multiple GPUs are detected AND interactive, prompts the user
    with the auto-pick as the default.

    Wizard prompt uses *list position* (1..N) rather than vendor-local
    index, because a multi-vendor host (e.g. NVIDIA + AMD) would have
    colliding indices otherwise — each vendor enumerates from 0.
    """
    if args.gpu_position is not None:
        if not 1 <= args.gpu_position <= len(probe.gpus):
            raise ValueError(f"No GPU at position {args.gpu_position}. Detected {len(probe.gpus)} GPUs.")
        return probe.gpus[args.gpu_position - 1]
    override_vendor, override_index = _gpu_override()
    auto = tier.primary_gpu(probe.gpus, override_vendor=override_vendor,
                            override_index=override_index)
    if auto is None or len(probe.gpus) == 1 or not _is_interactive(args):
        return auto

    _safe_print(f"  Multiple GPUs detected ({len(probe.gpus)}):")
    auto_pos = probe.gpus.index(auto) + 1
    for pos, g in enumerate(probe.gpus, start=1):
        marker = "*" if pos == auto_pos else " "
        _safe_print(f"    {marker} {_gpu_label(pos, g)}")
    _safe_print(f"  Default: position {auto_pos} ({auto.name})")

    choices = [str(i + 1) for i in range(len(probe.gpus))]
    pick = _choose("Pick a GPU position", choices, str(auto_pos), args)
    return probe.gpus[int(pick) - 1]


def _gpu_override() -> Tuple[Optional[str], Optional[int]]:
    """The vendor ATLAS_GPU_VENDOR names and the index ATLAS_GPU_INDEX
    names, each None when unset; an index that is not a number counts as
    unset."""
    override_vendor = os.environ.get("ATLAS_GPU_VENDOR") or None
    override_index_str = os.environ.get("ATLAS_GPU_INDEX")
    try:
        override_index = int(override_index_str) if override_index_str else None
    except ValueError:
        override_index = None
    return override_vendor, override_index


# ---------------------------------------------------------------------------
# Step 1 — hardware probe
# ---------------------------------------------------------------------------

def _step_probe(args: argparse.Namespace, color: bool
                 ) -> Tuple[tier.Probe, tier.TierProfile, Optional[tier.GPUInfo]]:
    probe = tier.probe()
    selected = _pick_gpu(probe, args, color)
    profile = tier.classify(replace(probe, vram_gb=selected.vram_gb) if selected else probe)
    _safe_print(f"  Detected tier: {BOLD if color else ''}{profile.tier}{RESET if color else ''} "
                f"({profile.label})")
    if probe.has_gpu:
        _safe_print(f"    Primary GPU: [{probe.gpu_vendor}] "
                    f"{probe.gpu_name or 'unknown'} "
                    f"({probe.vram_gb:.1f} GB VRAM)")
    else:
        _safe_print("    GPU: none detected")
    _safe_print(f"    System: {probe.system_ram_gb:.1f} GB RAM, "
                f"{probe.cpu_cores} cores, "
                f"{probe.disk_free_gb:.1f} GB free")
    # #115: surface arch when it's not the default. arm64 hosts (DGX Spark,
    # Snapdragon X Elite, Apple Silicon, Jetson, Pi 5) have a different
    # backend matrix — no rocm, vulkan as universal fallback, cuda needs
    # the sbsa/l4t base image swap.
    if probe.system_arch != "x86_64":
        _safe_print(f"    Architecture: {probe.system_arch} (see "
                    f"docs/guides/SETUP.md#arm64 for backend availability)")
    if selected is not None and probe.gpu_count > 1:
        _safe_print(f"    Selected: {selected.name} "
                    f"(vendor-idx={selected.index})")
    return probe, profile, selected


# ---------------------------------------------------------------------------
# Step 2 — model selection
# ---------------------------------------------------------------------------

def _step_select_model(profile: tier.TierProfile,
                        selected_gpu: Optional[tier.GPUInfo],
                        probe: tier.Probe,
                        args: argparse.Namespace,
                        color: bool) -> Optional[model_registry.Model]:
    """Pick a model for the user. Tier default if `supported`, otherwise
    surface the supported-fallback so wizard never recommends a model
    that the lens cannot score (ATLAS stops agent work on such a model).

    PC-054 audit fix: refuse on cpu tier — the user has no GPU and
    `docker compose up -d` would fail at llama-server load. Better to
    refuse here than write a broken .env.

    V3.1.1 addition: refuse on unsupported backends (SYCL, and metal on
    non-macOS hosts) — the Dockerfile for that backend hasn't shipped, so
    `docker compose up` would fail at image pull. Better to refuse with a
    clear message. Apple Silicon metal is handled by the hybrid branch below.

    #115 addition: arch-aware backend filtering. AMD ROCm has no aarch64
    release, so on arm64 hosts with an AMD GPU we treat rocm as
    not-supported and offer the Vulkan fallback (Mesa RADV is multi-arch)."""
    if probe.platform == "darwin" and args.backend not in (None, "metal"):
        _print_backend_not_on_a_mac(args.backend, color)
        return None

    if profile.tier == "cpu":
        _safe_print(f"  {RED if color else ''}No GPU detected. "
                    f"ATLAS requires a CUDA, ROCm, or Metal-capable GPU for "
                    f"llama.cpp inference.{RESET if color else ''}")
        _safe_print("  Supported: NVIDIA (CUDA), AMD (ROCm — V3.1.1), Apple "
                    "Silicon (Metal — macOS hybrid, #32). See SETUP.md. The "
                    "wizard refuses here rather than write a .env that won't boot.")
        return None

    if selected_gpu is not None:
        backend_id, backend_name, supported = _gpu_backend(selected_gpu, probe,
                                                           color)
        # #32: Apple Silicon hybrid path — native llama-server (Metal) +
        # Docker for the rest of the stack. Surface the setup-script
        # prerequisite so users know they need to run it before bringing
        # the stack up.
        if (backend_id == "metal" and probe.platform == "darwin"
                and not args.backend and not _apple_silicon_setup_confirmed(args, color)):
            return None
        # Operator-forced backend (--backend vulkan) short-circuits the
        # vendor probe entirely. Useful for users who want the universal
        # fallback even when their card has native support, or to test
        # the Vulkan path on a CUDA box.
        if args.backend:
            _safe_print(f"  --backend {args.backend} requested — overriding "
                        f"the vendor-default ({backend_name}).")
        elif not supported and not _vulkan_fallback_accepted(
                selected_gpu, backend_id, backend_name, args, color):
            return None

    return _pick_model(profile, selected_gpu, args, color)


def _print_backend_not_on_a_mac(backend_id: str, color: bool) -> None:
    """Say that Docker on macOS cannot use the GPU, and name the Metal setup."""
    _safe_print(f"  {RED if color else ''}--backend {backend_id} does not work on a Mac: "
                f"Docker on macOS cannot use the GPU of the Mac.{RESET if color else ''}")
    _safe_print("  On Apple Silicon, run ./scripts/install/atlas-setup-macos.sh and then "
                "`atlas init`. See docs/guides/SETUP_MACOS.md.")


def _gpu_backend(selected_gpu: tier.GPUInfo, probe: tier.Probe,
                 color: bool) -> Tuple[str, str, bool]:
    """The selected GPU's (backend_id, display_name, supported), with ROCm
    not supported off x86_64."""
    backend_id, backend_name, supported = _backend_for(selected_gpu.vendor)
    # #115: rocm has no aarch64 release. Strip support on non-x86_64
    # so the wizard falls through to the Vulkan fallback rather than
    # writing ATLAS_BACKEND=rocm + failing at image pull. Mesa RADV
    # under vulkan covers AMD GPUs on arm64 (slower than rocm would
    # be, but it actually exists).
    if backend_id == "rocm" and probe.system_arch != "x86_64":
        supported = False
        _safe_print(f"  {YELLOW if color else ''}Note: ROCm has no "
                    f"{probe.system_arch} release.{RESET if color else ''} "
                    f"Vulkan-via-Mesa-RADV is the path for AMD GPUs on "
                    f"arm64 hosts (see #115).")
    return backend_id, backend_name, supported


def _apple_silicon_setup_confirmed(args: argparse.Namespace,
                                   color: bool) -> bool:
    """Show the native Metal setup and ask to go on; False when the user
    declines."""
    _print_apple_silicon_setup(color)
    if not _confirm("Continue with the recommended setup?",
                    default_yes=True, args=args):
        _safe_print("  Refusing rather than writing a .env that won't "
                    "boot. Run ./scripts/install/atlas-setup-macos.sh, then "
                    "run `atlas init` again.")
        return False
    return True


def _vulkan_fallback_accepted(selected_gpu: tier.GPUInfo, backend_id: str,
                              backend_name: str, args: argparse.Namespace,
                              color: bool) -> bool:
    """Offer Vulkan for a GPU whose native backend is not packaged, and set
    args.backend to it when accepted; False when the host has no Vulkan or
    the user declines."""
    # PC-114 (#114): when the native backend isn't packaged, offer
    # Vulkan as the universal fallback before refusing. Vulkan
    # works on Intel Arc (Mesa ANV), Snapdragon Adreno, and CPU
    # lavapipe — covering the gap left by the cuda/rocm-only matrix.
    _print_backend_not_packaged(selected_gpu, backend_id, backend_name,
                                color)
    if tier.vulkan_available():
        _print_vulkan_fallback(color)
        if _confirm("Use Vulkan?", default_yes=True, args=args):
            args.backend = "vulkan"
        else:
            _safe_print("  Refusing rather than writing a .env that "
                        "won't boot. Re-run with --backend vulkan to "
                        "skip this prompt next time.")
            return False
    else:
        _safe_print("  Vulkan fallback isn't available on this host "
                    "either (no vulkaninfo, no /dev/dri, no detected "
                    "GPU). Refusing.")
        return False
    return True


def _print_apple_silicon_setup(color: bool) -> None:
    """Recommend the native Metal setup on Apple Silicon and name its
    prerequisite (the macOS setup script)."""
    _safe_print(f"  {GREEN if color else ''}Apple Silicon detected. "
                f"Recommended setup: native Metal inference + Docker "
                f"for the supporting services.{RESET if color else ''}")
    _safe_print("")
    _safe_print(f"  {BOLD if color else ''}Before you continue:{RESET if color else ''} "
                f"run ./scripts/install/atlas-setup-macos.sh if you haven't. "
                f"It installs the build tools and compiles llama.cpp "
                f"with Metal. Full instructions in docs/guides/SETUP_MACOS.md.")


def _print_backend_not_packaged(selected_gpu: tier.GPUInfo, backend_id: str,
                                backend_name: str, color: bool) -> None:
    """Say that the selected GPU's native backend is not packaged yet, with
    the roadmap note for that backend."""
    _safe_print(f"  {YELLOW if color else ''}Selected GPU vendor "
                f"'{selected_gpu.vendor}' uses the {backend_name} backend, "
                f"which is not yet packaged.{RESET if color else ''}")
    roadmap = {
        # 'metal' no longer in this dict — apple+darwin is handled
        # by the hybrid-metal branch in _step_select_model. 'metal' only
        # lands here if the vendor is apple but the host is NOT darwin
        # (very unusual, e.g. someone forced ATLAS_GPU_VENDOR=apple on
        # Linux), in which case Vulkan is the right fallback.
        "sycl":  "Roadmap (Intel Arc / oneAPI SYCL backend).",
        "unknown": "Vendor not recognized — file an issue with "
                   "your GPU details.",
    }
    _safe_print(f"  {roadmap.get(backend_id, '')}")


def _print_vulkan_fallback(color: bool) -> None:
    """Offer the Vulkan universal backend and its speed cost."""
    _safe_print("")
    _safe_print(f"  {GREEN if color else ''}Vulkan universal "
                f"backend is available as a fallback.{RESET if color else ''}")
    _safe_print("  Vulkan covers this GPU (and the CPU lavapipe "
                "fallback) but runs ~20–40% slower than a tuned "
                "native backend would.")


def _pick_model(profile: tier.TierProfile,
                selected_gpu: Optional[tier.GPUInfo],
                args: argparse.Namespace,
                color: bool) -> Optional[model_registry.Model]:
    """The tier's default model when the lens supports it, else the first
    Lens-supported model; None when the user declines or none exists."""
    tier_default = model_registry.for_tier(profile.tier)
    supported = model_registry.supported_models()
    fallback = supported[0] if supported else None

    if tier_default and tier_default.lens_status == "supported":
        _safe_print(f"  Recommended: {BOLD if color else ''}{tier_default.name}{RESET if color else ''} "
                    f"({tier_default.model_size_gb:.1f} GB, Lens supported)")
        if not _confirm(f"Use {tier_default.name}?", default_yes=True, args=args):
            _safe_print("  User declined — re-run with `atlas model list` to pick "
                        "a different model, then `atlas init --reconfigure --skip-download` "
                        "to wire the .env without re-downloading.")
            return None
        return tier_default

    # Tier default is missing or no-artifacts — fall back.
    return _offer_fallback_model(tier_default, fallback, selected_gpu, args, color)


def _offer_fallback_model(tier_default: Optional[model_registry.Model],
                          fallback: Optional[model_registry.Model],
                          selected_gpu: Optional[tier.GPUInfo],
                          args: argparse.Namespace,
                          color: bool) -> Optional[model_registry.Model]:
    """Offer the first Lens-supported model when the tier default cannot be
    used; None when there is none or the user declines."""
    if tier_default and tier_default.lens_status != "supported":
        _safe_print(f"  Tier default ({tier_default.name}) has lens_status="
                    f"{tier_default.lens_status}: the lens could not score it, and "
                    f"ATLAS would stop agent work on it.")
    if fallback is None:
        _safe_print(f"  {RED if color else ''}No Lens-supported model in registry; "
                    f"cannot recommend.{RESET if color else ''}")
        return None
    _safe_print(f"  Falling back to: {BOLD if color else ''}{fallback.name}{RESET if color else ''} "
                f"({fallback.model_size_gb:.1f} GB, Lens supported)")
    fits = _fits_by_estimate(fallback, selected_gpu, color)
    # With --skip-download the user brings a model file of their own, so the
    # default answer is yes even when the estimate says the model does not fit.
    if not _confirm(f"Use {fallback.name}?", default_yes=fits or args.skip_download, args=args):
        _safe_print("  Model not selected — see `atlas model list` for alternatives.")
        return None
    return fallback


def _fits_by_estimate(model: model_registry.Model,
                      selected_gpu: Optional[tier.GPUInfo],
                      color: bool) -> bool:
    """True when the model fits the graphics memory by the estimate, or when
    the GPU is unknown. Otherwise prints why it probably does not fit."""
    if selected_gpu is None:
        return True
    misfit = fit.misfit_by_estimate(model, selected_gpu)
    if misfit is None:
        return True
    needed, budget = misfit
    _safe_print(f"  {YELLOW if color else ''}{model.name} most likely does not fit "
                f"the graphics memory.{RESET if color else ''}")
    _safe_print(f"  Estimate: the model needs {needed:.1f} GiB with one slot of 8192 tokens.")
    _safe_print(f"  The budget is {budget:.1f} GiB, the memory that the engine can use. "
                "This is an estimate, not a measurement.")
    _safe_print("  The engine does not start with a model that does not fit.")
    _safe_print("  With --skip-download, the wizard writes the settings only. "
                "Use it for a model file of your own.")
    return False


# ---------------------------------------------------------------------------
# Step 3 — download (delegate to atlas model install)
# ---------------------------------------------------------------------------

def _step_download(m: model_registry.Model, models_dir: str,
                    args: argparse.Namespace, color: bool) -> int:
    """Returns 0 on success (or already-installed), non-zero on failure.
    Skips when --skip-download or --dry-run."""
    if args.skip_download:
        _safe_print(f"  Skipping download (--skip-download). "
                    f"Place {m.model_file} in {models_dir} before bringing the stack up.")
        return 0
    if model_registry.is_installed(m, models_dir):
        _safe_print(f"  Already installed: {os.path.join(models_dir, m.model_file)}")
        return 0
    if args.dry_run:
        _safe_print(f"  (dry-run) would install {m.name} into {models_dir}")
        return 0

    # Compose `atlas model install` — inherits all of PC-056.1/.2's gates,
    # SHA verification, lock, oversized-part guard, HF_TOKEN handling.
    install_argv = ["install", m.name, "--models-dir", models_dir]
    if args.no_color:
        install_argv.append("--no-color")
    if args.yes:
        install_argv.append("--yes")
    rc = model.main(install_argv)
    if rc != 0:
        _safe_print(f"  {RED if color else ''}Model install failed (rc={rc}). "
                    f"Re-run `atlas model install {m.name}` after resolving the issue, "
                    f"then re-run `atlas init --reconfigure` to finish wiring .env."
                    f"{RESET if color else ''}")
    return rc


# ---------------------------------------------------------------------------
# Step 4 — write .env
# ---------------------------------------------------------------------------

def _detect_total_ram_gib() -> float:
    """Best-effort total physical RAM in GiB, portable across the platforms
    ATLAS installs on. Returns 0.0 when it can't tell (caller treats that as
    "leave the sandbox memory uncapped")."""
    # Linux — authoritative and dependency-free.
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / (1024 ** 2)  # kB → GiB
    except OSError:
        # /proc is Linux-specific; continue to macOS and psutil probes.
        pass
    # macOS / BSD.
    try:
        import subprocess
        out = subprocess.run(["sysctl", "-n", "hw.memsize"],
                             capture_output=True, text=True, timeout=3)
        if out.returncode == 0 and out.stdout.strip():
            return int(out.stdout.strip()) / (1024 ** 3)
    except Exception:  # noqa: S110
        # sysctl is a best-effort platform probe; psutil remains available as
        # the portable fallback.
        pass
    # Portable fallback if psutil happens to be installed.
    try:
        import psutil
        return psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        return 0.0


def _sandbox_limits() -> Tuple[str, str, str, str, str]:
    """Compute (MEM, PIDS, CPUS, UID, GID) sandbox settings for THIS host.

    The sandbox runs untrusted model-authored shell, so the container is the
    real backstop against resource exhaustion. Memory caps at ~75% of host
    RAM (a ceiling, not a reservation) with a 2 GiB floor; CPUs cap at ~75%
    of cores (1-core floor) so a runaway build can't starve the
    latency-sensitive llama-server; pids_limit is a constant fork-bomb stop.
    UID/GID are the invoking user's, so the non-root sandbox writes
    /workspace files with the right owner (no CAP_DAC_OVERRIDE needed —
    the container drops all capabilities). "0" for mem/cpus means Docker
    leaves them uncapped, so detection failure degrades to the prior
    behavior rather than a bad cap.
    """
    ram = _detect_total_ram_gib()
    if ram <= 0:
        mem = "0"  # undetectable → no cap (no regression vs. before)
    else:
        mem = f"{max(2, int(ram * 0.75))}g"
    cores = os.cpu_count() or 0
    cpus = str(max(1, int(cores * 0.75))) if cores else "0"
    try:
        uid, gid = str(os.getuid()), str(os.getgid())
    except AttributeError:  # non-POSIX host
        uid, gid = "1000", "1000"
    return mem, "1024", cpus, uid, gid


def _host_group_ids() -> dict:
    """The host's video and render group numbers, for the ROCm and Vulkan overlays.

    A name in group_add resolves in the image, while the device nodes belong
    to the host's numbers. A group the host does not have stays out of .env,
    and the overlay keeps the name.
    """
    import grp  # POSIX only, as are these two backends
    ids = {}
    for key, name in (("ATLAS_VIDEO_GID", "video"), ("ATLAS_RENDER_GID", "render")):
        with contextlib.suppress(KeyError):
            ids[key] = str(grp.getgrnam(name).gr_gid)
    return ids


def _render_env(m: model_registry.Model, profile: tier.TierProfile,
                 selected_gpu: Optional[tier.GPUInfo],
                 models_dir: str, atlas_root: str, image_tag: str,
                 ghcr_owner: str,
                 backend_override: Optional[str] = None,
                 models_from_option: bool = False) -> str:
    """Compose the .env body. Order is stable for diff-friendliness.

    `backend_override` (PC-114): when set, takes precedence over the
    vendor-derived backend. Set by `atlas init --backend vulkan` (or
    the wizard's Vulkan-fallback path when the native backend isn't
    packaged).

    `models_from_option`: the model folder came from --models-dir, so
    it is written as given and the old .env text does not apply.
    """
    # models_dir written as a relative path when it's the default
    # <atlas_root>/models, absolute otherwise — keeps `.env` portable
    # across cloned checkouts that follow the same layout.
    default_models = os.path.join(atlas_root, "models")
    models_value = "./models" if os.path.abspath(models_dir) == os.path.abspath(default_models) \
        else models_dir

    # Backend selection (V3.1.1) — drives which Dockerfile / image is used
    # and which docker-compose override files apply.
    vendor = selected_gpu.vendor if selected_gpu else "nvidia"
    if backend_override:
        backend_id = backend_override
        # Pretty name for the .env header — keep aligned with the
        # backend-id values the entrypoint dispatches on.
        backend_name = {"cuda": "CUDA", "rocm": "ROCm",
                        "vulkan": "Vulkan",
                        "metal": "Metal (native + hybrid Docker)"}.get(
                            backend_override, backend_override)
    else:
        backend_id, backend_name, _ = _backend_for(vendor)
    gpu_index = str(selected_gpu.index) if selected_gpu else "0"

    sandbox_mem, sandbox_pids, sandbox_cpus, sandbox_uid, sandbox_gid = _sandbox_limits()

    keys = {
        "COMPOSE_PROFILES": "reference-client",
        "ATLAS_MODELS_DIR": models_value,
        "ATLAS_MODEL_FILE": m.model_file,
        "ATLAS_MODEL_NAME": m.model_file.rsplit(".", 1)[0],
        # The model's grammar mode from the registry: an install runs the
        # configuration the model was measured with.
        "ATLAS_GRAMMAR_MODE": m.grammar_mode,
        "ATLAS_CTX_SIZE": str(profile.context_length),
        "ATLAS_PARALLEL_SLOTS": str(profile.parallel_slots),
        "ATLAS_KV_TYPE_K": profile.kv_cache_k,
        "ATLAS_KV_TYPE_V": profile.kv_cache_v,
        "ATLAS_BACKEND": backend_id,
        "ATLAS_GPU_VENDOR": vendor,
        "ATLAS_GPU_INDEX": gpu_index,
        "ATLAS_GHCR_OWNER": ghcr_owner,
        "ATLAS_IMAGE_TAG": image_tag,
        "ATLAS_MACOS_PREFIX": "~/.atlas/macos",
        "ATLAS_LLAMA_PORT": "8080",
        "ATLAS_LENS_PORT": "8099",
        "ATLAS_V3_PORT": "8070",
        "ATLAS_SANDBOX_PORT": "30820",
        "ATLAS_PROXY_PORT": "8090",
        # Sandbox resource caps, sized to this host (see _sandbox_limits).
        # mem ~75% of detected RAM; pids a constant fork-bomb stop.
        "ATLAS_SANDBOX_MEM": sandbox_mem,
        "ATLAS_SANDBOX_PIDS": sandbox_pids,
        "ATLAS_SANDBOX_CPUS": sandbox_cpus,
        "ATLAS_SANDBOX_UID": sandbox_uid,
        "ATLAS_SANDBOX_GID": sandbox_gid,
        # The proxy writes the /workspace host bind mount; run it as the
        # invoking user for the same reason as the sandbox — the image's
        # baked-in uid 1001 can't write operator-owned host dirs.
        "ATLAS_PROXY_UID": sandbox_uid,
        "ATLAS_PROXY_GID": sandbox_gid,
    }
    if backend_id in ("rocm", "vulkan"):
        keys.update(_host_group_ids())
        keys["ATLAS_LLAMA_USER"] = f"{sandbox_uid}:{sandbox_gid}"
    # --reconfigure replaces .env: keep the folder that holds the keys of this install.
    key_folder = compose.read_env_file(atlas_root).get(compose.KEY_FOLDER_SETTING)
    if key_folder:
        keys[compose.KEY_FOLDER_SETTING] = key_folder

    gpu_descr = (f"{selected_gpu.name} ({selected_gpu.vram_gb:.1f} GB VRAM)"
                 if selected_gpu else "none")
    lines = [
        "# ATLAS Compose configuration — generated by `atlas init` (PC-054).",
        f"# Tier: {profile.tier} ({profile.label})",
        f"# Model: {m.name} (lens_status={m.lens_status})",
        f"# Backend: {backend_name} ({backend_id})  |  GPU: {gpu_descr}",
        "# Re-run `atlas init --reconfigure` to regenerate from new defaults.",
        "",
    ]
    _append_backend_note(lines, backend_id)
    lines.extend(_setting_lines(keys, atlas_root, models_from_option))
    lines.append("")
    return "\n".join(lines)


def _setting_lines(keys: Dict[str, str], atlas_root: str, models_from_option: bool) -> List[str]:
    """One `KEY=value` line per setting. Folder settings get the text that compose.folder_setting_text picks."""
    lines = []
    for k, v in keys.items():
        if k in compose.FOLDER_SETTINGS:
            from_option = models_from_option and k == "ATLAS_MODELS_DIR"
            lines.append(f"{k}={compose.folder_setting_text(atlas_root, k, v, from_option)}")
        else:
            lines.append(f"{k}={v}")
    return lines


def _append_backend_note(lines: List[str], backend_id: str) -> None:
    """Add the .env header note for a backend that starts differently: the
    ROCm or Vulkan compose override, or the two-step Metal start on a Mac."""
    if backend_id == "rocm":
        lines.append(
            "# NOTE (ROCm): bring the stack up with the ROCm override:")
        lines.append(
            "#   docker compose -f docker-compose.yml "
            "-f deploy/compose/docker-compose.rocm.yml up -d")
        lines.append("")
    elif backend_id == "vulkan":
        lines.append(
            "# NOTE (Vulkan, PC-114): bring the stack up with the Vulkan override:")
        lines.append(
            "#   docker compose -f docker-compose.yml "
            "-f deploy/compose/docker-compose.vulkan.yml up -d")
        lines.append(
            "# Vulkan is the universal fallback (~20-40% slower than tuned "
            "native backends) — works on AMD/Intel/Snapdragon/CPU, not on a Mac.")
        lines.append("")
    elif backend_id == "metal":
        lines.append(
            "# NOTE (Metal, #32): hybrid Mac path — native llama-server "
            "+ Docker for everything else.")
        lines.append(
            "# Bring the stack up in TWO steps:")
        lines.append(
            "#   1. ./scripts/install/atlas-llama-macos.sh        # native llama-server "
            "(uses Metal)")
        lines.append("#   2. atlas serve        # the endpoint, in Docker")
        lines.append(
            "# Run ./scripts/install/atlas-setup-macos.sh first if you haven't already "
            "(installs brew deps + builds llama.cpp with Metal). See "
            "docs/guides/SETUP_MACOS.md.")
        lines.append("")


def _backup_if_exists(path: str) -> Optional[str]:
    if not os.path.exists(path):
        return None
    bak = path + ".bak"
    shutil.copy2(path, bak)
    return bak


def _step_write_env(m: model_registry.Model, profile: tier.TierProfile,
                     selected_gpu: Optional[tier.GPUInfo],
                     models_dir: str, atlas_root: str, args: argparse.Namespace,
                     color: bool) -> Tuple[str, Optional[str]]:
    """Returns (env_path, backup_path_or_None). On --dry-run, no writes."""
    env_path = os.path.join(atlas_root, ".env")
    body = _render_env(m, profile, selected_gpu, models_dir, atlas_root,
                       image_tag=args.image_tag,
                       ghcr_owner=args.ghcr_owner,
                       backend_override=args.backend,
                       models_from_option=args.models_dir is not None)
    if args.dry_run:
        _safe_print(f"  (dry-run) would write {env_path} ({len(body)} bytes)")
        return env_path, None

    backup = _backup_if_exists(env_path) if args.reconfigure else None
    if backup:
        _safe_print(f"  Backed up existing .env → {backup}")

    with open(env_path, "w") as fh:
        fh.write(body)
    _safe_print(f"  Wrote {env_path}")
    return env_path, backup


# ---------------------------------------------------------------------------
# Step 5 — generate api-keys.json
# ---------------------------------------------------------------------------

def _print_secrets_dir_refused(secrets_dir: str, filename: str, st: os.stat_result,
                               color: bool) -> None:
    """Why the named file is not written into a secrets/ folder that cannot be set to 0700, and the fix."""
    try:
        uid = os.getuid()
        you = f"{uid}:{os.getgid()}"
    except AttributeError:  # non-POSIX host
        uid, you = None, "<your uid>:<your gid>"
    mode = oct(st.st_mode & 0o777)
    if st.st_uid == uid:
        _safe_print(f"  {RED if color else ''}{secrets_dir} is yours, with mode {mode}, but its filesystem "
                    f"refused the change to 0700, so atlas init does not write {filename} into it."
                    f"{RESET if color else ''}")
        _safe_print(f"  Fix: chmod 700 {secrets_dir} where the filesystem allows it, or keep the checkout "
                    "on a filesystem that does, then run atlas init again.")
        return
    try:
        import pwd
        owner = f"{pwd.getpwuid(st.st_uid).pw_name} (uid {st.st_uid})"
    except (ImportError, KeyError):  # non-POSIX host, or a uid with no name
        owner = f"uid {st.st_uid}"
    _safe_print(f"  {RED if color else ''}{secrets_dir} belongs to {owner}, with mode {mode}: atlas init "
                f"cannot set it to 0700, so it does not write {filename} into it.{RESET if color else ''}")
    _safe_print("  Docker makes a folder it bind-mounts as root when the folder does not exist yet.")
    _safe_print(f"  Fix: sudo chown -R {you} {secrets_dir}, then run atlas init again.")


def _step_write_api_keys(atlas_root: str, args: argparse.Namespace,
                          color: bool) -> Tuple[str, Optional[str]]:
    """Return the legacy key file path and its backup.

    Permissions: parent dir 0700, file 0600. Refuses to fix loose perms
    on existing parent dir without --yes (security guardrail — the user
    might have intentionally chmod'd it for a multi-user setup)."""
    secrets_dir = os.path.join(atlas_root, "secrets")
    keys_path = os.path.join(secrets_dir, _API_KEYS_FILE)

    if not _prepare_secrets_dir(secrets_dir, _API_KEYS_FILE, args, color):
        return keys_path, None

    if args.dry_run:
        _safe_print(f"  (dry-run) would write {keys_path}")
        return keys_path, None

    backup = _backup_if_exists(keys_path) if args.reconfigure else None
    if backup:
        _safe_print(f"  Backed up existing api-keys.json → {backup}")

    key = "sk-atlas-" + secrets_mod.token_urlsafe(32)
    _write_api_keys_file(keys_path, key)

    _safe_print(f"  Wrote {keys_path} (mode 0600)")
    return keys_path, backup


def _prepare_secrets_dir(secrets_dir: str, filename: str, args: argparse.Namespace,
                         color: bool) -> bool:
    if not _loose_secrets_dir_accepted(secrets_dir, filename, args, color):
        return False
    return args.dry_run or _make_private_secrets_dir(secrets_dir, filename, color)


def _loose_secrets_dir_accepted(secrets_dir: str, filename: str, args: argparse.Namespace,
                                color: bool) -> bool:
    """False when the folder exists with loose permissions and the user did
    not agree to set it to 0700. True in all other cases."""
    yellow, reset = (YELLOW, RESET) if color else ("", "")
    folder = os.path.basename(secrets_dir) + "/"
    if os.path.islink(secrets_dir):
        _safe_print(f"  {secrets_dir} must be a directory, not a symbolic link.")
        return False
    if not os.path.isdir(secrets_dir):
        return True
    mode = os.stat(secrets_dir).st_mode & 0o777
    if not mode & 0o077 or args.yes:
        return True
    _safe_print(f"  {yellow}{folder} exists with "
                f"loose permissions ({oct(mode)})."
                f"{reset}")
    # Interactive: ask before tightening (the user might have
    # chmod'd it intentionally for a multi-user setup).
    # Non-interactive without --yes: refuse — the caller reports
    # failure instead of a silent skip masquerading as success.
    if _confirm(f"chmod {folder} to 0700 and continue?",
                default_yes=False, args=args):
        return True
    _safe_print(f"  Not writing {filename} into a loose "
                f"{folder} dir. Re-run with --yes to chmod to "
                "0700, or chmod manually.")
    _safe_print(f"  Fix: chmod 700 {secrets_dir}")
    return False


def _make_private_secrets_dir(secrets_dir: str, filename: str, color: bool) -> bool:
    """Make secrets/ if it is missing and set it to 0700. False, with the
    reason printed, when the folder cannot be made private and writable."""
    os.makedirs(secrets_dir, mode=0o700, exist_ok=True)
    try:
        os.chmod(secrets_dir, 0o700)
    except PermissionError:
        # A filesystem that refuses chmod is fine when the folder is already
        # 0700 and writable. One that another user owns, as Docker makes a
        # bind-mount folder that did not exist, is neither.
        st = os.stat(secrets_dir)
        if st.st_mode & 0o077 or not os.access(secrets_dir, os.W_OK):
            _print_secrets_dir_refused(secrets_dir, filename, st, color)
            return False
    return True


def _write_api_keys_file(keys_path: str, key: str) -> None:
    """Write api-keys.json with the one key, mode 0600."""
    payload = {key: {"user": "local", "created_by": "atlas init"}}
    body = jsonlib.dumps(payload, indent=2) + "\n"

    # Write with explicit mode via O_CREAT to avoid a brief 0644 window.
    fd = os.open(keys_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(body)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            # best-effort: swallow on failure (caller continues)
            pass
        raise
    try:
        os.chmod(keys_path, 0o600)
    except PermissionError:
        # best-effort: swallow on failure (caller continues)
        pass


def _step_write_service_token(atlas_root: str, args: argparse.Namespace,
                               color: bool) -> str:
    """Generate service-token (0600) in the key folder unless present.

    The token authenticates internal service-to-service and CLI-to-
    service requests (Authorization: Bearer). Existing tokens are kept
    so re-running init doesn't break a live stack; --rotate-token
    regenerates (restart services afterwards so they reload it). The
    value itself is never printed.
    """
    secrets_dir = compose.key_folder(atlas_root)
    tok_path = os.path.join(secrets_dir, "service-token")

    if args.dry_run:
        _safe_print(f"  (dry-run) would write {tok_path}")
        return tok_path

    if os.path.isfile(tok_path) and not getattr(args, "rotate_token", False):
        _safe_print(f"  Service token already present at {tok_path} (kept; "
                    "use --rotate-token to regenerate)")
        return tok_path

    os.makedirs(secrets_dir, mode=0o700, exist_ok=True)
    token = "atlas-st-" + secrets_mod.token_urlsafe(32)
    _replace_private_file(tok_path, token + "\n")
    action = "Rotated" if getattr(args, "rotate_token", False) else "Wrote"
    _safe_print(f"  {action} {tok_path} (mode 0600) — internal service auth")
    if getattr(args, "rotate_token", False):
        _print_restart_advice()
    return tok_path


def _replace_private_file(path: str, text: str) -> None:
    """Put text into path with mode 0600. The old file stays whole until the new one is complete.

    The text goes to a new file in the same folder. That file replaces path
    only after it is written, closed and checked. A link at path is refused,
    so the write never changes the file the link points to.
    """
    if os.path.islink(path):
        raise OSError(f"{path} is a symbolic link. Remove the link, then run atlas init --rotate-token again.")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
        mode = os.stat(tmp).st_mode & 0o777
        if mode != 0o600:
            raise OSError(f"{tmp} has mode {oct(mode)}, not 0600. The old file is unchanged.")
        os.replace(tmp, path)
    except BaseException:
        # fdopen failing before it takes ownership leaves fd open; a close
        # after fdopen succeeded raises OSError, which is ignored.
        with contextlib.suppress(OSError):
            os.close(fd)
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _print_restart_advice() -> None:
    """The commands that reload the token. Each command line is complete; the labels stand outside it."""
    _safe_print("    Restart the services so they reload it:")
    _safe_print("      atlas compose --profile endpoint restart")
    _safe_print("    If you use the 3.x reference client, also run:")
    _safe_print("      atlas compose --profile reference-client restart")
    _safe_print("    On macOS with the native engine, stop it with Ctrl-C, then start it again:")
    _safe_print("      ./scripts/install/atlas-llama-macos.sh")


# ---------------------------------------------------------------------------
# Endpoint key and existing installations
# ---------------------------------------------------------------------------

def _step_endpoint_key(path: Path, dry_run: bool) -> None:
    if dry_run:
        _safe_print(f"  (dry-run) endpoint key file: {path}")
        return
    endpoint_key.write_key(path)
    _safe_print(f"  Endpoint key file: {path}. Run `atlas key` to see the key.")


def _existing_install(atlas_root: str, env_path: Path, key_path: Path, args: argparse.Namespace,
                     color: bool) -> int:
    if args.rotate_token:
        # Only the service token changes: .env and the other keys stay as they are.
        # A preview writes nothing, so it does not ask about a loose folder.
        if not args.dry_run and not _prepare_secrets_dir(str(key_path.parent), "service-token", args, color):
            return 1
        _step_write_service_token(atlas_root, args, color)
        return 0
    if (key_path.parent / "service-token").is_file() and not key_path.exists():
        if not _prepare_secrets_dir(str(key_path.parent), key_path.name, args, color):
            return 1
        _step_endpoint_key(key_path, args.dry_run)
        return 0
    _safe_print(f"  {RED if color else ''}Already configured: "
                f"{env_path} exists.{RESET if color else ''}")
    _safe_print("  Pass --reconfigure to back up + regenerate, or edit .env directly.")
    return 1


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    args = _parse_args(argv)
    summary = {}
    try:
        if args.json:
            with contextlib.redirect_stdout(sys.stderr):
                status = _run_init(args, summary)
            if status == 0:
                print(jsonlib.dumps(summary, indent=2))
            return status
        return _run_init(args, summary)
    except (OSError, ValueError) as exc:
        print(f"atlas init: {exc}", file=sys.stderr)
        return 1


def _run_init(args: argparse.Namespace, summary: dict) -> int:
    color = (not args.no_color) and sys.stdout.isatty()
    red, bold, reset = (RED, BOLD, RESET) if color else ("", "", "")
    atlas_root = checkout_root(os.getcwd())
    if atlas_root is None:
        _print_no_checkout(color)
        return 1
    models_dir = model._resolve_models_dir(args.models_dir, atlas_root)

    # Header
    _safe_print(f"{bold}atlas init{reset} — "
                f"first-run wizard (atlas_root: {atlas_root})")
    _safe_print("")

    key_path = endpoint_key.key_path(atlas_root)
    summary.update(atlas_root=atlas_root, endpoint_key_path=str(key_path), dry_run=args.dry_run)
    env_file = Path(atlas_root) / ".env"
    if env_file.is_file() and not args.reconfigure:
        return _existing_install(atlas_root, env_file, key_path, args, color)

    # Step 1
    _safe_print("[1/5] Probing hardware…")
    probe, profile, selected_gpu = _step_probe(args, color)
    _safe_print("")

    # Step 2
    _safe_print("[2/5] Selecting model…")
    chosen = _step_select_model(profile, selected_gpu, probe, args, color)
    if chosen is None:
        _safe_print(f"  {red}No installable model found "
                    f"for tier={profile.tier}.{reset}")
        return 1
    _safe_print("")

    # Check both folders first: after a refusal, the settings stay as they were and the same command works again.
    if not args.dry_run:
        if not _prepare_secrets_dir(os.path.join(atlas_root, "secrets"), _API_KEYS_FILE, args, color):
            _safe_print(f"  {red}Setup incomplete: api-keys.json was not written.{reset}")
            return 1
        endpoint_key.prepare_directory(key_path.parent)

    # Step 3
    _safe_print("[3/5] Downloading model…")
    rc = _step_download(chosen, models_dir, args, color)
    if rc != 0:
        return rc
    _safe_print("")

    # Step 4
    _safe_print("[4/5] Writing .env…")
    env_path, env_backup = _step_write_env(chosen, profile, selected_gpu,
                                            models_dir, atlas_root, args, color)
    _safe_print("")

    # Step 5
    _safe_print("[5/5] Generating api-keys.json…")
    keys_path, keys_backup = _step_write_api_keys(atlas_root, args, color)
    _step_write_service_token(atlas_root, args, color)
    _step_endpoint_key(key_path, args.dry_run)
    _safe_print("")

    backend_id = _next_steps_backend(args, selected_gpu)
    if not args.dry_run:
        _print_next_steps(backend_id, color)

    if args.json:
        summary.update({
            "tier": profile.tier,
            "model": chosen.name,
            "models_dir": models_dir,
            "env_path": env_path,
            "env_backup": env_backup,
            "api_keys_path": keys_path,
            "api_keys_backup": keys_backup,
            "image_tag": args.image_tag,
            "ghcr_owner": args.ghcr_owner,
            "backend": backend_id,
            "gpu": _gpu_summary(selected_gpu),
        })

    return 0


def _next_steps_backend(args: argparse.Namespace,
                        selected_gpu: Optional[tier.GPUInfo]) -> str:
    """The backend that the next steps and the JSON summary name.
    args.backend wins over vendor-derived since the wizard writes that into
    ATLAS_BACKEND."""
    if args.backend:
        return args.backend
    backend_id, _, _ = _backend_for(selected_gpu.vendor if selected_gpu else None)
    return backend_id


def _gpu_summary(selected_gpu: Optional[tier.GPUInfo]) -> Optional[dict]:
    """The selected GPU as the JSON summary shows it, None when there is none."""
    if not selected_gpu:
        return None
    return {"vendor": selected_gpu.vendor, "name": selected_gpu.name,
            "vram_gb": round(selected_gpu.vram_gb, 1),
            "index": selected_gpu.index,
            "compute_target": selected_gpu.compute_target}


def _parse_args(argv: Optional[List[str]]) -> argparse.Namespace:
    """The `atlas init` command line."""
    parser = argparse.ArgumentParser(
        prog="atlas init",
        description="First-run install wizard: probe hardware, pick a "
                    "model, write .env + api-keys.json. (PC-054)")
    parser.add_argument("--yes", action="store_true",
        help="non-interactive: accept all defaults; required for "
             "scripted bootstrap")
    parser.add_argument("--skip-download", action="store_true",
        help="write config but don't download the model "
             "(bring-your-own gguf)")
    parser.add_argument("--rotate-token", action="store_true",
        help="regenerate service-token (internal service auth); "
             "restart the stack afterwards so services reload it")
    parser.add_argument("--reconfigure", action="store_true",
        help="back up existing .env and api-keys.json (.bak suffix) "
             "before writing new ones")
    parser.add_argument("--dry-run", action="store_true",
        help="print proposed writes, touch no files, no network")
    parser.add_argument("--json", action="store_true",
        help="machine-readable summary on stdout")
    parser.add_argument("--models-dir", default=None,
        help="model folder (default: ATLAS_MODELS_DIR from the shell or "
             ".env, then <atlas_root>/models)")
    parser.add_argument("--gpu-position", type=int,
        help="select a GPU by its position in the detected list (starts at 1)")
    parser.add_argument("--image-tag", default="latest",
        help="ATLAS_IMAGE_TAG to write into .env (default: latest)")
    parser.add_argument("--ghcr-owner", default="inferstep",
        help="ATLAS_GHCR_OWNER to write into .env (default: inferstep)")
    parser.add_argument("--backend", default=None,
        choices=["cuda", "rocm", "vulkan", "metal"],
        help="force a specific llama-server backend instead of "
             "auto-detecting from GPU vendor. `vulkan` is the universal "
             "fallback (PC-114, #114) — works on basically any GPU + "
             "CPU lavapipe, ~30%% slower than the native backends, but not on a Mac. "
             "`metal` is the macOS hybrid path (#32) — native llama-server "
             "+ Docker for the rest. Requires running "
             "./scripts/install/atlas-setup-macos.sh first. See "
             "docs/guides/SETUP_MACOS.md.")
    parser.add_argument("--no-color", action="store_true")
    args = parser.parse_args(argv)
    return args


def _print_no_checkout(color: bool) -> None:
    """Explain that the wizard runs only inside an ATLAS checkout."""
    _safe_print(f"{RED if color else ''}atlas init: "
                f"no docker-compose.yml found in {os.getcwd()} or any "
                f"parent directory.{RESET if color else ''}")
    _safe_print("  The wizard writes .env and secrets/ relative to your "
                "ATLAS checkout. cd into the repo (or clone it: "
                "git clone https://github.com/inferstep/ATLAS.git) "
                "before re-running.")


def _print_next_steps(backend_id: str, color: bool) -> None:
    """Print the setup-complete banner and the steps from here to a connected coding client."""
    _safe_print(f"{GREEN if color else ''}Setup complete.{RESET if color else ''}")
    _safe_print("Next:")
    steps = [
        "atlas tier fit --write     # size the runtime for this model + GPU (tier presets are VRAM-band defaults)",
    ]
    if backend_id == "metal":
        # #32 hybrid path: llama-server runs natively on macOS, so two more steps
        # come before the endpoint. The setup script is idempotent.
        steps += [
            "./scripts/install/atlas-setup-macos.sh    # one-time: brew + build llama.cpp with Metal (skip if already done)",
            "./scripts/install/atlas-llama-macos.sh    # starts native llama-server (run in its own terminal)",
        ]
    # `atlas serve` selects the Compose files of the backend (atlas/compose.py).
    steps += ["atlas serve                # start the endpoint and show the connection data",
              "atlas connect opencode --write   # in a second terminal: connect a coding client",
              "atlas doctor               # verify install health"]
    for number, step in enumerate(steps, 1):
        _safe_print(f"  {number}. {step}")
    _safe_print("")
    if backend_id == "metal":
        _safe_print("  See docs/guides/SETUP_MACOS.md for the setup on macOS.")
    _safe_print("  See docs/guides/USE_WITH_A_CLIENT.md for the full walkthrough.")


if __name__ == "__main__":
    sys.exit(main())
