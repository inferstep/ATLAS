"""atlas asa — ASA control-vector probe + build + publish (PC-061, GH #113).

Parallels `atlas lens` for the BiasBusters #4 steering vectors. Same
model-coupling problem the Lens had before PC-057/058: a steering vector
trained against one model's residual-stream geometry doesn't transfer to
a different model. This module wraps the
existing `services/geometric-lens/asa_calibration/build_steering_vector.py`
workflow into one CLI so swap-in models can be calibrated end-to-end.

Subcommands:
    atlas asa check   - is the configured ATLAS_CONTROL_VECTOR compatible
                        with the loaded model? (PC-061 Phase 1)
    atlas asa build   - wrap build_steering_vector.py end-to-end:
                        docker cp script + pairs into the lens container,
                        run inside (it has the hidden-states client
                        + numpy + gguf-writer), copy the .gguf back out.
    atlas asa publish - upload the trained .gguf to HF + open registry-PR
                        (shares the pipeline added by `atlas lens publish`).

Why the build step shells out to docker: the script needs llama-server
reachable via the in-cluster network AND needs the geometric_lens.embedding_extractor
client (which is /app/ in the lens container, not on host PYTHONPATH).
Bundling the script onto the host would duplicate the dep surface; the
docker-cp + docker-exec dance keeps the source of truth at one path.

Invoke:
    atlas asa check                       # probe the running stack
    atlas asa build                       # generate pairs + train fresh vector
    atlas asa build --pairs custom.jsonl  # train with custom contrast pairs
    atlas asa build --limit 50            # smoke test (50 pairs, ~1 min)
    atlas asa publish --repo USER/REPO    # upload + open registry-PR

Exit codes (check):
    0  compat        - vector exists at the configured path
    1  needs-build   - vector missing
    2  incompatible  - llama-server unreachable
"""

import argparse
import json as jsonlib
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import List, Optional

from atlas import compose as compose_config
from atlas import publishing
from atlas.client import LlamaProbe, probe_llama
from atlas.commands import model_registry
# Canonical resolver; imported under the module-local name so tests can
# pin the root with monkeypatch.setattr(asa, "_atlas_root", ...).
from atlas.env import atlas_root as _atlas_root


# Shared ANSI colors + unicode-safe output primitives.
from atlas.display import (
    RESET, BOLD, RED, GREEN, YELLOW as YELL,
    safe_print as _safe_print,
)


# Default paths shared with the entrypoint (services/inference/entrypoint-v3.1.sh).
# Keep aligned — operators expect `atlas asa` to point at the same file
# llama-server will actually --control-vector-scaled at boot.
DEFAULT_VECTOR_NAME = "ast_edit_steering.gguf"
DEFAULT_HOST_VECTOR_PATH = "/models/" + DEFAULT_VECTOR_NAME  # llama-server view
DEFAULT_LENS_CONTAINER = "atlas-geometric-lens-1"


def _configured_vector_path(atlas_root: Optional[str] = None) -> str:
    """Path the lens / entrypoint use. Matches the env-var conventions
    in probeASAStatus() in services/proxy/internal/app/lens.go."""
    configured = os.environ.get("ATLAS_CONTROL_VECTOR")
    if not configured and atlas_root:
        configured = compose_config.read_env_file(atlas_root).get(
            "ATLAS_CONTROL_VECTOR")
    return configured or DEFAULT_HOST_VECTOR_PATH


def _host_resolve_vector_path(configured: str, atlas_root: str) -> str:
    """Translate a container-path (/models/foo.gguf) into the host-visible
    equivalent if possible. ATLAS's default deploy bind-mounts
    `${ATLAS_MODELS_DIR:-./models}` into the llama-server container at
    /models, so `/models/x` on the container == `<atlas_root>/models/x`
    on the host (or wherever ATLAS_MODELS_DIR points to).

    Returns the original `configured` path if no translation applies
    (already host-absolute, or no recognizable container prefix).
    """
    if os.path.isfile(configured):
        return configured  # the path resolved directly — use it
    if configured.startswith("/models/"):
        # Try ATLAS_MODELS_DIR first, then the default <atlas_root>/models
        env_dir = (os.environ.get("ATLAS_MODELS_DIR")
                   or compose_config.read_env_file(atlas_root).get(
                       "ATLAS_MODELS_DIR"))
        candidates = []
        if env_dir:
            host_dir = (env_dir if os.path.isabs(env_dir)
                        else os.path.normpath(os.path.join(atlas_root, env_dir)))
            candidates.append(os.path.join(host_dir, configured[len("/models/"):]))
        candidates.append(os.path.join(atlas_root, "models",
                                         configured[len("/models/"):]))
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
    return configured


def _gguf_block_count(path: str) -> int:
    """Model depth from the GGUF header (`<arch>.block_count`), 0 on any
    failure. Fallback for llama-server builds whose /props carries no
    n_layer. Keyed off general.architecture, so any GGUF works."""
    import struct
    try:
        from atlas.gguf import read_gguf_kv
        found = {}
        with open(path, "rb") as f:
            for key, val in read_gguf_kv(f):
                if key == "general.architecture" or key.endswith(".block_count"):
                    found[key] = val
                arch = found.get("general.architecture")
                if arch and f"{arch}.block_count" in found:
                    return int(found[f"{arch}.block_count"])
    except (OSError, ValueError, struct.error):
        return 0
    return 0


# ---------------------------------------------------------------------------
# GGUF inspection — read the control-vector dim without loading the file
# ---------------------------------------------------------------------------

