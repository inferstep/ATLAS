"""atlas model — registry-aware install/list/recommend/remove/verify
(PC-056, hardened in PC-056.1).

Subcommands:
    atlas model list       — table of known models with install + lens columns
    atlas model recommend  — best model for this hardware (composes tier.classify
                              + registry, honors lens_status)
    atlas model install    — download from registry's download_url with progress,
                              SHA verify, resume support, HF_TOKEN auth
    atlas model verify     — recompute SHA of installed file vs. registry
    atlas model remove     — delete a model file from ATLAS_MODELS_DIR

The lens_status field is the central truth this command surfaces. A
user installing a registry model on a compatible hardware tier gets a working
llama.cpp model but no G(x) verification — half of what makes ATLAS
*ATLAS*. Doctor warns at runtime; this command warns at install time.

Implementation notes:
- urllib (stdlib) for downloads, no third-party deps. Streams in chunks
  with a progress bar.
- **PC-056.1 hardening:**
    * SHA256 is computed during the chunk loop (hashlib.sha256.update)
      and verified against the registered hash after the download
      completes. Mismatch = delete file + exit 1. Skipped when registry
      has no expected SHA, with a warning printed.
    * Resume is supported by default. If `<target>.part` exists, the
      next install picks up from `len(.part)` via `Range: bytes=N-`,
      verifies the server returns 206 Partial Content, and appends.
      `--no-resume` deletes the .part and starts fresh.
    * HF_TOKEN env var is honored — adds `Authorization: Bearer <token>`
      to the request, which unlocks gated repos for users with HF
      access. 401 without token prints a helpful "set HF_TOKEN" message.
- ATLAS_MODELS_DIR resolution: --models-dir flag > ATLAS_MODELS_DIR env
  > ./models/ relative to atlas_root (containing docker-compose.yml).
- --dry-run prints what would happen without touching the network or disk;
  used by tests + by users who want to verify URLs without committing.
"""

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional, Tuple

from atlas import compose as compose_config
# The repo-root resolver, imported under a module-local name so tests can
# pin it with monkeypatch.setattr(model, "_find_atlas_root", ...).
from atlas.env import atlas_root as _find_atlas_root
from atlas.commands import fit, model_registry, tier
from atlas.commands.model_registry import Model
# HF token resolution is shared publish machinery; the canonical resolver
# (which also reads HUGGINGFACE_HUB_TOKEN) lives in atlas.publishing.
from atlas.publishing import hf_token as _hf_token
# The download's request and the checks around its GET are in model_download.py,
# beside this module; imported back under their names.
from atlas.commands.model_download import (
    _build_request, _finish_part, _fold_part_into_hash, _human_bytes,
    _print_http_error, _print_range_ignored, _print_unexpected_range_status,
    _resume_point, _total_size,
)


