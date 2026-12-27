"""Shared CLI environment resolution.

Parses the compose .env (the Docker deployment's source of truth) and
resolves the service URLs and model settings the CLI commands share.
Shell environment wins over .env values. Lives outside the command
modules so doctor and fit read one source without
importing each other.
"""

import os
from typing import Optional

from atlas import compose as compose_config


class NoCheckout(Exception):
    """No ATLAS checkout belongs to this command. The message tells the user what to set."""


def _is_checkout(folder: str) -> bool:
    # The same two paths as in scripts/atlas-bootstrap.sh: many projects have a docker-compose.yml.
    return (os.path.isfile(os.path.join(folder, "docker-compose.yml"))
            and os.path.isdir(os.path.join(folder, "services", "proxy")))


def checkout_root(start: str) -> Optional[str]:
    """The nearest checkout that contains start."""
    cur = os.path.abspath(start)
    while True:
        if _is_checkout(cur):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def atlas_root() -> str:
    """The checkout that holds this package, else the one that ATLAS_ROOT names.

    The working folder has no effect, so a command cannot read the settings or
    start the services of a project that the user only happens to be in.
    """
    package_parent = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if _is_checkout(package_parent):
        return package_parent
    setting = os.environ.get("ATLAS_ROOT", "")
    if os.path.isabs(setting) and _is_checkout(setting):
        return setting
    raise NoCheckout(
        "no ATLAS checkout found. Set ATLAS_ROOT to the absolute path of your ATLAS checkout, "
        "for example: export ATLAS_ROOT=\"$HOME/ATLAS\". "
        "The checkout must hold the file docker-compose.yml and the folder services/proxy.")


# The compose .env at the resolved repo root. It is the Docker deployment's
# source of truth, so the model/dir checks below reflect what is actually
# configured even when the shell doesn't export ATLAS_MODEL_FILE. Parsing
# lives in compose.read_env_file — one .env parser for the whole CLI.
# Without a checkout, the shell environment and the defaults apply.
try:
    _ENV = compose_config.read_env_file(atlas_root())
except NoCheckout:
    _ENV = {}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name) or _ENV.get(name)
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError:
        return default


# Defaults — shell env first, then the compose .env's port keys. Model
# selection has no vendor fallback: the installer must choose a concrete
# model explicitly.
PROXY_URL    = compose_config.service_url("proxy",   values=_ENV)
LLAMA_URL    = compose_config.service_url("llama",   values=_ENV)
V3_URL       = compose_config.service_url("v3",      values=_ENV)
MODEL_DIR    = os.environ.get("ATLAS_MODELS_DIR")  or _ENV.get("ATLAS_MODELS_DIR", "./models")
MODEL_FILE   = os.environ.get("ATLAS_MODEL_FILE")  or _ENV.get("ATLAS_MODEL_FILE", "")
MODEL_NAME   = os.environ.get("ATLAS_MODEL_NAME")  or _ENV.get("ATLAS_MODEL_NAME", "local-model")
LLAMA_PORT   = _env_int("ATLAS_LLAMA_PORT", 8080)