def _read_cvector_meta(path: str) -> dict:
    """Read minimal metadata from a control-vector GGUF.

    Returns:
        {"present": bool, "size_bytes": int, "dim": Optional[int],
         "layer_count": Optional[int], "model_hint": Optional[str],
         "error": str}

    We use the `gguf` Python package (already a dep of build_steering_vector.py
    via the lens container) when available on the host; otherwise we fall
    back to a magic-byte heuristic. The full dim probe requires gguf —
    without it we report "present, dim unverified" and let the user verify
    via the build step.
    """
    out = {
        "present": False, "size_bytes": 0, "dim": None,
        "layer_count": None, "model_hint": None, "steered_layer": None,
        "error": "",
    }
    if not os.path.isfile(path):
        out["error"] = "file not found"
        return out
    out["present"] = True
    out["size_bytes"] = os.path.getsize(path)

    # Magic-byte sanity: GGUF files start with "GGUF" (0x47475546).
    try:
        with open(path, "rb") as f:
            magic = f.read(4)
    except OSError as e:
        out["error"] = f"read failed: {e}"
        return out
    if magic != b"GGUF":
        out["error"] = f"not a GGUF (magic={magic!r})"
        return out

    # Deep parse via the gguf package, if installed.
    try:
        import gguf
    except ImportError:
        out["error"] = "gguf python pkg not installed; dim unverified"
        return out
    try:
        reader = gguf.GGUFReader(path)
        _read_cvector_fields(reader, out)
        _read_cvector_direction(reader, out)
    except Exception as e:  # tolerate broken GGUFs
        out["error"] = f"gguf parse failed: {e}"
    return out


def _read_cvector_fields(reader, out: dict) -> None:
    """Copy the metadata keys that build_steering_vector.py writes into out."""
    for field_obj in reader.fields.values():
        name = field_obj.name
        if name == "controlvector.layer_count":
            try:
                out["layer_count"] = int(field_obj.parts[-1][0])
            except (IndexError, ValueError, TypeError):
                # best-effort: swallow on failure (caller continues)
                pass
        elif name == "controlvector.model_hint":
            try:
                raw = field_obj.parts[-1]
                out["model_hint"] = bytes(raw).decode("utf-8")
            except (UnicodeDecodeError, TypeError):
                # best-effort: swallow on failure (caller continues)
                pass


def _read_cvector_direction(reader, out: dict) -> None:
    """Copy the dim and the steered layer of the first direction tensor
    into out.

    Each "direction.<layer>" tensor has shape (hidden_dim,) — its length IS
    the residual stream dim we need to match against the model's embedding
    dim, and its name suffix is the layer the vector actually steers.
    """
    for tensor in reader.tensors:
        if tensor.name.startswith("direction."):
            shape = list(tensor.shape)
            if shape:
                # First (and typically only) dim
                out["dim"] = int(shape[0])
            try:
                out["steered_layer"] = int(tensor.name.split(".", 1)[1])
            except (IndexError, ValueError):
                # best-effort: swallow on failure (caller continues)
                pass
            break


# ---------------------------------------------------------------------------
# atlas asa check  (PC-061 Phase 1)
# ---------------------------------------------------------------------------

@dataclass
class ASACheckVerdict:
    verdict: str          # 'compat' | 'needs-build' | 'incompatible'
    reason: str
    probe: LlamaProbe = field(default_factory=lambda: LlamaProbe(reachable=False, url=""))
    vector_path: str = ""
    vector_present: bool = False
    vector_size_bytes: int = 0
    vector_dim: Optional[int] = None
    vector_layer_count: Optional[int] = None
    vector_model_hint: Optional[str] = None
    vector_model_marker: Optional[str] = None
    unverified: bool = False  # True when dim couldn't be parsed

    @property
    def exit_code(self) -> int:
        return {"compat": 0, "needs-build": 1, "incompatible": 2}.get(self.verdict, 2)


def _check_asa(atlas_root: str) -> ASACheckVerdict:
    probe = probe_llama()
    if not probe.reachable:
        return ASACheckVerdict(
            verdict="incompatible", reason=probe.error, probe=probe,
            vector_path=_configured_vector_path(atlas_root),
        )

    configured = _configured_vector_path(atlas_root)
    vpath = _host_resolve_vector_path(configured, atlas_root)
    meta = _read_cvector_meta(vpath)
    # Appended to every needs-build reason: when the registry has a
    # published vector for the loaded model, downloading beats retraining.
    dl_hint = model_registry.artifact_download_hint(probe.model_name, "asa")
    v = ASACheckVerdict(
        verdict="needs-build",
        reason=meta["error"] or "no control vector at " + vpath,
        probe=probe,
        vector_path=vpath,
        vector_present=meta["present"],
        vector_size_bytes=meta["size_bytes"],
        vector_dim=meta["dim"],
        vector_layer_count=meta["layer_count"],
        vector_model_hint=meta["model_hint"],
    )

    if not meta["present"]:
        v.reason = (f"no control vector at {vpath}. Run `atlas asa build` "
                    f"to train one, or drop a pre-built .gguf at the path."
                    f"{dl_hint}")
        return v

    marker_path = vpath + ".model"
    try:
        with open(marker_path) as marker_file:
            v.vector_model_marker = marker_file.read().strip() or None
    except OSError:
        v.vector_model_marker = None
    selected_model = probe.model_name or os.environ.get("ATLAS_MODEL_NAME", "")
    if not v.vector_model_marker:
        v.reason = (f"control vector is present but {marker_path} is missing. "
                    "The inference entrypoint will keep it disabled; run "
                    "`atlas asa build` to create a vector and its model marker."
                    f"{dl_hint}")
        return v
    if (selected_model and publishing.canonical_model_identity(v.vector_model_marker)
            != publishing.canonical_model_identity(selected_model)):
        v.reason = (f"control vector is marked for {v.vector_model_marker!r}, "
                    f"but llama-server has {selected_model!r} loaded. The "
                    "entrypoint will keep it disabled; run `atlas asa build`."
                    f"{dl_hint}")
        return v

    if meta["dim"] is None:
        # gguf pkg missing on host OR parse failed. File exists, magic
        # bytes check passed. Don't fail the verdict over a host-tooling
        # gap — same fallback the lens check uses for missing torch.
        v.verdict = "compat"
        v.unverified = True
        v.reason = (f"control vector present at {vpath} "
                    f"({meta['size_bytes']} bytes). Dim verification needs "
                    f"the `gguf` Python pkg on the host (pip install gguf). "
                    f"llama-server will refuse to load an incompat vector at "
                    f"boot, so it's safe to proceed — just watch for "
                    f"`control_vector_load failed` in container logs.")
        return v

    if probe.embedding_dim > 0 and meta["dim"] != probe.embedding_dim:
        v.verdict = "needs-build"
        v.reason = (f"Dim mismatch: control vector at {vpath} is "
                    f"{meta['dim']}-dim, but model emits {probe.embedding_dim}-dim "
                    f"residuals. Vector was trained for a different model; "
                    f"run `atlas asa build` to retrain.{dl_hint}")
        return v

    v.verdict = "compat"
    v.reason = (f"Control vector at {vpath} matches model "
                f"({meta['dim']}-dim residuals). Ready for "
                f"--control-vector-scaled.")
    return v


