"""Shared CLI environment resolution.

Parses the compose .env (the Docker deployment's source of truth) and
resolves the service URLs and model settings the CLI commands share.
Shell environment wins over .env values. Lives outside the command
modules so doctor and fit read one source without
importing each other.
"""

import os

from atlas import compose as compose_config
from atlas.checkout import NoCheckout, atlas_root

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
