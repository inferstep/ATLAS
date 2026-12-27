"""atlas model — registry-aware install/list/recommend/remove/verify
(PC-056, hardened in PC-056.1).

Subcommands:
    atlas model list       — table of known models with the install state
    atlas model recommend  — best model for this hardware (composes tier.classify
                              + registry)
    atlas model install    — download from registry's download_url with progress,
                              SHA verify, resume support, HF_TOKEN auth
    atlas model verify     — recompute SHA of installed file vs. registry
    atlas model remove     — delete a model file from ATLAS_MODELS_DIR

Implementation notes:
- urllib (stdlib) for downloads, no third-party deps. Streams in chunks
  with a progress bar.
- **PC-056.1 hardening:**
    * SHA256 is computed during the chunk loop (hashlib.sha256.update)
      and verified against the registered hash after the download
      completes. Mismatch = delete the .part + exit 1. Without an expected
      SHA the download finishes and the result says "not verified".
    * `--url` takes an optional expected hash with --sha256.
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
import re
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
# The download's request and the checks around its GET are in model_download.py,
# beside this module; imported back under their names.
from atlas.commands.model_download import (
    _build_request, _finish_part, _fold_part_into_hash, _human_bytes,
    _print_http_error, _print_range_ignored, _print_unexpected_range_status,
    _resume_point, _total_size, existing_file_allows_use,
)


def hf_token() -> Optional[str]:
    """Resolve the HF token from the standard places huggingface_hub looks."""
    return (os.environ.get("HF_TOKEN")
            or os.environ.get("HUGGINGFACE_HUB_TOKEN")
            or os.environ.get("HUGGING_FACE_HUB_TOKEN"))


def _hf_token_for(url: str) -> Optional[str]:
    """The Hugging Face token for a download from Hugging Face itself, and
    None for any other address, such as a --url download from another host."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https" and (parts.hostname or "").lower() == "huggingface.co" and parts.port in (None, 443):
        return hf_token()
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
# `atlas model list`
# ---------------------------------------------------------------------------

def _filter_models(models: List[Model], args: argparse.Namespace,
                   models_dir: str) -> List[Model]:
    out = list(models)
    if args.tier:
        out = [m for m in out if m.tier == args.tier]
    if args.installed:
        out = [m for m in out if model_registry.is_installed(m, models_dir)]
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

    have_token = bool(hf_token())
    for m in models:
        _emit_list_model(m, models_dir, have_token, color)
    _safe_print(f"  {DIM if color else ''}Run `atlas model install <name>` "
                f"to download.{RESET if color else ''}")


def _emit_list_model(m: Model, models_dir: str, have_token: bool, color: bool) -> None:
    installed = model_registry.is_installed(m, models_dir)
    inst_marker = _list_install_marker(m, installed, have_token, color)
    if m.sha256 is None:
        inst_marker += f"  {YELL if color else ''}[no expected SHA256]{RESET if color else ''}"
    name_col = f"{BOLD}{m.name}{RESET}" if color else m.name
    _safe_print(f"  {name_col}")
    _safe_print(f"      tier: {m.tier:6s}  size: {m.model_size_gb:5.1f} GB  "
                f"{DASH}  {inst_marker}")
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
    if not rec.can_install:
        _print_recommend_fallback(t.tier, p, color)
    return 0


def _print_recommend_json(host_tier: str, rec: Optional[Model]) -> None:
    out = {
        "host_tier": host_tier,
        "recommendation": (model_registry.as_dict(rec) if rec else None),
        "fallback": None,
    }
    # When the tier default has no download source, give the first model that has one.
    if rec is None or not rec.can_install:
        fallback = model_registry.first_installable()
        if fallback:
            out["fallback"] = model_registry.as_dict(fallback)
    print(json.dumps(out, indent=2, ensure_ascii=not UNICODE_OK))