def _emit_check(args: argparse.Namespace, color: bool) -> int:
    atlas_root = _atlas_root()
    v = _check_asa(atlas_root)

    if args.json:
        _print_check_json(v)
    else:
        _print_check_report(v, color)
    return v.exit_code


def _print_check_json(v: ASACheckVerdict) -> None:
    out = asdict(v)
    out["probe"] = asdict(v.probe)
    out["exit_code"] = v.exit_code
    print(jsonlib.dumps(out, indent=2))


def _print_check_report(v: ASACheckVerdict, color: bool) -> None:
    green, yell, red, bold, reset = ((GREEN, YELL, RED, BOLD, RESET) if color
                                     else ("", "", "", "", ""))
    badge = {
        "compat":       f"{green}compat{reset}",
        "needs-build":  f"{yell}needs-build{reset}",
        "incompatible": f"{red}incompatible{reset}",
    }[v.verdict]
    _safe_print(f"{bold}atlas asa check{reset}  verdict: {badge}")
    _safe_print(f"  llama-server: {v.probe.url} "
                f"({'reachable' if v.probe.reachable else 'unreachable'})")
    if v.probe.reachable:
        _safe_print(f"  model:        {v.probe.model_name or '(unknown)'}")
        _safe_print(f"  embed dim:    {v.probe.embedding_dim}")
        _safe_print(f"  per-layer hidden states (research build): "
                    f"{'yes' if v.probe.has_hidden_states_patch else 'no'}")
    _safe_print(f"  vector path:  {v.vector_path}")
    if v.vector_present:
        _print_check_vector_lines(v)
    _safe_print("")
    _safe_print(f"  {v.reason}")
    if v.verdict != "compat":
        _safe_print("")
        _safe_print("  This is the ASA-only view. `atlas doctor` runs the "
                    "full stack diagnosis (service health, auth, disk, "
                    "lens/ASA state) if the fix above isn't enough.")


def _print_check_vector_lines(v: ASACheckVerdict) -> None:
    _safe_print(f"  vector size:  {v.vector_size_bytes} bytes")
    _safe_print(f"  vector dim:   {v.vector_dim if v.vector_dim else '(unverified)'}")
    if v.vector_layer_count is not None:
        _safe_print(f"  layer count:  {v.vector_layer_count}")
    if v.vector_model_hint:
        _safe_print(f"  model hint:   {v.vector_model_hint}")
    _safe_print(f"  model marker: {v.vector_model_marker or '(missing)'}")


# ---------------------------------------------------------------------------
# atlas asa build  (PC-061 Phase 1)
# ---------------------------------------------------------------------------

def _docker_available() -> bool:
    import shutil as _shutil
    return _shutil.which("docker") is not None


def _docker_exec(container: str, cmd: List[str], capture: bool = False):
    """Wrap docker exec with a 1h timeout — long enough for a full ASA
    training run (~25 min on a 5060 Ti) without inviting a runaway."""
    full = ["docker", "exec", "-i", container] + cmd
    if capture:
        return subprocess.run(full, capture_output=True, text=True, timeout=3600)
    return subprocess.run(full, timeout=3600)


def _docker_exec_rm(container: str, path: str) -> None:
    """Best-effort rm inside the container. A hung docker exec must not
    turn staging/cleanup into a traceback."""
    try:
        _docker_exec(container, ["rm", "-f", path])
    except subprocess.TimeoutExpired:
        _safe_print(f"  (cleanup of {path} in {container} timed out)")


def _check_docker(color: bool) -> Optional[int]:
    """Check docker is on PATH: the build shells into the lens container.
    Returns 1 when it is missing, else None."""
    if not _docker_available():
        _safe_print(f"  {RED if color else ''}docker not on PATH. "
                    f"`atlas asa build` shells into the lens container; "
                    f"install Docker or use the legacy direct invocation "
                    f"(services/geometric-lens/asa_calibration/README.md)."
                    f"{RESET if color else ''}")
        return 1
    return None


def _check_server_and_container(probe: LlamaProbe, container: str,
                                color: bool) -> Optional[int]:
    """Check llama-server is reachable and is the research build, and the lens
    container is running. Returns 2 when not, None when the build can go on."""
    rc = _check_llama_server(probe, color)
    if rc is not None:
        return rc
    ping = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}",
                            container], capture_output=True, text=True)
    if ping.returncode != 0 or ping.stdout.strip() != "true":
        _safe_print(f"  {RED if color else ''}container '{container}' is not "
                    f"running. `docker compose up -d geometric-lens` first."
                    f"{RESET if color else ''}")
        return 2
    _safe_print(f"  model emits {probe.embedding_dim}-dim residuals; "
                f"container running")
    return None


def _check_llama_server(probe: LlamaProbe, color: bool) -> Optional[int]:
    """Check llama-server is reachable and gives per-layer hidden states
    (the research build). Returns 2 when not, else None."""
    if not probe.reachable:
        _safe_print(f"  {RED if color else ''}llama-server unreachable: "
                    f"{probe.error}{RESET if color else ''}")
        return 2
    if not probe.has_hidden_states_patch:
        _safe_print(f"  {RED if color else ''}llama-server does not give "
                    f"per-layer hidden states. The default image builds stock "
                    f"llama.cpp. ASA training needs the research build: build "
                    f"services/inference/Dockerfile.v31 with "
                    f"--build-arg HIDDEN_STATES_PATCH=1. AMD (ROCm), Vulkan and "
                    f"macOS have no research build.{RESET if color else ''}")
        return 2
    return None