def _hf_token_for(url: str) -> Optional[str]:
    """The Hugging Face token for a download from Hugging Face itself, and
    None for any other address, such as a --url download from another host."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https" and (parts.hostname or "").lower() == "huggingface.co" and parts.port in (None, 443):
        return _hf_token()
    return None


# Shared ANSI colors + unicode-safe output primitives.
from atlas.display import (
    RESET, BOLD, DIM, RED, GREEN, YELLOW as YELL,
    UNICODE_OK, DASH, safe_print as _safe_print,
)


def _resolve_models_dir(arg_models_dir: Optional[str], atlas_root: Optional[str] = None) -> str:
    """Resolution order: --models-dir flag > ATLAS_MODELS_DIR env >
    ATLAS_MODELS_DIR in the compose .env > ./models/ relative to
    atlas_root. Relative values resolve against the atlas root (the
    compose deployment's frame of reference), not the cwd."""
    if arg_models_dir:
        return os.path.abspath(arg_models_dir)
    atlas_root = atlas_root or _find_atlas_root()
    env = (os.environ.get("ATLAS_MODELS_DIR")
           or compose_config.read_env_file(atlas_root).get("ATLAS_MODELS_DIR"))
    if env:
        return env if os.path.isabs(env) else \
            os.path.normpath(os.path.join(atlas_root, env))
    return os.path.join(atlas_root, "models")


# ---------------------------------------------------------------------------
# Lens-status rendering
# ---------------------------------------------------------------------------

# How a user makes a Lens bundle for a model that has none.
BUILD = "`atlas bench`, then `atlas lens build --from-results`"


def _lens_icon(status: str, color: bool) -> str:
    if not color or not UNICODE_OK:
        return {"supported": "[OK]  ", "no-artifacts": "[WARN]",
                "unverified": "[????]"}.get(status, "[????]")
    return {"supported":   f"{GREEN}✓{RESET}",
            "no-artifacts": f"{YELL}⚠{RESET}",
            "unverified":   f"{YELL}?{RESET}"}.get(status, "?")


def _lens_label(status: str) -> str:
    return {"supported": "Lens supported",
            "no-artifacts": "Lens no-artifacts",
            "unverified": "Lens unverified"}.get(status, status)


# ---------------------------------------------------------------------------
# `atlas model list`
# ---------------------------------------------------------------------------

def _filter_models(models: List[Model], args: argparse.Namespace,
                   models_dir: str) -> List[Model]:
    out = list(models)
    if args.tier:
        out = [m for m in out if m.tier == args.tier]
    if args.installed:
        out = [m for m in out if model_registry.is_installed(m, models_dir)]
    if args.lens_supported:
        out = [m for m in out if m.lens_status == "supported"]
    return out


def _emit_list(args: argparse.Namespace, color: bool) -> int:
    models_dir = _resolve_models_dir(args.models_dir)
    models = _filter_models(model_registry.all_models(), args, models_dir)
    if args.json:
        _emit_list_json(models, models_dir)
    else:
        _emit_list_table(models, models_dir, color)
    return 0


def _emit_list_json(models: List[Model], models_dir: str) -> None:
    out = []
    for m in models:
        d = model_registry.as_dict(m)
        d["installed"] = model_registry.is_installed(m, models_dir)
        d["installed_size_gb"] = model_registry.installed_size_gb(m, models_dir)
        out.append(d)
    print(json.dumps({"models_dir": models_dir, "models": out},
                     indent=2, ensure_ascii=not UNICODE_OK))


def _emit_list_table(models: List[Model], models_dir: str, color: bool) -> None:
    hdr = f"{BOLD}ATLAS model registry{RESET}" if color else "ATLAS model registry"
    _safe_print(f"{hdr} {DASH} models dir: {models_dir}")
    _safe_print()
    if not models:
        _safe_print("  (no models match these filters)")
        return

    have_token = bool(_hf_token())
    for m in models:
        _emit_list_model(m, models_dir, have_token, color)
    _safe_print(f"  {DIM if color else ''}Run `atlas model install <name>` "
                f"to download. A model marked Lens no-artifacts installs only "
                f"with --no-lens, and ATLAS stops agent work on it until it "
                f"has its own Lens bundle ({BUILD}).{RESET if color else ''}")


def _emit_list_model(m: Model, models_dir: str, have_token: bool, color: bool) -> None:
    installed = model_registry.is_installed(m, models_dir)
    inst_marker = _list_install_marker(m, installed, have_token, color)
    icon = _lens_icon(m.lens_status, color)
    name_col = f"{BOLD}{m.name}{RESET}" if color else m.name
    _safe_print(f"  {icon}  {name_col}")
    _safe_print(f"      tier: {m.tier:6s}  size: {m.model_size_gb:5.1f} GB  "
                f"{_lens_label(m.lens_status)}  {DASH}  {inst_marker}")
    if m.lens_status == "supported" and not m.lens_calibrated:
        _safe_print(f"      {YELL if color else ''}Lens calibration: "
                    f"legacy bundle; run `atlas lens build` before "
                    f"production use{RESET if color else ''}")
    if installed:
        _emit_list_size_warning(m, models_dir, color)
    _safe_print()


def _list_install_marker(m: Model, installed: bool, have_token: bool, color: bool) -> str:
    if installed:
        marker, tone = "installed", GREEN
    elif not m.can_install:
        marker, tone = "(no download URL)", DIM
    elif m.requires_hf_token and not have_token:
        marker, tone = "(requires HF_TOKEN)", YELL
    elif m.requires_hf_token:
        marker, tone = "gated, HF_TOKEN present", DIM
    else:
        marker, tone = "not installed", DIM
    return f"{tone}{marker}{RESET}" if color else marker


def _emit_list_size_warning(m: Model, models_dir: str, color: bool) -> None:
    cur = model_registry.installed_size_gb(m, models_dir)
    if cur is not None and abs(cur - m.model_size_gb) > 0.5:
        _safe_print(f"      {YELL if color else ''}note: on-disk size "
                    f"{cur:.1f} GB differs from registered "
                    f"{m.model_size_gb:.1f} GB{RESET if color else ''}")


# ---------------------------------------------------------------------------
# `atlas model recommend`
# ---------------------------------------------------------------------------

def _emit_recommend(args: argparse.Namespace, color: bool) -> int:
    p = tier.probe(install_dir=args.install_dir)
    t = tier.classify(p)
    rec = model_registry.for_tier(t.tier)

    if args.json:
        _print_recommend_json(t.tier, rec)
        return 0

    yell, bold, reset = (YELL, BOLD, RESET) if color else ("", "", "")
    _safe_print(f"{bold}ATLAS model recommend{reset} {DASH} "
                f"matching registry to your hardware tier")
    _safe_print()
    _safe_print(f"  Detected tier: {t.tier}  ({p.gpu_name or 'no GPU'}, "
                f"{p.vram_gb:.1f} GB VRAM)")
    _safe_print()
    if rec is None:
        _safe_print(f"  {yell}No registered model for tier `{t.tier}`.{reset}")
        return 1
    _print_tier_default(rec, color)
    if rec.lens_status != "supported":
        # Tier-default has no Lens artifacts. Surface a published bundle.
        _print_recommend_fallback(t.tier, p, color)
    return 0


def _print_recommend_json(host_tier: str, rec: Optional[Model]) -> None:
    out = {
        "host_tier": host_tier,
        "recommendation": (model_registry.as_dict(rec) if rec else None),
        "fallback": None,
    }
    # If the tier recommendation has no published weights, surface the
    # best available Lens bundle as a fallback.
    if rec is None or rec.lens_status != "supported":
        supported = sorted(model_registry.supported_models(),
                           key=lambda item: not item.lens_calibrated)
        if supported:
            out["fallback"] = model_registry.as_dict(supported[0])
    print(json.dumps(out, indent=2, ensure_ascii=not UNICODE_OK))


def _print_tier_default(rec: Model, color: bool) -> None:
    green, yell, bold, reset = ((GREEN, YELL, BOLD, RESET) if color
                                else ("", "", "", ""))
    icon = _lens_icon(rec.lens_status, color)
    _safe_print(f"  {icon}  Tier-default: {bold}{rec.name}{reset} "
                f"({rec.model_display}, {rec.model_size_gb:.1f} GB)")
    _safe_print(f"      Lens status: {_lens_label(rec.lens_status)}")
    if rec.lens_status != "supported":
        return
    if not rec.lens_calibrated:
        _safe_print(f"      {yell}Calibration required: "
                    f"published weights predate per-model C(x)/G(x) "
                    f"calibration. Run `atlas lens build` before "
                    f"production use.{reset}")
    if rec.can_install:
        _safe_print(f"      {green}Ready to install:{reset} "
                    f"`atlas model install {rec.name}`")
    else:
        _safe_print(f"      {yell}Upstream is gated; "
                    f"see SETUP.md for manual download.{reset}")


def _print_recommend_fallback(host_tier: str, p: tier.Probe, color: bool) -> None:
    green, yell, bold, reset = ((GREEN, YELL, BOLD, RESET) if color
                                else ("", "", "", ""))
    _safe_print()
    _safe_print(f"  {yell}This tier's recommended model has "
                f"no Lens artifacts.{reset} The lens could not "
                f"score it, so ATLAS would stop agent work on it until you "
                f"build a bundle for it.")
    supported = sorted(model_registry.supported_models(),
                       key=lambda item: not item.lens_calibrated)
    if not supported:
        return
    f = supported[0]
    _safe_print()
    misfit = _misfit_sentence(f, p)
    if misfit:
        _safe_print(f"  {yell}{misfit}{reset}")
        _safe_print("  Install a smaller model of your own: "
                    "`atlas model install --url <link>`")
        return
    fallback_label = ("calibrated end-to-end" if f.lens_calibrated
                      else "published Lens weights; calibration required")
    fit_note = ("over-provisioned, fine" if host_tier in ("large", "xlarge")
                else "fits by the estimate; run `atlas tier fit --write` "
                     "after the download")
    _safe_print(f"  {green}Recommended fallback ({fallback_label}):{reset} "
                f"{bold}{f.name}{reset}")
    _safe_print(f"      tier: {f.tier} (your hardware: {host_tier} {DASH} {fit_note})")
    _safe_print(f"      `atlas model install {f.name}`")


# ---------------------------------------------------------------------------
# `atlas model install`
# ---------------------------------------------------------------------------


def _remote_size_gb(url: str, token: Optional[str]) -> float:
    """Best-effort HEAD to read Content-Length (GB); 0.0 if unknown. Follows
    redirects (HF resolve → CDN). Used to disk-check --url installs that carry
    no registry size."""
    try:
        req = urllib.request.Request(url, method="HEAD")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req, timeout=15) as resp:
            cl = resp.headers.get("Content-Length")
            return int(cl) / (1024 ** 3) if cl else 0.0
    except Exception:
        return 0.0


def _print_no_download_source(m: model_registry.Model, color: bool) -> None:
    _safe_print(f"  {RED if color else ''}Cannot install `{m.name}`: "
                f"ATLAS has no download source for this model."
                f"{RESET if color else ''}")
    _safe_print("  If you have a source for its .gguf file, give it with "
                "`atlas model install --url <url>`.")
    _safe_print(f"  Notes: {m.notes}")


