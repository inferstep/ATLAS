"""The local gate runs the Python tests in four processes when pytest-xdist is installed.

CI gives --pytest-workers in each call, so only a local run uses the default.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ci" / "production-readiness.py"


@pytest.fixture(scope="module")
def gates_module():
    spec = importlib.util.spec_from_file_location("production_readiness", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # the dataclasses resolve their annotations through it
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop(spec.name, None)


def test_with_xdist_and_no_option_the_gate_uses_four_workers(gates_module, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["production-readiness.py"])
    monkeypatch.setattr(gates_module, "_module_available", lambda name: name == "xdist")

    args = gates_module._parse_args()

    assert args.pytest_workers == 4


def test_without_xdist_and_no_option_the_gate_uses_one_worker(gates_module, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["production-readiness.py"])
    monkeypatch.setattr(gates_module, "_module_available", lambda name: False)

    args = gates_module._parse_args()

    assert args.pytest_workers == 1


def test_an_explicit_option_wins_over_the_default(gates_module, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["production-readiness.py", "--pytest-workers", "1"])
    monkeypatch.setattr(gates_module, "_module_available", lambda name: name == "xdist")

    args = gates_module._parse_args()

    assert args.pytest_workers == 1