def _model_depth(probe: LlamaProbe, atlas_root: str) -> int:
    """Model depth from llama-server's /props, else from the model's GGUF
    header when the file is on this host; 0 when neither tells."""
    n_layers = probe.n_layers
    if not n_layers and probe.model_name:
        # Some llama-server builds omit n_layer from /props; read
        # <arch>.block_count from the model's GGUF header instead.
        model_host = _host_resolve_vector_path(probe.model_name, atlas_root)
        if os.path.isfile(model_host):
            n_layers = _gguf_block_count(model_host)
            if n_layers:
                _safe_print(f"  model depth {n_layers} read from GGUF "
                            f"header ({os.path.basename(model_host)})")
    return n_layers


def _print_layer_unknown(color: bool) -> None:
    """Explain that the model depth is unknown, so --layer is needed."""
    _safe_print(f"  {RED if color else ''}can't derive an ASA layer: "
                f"llama-server did not report model depth and the "
                f"model GGUF was not readable on this host. Pass "
                f"--layer explicitly (e.g. --layer 36 for a 48-layer "
                f"model: depth × 0.75).{RESET if color else ''}")


def _check_loaded_model(args: argparse.Namespace, probe: LlamaProbe,
                        color: bool) -> Optional[int]:
    """Refuse to train for a requested model that llama-server has not
    loaded. Returns 2 then, else None."""
    if (args.model and probe.model_name
            and publishing.canonical_model_identity(args.model)
            != publishing.canonical_model_identity(probe.model_name)):
        _safe_print(f"  {RED if color else ''}requested model "
                    f"{args.model!r}, but llama-server has "
                    f"{probe.model_name!r} loaded. Refusing to train and "
                    f"mislabel a vector.{RESET if color else ''}")
        return 2
    return None


def _check_script_and_pairs(args: argparse.Namespace, asa_dir: str,
                            script_host: str, pairs_host: str,
                            color: bool) -> Optional[int]:
    """Check the build script and the contrast pairs are on the host, and
    generate the default pairs when missing. Returns 1 on a failure, else None."""
    if not os.path.isfile(script_host):
        _safe_print(f"  {RED if color else ''}can't find "
                    f"build_steering_vector.py at {script_host}. Are you in "
                    f"an ATLAS checkout?{RESET if color else ''}")
        return 1
    if not os.path.isfile(pairs_host) and not args.pairs:
        rc = _generate_default_pairs(asa_dir, pairs_host, color)
        if rc is not None:
            return rc
    if not os.path.isfile(pairs_host):
        _safe_print(f"  {RED if color else ''}contrast pairs not found at "
                    f"{pairs_host}.{RESET if color else ''}")
        return 1
    # Quick line-count sanity — script needs each pair as 2 lines.
    with open(pairs_host) as fh:
        n_pairs_lines = sum(1 for line in fh if line.strip())
    _safe_print(f"  pairs file: {pairs_host} ({n_pairs_lines} non-empty lines)")
    return None


def _generate_default_pairs(asa_dir: str, pairs_host: str,
                            color: bool) -> Optional[int]:
    """Generate the default model-neutral contrast pairs at pairs_host.
    Returns 1 when the generator is missing or fails, else None."""
    generator = os.path.join(asa_dir, "generate_pairs.py")
    if not os.path.isfile(generator):
        _safe_print(f"  {RED if color else ''}contrast-pair generator "
                    f"not found at {generator}.{RESET if color else ''}")
        return 1
    _safe_print("  generating default model-neutral contrast pairs…")
    generated = subprocess.run(
        [sys.executable, generator, "--out", pairs_host,
         "--n", "1000", "--seed", "42"],
        capture_output=True, text=True,
    )
    if generated.returncode != 0:
        _safe_print(f"  {RED if color else ''}contrast-pair generation "
                    f"failed: {generated.stderr.strip()}"
                    f"{RESET if color else ''}")
        return 1
    return None


def _stage_build_inputs(container: str, script_host: str, pairs_host: str,
                       color: bool) -> Optional[int]:
    """Copy the build script and the pairs into the container's /tmp, after
    removing a stale vector there. Returns 1 on a failure, else None."""
    _safe_print(f"[2/5] Staging script + pairs into {container}…")
    _docker_exec_rm(container, "/tmp/ast_edit_steering.gguf")
    for src, dst in [(script_host, "/tmp/build_steering_vector.py"),
                      (pairs_host, "/tmp/contrast_pairs.jsonl")]:
        cp = subprocess.run(["docker", "cp", src, f"{container}:{dst}"],
                             capture_output=True, text=True)
        if cp.returncode != 0:
            _safe_print(f"  {RED if color else ''}docker cp {src} failed: "
                        f"{cp.stderr.strip()}{RESET if color else ''}")
            return 1
    _safe_print("  staged")
    return None


def _print_dry_run(args: argparse.Namespace, layer: int) -> None:
    """Say what the training run would do (--dry-run)."""
    _safe_print(f"[3/5] (dry-run) would run build_steering_vector.py "
                f"with --layer {layer} "
                f"--limit {args.limit if args.limit else 'all'}")


