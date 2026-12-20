"""v3-service ships no torch: it parses and orchestrates and runs no tensor code."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_v3_service_ships_no_torch():
    """v3-service must not install torch: it imports none.

    It shipped ~900 MB of unimported torch until 2026-08-01 (E2/W1) —
    the image was 1.37 GB, nearly all of it a tensor stack the service
    never touches. Model inference lives in llama-server.
    """
    for path in (REPO / "services" / "v3-service" / "requirements.txt",
                 REPO / "services" / "v3-service" / "Dockerfile"):
        assert not re.search(r"(?m)^\s*torch[=<>~ ]|pip install[^&\n]*torch",
                             path.read_text()), (
            f"{path.name} reintroduces torch into v3-service. No module "
            f"under services/v3-service/ imports it.")

    src = " ".join(
        p.read_text() for p in (REPO / "services" / "v3-service").rglob("*.py")
        if "__pycache__" not in str(p))
    assert not re.search(r"(?m)^\s*(import torch|from torch\b)", src), (
        "a v3-service module imports torch — update this contract deliberately "
        "only if v3-service actually needs tensor dependencies.")
