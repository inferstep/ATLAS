"""Backend-aware Docker Compose command construction.

ATLAS has one base Compose file plus backend overlays.  Any CLI command that
mutates or inspects the deployment must select the same files that were used
to start it; otherwise a Metal host can accidentally resolve the CUDA
llama-server service from the base file.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Mapping, Optional, Tuple


# Backend -> the overlay file(s) layered on top of docker-compose.yml, in
# merge order. Most backends add a single overlay; the GPU-less CPU path
# stacks two (the Vulkan overlay for the lavapipe image, then the CPU
# overlay that strips the /dev/dri passthrough for headless hosts). cuda /
# nvidia are intentionally absent: they keep Compose's default discovery
# (base file alone), so a developer's docker-compose.override.yml still
# applies. These keys match scripts/atlas-bootstrap.sh's compose_files_args.
_OVERLAY_BY_BACKEND = {
    "metal": ["deploy/compose/docker-compose.macos.yml"],
    "rocm": ["deploy/compose/docker-compose.rocm.yml"],
    "vulkan": ["deploy/compose/docker-compose.vulkan.yml"],
    "cpu": ["deploy/compose/docker-compose.vulkan.yml", "deploy/compose/docker-compose.cpu.yml"],
}

# Service URL resolution: explicit URL env var > port env var / `.env`
# port key > built-in default. The port keys and defaults mirror
# docker-compose.yml's `${ATLAS_*_PORT:-...}` publish stanzas.
_SERVICES = {
    "proxy":   ("ATLAS_PROXY_URL",     "ATLAS_PROXY_PORT",   "8090"),
    "llama":   ("ATLAS_INFERENCE_URL", "ATLAS_LLAMA_PORT",   "8080"),
    "lens":    ("ATLAS_LENS_URL",      "ATLAS_LENS_PORT",    "8099"),
    "sandbox": ("ATLAS_SANDBOX_URL",   "ATLAS_SANDBOX_PORT", "30820"),
    "v3":      ("ATLAS_V3_URL",        "ATLAS_V3_PORT",      "8070"),
}

# The `.env` line that names the host folder of the client key and the service token.
KEY_FOLDER_SETTING = "ATLAS_SECRETS_DIR"
# The settings whose values are folder paths. Only these get quotes or keep their own text.
FOLDER_SETTINGS = ("ATLAS_MODELS_DIR", KEY_FOLDER_SETTING)


def service_port(
    service: str,
    atlas_root: Optional[str] = None,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> str:
    """Resolve a service's published host port: shell env > `.env` > default."""
    env = os.environ if environ is None else environ
    _, port_key, default_port = _SERVICES[service]
    port = env.get(port_key)
    if not port:
        if values is None:
            # Function-local: atlas.env imports this module, so the repo-root
            # resolver can only be reached lazily from here.
            from atlas.env import atlas_root as _resolve_root
            values = read_env_file(atlas_root or _resolve_root())
        port = values.get(port_key)
    return port or default_port


def key_folder(atlas_root: str) -> Path:
    """The host folder that Compose mounts at /run/atlas-secrets: shell env > `.env` > <root>/secrets.
    As in Compose, an empty value in the shell hides `.env` and gives the default."""
    folder = os.environ.get(KEY_FOLDER_SETTING, read_env_file(atlas_root).get(KEY_FOLDER_SETTING))
    return Path(atlas_root) / Path(folder or "secrets").expanduser()


