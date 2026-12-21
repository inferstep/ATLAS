"""Shared helpers for the end-to-end tests of the endpoint.

Internal service auth is on for the whole session: a synthetic token file is
made once, and a test hands it to the process it starts through
ATLAS_SERVICE_TOKEN_FILE.
"""

import secrets as _secrets
import socket
import subprocess
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

# Synthetic per-run token (never a real credential).
SERVICE_TOKEN = "atlas-st-e2e-" + _secrets.token_urlsafe(16)

# The request fields that ask the engine for token scores (log-probabilities).
# n_probs is the field of llama.cpp. ATLAS adds none of them (ADR 0028).
TOKEN_SCORE_FIELDS = {"logprobs", "top_logprobs", "n_probs"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for_port(port: int, timeout: float = 20.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError(f"port {port} never came up")


@pytest.fixture(scope="session", autouse=True)
def service_token_file(tmp_path_factory):
    """Write the synthetic token once; 0600 like the real installer."""
    path = tmp_path_factory.mktemp("auth") / "service-token"
    path.write_text(SERVICE_TOKEN + "\n")
    path.chmod(0o600)
    return str(path)


@pytest.fixture(autouse=True)
def _ignore_the_key_folder_of_the_shell(monkeypatch):
    """With ATLAS_SECRETS_DIR from the shell, a test would replace the keys of a real install."""
    monkeypatch.delenv("ATLAS_SECRETS_DIR", raising=False)


@pytest.fixture(scope="session")
def endpoint_binary(tmp_path_factory):
    """The atlas-endpoint command of this checkout. The build needs `go` on the PATH."""
    binary = tmp_path_factory.mktemp("endpoint") / "atlas-endpoint"
    subprocess.run(["go", "build", "-buildvcs=false", "-o", str(binary), "./cmd/atlas-endpoint"],
                   cwd=REPO / "services" / "proxy", check=True)
    return str(binary)