def _model_from_url(args: argparse.Namespace, color: bool) -> Optional[Tuple[Model, str]]:
    """--url: an UNREGISTERED model, as a registry entry of its own. Returns
    (model, models_dir); None after printing that the URL names no .gguf file."""
    # --url: install an UNREGISTERED model (drop-in / BYO). Synthesize a
    # registry entry with no SHA pin and no lens artifacts; the lens-status
    # gate and registry lookup below are bypassed. The download path handles
    # sha256=None (skips verification) and model_size_gb=0.0 (uses the
    # Content-Length header for progress). See docs/guides/CONFIGURATION.md
    # "Adding your own model".
    from urllib.parse import urlparse, unquote
    fname = args.file or unquote(os.path.basename(urlparse(args.url).path))
    if not fname or not fname.lower().endswith(".gguf"):
        _safe_print(f"  {RED if color else ''}Could not infer a .gguf "
                    f"filename from the URL.{RESET if color else ''}")
        _safe_print("  Pass --file <name.gguf> to set the on-disk filename.")
        return None
    m = Model(name=fname.rsplit(".", 1)[0], tier="unknown", model_file=fname,
              model_display=fname, model_size_gb=0.0,
              lens_status="no-artifacts", download_url=args.url, sha256=None,
              notes="unregistered (installed via --url)")
    models_dir = _resolve_models_dir(args.models_dir)
    _safe_print(f"  {YELL if color else ''}Unregistered model (--url): no "
                f"SHA pin, no bundled Lens artifacts.{RESET if color else ''}")
    _safe_print("  After download: set ATLAS_MODEL_FILE + ATLAS_MODEL_NAME "
                "in .env, then run `atlas onboard` to finish (rebuild check "
                "+ Lens retrain). See docs/guides/CONFIGURATION.md \"Adding your "
                "own model\".")
    _safe_print()
    return m, models_dir


def _passes_lens_gate(m: Model, args: argparse.Namespace, color: bool) -> bool:
    """The Lens-status gate: False after printing why a model with no Lens
    bundle is refused (unless --no-lens); True otherwise, after a note for a
    bundle without current calibration."""
    # Lens-status gate: refuse no-artifacts unless --no-lens.
    if m.lens_status != "supported" and not args.no_lens:
        _safe_print(f"  {YELL if color else ''}Refusing to install `{m.name}`: "
                    f"Lens status `{m.lens_status}`.{RESET if color else ''}")
        _safe_print()
        _safe_print("  This model has no Lens bundle of its own. The lens is "
                    "required: it cannot score this model, so ATLAS stops "
                    "agent work on it and says why. The lens loads a bundle "
                    "only for the model it was built for, so a bundle for "
                    "another quant of the same model does not load.")
        _safe_print()
        _safe_print("  To build one: install with `--no-lens`, then run "
                    f"{BUILD}.")
        return False
    if m.lens_status == "supported" and not m.lens_calibrated:
        _safe_print(f"  {YELL if color else ''}Note: `{m.name}` has a "
                    f"legacy Lens weight bundle without current per-model "
                    f"C(x)/G(x) calibration. Installation may continue, "
                    f"but Lens interventions remain disabled until you run "
                    f"`atlas lens build`.{RESET if color else ''}")
        _safe_print()
    return True


def _misfit_sentence(m: Model, p: tier.Probe) -> Optional[str]:
    """Why the model most likely does not fit the probed GPU; None when it
    fits by the estimate or when no GPU memory was detected."""
    if p.vram_gb <= 0:
        return None
    gpu = tier.GPUInfo(vendor=p.gpu_vendor or "unknown",
                       name=p.gpu_name or "unknown", vram_gb=p.vram_gb)
    misfit = fit.misfit_by_estimate(m, gpu)
    if misfit is None:
        return None
    needed, budget = misfit
    return (f"{m.name} most likely does not fit the graphics memory: by estimate "
            f"it needs {needed:.1f} GiB and the budget is {budget:.1f} GiB.")


def _passes_fit_gate(m: Model, color: bool) -> bool:
    """The --require-fit gate: False after printing why the model most likely
    does not fit the GPU."""
    misfit = _misfit_sentence(m, tier.probe())
    if misfit is None:
        return True
    _safe_print(f"  {RED if color else ''}{misfit}{RESET if color else ''}")
    _safe_print("  Nothing was downloaded.")
    return False


def _model_from_registry(args: argparse.Namespace, color: bool) -> Optional[Tuple[Model, str]]:
    """A registry model by name, past the Lens-status gate. Returns (model,
    models_dir); None after printing why it cannot be installed."""
    if not args.name:
        _safe_print(f"  {RED if color else ''}Provide a registry model name "
                    f"or --url.{RESET if color else ''}")
        _safe_print("  `atlas model list` for names, or "
                    "`atlas model install --url <hf-url>` for your own model.")
        return None
    m = model_registry.by_name(args.name)
    if m is None:
        _safe_print(f"  {RED if color else ''}Unknown model: `{args.name}`"
                    f"{RESET if color else ''}")
        _safe_print("  Run `atlas model list` to see available names.")
        return None

    models_dir = _resolve_models_dir(args.models_dir)
    if not _passes_lens_gate(m, args, color):
        return None
    return m, models_dir


def _print_hf_token_needed(m: Model, color: bool) -> None:
    """Say how to give the HF token a gated repo needs."""
    _safe_print(f"  {YELL if color else ''}`{m.name}` upstream "
                f"({m.download_url}) requires HuggingFace authentication."
                f"{RESET if color else ''}")
    _safe_print()
    _safe_print("  Set the HF_TOKEN env var to a HuggingFace access "
                "token with read access:")
    _safe_print("    export HF_TOKEN='hf_xxxxxxxxxxxxxxxx'")
    _safe_print(f"    atlas model install {m.name}")
    _safe_print("  Get one at https://huggingface.co/settings/tokens")
    _safe_print()
    if m.lens_status != "supported":
        _safe_print(f"  Note: even with auth, this model has Lens "
                    f"status `{m.lens_status}`: ATLAS stops agent work on "
                    f"it until it has its own Lens bundle.")


def _print_dry_run(m: Model, target: str) -> None:
    """--dry-run: say what would be downloaded, and where."""
    _safe_print("  [DRY-RUN] Would download:")
    _safe_print(f"    URL:    {m.download_url}")
    _safe_print(f"    Target: {target}")
    _safe_print(f"    Size:   ~{m.model_size_gb:.1f} GB")
    if m.sha256:
        _safe_print(f"    SHA256: {m.sha256}")


def _enough_free_disk(m: Model, models_dir: str, color: bool) -> bool:
    """True when the models dir has room for the model and some headroom;
    False after printing how much is free and needed."""
    # Free-disk sanity check: refuse if free disk < 1.2 * model size.
    try:
        free_gb = shutil.disk_usage(models_dir).free / (1024 ** 3)
    except OSError:
        free_gb = 0.0
    needed = m.model_size_gb * 1.2
    if needed == 0:
        # Unregistered (--url) models carry no registry size. Probe the remote
        # Content-Length so the disk check still fails fast; if the server
        # won't report it, proceed (the mid-download OSError path keeps the
        # .part for retry) rather than refuse with an arbitrary floor.
        remote_gb = _remote_size_gb(m.download_url, _hf_token_for(m.download_url))
        if remote_gb > 0:
            needed = remote_gb * 1.2
            _safe_print(f"  Remote size ~{remote_gb:.1f} GB (from Content-Length)")
        else:
            _safe_print("  (remote size unknown — skipping disk pre-check; "
                        "ensure the partition has room)")
    if free_gb < needed:
        _safe_print(f"  {RED if color else ''}Insufficient disk: "
                    f"{free_gb:.1f} GB free, need ~{needed:.1f} GB "
                    f"(model + headroom).{RESET if color else ''}")
        _safe_print("  Free up space or pass `--models-dir` pointing "
                    "at a larger partition.")
        return False
    return True