def service_url(
    service: str,
    atlas_root: Optional[str] = None,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> str:
    """Resolve a service's base URL: explicit URL env var wins, then the
    port keys via :func:`service_port`, then the built-in default."""
    env = os.environ if environ is None else environ
    url_key, _, _ = _SERVICES[service]
    explicit = env.get(url_key)
    if explicit:
        return explicit.rstrip("/")
    port = service_port(service, atlas_root, values, environ)
    return "http://localhost:{}".format(port)


def container_id(
    atlas_root: str,
    service: str,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
    fallback: Optional[str] = None,
) -> Optional[str]:
    """Resolve a compose service's running container via `docker compose
    ps -q <service>` so non-default project names (COMPOSE_PROJECT_NAME,
    a renamed checkout dir) still work. Returns `fallback` when compose
    resolution fails or the service isn't up."""
    try:
        result = subprocess.run(
            command(atlas_root, ["ps", "-q", service], values=values,
                    environ=environ),
            cwd=atlas_root, capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired, FileNotFoundError):
        return fallback
    if result.returncode != 0:
        return fallback
    ids = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return ids[0] if ids else fallback


def read_env_file(atlas_root: str) -> Dict[str, str]:
    """Read the checkout's Compose ``.env`` without executing shell code."""
    return read_env_path(os.path.join(atlas_root, ".env"))


def _expand_and_unquote(value: str) -> str:
    """As in Compose, a single-quoted value keeps its ``$``. An unset variable stays as written.
    ``~/`` at the start is the home folder, as Compose reads a folder that it mounts."""
    if not value.startswith("'"):
        value = os.path.expandvars(value)
    value = value.strip("'\"")
    # Only ``~/``: ``~user/`` stays as written, because Python and Compose read it differently.
    return os.path.expanduser(value) if value.startswith("~/") else value


def _without_comment(value: str) -> str:
    """A ``#`` between quotes is part of the value. Any other ``#`` after white space starts a comment.
    Compose differs in two cases: it keeps the comment of ``KEY= # note`` and of a ``#`` after a tab,
    and ATLAS drops both."""
    quoted = re.match(r"""\s*("[^"]*"|'[^']*')\s*(#|$)""", value)
    if quoted:
        return quoted.group(1)
    return re.split(r"\s#", value, maxsplit=1)[0].strip()


def quote_env_value(value: str) -> str:
    """The text of a value for `.env`. In quotes, `` #`` starts no comment and ``$NAME`` is no variable.
    ``${NAME:-default}`` stays without quotes: only Compose expands it. So does a value with a ``'``,
    because Compose stops at a ``'`` between single quotes. So does a value that ends in a ``\\``,
    because the backslash would escape the closing quote."""
    if "'" in value or value.endswith("\\"):
        return value
    if re.search(r"\s#|\$[^{]", value):
        return f"'{value}'"
    return value


def _env_assignments(path: str) -> Iterator[Tuple[str, str]]:
    """Each ``KEY=VALUE`` line of a ``.env``-shaped file, in order. The value keeps its quotes and
    has its comment removed. Raises OSError when the file cannot be read."""
    with open(path, encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.strip()
            if line.startswith("export "):
                line = line[len("export "):].lstrip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            yield key.strip(), _without_comment(value)


def read_env_path(path: str) -> Dict[str, str]:
    """Parse one ``.env``-shaped file. The single .env parser for the CLI and the macOS launcher:
    ``KEY=VALUE`` lines, an optional ``export`` prefix, ``#`` comments
    (whole-line and inline after white space), and surrounding quotes
    stripped. Never executes the file. The launcher reads it through read_env_file."""
    values: Dict[str, str] = {}
    try:
        for key, value in _env_assignments(path):
            values[key] = _expand_and_unquote(value)
    except OSError:
        # An unreadable optional .env is treated as absent; callers still
        # honor explicit process-environment values and built-in defaults.
        pass
    return values


def folder_setting_text(atlas_root: str, key: str, value: str, from_option: bool = False) -> str:
    """The text of a folder setting for a new `.env`. A value given on the command line is written
    as it is. Otherwise, when the current `.env` has a ``$`` in this setting and names the same
    folder, its text is kept, so the ``$`` stays a variable. In all other cases the value gets
    the quotes that it needs."""
    if from_option:
        return quote_env_value(value)
    path = os.path.join(atlas_root, ".env")
    try:
        kept = [text for name, text in _env_assignments(path) if name == key]
    except OSError:
        kept = []
    if kept and "$" in kept[-1]:
        kept_folder = _folder_in(atlas_root, _expand_and_unquote(kept[-1]))
        if kept_folder == _folder_in(atlas_root, value):
            return kept[-1]
    return quote_env_value(value)


def _folder_in(atlas_root: str, folder: str) -> str:
    """The folder that a setting names, as the reader resolves it: relative to the checkout."""
    return os.path.normpath(os.path.join(atlas_root, os.path.expanduser(folder)))


def resolve_backend(
    atlas_root: str,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Optional[str]:
    """Resolve backend with shell environment taking precedence over `.env`."""
    env = os.environ if environ is None else environ
    backend = env.get("ATLAS_BACKEND")
    if not backend and values is not None:
        backend = values.get("ATLAS_BACKEND")
    if not backend:
        backend = read_env_file(atlas_root).get("ATLAS_BACKEND")
    return backend.strip().lower() if backend else None


def file_args(
    atlas_root: str,
    backend: Optional[str] = None,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> List[str]:
    """Return Compose ``-f`` arguments for the resolved backend.

    CUDA keeps Compose's default discovery so a developer's conventional
    ``docker-compose.override.yml`` still applies. Backends with explicit
    ATLAS overlays name the base file plus each overlay in merge order (the
    ``cpu`` backend stacks the Vulkan + CPU overlays).
    """
    selected = backend or resolve_backend(atlas_root, values, environ)
    overlays = _OVERLAY_BY_BACKEND.get(selected or "")
    if not overlays:
        return []
    args = ["-f", "docker-compose.yml"]
    for overlay in overlays:
        if not os.path.isfile(os.path.join(atlas_root, overlay)):
            raise FileNotFoundError(
                "ATLAS backend {!r} requires missing {}".format(
                    selected, overlay)
            )
        args += ["-f", overlay]
    return args


def command(
    atlas_root: str,
    args: Iterable[str],
    backend: Optional[str] = None,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> List[str]:
    """Build a complete ``docker compose`` argv list."""
    return [
        "docker", "compose",
        *file_args(atlas_root, backend, values, environ),
        *list(args),
    ]


def format_command(
    atlas_root: str,
    args: Iterable[str],
    backend: Optional[str] = None,
    values: Optional[Mapping[str, str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> str:
    """Return a shell-display form of :func:`command`."""
    return shlex.join(command(atlas_root, args, backend, values, environ))
