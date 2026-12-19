"""Shared fixtures for the v3-service tests.

The service modules read their upstream URL from a module attribute that
defaults to the published service port (inference 8080). On a host running the stack, a test that forgets to stub one of those
calls talks to the live services. The deploy gate runs this suite on such a
host. This backstop points every upstream at an unroutable address first; a
test that needs a specific URL sets its own, which wins because it runs later.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services" / "v3-service"))

import adapters

_UNROUTABLE = "http://127.0.0.1:9"


@pytest.fixture(autouse=True)
def _no_live_services(monkeypatch):
    monkeypatch.setattr(adapters, "INFERENCE_URL", _UNROUTABLE)