def _emit_build(args: argparse.Namespace, color: bool) -> int:
    """Train fresh ASA vector by running build_steering_vector.py inside
    the lens container.

    Container needs to be running (operator hasn't `docker compose down`).
    Script + pairs are docker-cp'd in for the run; output .gguf is
    docker-cp'd back. This keeps the source of truth at one path
    (`services/geometric-lens/asa_calibration/`) instead of forking the workflow.
    """
    atlas_root = _atlas_root()

    rc = _check_docker(color)
    if rc is not None:
        return rc

    # Resolve the lens container via compose so non-"atlas" project names
    # (COMPOSE_PROJECT_NAME, renamed checkout dirs) work; fall back to the
    # conventional name when compose resolution fails.
    container = args.container or compose_config.container_id(
        atlas_root, "geometric-lens", fallback=DEFAULT_LENS_CONTAINER)

    # 1. Pre-flight: check the container is up + lens reachable
    _safe_print(f"[1/5] Pre-flight: container {container}, "
                f"llama-server reachable…")
    probe = probe_llama()
    rc = _check_server_and_container(probe, container, color)
    if rc is not None:
        return rc
    layer = args.layer
    if layer is None:
        n_layers = _model_depth(probe, atlas_root)
        if not n_layers:
            _print_layer_unknown(color)
            return 2
        layer = max(1, round(n_layers * 0.75))
    rc = _check_loaded_model(args, probe, color)
    if rc is not None:
        return rc

    # 2. Resolve script + pairs paths on the host
    asa_dir = os.path.join(atlas_root, "services", "geometric-lens", "asa_calibration")
    script_host = os.path.join(asa_dir, "build_steering_vector.py")
    pairs_host = args.pairs or os.path.join(asa_dir, "contrast_pairs.jsonl")
    rc = _check_script_and_pairs(args, asa_dir, script_host, pairs_host, color)
    if rc is not None:
        return rc

    # 3. Stage script + pairs into the container. We also pre-emptively
    # delete any stale `/tmp/ast_edit_steering.gguf` from a previous
    # failed run. Otherwise a fresh crash that writes nothing could copy
    # the old vector back to the host as if it were a new build.
    rc = _stage_build_inputs(container, script_host, pairs_host, color)
    if rc is not None:
        return rc

    if args.dry_run:
        _print_dry_run(args, layer)
        # Even in dry-run, clean up the staged script + pairs so we
        # don't leave them in the container's /tmp. The cleanup loop
        # in the real-run path uses try/finally; here it's just a
        # direct pair of removes since we have no run to wrap.
        for f in ("/tmp/build_steering_vector.py", "/tmp/contrast_pairs.jsonl"):
            _docker_exec_rm(container, f)
        return 0

    # 4. Run the build inside the container. _train_and_save_vector runs it
    # in a try/finally, so the staged files in the container's /tmp always
    # get cleaned up — even when
    # the training run crashes or we hit a sanity-check failure on the
    # output. Otherwise repeated failed runs would pile up in /tmp.
    _safe_print(f"[3/5] Training (layer {layer}, "
                f"{args.limit or 'all'} pairs). Takes ~25 min for 1000 pairs…")
    cmd = ["python3", "/tmp/build_steering_vector.py",
            "--pairs", "/tmp/contrast_pairs.jsonl",
            "--out", "/tmp/ast_edit_steering.gguf",
            "--layer", str(layer)]
    cmd = _with_training_options(args, cmd)
    return _train_and_save_vector(args, color, atlas_root, container, probe,
                                  cmd)


def _with_training_options(args: argparse.Namespace,
                           cmd: List[str]) -> List[str]:
    """The build_steering_vector.py command cmd, with --limit when given and
    the model's architecture and layer count stamped in when known."""
    if args.limit:
        cmd += ["--limit", str(args.limit)]
    # Stamp the vector's metadata with the real model's architecture and
    # layer count (read from the configured GGUF) instead of placeholders.
    try:
        from atlas.commands import fit as fit_module
        model_path = fit_module._default_model_path()
        if model_path:
            meta = fit_module.read_gguf_meta(model_path)
            if meta.architecture:
                cmd += ["--model-hint", meta.architecture]
            if meta.n_layers:
                cmd += ["--layer-count", str(meta.n_layers)]
    except Exception:  # noqa: S110
        pass   # metadata stamps are informational — never block the build
    return cmd


def _print_training_timeout(container: str, color: bool) -> None:
    """Say the training timed out and how to recover a vector it may
    have written."""
    _safe_print(f"  {RED if color else ''}training timed out after "
                f"1h inside {container}.{RESET if color else ''}")
    _safe_print(f"  If the run finished writing before the timeout, "
                f"the vector may still be in the container — recover "
                f"it with: docker cp "
                f"{container}:/tmp/ast_edit_steering.gguf .")


def _vector_artifact_dir(args: argparse.Namespace, atlas_root: str) -> str:
    """The host directory for the built vector: --artifact-dir, else where
    the configured vector path points on the host."""
    artifact_dir = args.artifact_dir
    if not artifact_dir:
        configured = _configured_vector_path(atlas_root)
        resolved = _host_resolve_vector_path(configured, atlas_root)
        if resolved.startswith("/models/"):
            # No existing host file to anchor the translation (first
            # build for this model) — target the bind-mount source.
            env_dir = (os.environ.get("ATLAS_MODELS_DIR")
                       or compose_config.read_env_file(atlas_root).get(
                           "ATLAS_MODELS_DIR")
                       or "models")
            artifact_dir = (env_dir if os.path.isabs(env_dir)
                            else os.path.normpath(
                                os.path.join(atlas_root, env_dir)))
        else:
            artifact_dir = os.path.dirname(resolved)
    return artifact_dir


def _copy_out_vector(args: argparse.Namespace, container: str,
                     artifact_dir: str, probe: LlamaProbe,
                     color: bool) -> Optional[int]:
    """Copy the built vector to the host, refuse a truncated one, and write
    its model marker. Returns 1 on a failure, None when it is saved."""
    os.makedirs(artifact_dir, exist_ok=True)
    out_path = args.out or os.path.join(artifact_dir, DEFAULT_VECTOR_NAME)
    _safe_print(f"[4/5] Copying built vector to {out_path}…")
    cp = subprocess.run(["docker", "cp",
                          f"{container}:/tmp/ast_edit_steering.gguf",
                          out_path],
                         capture_output=True, text=True)
    if cp.returncode != 0:
        _safe_print(f"  {RED if color else ''}docker cp out failed: "
                    f"{cp.stderr.strip()}{RESET if color else ''}")
        return 1

    # Size sanity check. A real ASA vector contains at least one
    # float32 direction plus a GGUF header. A few hundred bytes means
    # the training script crashed mid-write to
    # its tempfile and produced a truncated/empty GGUF — reporting
    # that as success would be worse than a clean failure. 1 KB
    # floor catches all realistic truncation modes while staying
    # well below the smallest valid vector.
    size = os.path.getsize(out_path)
    if size < 1024:
        _safe_print(f"  {RED if color else ''}output is suspiciously "
                    f"small ({size} bytes) — training likely crashed "
                    f"mid-write. Deleting and aborting.{RESET if color else ''}")
        try:
            os.remove(out_path)
        except OSError:
            # best-effort: swallow on failure (caller continues)
            pass
        return 1
    _safe_print(f"  saved: {out_path} ({size} bytes)")
    return _write_model_marker(args, probe, out_path, color)


