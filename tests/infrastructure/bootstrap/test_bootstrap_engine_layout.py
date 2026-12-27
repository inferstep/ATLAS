"""The one-command install sizes the engine when .env has the default layout, and keeps any other layout.

Each case runs the real function size_engine_for_gpu in bash, in a folder with
a .env and a .env.example. The command python3 is a stand-in that writes its
arguments to a file, so each test shows which command the install would run.
"""
import re
import subprocess
from pathlib import Path

import pytest

STEPS = Path(__file__).resolve().parents[3] / "scripts" / "install" / "bootstrap-checkout-steps.sh"
DEFAULT_LAYOUT = "ATLAS_CTX_SIZE=65536\n"
LOGS = 'log_info() { echo "INFO $*"; }\nlog_ok() { echo "OK $*"; }\nlog_warn() { echo "WARN $*"; }\n'
AS_TARGET = 'run_as_target() { "$@"; }\n'


def function_text():
    found = re.search(r"^size_engine_for_gpu\(\) \{\n.*?^\}\n", STEPS.read_text(encoding="utf-8"), re.M | re.S)
    assert found, "size_engine_for_gpu() is not in bootstrap-checkout-steps.sh"
    return found.group(0)


def run_step(folder, env_text, fit_status=0):
    (folder / ".env").write_text(env_text, encoding="utf-8")
    (folder / ".env.example").write_text(DEFAULT_LAYOUT, encoding="utf-8")
    stand_in = folder / "python3"
    stand_in.write_text(f'#!/bin/bash\necho "$*" >> python3.log\nexit {fit_status}\n', encoding="utf-8")
    stand_in.chmod(0o755)
    script = "set -euo pipefail\n" + LOGS + AS_TARGET + function_text() + "size_engine_for_gpu\n"
    return subprocess.run(["bash", "-c", script], cwd=folder, env={"PATH": f"{folder}:/usr/bin:/bin"},
                          capture_output=True, text=True, timeout=20)


def test_the_default_layout_runs_the_fit_with_its_arguments(tmp_path):
    done = run_step(tmp_path, DEFAULT_LAYOUT)

    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "python3.log").read_text(encoding="utf-8") == "-m atlas tier fit --write\n"


@pytest.mark.parametrize("env_text", [
    pytest.param("ATLAS_CTX_SIZE=131072\n", id="another-context-size"),
    pytest.param("ATLAS_CTX_SIZE=65536\nATLAS_PARALLEL_SLOTS=1\n", id="slot-count"),
    pytest.param("ATLAS_CTX_SIZE=65536\nATLAS_KV_TYPE_K=q8_0\n", id="cache-type"),
    pytest.param("ATLAS_CTX_SIZE=65536\nATLAS_UBATCH=2048\n", id="ubatch"),
    pytest.param("ATLAS_CTX_SIZE=65536\nPARALLEL_SLOTS=1\n", id="old-name"),
])
def test_a_layout_of_the_user_stays_and_no_fit_runs(tmp_path, env_text):
    done = run_step(tmp_path, env_text)

    assert done.returncode == 0, done.stdout + done.stderr
    assert not (tmp_path / "python3.log").exists()
    assert "Keeping the engine layout of .env" in done.stdout


def test_a_fit_that_fails_gives_a_warning_and_the_step_ends_with_status_zero(tmp_path):
    done = run_step(tmp_path, DEFAULT_LAYOUT, fit_status=1)

    assert done.returncode == 0, done.stdout + done.stderr
    assert "WARN The engine keeps the default layout of .env." in done.stdout