def _target_ready(args: argparse.Namespace, m: Model, models_dir: str, target: str,
                  color: bool) -> bool:
    """True when the download may go to target: no file to overwrite without
    --yes, a models dir that exists, and room on its disk."""
    # Confirm before clobbering an existing file.
    if os.path.exists(target) and not args.yes:
        cur = model_registry.installed_size_gb(m, models_dir) or 0.0
        _safe_print(f"  Target file already exists: {target} ({cur:.1f} GB)")
        _safe_print(f"  Re-download will overwrite it. Pass `--yes` to "
                    f"proceed, or `atlas model remove {m.name}` first.")
        return False

    # Make sure models_dir exists.
    try:
        os.makedirs(models_dir, exist_ok=True)
    except OSError as e:
        _safe_print(f"  {RED if color else ''}Cannot create models dir "
                    f"`{models_dir}`: {e}{RESET if color else ''}")
        return False

    return _enough_free_disk(m, models_dir, color)


def _fetch_artifacts_or_warn(m: Model, models_dir: str, color: bool,
                             args: argparse.Namespace) -> None:
    """Fetch the model's Lens and ASA artifacts; warn, without failing the
    install, when a download fails."""
    artifact_rc = _install_artifacts(m, models_dir, color, args)
    if artifact_rc != 0:
        # Non-fatal: gguf is installed, just artifacts failed. Warn
        # and continue so the user can still run the model (G(x) will
        # no-op, ASA steering disabled, both surfaced by atlas doctor).
        _safe_print(f"  {YELL if color else ''}Warning: artifact "
                    f"download had failures. Run `atlas model "
                    f"install-artifacts {m.name}` to retry.{RESET if color else ''}")


def _emit_install(args: argparse.Namespace, color: bool) -> int:
    if getattr(args, "url", None):
        chosen = _model_from_url(args, color)
    else:
        chosen = _model_from_registry(args, color)
    if chosen is None:
        return 1
    m, models_dir = chosen
    if not m.can_install:
        _print_no_download_source(m, color)
        return 1

    # PC-056.1: HF_TOKEN gate for known-gated repos. Refuse early with
    # a helpful message rather than letting the download path 401.
    if m.requires_hf_token and not _hf_token():
        _print_hf_token_needed(m, color)
        return 1

    target = os.path.join(models_dir, m.model_file)

    if args.dry_run:
        _print_dry_run(m, target)
        return 0

    if args.require_fit and not _passes_fit_gate(m, color):
        return 1

    if not _target_ready(args, m, models_dir, target, color):
        return 1

    _safe_print(f"  Downloading {m.name} ({m.model_size_gb:.1f} GB)")
    _safe_print(f"    From: {m.download_url}")
    _safe_print(f"    To:   {target}")
    if _hf_token_for(m.download_url):
        _safe_print("    Auth: HF_TOKEN present (will send Authorization header)")
    _safe_print()

    rc = _stream_download(m, target, color, resume=not args.no_resume)
    if rc != 0:
        return rc

    # After the gguf lands, fetch lens + asa artifacts if their URL bases
    # are populated and the corresponding *_status is supported. Without
    # this the user has a model that loads but with G(x) scoring no-op'd
    # and ASA steering disabled — the doctor flags both as failures and
    # the user has to know to download them by hand. This closes that gap.
    if not args.no_artifacts:
        _fetch_artifacts_or_warn(m, models_dir, color, args)
    return 0


def _emit_install_artifacts(args: argparse.Namespace, color: bool) -> int:
    """`atlas model install-artifacts <name>` — fetch lens + asa artifacts
    without re-downloading the gguf. Recovery path for users who got the
    model before auto-artifact-download landed.
    """
    green, red, reset = (GREEN, RED, RESET) if color else ("", "", "")
    m = model_registry.by_name(args.name)
    if m is None:
        _safe_print(f"  {red}Unknown model: `{args.name}`{reset}")
        return 1
    # Distinguish "nothing registered for direct download" from a real
    # install: without a URL base there is nothing this command can fetch,
    # and reporting success would be misleading.
    has_lens_urls = (m.lens_status in ("supported", "unverified")
                     and m.lens_artifact_url_base and m.lens_artifact_files)
    has_asa_urls = (m.asa_status in ("supported", "unverified")
                    and m.asa_artifact_url_base and m.asa_artifact_files)
    if not has_lens_urls and not has_asa_urls:
        _print_no_direct_artifacts(m, color)
        return 3
    models_dir = _resolve_models_dir(args.models_dir)
    try:
        os.makedirs(models_dir, exist_ok=True)
    except OSError as e:
        _safe_print(f"  {red}Cannot create models dir `{models_dir}`: {e}{reset}")
        return 1
    # Reuse the same _install_artifacts helper used by the gguf-install
    # path. Need to inject the flags the helper expects.
    args.force_artifacts = getattr(args, "force_artifacts", False)
    rc = _install_artifacts(m, models_dir, color, args)
    if rc == 0:
        _safe_print(f"  {green}Artifacts for {m.name} installed.{reset}")
    return rc


def _print_no_direct_artifacts(m: model_registry.Model, color: bool) -> None:
    yell, reset = (YELL, RESET) if color else ("", "")
    _safe_print(f"  {yell}No artifacts are registered "
                f"for direct download for `{m.name}`.{reset}")
    if m.lens_hf_repo:
        _safe_print(f"  Lens artifacts are published at "
                    f"https://huggingface.co/{m.lens_hf_repo} "
                    f"(fetch manually or via ATLAS_LENS_MODELS).")
    if m.asa_hf_repo:
        _safe_print(f"  ASA vector is published at "
                    f"https://huggingface.co/{m.asa_hf_repo}.")
    if not m.lens_hf_repo and not m.asa_hf_repo:
        _safe_print("  Train locally with `atlas lens build` / "
                    "`atlas asa build`.")


def _install_artifacts(m: model_registry.Model, models_dir: str,
                        color: bool, args: argparse.Namespace) -> int:
    """Download lens + asa artifacts for the given model. Returns 0 if
    everything either succeeded or had no URL to attempt, non-zero if
    any download we DID attempt failed.

    Skip rules:
      - lens_status != 'supported' AND lens_status != 'unverified': skip
        lens. The 'no-artifacts' case has nothing to download.
      - lens_artifact_url_base is None: skip lens (e.g. for models where
        artifacts must be trained locally — `atlas lens build`).
      - Same logic for ASA via asa_*.
    """
    green, reset = (GREEN, RESET) if color else ("", "")
    failures = 0
    attempted = 0

    if (m.lens_status in ("supported", "unverified")
            and m.lens_artifact_url_base
            and m.lens_artifact_files):
        lens_dir = _lens_download_dir(m)
        try:
            os.makedirs(lens_dir, exist_ok=True)
        except OSError as e:
            _safe_print(f"  Lens dir {lens_dir} not writable: {e}")
            return 1
        lens_attempted, lens_failures = _fetch_lens_artifacts(
            m, lens_dir, color, args)
        attempted += lens_attempted
        failures += lens_failures

    if (m.asa_status in ("supported", "unverified")
            and m.asa_artifact_url_base
            and m.asa_artifact_files):
        asa_attempted, asa_failures = _fetch_asa_artifacts(
            m, models_dir, color, args)
        attempted += asa_attempted
        failures += asa_failures

    if attempted == 0:
        return 0  # nothing to do or everything already present
    if failures:
        return 1
    _safe_print(f"  {green}All artifacts present.{reset}")
    return 0