def _write_model_marker(args: argparse.Namespace, probe: LlamaProbe,
                        out_path: str, color: bool) -> Optional[int]:
    """Write the vector's .model marker naming the model it was trained for.
    Returns 1 (and deletes the vector) when the model is unknown, else None."""
    model_identity = publishing.model_marker_value(args.model or probe.model_name)
    if not model_identity:
        _safe_print(f"  {RED if color else ''}could not identify the "
                    f"loaded model for the ASA safety marker."
                    f"{RESET if color else ''}")
        try:
            os.remove(out_path)
        except OSError:
            # Best-effort cleanup after refusing an unmarked vector; the
            # command is already returning failure to the operator.
            pass
        return 1
    with open(out_path + ".model", "w") as marker:
        marker.write(str(model_identity).strip() + "\n")
    _safe_print(f"  model marker: {out_path}.model ({model_identity})")
    return None


# ---------------------------------------------------------------------------
# atlas asa publish  (PC-061 — shares pipeline w/ lens publish)
# ---------------------------------------------------------------------------

def _train_and_save_vector(args: argparse.Namespace, color: bool,
                           atlas_root: str, container: str,
                           probe: LlamaProbe, cmd: List[str]) -> int:
    """Run the training inside the container and save the vector and its
    model marker on the host; the staged files are always cleaned up."""
    built_ok = False     # training produced a vector in the container
    copied_out = False   # the built vector survives in the container until True
    try:
        start = time.time()
        try:
            result = _docker_exec(container, cmd)
        except subprocess.TimeoutExpired:
            _print_training_timeout(container, color)
            # Leave /tmp/ast_edit_steering.gguf in the container for
            # recovery (the finally block only removes it after copy-out
            # or a clean pre-training failure).
            built_ok = True
            return 1
        elapsed = time.time() - start
        if result.returncode != 0:
            _safe_print(f"  {RED if color else ''}build script exited "
                        f"{result.returncode}. Check container logs: "
                        f"docker logs {container}{RESET if color else ''}")
            return 1
        _safe_print(f"  build completed in {elapsed:.1f}s")
        built_ok = True

        # 5. Copy result back + save to artifact dir. The configured vector
        # path is the CONTAINER view (/models/...); the host-side build must
        # write to the bind-mounted models dir, not literally /models.
        artifact_dir = _vector_artifact_dir(args, atlas_root)
        rc = _copy_out_vector(args, container, artifact_dir, probe, color)
        if rc is not None:
            return rc

        copied_out = True
        _safe_print("")
        _safe_print(f"  {GREEN if color else ''}Build complete.{RESET if color else ''}")
        _safe_print("  Next: restart llama-server so it picks up the new vector:")
        _safe_print("    docker compose restart llama-server")
        _safe_print("  Then verify: atlas asa check")
        _safe_print("  Or share it: atlas asa publish --repo USER/REPO")
        return 0
    finally:
        # Clean up staged inputs in the container's /tmp. The built OUTPUT
        # is only removed once it has been copied to the host — a failure
        # between training and copy-out must leave the vector recoverable
        # (`docker cp <container>:/tmp/ast_edit_steering.gguf .`), not
        # destroy ~15 min of training. Staleness across runs is handled by
        # the pre-flight rm in _stage_build_inputs.
        cleanup = ["/tmp/build_steering_vector.py",
                   "/tmp/contrast_pairs.jsonl"]
        if copied_out or not built_ok:
            cleanup.append("/tmp/ast_edit_steering.gguf")
        else:
            _safe_print(f"  Built vector left in the container for recovery: "
                        f"docker cp {container}:/tmp/ast_edit_steering.gguf .")
        for f in cleanup:
            _docker_exec_rm(container, f)


def _render_asa_pr_body(model_name: str, hf_repo: str, base_model: str,
                         dim: Optional[int], layer: Optional[int],
                         sha256: str, license_id: str) -> str:
    dim_label = f"{dim}-dim" if dim else "(unverified — install gguf pkg)"
    layer_label = f"layer {layer}" if layer else "(unrecorded)"
    return f"""## Add ASA control vector for `{model_name}` (auto-generated by `atlas asa publish`)

### Summary

User-trained BiasBusters #4 ASA steering vector for `{model_name}`,
uploaded to HuggingFace at https://huggingface.co/{hf_repo}.

### Verification checklist (maintainer review per PC-061)

- [ ] HF link reachable: https://huggingface.co/{hf_repo}
- [ ] License is permissive for redistribution ({license_id})
- [ ] `{DEFAULT_VECTOR_NAME}` SHA256 matches: `{sha256}`
- [ ] Residual dim ({dim_label}) matches the base model
- [ ] Trained at {layer_label} (paper recommendation: ~75% of model depth)
- [ ] Spot-check: drop the .gguf at `/models/{DEFAULT_VECTOR_NAME}` and
      confirm llama-server boots without `control_vector_load failed`
- [ ] Behavior smoke-test: pre-vs-post task that benefits from the bias
      (whole-function rewrite via `structural_edit` over `edit_file`)

### Suggested registry diff

Most ASA vectors are distributed alongside the Lens artifacts in the
same model entry. Add an `asa_artifact_files` field if the registry
doesn't already track ASA per-model (V3.1.2 work):

```python
Model(
    name="{model_name}",
    # ... existing fields ...
    lens_status="supported",
    # New (V3.1.2 forward-compat): ASA vector tracking. "unverified" until
    # an A/B measurement shows the effect; then promote to "supported".
    asa_artifact_files=["{DEFAULT_VECTOR_NAME}"],
    asa_status="unverified",
    license="{license_id}",
),
```

### Provenance

Trained locally via `atlas asa build` against `{base_model}`. Algorithm:
mean-difference (positives−negatives) over per-token residuals at
{layer_label}, projected to a single direction. Same approach as the
Feb 2026 ASA paper (arxiv 2602.04935).
"""