def _print_tier_default(rec: Model, color: bool) -> None:
    green, yell, bold, reset = ((GREEN, YELL, BOLD, RESET) if color
                                else ("", "", "", ""))
    _safe_print(f"  Tier-default: {bold}{rec.name}{reset} "
                f"({rec.model_display}, {rec.model_size_gb:.1f} GB)")
    if rec.can_install:
        _safe_print(f"      {green}Ready to install:{reset} "
                    f"`atlas model install {rec.name}`")
    else:
        _safe_print(f"      {yell}ATLAS has no download source for this model.{reset}")


def _print_recommend_fallback(host_tier: str, p: tier.Probe, color: bool) -> None:
    """Offer the first model that has a download source."""
    green, yell, bold, reset = ((GREEN, YELL, BOLD, RESET) if color
                                else ("", "", "", ""))
    f = model_registry.first_installable()
    if f is None:
        return
    _safe_print()
    misfit = _misfit_sentence(f, p)
    if misfit:
        _safe_print(f"  {yell}{misfit}{reset}")
        _safe_print("  Install a smaller model of your own: "
                    "`atlas model install --url <link>`")
        return
    fit_note = ("over-provisioned, fine" if host_tier in ("large", "xlarge")
                else "fits by the estimate; run `atlas tier fit --write` "
                     "after the download")
    _safe_print(f"  {green}Recommended fallback:{reset} {bold}{f.name}{reset}")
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
    (model, models_dir); None after printing why the file name is refused."""
    # --url: install an UNREGISTERED model (drop-in / BYO). Synthesize a
    # registry entry whose only expected hash is --sha256; the registry
    # lookup below is bypassed. The download path handles
    # sha256=None (not verified) and model_size_gb=0.0 (uses the
    # Content-Length header for progress). See docs/guides/CONFIGURATION.md
    # "Adding your own model".
    from urllib.parse import urlparse, unquote
    fname = args.file or unquote(os.path.basename(urlparse(args.url).path))
    if not fname or not fname.lower().endswith(".gguf"):
        _safe_print(f"  {RED if color else ''}Could not infer a .gguf "
                    f"filename from the URL.{RESET if color else ''}")
        _safe_print("  Pass --file <name.gguf> to set the on-disk filename.")
        return None
    # The name becomes a path in the models folder and a value in .env.
    if not re.fullmatch(r"\w[\w .()+-]*", fname):
        _safe_print(f"  {RED if color else ''}{fname!r} is not a usable model "
                    f"file name.{RESET if color else ''}")
        _safe_print("  Pass --file <name.gguf> with only letters, digits, spaces "
                    "and the signs . _ - + ( ).")
        return None
    m = Model(name=fname.rsplit(".", 1)[0], tier="unknown", model_file=fname,
              model_display=fname, model_size_gb=0.0,
              download_url=args.url, sha256=args.sha256,
              notes="unregistered (installed via --url)")
    models_dir = _resolve_models_dir(args.models_dir)
    hash_note = ("the download must match the given SHA256" if m.sha256
                 else "no expected SHA256. Give it with --sha256 to check the download")
    _safe_print(f"  {YELL if color else ''}Unregistered model (--url): "
                f"{hash_note}.{RESET if color else ''}")
    _safe_print("  After download: set ATLAS_MODEL_FILE + ATLAS_MODEL_NAME "
                "in .env, then run `atlas onboard` to finish (rebuild check). "
                "See docs/guides/CONFIGURATION.md \"Adding your own model\".")
    _safe_print()
    return m, models_dir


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
    """A registry model by name. Returns (model, models_dir); None after
    printing why it cannot be installed."""
    if args.sha256 is not None:
        _safe_print(f"  {RED if color else ''}--sha256 needs --url. A registry model "
                    f"always uses its registry hash.{RESET if color else ''}")
        return None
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

    return m, _resolve_models_dir(args.models_dir)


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
    --yes, a models dir that exists, and room on its disk. An existing file is
    compared with its expected hash, so the user can decide on --yes."""
    # Confirm before clobbering an existing file.
    if os.path.exists(target) and not args.yes:
        cur = model_registry.installed_size_gb(m, models_dir) or 0.0
        _safe_print(f"  Target file already exists: {target} ({cur:.1f} GB)")
        existing_file_allows_use(target, m.sha256, color)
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
    if m.requires_hf_token and not hf_token():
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

    return _stream_download(m, target, color, resume=not args.no_resume)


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
        to model.sha256. Mismatch deletes the .part and returns 1.
      - When model.sha256 is None (no expected hash), we skip the
        comparison and print "not verified".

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
    """HTTP 416 on resume: the .part already spans the whole file. Check
    it (its expected SHA256 when there is one, otherwise the total from the
    416's Content-Range header) and promote it via os.replace. A .part that
    fails the check, or has neither to compare with, is deleted with retry
    guidance rather than promoted. A size match accepts the .part, but it
    does not verify the bytes, and the result says so."""
    green, yellow, red, reset = (GREEN, YELL, RED, RESET) if color else ("", "", "", "")
    accepted, how = _complete_part_proof(m, h, range_start,
                                         _content_range_total(e))

    if not accepted:
        detail = how or "no expected SHA256 or Content-Range header to compare with"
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
    result = (f"{green}verified (sha256){reset}" if m.sha256
              else f"{yellow}not verified{reset} (only the size matches)")
    _safe_print(f"  Download was already complete: {result}. "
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
    """Returns (accepted, the proof that was tried). The proof is "" when
    there was none to try."""
    # Decide whether the on-disk .part is trustworthy enough to promote.
    # Two accepted proofs, in priority order:
    #   1. SHA256 match, when there is an expected hash (from the registry or
    #      --sha256). Authoritative: it ALONE decides, and a mismatch deletes the
    #      .part rather than falling back to a weaker size check (otherwise a
    #      corrupt part whose size happens to line up would be promoted).
    #   2. A Content-Range total from the 416 response that the .part size
    #      matches within the existing tolerance. Used only without an
    #      expected SHA256. It shows a complete file, not correct bytes.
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


def _sha256_argument(text: str) -> str:
    """The --sha256 value in lowercase; argparse reports any other text."""
    if not re.fullmatch(r"[0-9a-fA-F]{64}", text):
        raise argparse.ArgumentTypeError("must be exactly 64 hexadecimal digits")
    return text.lower()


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
             "resolve/main/*.gguf link). Skips the registry; pair with "
             "--file to set the on-disk name and --sha256 to check the download. "
             "See docs/guides/CONFIGURATION.md \"Adding your own model\".")
    p_inst.add_argument("--sha256", type=_sha256_argument, default=None,
        help="expected SHA256 of the --url file, 64 hexadecimal digits. Without "
             "it, the download is not verified")
    p_inst.add_argument("--file", default=None,
        help="on-disk filename for --url installs (default: basename of the URL)")
    p_inst.add_argument("--dry-run", action="store_true",
        help="print what would happen, no network or disk writes")
    p_inst.add_argument("--require-fit", action="store_true",
        help="stop with exit code 1 before the download when the registry "
             "model does not fit the graphics memory by estimate")
    p_inst.add_argument("--yes", action="store_true",
        help="replace an existing file. Without it, the install compares the "
             "file with its expected SHA256, leaves it and stops")
    p_inst.add_argument("--no-resume", action="store_true",
        help="ignore any existing .part file and start the download "
             "from byte 0 (default: resume from .part if present)")
    p_inst.add_argument("--models-dir", default=None,
        help=_MODELS_DIR_HELP)
    p_inst.add_argument("--no-color", action="store_true")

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
    if args.subcommand == "verify":
        return _emit_verify(args, color)
    if args.subcommand == "remove":
        return _emit_remove(args, color)
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