def _lens_download_dir(m: model_registry.Model) -> str:
    # Target dir: the registry's per-model resolution (model override
    # > ATLAS_LENS_MODELS > <atlas_root>/services/geometric-lens/geometric_lens/
    # models/) so downloads land where the lens service reads them.
    atlas_root = _find_atlas_root()
    lens_dir = model_registry.lens_artifact_dir_for(m, atlas_root)
    if lens_dir:
        return lens_dir
    # `unverified` entries with a URL base resolve like the
    # global default lens_artifact_dir_for uses.
    env_dir = (os.environ.get("ATLAS_LENS_MODELS")
               or compose_config.read_env_file(atlas_root).get(
                   "ATLAS_LENS_MODELS"))
    if not env_dir:
        return os.path.normpath(os.path.join(
            atlas_root, "services", "geometric-lens", "geometric_lens", "models"))
    if os.path.isabs(env_dir):
        return env_dir
    return os.path.normpath(os.path.join(atlas_root, env_dir))


def _fetch_lens_artifacts(m: model_registry.Model, lens_dir: str, color: bool,
                          args: argparse.Namespace) -> Tuple[int, int]:
    """Download the Lens files that are not there yet. Returns
    (downloads attempted, downloads failed)."""
    attempted = 0
    failures = 0
    _safe_print(f"  Fetching {len(m.lens_artifact_files)} Lens artifact(s) "
                f"→ {lens_dir}")
    for fname in m.lens_artifact_files:
        target_path = os.path.join(lens_dir, fname)
        if os.path.isfile(target_path) and not args.force_artifacts:
            _safe_print(f"    [skip] {fname} already present")
            continue
        attempted += 1
        url = m.lens_artifact_url_base + fname
        if _download_artifact(url, target_path, color,
                              expected_sha256=m.lens_artifact_sha256.get(fname)) != 0:
            failures += 1
    return attempted, failures


def _fetch_asa_artifacts(m: model_registry.Model, models_dir: str, color: bool,
                         args: argparse.Namespace) -> Tuple[int, int]:
    """Download the ASA files that are not there yet or belong to another
    model. Returns (downloads attempted, downloads failed)."""
    attempted = 0
    failures = 0
    # ASA vectors live alongside the gguf in models_dir — llama-server's
    # --control-vector-scaled takes a path relative to its model dir.
    _safe_print(f"  Fetching {len(m.asa_artifact_files)} ASA artifact(s) "
                f"→ {models_dir}")
    for fname in m.asa_artifact_files:
        target_path = os.path.join(models_dir, fname)
        marker_path = target_path + ".model"
        marker = _read_asa_marker(marker_path)
        if (os.path.isfile(target_path) and not args.force_artifacts
                and marker in (m.name, m.model_file)):
            _safe_print(f"    [skip] {fname} already present")
            continue
        if os.path.isfile(target_path) and not args.force_artifacts:
            _safe_print(f"    [replace] {fname} is unmarked or belongs "
                        f"to {marker or 'another model'}")
        attempted += 1
        url = m.asa_artifact_url_base + fname
        if _download_artifact(url, target_path, color,
                              expected_sha256=m.asa_artifact_sha256.get(fname)) != 0:
            failures += 1
        elif not _write_asa_marker(marker_path, m.name):
            failures += 1
    return attempted, failures


def _read_asa_marker(marker_path: str) -> str:
    try:
        with open(marker_path) as marker_file:
            return marker_file.read().strip()
    except OSError:
        # Missing/unreadable marker means the artifact is unverified
        # and must be replaced; the marker is empty intentionally.
        return ""


def _write_asa_marker(marker_path: str, model_name: str) -> bool:
    try:
        with open(marker_path, "w") as marker_file:
            marker_file.write(model_name + "\n")
    except OSError as e:
        _safe_print(f"    could not write ASA model marker: {e}")
        return False
    return True


def _download_artifact(url: str, target_path: str, color: bool,
                       expected_sha256: Optional[str] = None) -> int:
    """Download a single artifact file (lens .pt or asa .gguf). These
    are small (KB to a few MB) compared to the model gguf, so no
    progress bar or resume — just a one-shot urlretrieve-style fetch
    with the HF token header if available.

    Lens .pt files are torch checkpoints and ASA vectors are fed to
    llama-server, so when the registry carries a hash the bytes are
    verified before the file is moved into place; a mismatch is a hard
    failure. Files without a registry hash download with an explicit
    "unverified" note rather than a silent [ok].
    """
    token = _hf_token_for(url)
    req = _build_request(url, range_start=0, token=token)
    fname = os.path.basename(target_path)
    tmp_path = target_path + ".part"
    try:
        hasher = hashlib.sha256()
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(tmp_path, "wb") as out:
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    hasher.update(chunk)
                    out.write(chunk)
        if expected_sha256:
            actual = hasher.hexdigest()
            if actual != expected_sha256.lower():
                _safe_print(f"    [fail] {fname}: SHA-256 mismatch — "
                            f"expected {expected_sha256[:16]}…, got {actual[:16]}…. "
                            f"Refusing to install; the artifact may have been "
                            f"re-published (update the registry hash) or tampered with.")
                with contextlib.suppress(OSError):
                    os.remove(tmp_path)
                return 1
        os.replace(tmp_path, target_path)
        size_kb = os.path.getsize(target_path) / 1024
        if expected_sha256:
            _safe_print(f"    [ok] {fname} ({size_kb:.1f} KB, sha256 verified)")
        else:
            _safe_print(f"    [ok] {fname} ({size_kb:.1f} KB, unverified — "
                        f"no registry hash for this file)")
        return 0
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as e:
        _safe_print(f"    [fail] {fname}: {e}")
        if os.path.exists(tmp_path):
            with contextlib.suppress(OSError):
                os.remove(tmp_path)
        return 1


# ---------------------------------------------------------------------------
# Concurrent-install protection (PC-056.2 item A)
# ---------------------------------------------------------------------------

def _pid_alive(pid: int) -> bool:
    """POSIX trick: kill(pid, 0) raises ProcessLookupError if no such PID,
    PermissionError if PID exists but we can't signal it (other user).
    Both 'exists' cases return True — a PID owned by another user is
    still a real running process from our perspective."""
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        # Unknown — be conservative, assume alive.
        return True