def _emit_publish(args: argparse.Namespace, color: bool) -> int:
    if not publishing.publish_preflight("asa", dry_run=args.dry_run,
                                        color=color):
        return 1

    if not args.dry_run and not args.repo:
        _safe_print(f"  {RED if color else ''}--repo HF_USERNAME/REPO_NAME "
                    f"is required (or pass --dry-run to skip upload)."
                    f"{RESET if color else ''}")
        return 1

    atlas_root = _atlas_root()
    raw = args.vector or _configured_vector_path(atlas_root)
    vpath = _host_resolve_vector_path(raw, atlas_root)
    if not os.path.isfile(vpath):
        _safe_print(f"  {RED if color else ''}No control vector at {vpath}. "
                    f"Run `atlas asa build` first.{RESET if color else ''}")
        return 1

    return _publish_vector(args, color, atlas_root, vpath)


def _publish_vector(args: argparse.Namespace, color: bool, atlas_root: str,
                    vpath: str) -> int:
    """Hash the vector, check its model marker, upload it, and open the
    registry PR (or print the body for paste)."""
    sha, meta, dim = _hash_vector(vpath)

    matched, model_label = _publish_model_label(args)
    if not model_label:
        _safe_print(f"  {RED if color else ''}Could not identify the model "
                    f"this vector belongs to. Pass the registry model name "
                    f"explicitly.{RESET if color else ''}")
        return 1
    rc = _check_vector_marker(vpath, model_label, color)
    if rc is not None:
        return rc
    base_model = (matched.model_display if matched else
                  model_label)
    license_id = args.license or "apache-2.0"

    hf_repo = args.repo or f"<your-hf-username>/atlas-asa-{model_label.lower()}"
    rc = _upload_vector(args, vpath, hf_repo, color)
    if rc is not None:
        return rc

    _safe_print("[3/4] Rendering registry-PR body…")
    # The vector file knows which layer it steers (direction.<N> tensor) —
    # trust it over the --layer flag's default.
    layer = meta.get("steered_layer") or args.layer
    pr_body = _render_asa_pr_body(model_label, hf_repo, base_model,
                                    dim, layer, sha, license_id)
    if args.skip_pr or args.dry_run:
        _print_body_for_paste(args, pr_body, color)
        return 0

    if not publishing.gh_available():
        _safe_print("[4/4] `gh` not found — printing PR body for manual paste")
        _safe_print("")
        _safe_print(pr_body)
        return 0
    return _open_asa_registry_pr(color, atlas_root, model_label, hf_repo,
                                 pr_body)


def _hash_vector(vpath: str):
    """Hash the vector and print its size, dim and model hint. Returns the
    SHA256, the vector's metadata and its dim."""
    _safe_print(f"[1/4] Hashing {vpath}…")
    sha = publishing.sha256_file(vpath)
    size = os.path.getsize(vpath)
    meta = _read_cvector_meta(vpath)
    dim = meta["dim"]
    _safe_print(f"  SHA256: {sha}")
    _safe_print(f"  Size:   {size} bytes")
    _safe_print(f"  Dim:    {dim if dim else '(unverified)'}")
    if meta["model_hint"]:
        _safe_print(f"  Hint:   {meta['model_hint']}")
    return sha, meta, dim


def _publish_model_label(args: argparse.Namespace):
    """The registry match and the model label the vector is published for:
    the model argument, else the configured model."""
    matched = publishing.resolve_model_arg(args.model)
    model_label = matched.name if matched else (args.model or "")
    if not model_label:
        # No model argument — fall back to the configured model, the same
        # resolution every other subcommand uses.
        try:
            from atlas.commands import fit as fit_module
            mp = fit_module._default_model_path()
            if mp:
                model_label = os.path.splitext(os.path.basename(mp))[0]
        except Exception:  # noqa: S110
            # Configured-model discovery is best-effort; the explicit-model
            # validation in the caller gives the user the actionable error.
            pass
    return matched, model_label


def _check_vector_marker(vpath: str, model_label: str,
                         color: bool) -> Optional[int]:
    """Check the vector's .model marker names the publish target. Returns 1
    when it is missing or names another model, else None."""
    marker_path = vpath + ".model"
    try:
        with open(marker_path) as marker_file:
            marked_model = marker_file.read().strip()
    except OSError:
        marked_model = ""
    if not marked_model:
        _safe_print(f"  {RED if color else ''}Missing model marker at "
                    f"{marker_path}. Rebuild with `atlas asa build` before "
                    f"publishing.{RESET if color else ''}")
        return 1
    if (publishing.canonical_model_identity(marked_model)
            != publishing.canonical_model_identity(model_label)):
        _safe_print(f"  {RED if color else ''}Vector marker says "
                    f"{marked_model!r}, but publish target is "
                    f"{model_label!r}. Refusing to mislabel the artifact."
                    f"{RESET if color else ''}")
        return 1
    return None


def _upload_vector(args: argparse.Namespace, vpath: str, hf_repo: str,
                   color: bool) -> Optional[int]:
    """Upload the vector to the HF repo (--dry-run only names the target).
    Returns 1 on a failure, else None."""
    if args.dry_run:
        _safe_print(f"[2/4] (dry-run) would upload to "
                    f"https://huggingface.co/{hf_repo}")
        return None
    return _upload_to_hf(vpath, hf_repo, color)


def _upload_to_hf(vpath: str, hf_repo: str, color: bool) -> Optional[int]:
    """Upload the vector to the HF repo with the HF_TOKEN. Returns 1 on a
    failure, else None."""
    token = publishing.hf_token()
    if not token:
        _safe_print(f"  {RED if color else ''}HF_TOKEN env var not set. "
                    f"Get a write token from https://huggingface.co/settings/tokens "
                    f"and: export HF_TOKEN=hf_…{RESET if color else ''}")
        return 1
    try:
        from huggingface_hub import HfApi
    except ImportError:
        _safe_print(f"  {RED if color else ''}huggingface_hub not installed. "
                    f"Install with: pip install huggingface_hub{RESET if color else ''}")
        return 1
    _safe_print(f"[2/4] Uploading {DEFAULT_VECTOR_NAME} to "
                f"https://huggingface.co/{hf_repo}…")
    api = HfApi(token=token)
    try:
        api.create_repo(repo_id=hf_repo, exist_ok=True)
        api.upload_file(path_or_fileobj=vpath,
                         path_in_repo=DEFAULT_VECTOR_NAME,
                         repo_id=hf_repo)
        _safe_print("  uploaded")
    except Exception as e:
        _safe_print(f"  {RED if color else ''}upload failed: "
                    f"{e}{RESET if color else ''}")
        return 1
    return None


def _print_body_for_paste(args: argparse.Namespace, pr_body: str,
                          color: bool) -> None:
    """Print the PR body for a manual paste, then how the publish ended."""
    _safe_print("[4/4] (skipping PR open — printing body for paste)")
    _safe_print("")
    _safe_print(pr_body)
    _safe_print("")
    if args.dry_run:
        _safe_print(f"  {GREEN if color else ''}Publish complete (dry-run mode).{RESET if color else ''}")
    else:
        _safe_print(f"  {GREEN if color else ''}Upload complete.{RESET if color else ''} "
                    "Paste the body above into a PR.")


def _open_asa_registry_pr(color: bool, atlas_root: str, model_label: str,
                          hf_repo: str, pr_body: str) -> int:
    """Open the registry PR that records the vector through the GitHub API,
    or print the body for manual paste when the PR cannot be opened."""
    # GitHub-API PR (shared with lens publish): commits a real registry
    # edit — flips the model's asa_status to supported and records the
    # vector's HF repo — no local git checkout required. The model must
    # already have a registry entry (the lens publish PR adds it); when
    # it doesn't, fall back to the printed body.
    _safe_print("[4/4] Opening registry-PR via the GitHub API…")
    title = (f"Registry: add ASA vector for {model_label} "
             f"(via atlas asa publish)")
    vector_name = os.path.basename(
        _configured_vector_path(atlas_root)) or "ast_edit_steering.gguf"
    pr_url = publishing.open_registry_pr_via_api(
        model_label, title, pr_body,
        lambda content: publishing.registry_set_asa(
            content, model_label, hf_repo, [vector_name]))
    if pr_url:
        _safe_print(f"  {GREEN if color else ''}PR opened: "
                    f"{pr_url}{RESET if color else ''}")
    else:
        _safe_print(f"  {YELL if color else ''}Could not open the PR "
                    f"automatically (is the model in the registry yet? the "
                    f"lens publish PR adds the entry) — body below for "
                    f"manual paste{RESET if color else ''}")
        _safe_print("")
        _safe_print(pr_body)
    return 0


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="atlas asa",
        description="ASA control-vector compat + build + publish (PC-061)")
    sub = parser.add_subparsers(dest="subcommand")

    p_check = sub.add_parser("check",
        help="probe llama-server + configured control vector (PC-061)")
    # NOTE: no positional `model` arg here (unlike lens check). ASA today
    # has one global vector path (ATLAS_CONTROL_VECTOR); there's no
    # per-model artifact-dir lookup to drive. If per-model vectors land
    # later, re-introduce the arg and wire it through _check_asa.
    p_check.add_argument("--json", action="store_true",
        help="machine-readable output")
    p_check.add_argument("--no-color", action="store_true")

    p_build = sub.add_parser("build",
        help="train fresh ASA vector via lens container (PC-061)")
    p_build.add_argument("model", nargs="?", default=None,
        help="registry name (default: whatever llama-server has loaded)")
    p_build.add_argument("--pairs", default=None,
        help="contrast pairs JSONL (default: generate "
             "services/geometric-lens/asa_calibration/contrast_pairs.jsonl on demand)")
    p_build.add_argument("--layer", type=int, default=None,
        help="layer to extract residuals from (default: 75%% of loaded model depth)")
    p_build.add_argument("--limit", type=int, default=0,
        help="cap pairs processed for smoke tests (0 = all)")
    p_build.add_argument("--container", default=None,
        help="lens container name (default: " + DEFAULT_LENS_CONTAINER + ")")
    p_build.add_argument("--out", default=None,
        help="where to write the .gguf (default: "
             "<artifact-dir>/" + DEFAULT_VECTOR_NAME + ")")
    p_build.add_argument("--artifact-dir", default=None,
        help="dir to save into (default: dirname of ATLAS_CONTROL_VECTOR)")
    p_build.add_argument("--dry-run", action="store_true",
        help="stage script + pairs, skip the training run")
    p_build.add_argument("--no-color", action="store_true")

    p_pub = sub.add_parser("publish",
        help="upload ASA vector to HF + open registry-PR (PC-061)")
    p_pub.add_argument("model", nargs="?", default=None)
    p_pub.add_argument("--repo", default=None,
        help="HF repo USERNAME/REPO_NAME. Required unless --dry-run.")
    p_pub.add_argument("--vector", default=None,
        help="path to the .gguf (default: ATLAS_CONTROL_VECTOR)")
    p_pub.add_argument("--license", default="apache-2.0",
        help="SPDX license id")
    p_pub.add_argument("--layer", type=int, default=None,
        help="layer the vector was trained at (default: read from vector metadata)")
    p_pub.add_argument("--dry-run", action="store_true",
        help="don't upload, don't open PR")
    p_pub.add_argument("--skip-pr", action="store_true",
        help="upload to HF but skip the registry PR")
    p_pub.add_argument("--no-color", action="store_true")

    args = parser.parse_args(argv)
    if args.subcommand is None:
        parser.print_help()
        return 1
    color = (sys.stdout.isatty()
             and not getattr(args, "no_color", False)
             and not getattr(args, "json", False))
    if args.subcommand == "check":
        return _emit_check(args, color)
    if args.subcommand == "build":
        return _emit_build(args, color)
    if args.subcommand == "publish":
        return _emit_publish(args, color)
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