def _acquire_install_lock(target: str, color: bool) -> Optional[str]:
    """Try to atomically create <target>.lock. Return the lock path on
    success, None if another live install is in progress.

    Stale lock recovery: if the lock file's PID is no longer alive,
    delete the stale lock and try again. This handles the SIGKILL'd
    process case so users don't have to manually clean .lock files.

    Lock contents: "<pid>\\n<unix_timestamp>\\n" — useful for the
    "install in progress (PID X, started Y)" message.
    """
    lock_path = target + ".lock"
    pid = os.getpid()
    payload = f"{pid}\n{int(time.time())}\n".encode()

    # Bounded retries — at most one stale-lock reclaim per call. Without
    # the bound, a permission error reading the lock could loop forever.
    for _ in range(2):
        try:
            # 0o600 (owner-only): the lock content (PID + timestamp)
            # isn't sensitive, but tightening from 0o644 keeps CodeQL
            # happy (py/overly-permissive-file) and matches the
            # convention for runtime-control files. Other users on the
            # host don't need to read the lock — just .exists() check.
            fd = os.open(lock_path,
                          os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            try:
                os.write(fd, payload)
            finally:
                os.close(fd)
            return lock_path
        except FileExistsError:
            state, other_pid, started = _read_install_lock(lock_path)
            if state == "alive":
                _print_install_in_progress(lock_path, other_pid, started, color)
                return None
            # Stale (the process is gone) or unreadable (treated as stale).
            # Reclaim by deleting + retrying.
            try:
                os.unlink(lock_path)
            except OSError:
                return None
            # loop continues for one more attempt
    return None


def _read_install_lock(lock_path: str) -> Tuple[str, int, int]:
    """Inspect an existing lock. Returns (state, pid, start time), where the
    state is "alive", "stale" (the process is gone) or "unreadable" (the file
    can't be read or parsed)."""
    try:
        with open(lock_path) as f:
            parts = f.read().strip().split("\n")
        other_pid = int(parts[0]) if parts and parts[0] else 0
        started = int(parts[1]) if len(parts) > 1 else 0
    except (OSError, ValueError, IndexError):
        return "unreadable", 0, 0
    if other_pid and _pid_alive(other_pid):
        return "alive", other_pid, started
    return "stale", other_pid, started


def _print_install_in_progress(lock_path: str, other_pid: int, started: int,
                               color: bool) -> None:
    red, reset = (RED, RESET) if color else ("", "")
    age_s = max(int(time.time()) - started, 0) if started else None
    age_msg = (f", started ~{age_s}s ago" if age_s is not None
               else "")
    _safe_print(f"  {red}Another install is "
                f"already in progress: PID {other_pid}{age_msg}.{reset}")
    _safe_print("  Wait for it to finish, or if you're sure "
                "it's hung, manually remove the lock:")
    _safe_print(f"    rm {lock_path}")


def _release_install_lock(lock_path: Optional[str]) -> None:
    """Best-effort lock release. Errors ignored — we'd rather leak a
    lock file than crash the CLI on the cleanup path."""
    if lock_path is None:
        return
    try:
        os.unlink(lock_path)
    except OSError:
        # best-effort: swallow on failure (caller continues)
        pass


def _stream_download(m: Model, target: str, color: bool,
                     resume: bool = True) -> int:
    """Stream-download the model with progress bar, SHA verification,
    resume support, HF_TOKEN auth (PC-056.1), concurrent-install lock,
    and oversized .part detection (PC-056.2).

    Resume strategy:
      - If <target>.part exists and resume=True: send Range: bytes=N-,
        expect 206 Partial Content, append-write, hash from start by
        also reading the existing .part contents into the SHA digest.
      - If resume=False: delete any existing .part, start fresh.
      - If the server returns 200 OK to a Range request (some endpoints
        ignore Range), we restart from byte 0 cleanly.
      - PC-056.2: if existing .part is suspiciously larger than the
        registered model size (>5% over), refuse — likely user-corrupted.

    SHA verification:
      - hashlib.sha256.update() runs alongside file.write() during the
        chunk loop. After download completes, hexdigest() is compared
        to model.sha256. Mismatch deletes the file and returns 1.
      - When model.sha256 is None (no expected hash), we skip the
        comparison and print a warning so users know integrity wasn't
        verified end-to-end.

    HF auth:
      - HF_TOKEN env var (or HUGGING_FACE_HUB_TOKEN as alt spelling) is
        added as Authorization: Bearer header. Unlocks gated repos for
        authenticated users.
      - On 401 without a token: helpful message points at HF_TOKEN.

    Concurrent-install lock (PC-056.2):
      - <target>.part.lock acquired with O_CREAT|O_EXCL before any I/O.
      - Stale locks from SIGKILL'd processes are reclaimed via
        os.kill(pid, 0) liveness check.
      - Released on any exit path (success, error, KeyboardInterrupt).
    """
    tmp = target + ".part"
    chunk = 1024 * 1024  # 1 MiB
    started = time.monotonic()
    token = _hf_token_for(m.download_url)

    # PC-056.2 item A: acquire lock before touching .part.
    lock_path = _acquire_install_lock(tmp, color)
    if lock_path is None:
        return 1

    try:
        return _stream_download_locked(m, target, tmp, chunk, started,
                                        token, color, resume)
    finally:
        _release_install_lock(lock_path)


def _get_into_part(m: Model, tmp: str, chunk: int, started: float, token: Optional[str],
                   color: bool, range_start: int, file_mode: str, h):
    """GET the model and write it to the .part: appended from range_start, or
    afresh when the server ignores Range. Returns (range_start, bytes_seen, h)
    after the write; None after printing an unexpected answer to Range."""
    bytes_seen = range_start  # for progress
    last_print = 0.0
    req = _build_request(m.download_url, range_start=range_start, token=token)
    with urllib.request.urlopen(req, timeout=60) as resp:
        status = resp.getcode()
        # If we sent Range and got 200, server ignored it — restart.
        if range_start > 0 and status == 200:
            _print_range_ignored(color)
            file_mode = "wb"
            range_start = 0
            bytes_seen = 0
            h = hashlib.sha256()
        elif range_start > 0 and status != 206:
            _print_unexpected_range_status(status, color)
            return None

        total_n = _total_size(resp, status, range_start)

        with open(tmp, file_mode) as f:
            while True:
                buf = resp.read(chunk)
                if not buf:
                    break
                f.write(buf)
                h.update(buf)
                bytes_seen += len(buf)
                now = time.monotonic()
                if now - last_print > 0.25 or (total_n and bytes_seen >= total_n):
                    last_print = now
                    _print_progress(bytes_seen, total_n, started, color)
    return range_start, bytes_seen, h


def _download_part(m: Model, target: str, tmp: str, chunk: int, started: float,
                   token: Optional[str], color: bool, range_start: int, file_mode: str,
                   h) -> int:
    """GET the model into the .part file, then check the .part and move it
    into place. Returns the install's exit code."""
    try:
        got = _get_into_part(m, tmp, chunk, started, token, color, range_start, file_mode, h)
    except KeyboardInterrupt:
        _safe_print()
        _safe_print(f"  {YELL if color else ''}Interrupted. .part file "
                    f"kept for resume — re-run install to continue."
                    f"{RESET if color else ''}")
        return 130
    except urllib.error.HTTPError as e:
        _safe_print()
        if e.code == 416 and range_start > 0:
            # Requested range starts at/after the end of the file — the
            # .part usually already holds the complete download. Verify
            # it (hash when the registry has one, size otherwise) and
            # finalize; on verification failure delete the .part so the
            # next attempt starts clean.
            return _finalize_complete_part(m, tmp, target, range_start,
                                            h, e, color)
        _print_http_error(e, m, token, color)
        # Don't delete .part on auth/HTTP errors — user may fix env and resume.
        return 1
    except OSError as e:
        _safe_print()
        _safe_print(f"  {RED if color else ''}Download failed: {e}"
                    f"{RESET if color else ''}")
        # Network errors: keep .part for retry.
        return 1
    if got is None:
        return 1
    range_start, bytes_seen, h = got
    _safe_print()
    return _finish_part(m, target, tmp, started, range_start, bytes_seen, h, color)


def _stream_download_locked(m: Model, target: str, tmp: str, chunk: int,
                              started: float, token: Optional[str],
                              color: bool, resume: bool) -> int:
    """The actual download logic, factored out so the lock-release in
    `_stream_download`'s `finally` always runs even on early returns
    here. No new behavior — just a structural split."""
    resumed = _resume_point(m, tmp, color, resume)
    if resumed is None:
        return 1
    range_start, file_mode = resumed

    h = hashlib.sha256()

    if not _fold_part_into_hash(tmp, chunk, range_start, h, color):
        return 1

    return _download_part(m, target, tmp, chunk, started, token, color, range_start,
                          file_mode, h)


def _finalize_complete_part(m: Model, tmp: str, target: str,
                             range_start: int, h: "hashlib._Hash",
                             e: "urllib.error.HTTPError", color: bool) -> int:
    """HTTP 416 on resume: the .part already spans the whole file. Verify
    it (SHA256 when the registry pins one, otherwise the total from the
    416's Content-Range header) and promote it via os.replace. A .part that
    can't be verified — failing SHA256, or with neither a SHA256 pin nor a
    Content-Range to check against — is deleted with retry guidance rather
    than promoted, so a corrupt or mismatched part is never finalized."""
    green, red, reset = (GREEN, RED, RESET) if color else ("", "", "")
    verified, how = _complete_part_proof(m, h, range_start,
                                         _content_range_total(e))

    if not verified:
        detail = how or "no SHA256 pin or Content-Range header to verify against"
        _safe_print(f"  {red}Server reports the download "
                    f"is complete (HTTP 416), but the existing .part could "
                    f"not be verified ({detail}).{reset}")
        try:
            os.unlink(tmp)
        except OSError:
            # best-effort: swallow on failure (caller continues)
            pass
        _safe_print("  Removed the .part file. Re-run the install to "
                    "download a fresh copy from scratch.")
        return 1

    try:
        os.replace(tmp, target)
    except OSError as replace_err:
        _safe_print(f"  {red}Failed to move into place: {replace_err}{reset}")
        return 1
    _safe_print(f"  {green}Download was already complete "
                f"(verified via {how}).{reset} "
                f"{_human_bytes(range_start)} moved into place.")
    return 0


def _content_range_total(e: "urllib.error.HTTPError") -> Optional[int]:
    """Total size, when the server reports it ("Content-Range: bytes */N")."""
    content_range = ""
    try:
        content_range = (e.headers.get("Content-Range") or "") if e.headers else ""
    except AttributeError:
        content_range = ""
    if not content_range.startswith("bytes */"):
        return None
    try:
        return int(content_range.split("/", 1)[1])
    except ValueError:
        return None


def _complete_part_proof(m: Model, h: "hashlib._Hash", range_start: int,
                         total: Optional[int]) -> Tuple[bool, str]:
    """Returns (verified, the proof that was tried). The proof is "" when
    there was none to try."""
    # Decide whether the on-disk .part is trustworthy enough to promote.
    # Two accepted proofs, in priority order:
    #   1. SHA256 match, when the registry pins one. Authoritative — if a
    #      hash is registered it ALONE decides, and a mismatch deletes the
    #      .part rather than falling back to a weaker size check (otherwise a
    #      corrupt part whose size happens to line up would be promoted).
    #   2. A Content-Range total from the 416 response that the .part size
    #      matches within the existing tolerance. Used only when no SHA256 is
    #      registered (BYO / --url models).
    # When NEITHER proof is available (no SHA256 and no Content-Range), we
    # cannot tell a complete download from a corrupt or mismatched .part —
    # e.g. the user re-ran with a different --url or a smaller file under the
    # same --file — so we refuse to finalize and delete the .part instead of
    # promoting it blindly.
    if m.sha256:
        return h.hexdigest() == m.sha256, "SHA256"
    if total is not None:
        return (abs(range_start - total) <= int(total * 0.05),
                "size (Content-Range)")
    return False, ""


def _print_progress(seen: int, total: int, started: float, color: bool) -> None:
    elapsed = max(time.monotonic() - started, 0.001)
    rate = seen / elapsed
    if total:
        pct = seen / total * 100
        eta = (total - seen) / rate if rate > 0 else 0
        bar_w = 30
        fill = int(bar_w * seen / total)
        bar = "=" * fill + ">" + " " * max(bar_w - fill - 1, 0)
        msg = (f"  [{bar[:bar_w]}] {pct:5.1f}%  "
               f"{_human_bytes(seen)} / {_human_bytes(total)}  "
               f"{_human_bytes(rate)}/s  ETA {eta:5.0f}s")
    else:
        msg = (f"  {_human_bytes(seen)} downloaded  "
               f"{_human_bytes(rate)}/s")
    sys.stdout.write("\r" + msg)
    sys.stdout.flush()


# ---------------------------------------------------------------------------
# `atlas model verify` (PC-056.1)
# ---------------------------------------------------------------------------

def _verify_one(m: Model, models_dir: str) -> Tuple[str, str]:
    """Run verify_installed on a single model and return
    (status, message) for table rendering. Status is one of
    'ok', 'mismatch', 'no-expected', 'missing'."""
    result = model_registry.verify_installed(m, models_dir)
    match = result["match"]
    if match == "missing":
        return "missing", "not installed"
    if match == "no-expected":
        sz = result["actual_size_gb"]
        return "no-expected", (f"installed ({sz:.1f} GB) but registry has "
                                f"no expected SHA256 — cannot verify")
    if match == "ok":
        return "ok", (f"SHA256 OK ({result['actual_sha256'][:16]}…)")
    # mismatch
    return "mismatch", (f"SHA256 MISMATCH "
                         f"expected {result['expected_sha256'][:16]}… "
                         f"got {result['actual_sha256'][:16]}…")


def _verify_icon(status: str, color: bool) -> str:
    if not color or not UNICODE_OK:
        return {"ok": "[OK]    ", "mismatch": "[FAIL]  ",
                "no-expected": "[?]     ", "missing": "[skip]  "}[status]
    return {"ok": f"{GREEN}✓{RESET}", "mismatch": f"{RED}✗{RESET}",
            "no-expected": f"{YELL}?{RESET}",
            "missing": f"{DIM}-{RESET}"}[status]


def _emit_verify(args: argparse.Namespace, color: bool) -> int:
    """Verify one model (if name given) or all installed models.

    Exit codes:
      0 — every checked model matched (or had nothing to check)
      1 — at least one mismatch (corrupted file or stale registry)
    """
    red, reset = (RED, RESET) if color else ("", "")
    models_dir = _resolve_models_dir(args.models_dir)
    if args.name:
        m = model_registry.by_name(args.name)
        if m is None:
            _safe_print(f"  {red}Unknown model: `{args.name}`{reset}")
            return 1
        targets = [m]
    else:
        targets = [m for m in model_registry.all_models()
                    if model_registry.is_installed(m, models_dir)]

    if args.json:
        return _print_verify_json(targets, models_dir)
    return _print_verify_report(targets, models_dir, color)


def _print_verify_json(targets: List[Model], models_dir: str) -> int:
    results = []
    for m in targets:
        r = model_registry.verify_installed(m, models_dir)
        r["name"] = m.name
        results.append(r)
    any_mismatch = any(r["match"] == "mismatch" for r in results)
    print(json.dumps({"models_dir": models_dir, "results": results,
                      "any_mismatch": any_mismatch},
                      indent=2, ensure_ascii=not UNICODE_OK))
    return 1 if any_mismatch else 0


def _print_verify_report(targets: List[Model], models_dir: str,
                         color: bool) -> int:
    red, bold, reset = (RED, BOLD, RESET) if color else ("", "", "")
    _safe_print(f"{bold}ATLAS model verify{reset} {DASH} "
                f"hashing installed models in {models_dir}")
    _safe_print()
    if not targets:
        _safe_print("  No installed models to verify.")
        return 0
    any_mismatch = False
    for m in targets:
        status, msg = _verify_one(m, models_dir)
        icon = _verify_icon(status, color)
        _safe_print(f"  {icon}  {bold}{m.name}{reset}")
        _safe_print(f"      {msg}")
        if status == "mismatch":
            any_mismatch = True
    _safe_print()
    if any_mismatch:
        _safe_print(f"  {red}One or more models failed "
                    f"SHA verification.{reset} The file "
                    f"may be corrupted, OR the registry's expected SHA is "
                    f"stale (upstream re-uploaded). Re-install with "
                    f"`atlas model install <name> --no-resume` to fetch "
                    f"a fresh copy.")
        return 1
    return 0


# ---------------------------------------------------------------------------
# `atlas model remove`
# ---------------------------------------------------------------------------

def _emit_remove(args: argparse.Namespace, color: bool) -> int:
    m = model_registry.by_name(args.name)
    if m is None:
        _safe_print(f"  {RED if color else ''}Unknown model: `{args.name}`"
                    f"{RESET if color else ''}")
        return 1
    models_dir = _resolve_models_dir(args.models_dir)
    target = os.path.join(models_dir, m.model_file)
    if not os.path.exists(target):
        _safe_print(f"  Model `{m.name}` is not installed at {target}.")
        return 0
    if not args.yes:
        cur = model_registry.installed_size_gb(m, models_dir) or 0.0
        _safe_print(f"  About to delete: {target} ({cur:.1f} GB)")
        _safe_print("  Pass `--yes` to confirm.")
        return 1
    try:
        os.unlink(target)
    except OSError as e:
        _safe_print(f"  {RED if color else ''}Failed to delete: {e}"
                    f"{RESET if color else ''}")
        return 1
    _safe_print(f"  {GREEN if color else ''}Removed:{RESET if color else ''} "
                f"{target}")
    return 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

# The help text of every --models-dir flag.
_MODELS_DIR_HELP = "override ATLAS_MODELS_DIR"


def _build_parser() -> argparse.ArgumentParser:
    """The `atlas model` parser, with one subparser per subcommand."""
    parser = argparse.ArgumentParser(
        prog="atlas model",
        description="Model registry: list, install, remove, recommend (PC-056)")
    sub = parser.add_subparsers(dest="subcommand")

    p_list = sub.add_parser("list", help="show known models")
    p_list.add_argument("--tier", choices=["cpu","small","medium","large","xlarge"],
        help="filter to a specific tier")
    p_list.add_argument("--installed", action="store_true",
        help="show only models already on disk")
    p_list.add_argument("--lens-supported", action="store_true",
        help="show only models with trained Lens artifacts")
    p_list.add_argument("--models-dir", default=None,
        help=_MODELS_DIR_HELP)
    p_list.add_argument("--json", action="store_true",
        help="machine output")
    p_list.add_argument("--no-color", action="store_true")

    p_rec = sub.add_parser("recommend",
        help="best model for this hardware (composes atlas tier + registry)")
    p_rec.add_argument("--install-dir", default=None,
        help="probe disk free against this path (defaults to /)")
    p_rec.add_argument("--json", action="store_true")
    p_rec.add_argument("--no-color", action="store_true")

    p_inst = sub.add_parser("install", help="download a model into ATLAS_MODELS_DIR")
    p_inst.add_argument("name", nargs="?", default=None,
        help="registry model name (see `atlas model list`); omit when using --url")
    p_inst.add_argument("--url", default=None,
        help="direct download URL for an UNREGISTERED model (e.g. a HuggingFace "
             "resolve/main/*.gguf link). Skips the registry + SHA pin; pair with "
             "--file to set the on-disk name. See docs/guides/CONFIGURATION.md "
             "\"Adding your own model\".")
    p_inst.add_argument("--file", default=None,
        help="on-disk filename for --url installs (default: basename of the URL)")
    p_inst.add_argument("--dry-run", action="store_true",
        help="print what would happen, no network or disk writes")
    p_inst.add_argument("--no-lens", action="store_true",
        help="install a model that has no Lens bundle yet, to build one "
             "(ATLAS stops agent work on it until the bundle exists)")
    p_inst.add_argument("--require-fit", action="store_true",
        help="stop with exit code 1 before the download when the registry "
             "model does not fit the graphics memory by estimate")
    p_inst.add_argument("--yes", action="store_true",
        help="overwrite existing file without prompt")
    p_inst.add_argument("--no-resume", action="store_true",
        help="ignore any existing .part file and start the download "
             "from byte 0 (default: resume from .part if present)")
    p_inst.add_argument("--models-dir", default=None,
        help=_MODELS_DIR_HELP)
    p_inst.add_argument("--no-artifacts", action="store_true",
        help="skip auto-download of Lens + ASA artifacts after the "
             "gguf lands. Useful for air-gapped installs or when you "
             "want to train Lens locally via `atlas lens build`.")
    p_inst.add_argument("--force-artifacts", action="store_true",
        help="re-download artifacts even when they're already present "
             "on disk (default: skip already-present files)")
    p_inst.add_argument("--no-color", action="store_true")

    # `atlas model install-artifacts <name>` — fetch lens + asa artifacts
    # without re-downloading the gguf. The recovery path for users who
    # installed the model before auto-artifact-download landed (or who
    # used --no-artifacts and now want them).
    p_artifacts = sub.add_parser("install-artifacts",
        help="download Lens + ASA artifacts for a model without "
             "re-downloading the gguf")
    p_artifacts.add_argument("name", help="model name (see `atlas model list`)")
    p_artifacts.add_argument("--models-dir", default=None,
        help=_MODELS_DIR_HELP)
    p_artifacts.add_argument("--force-artifacts", action="store_true",
        help="re-download even when files are already present")
    p_artifacts.add_argument("--no-color", action="store_true")

    p_ver = sub.add_parser("verify",
        help="recompute SHA256 of installed file(s) vs the registry "
             "(PC-056.1)")
    p_ver.add_argument("name", nargs="?", default=None,
        help="optional: verify only this model. Default: verify all "
             "installed models.")
    p_ver.add_argument("--models-dir", default=None,
        help=_MODELS_DIR_HELP)
    p_ver.add_argument("--json", action="store_true")
    p_ver.add_argument("--no-color", action="store_true")

    p_rm = sub.add_parser("remove", help="delete a model file from ATLAS_MODELS_DIR")
    p_rm.add_argument("name", help="model name (see `atlas model list`)")
    p_rm.add_argument("--yes", action="store_true", help="skip confirmation")
    p_rm.add_argument("--models-dir", default=None,
        help=_MODELS_DIR_HELP)
    p_rm.add_argument("--no-color", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()

    args = parser.parse_args(argv)
    if args.subcommand is None:
        parser.print_help()
        return 1

    color = (sys.stdout.isatty() and not getattr(args, "no_color", False)
             and not getattr(args, "json", False))

    if args.subcommand == "list":
        return _emit_list(args, color)
    if args.subcommand == "recommend":
        return _emit_recommend(args, color)
    if args.subcommand == "install":
        return _emit_install(args, color)
    if args.subcommand == "install-artifacts":
        return _emit_install_artifacts(args, color)
    if args.subcommand == "verify":
        return _emit_verify(args, color)
    if args.subcommand == "remove":
        return _emit_remove(args, color)
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
