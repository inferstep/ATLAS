"""The default model of the one-command install: its selection, the stop when it does not fit,
and the check of a file that is already present."""
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from atlas.commands import model_registry

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"
DOWNLOAD_MODELS = ROOT / "scripts" / "install" / "download-models.sh"


def shell_function(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", STEPS.read_text(), re.M | re.S).group()


def select_model(folder):
    script = "\n".join([
        "log_info() { :; }",
        "log_ok() { :; }",
        'die() { echo "$*" >&2; exit 1; }',
        'run_as_target() { "$@"; }',
        shell_function("env_file_value"),
        shell_function("set_env_file_value"),
        shell_function("ensure_default_model_selected"),
        "ensure_default_model_selected",
    ])

    subprocess.run(["bash", "-c", script], cwd=folder, env={**os.environ, "PYTHONPATH": str(ROOT)}, check=True)


def test_an_empty_env_gets_the_registry_default_of_the_medium_tier(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("")

    select_model(tmp_path)

    default = model_registry.for_tier("medium")
    lines = env_file.read_text().splitlines()
    assert f"ATLAS_MODEL_FILE={default.model_file}" in lines
    assert f"ATLAS_MODEL_NAME={default.name}" in lines


def test_a_model_below_the_empty_line_of_the_example_stays(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("ATLAS_MODEL_FILE=\nATLAS_MODEL_NAME=\nATLAS_MODEL_FILE=mine.gguf # my model\n")

    select_model(tmp_path)

    assert env_file.read_text() == "ATLAS_MODEL_FILE=\nATLAS_MODEL_NAME=mine\nATLAS_MODEL_FILE=mine.gguf # my model\n"


def test_the_default_model_is_not_downloaded_on_an_8_gb_card(tmp_path):
    default = model_registry.for_tier("medium")
    nvidia_smi = tmp_path / "bin" / "nvidia-smi"
    nvidia_smi.parent.mkdir()
    nvidia_smi.write_text('#!/bin/sh\necho "0, NVIDIA RTX 3050, 8192, 8.6"\n')
    nvidia_smi.chmod(0o755)
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    closed_port = "http://127.0.0.1:9"  # a defect must not start the 6.6 GB download
    env = {
        **os.environ,
        "PATH": f"{nvidia_smi.parent}:{os.environ['PATH']}",
        "ATLAS_GPU_VENDOR": "nvidia",
        "ATLAS_GPU_INDEX": "0",
        "ATLAS_MODELS_DIR": str(models_dir),
        "ATLAS_MODEL_NAME": default.name,
        "ATLAS_MODEL_FILE": default.model_file,
        "HTTPS_PROXY": closed_port,
        "https_proxy": closed_port,
    }

    result = subprocess.run(["bash", str(DOWNLOAD_MODELS)], env=env,
                            capture_output=True, text=True, timeout=60)

    assert result.returncode == 1
    assert "most likely does not fit" in result.stdout
    assert list(models_dir.rglob("*.gguf")) == []


@pytest.mark.parametrize("model_file, content, readable, expected_rc, result, link", [
    pytest.param("registered.gguf", b"right bytes", True, 0,
                 "verified (sha256)", "registered.gguf", id="match"),
    pytest.param("registered.gguf", b"wrong bytes", True, 1,
                 "SHA256 mismatch", "earlier.gguf", id="mismatch"),
    pytest.param("registered.gguf", b"right bytes", False, 1,
                 "not verified: cannot read", "earlier.gguf", id="unreadable",
                 marks=pytest.mark.skipif(os.geteuid() == 0, reason="root can read a file of any mode")),
    pytest.param("mine.gguf", b"my bytes", True, 0,
                 "not verified: no expected SHA256", "mine.gguf", id="no-expected-hash"),
])
def test_a_present_model_is_checked_before_the_default_link_changes(
        tmp_path, model_file, content, readable, expected_rc, result, link):
    # A copy of the installer whose registry expects the hash of a few test bytes.
    checkout = tmp_path / "checkout"
    shutil.copytree(ROOT / "atlas", checkout / "atlas", ignore=shutil.ignore_patterns("__pycache__"))
    (checkout / "docker-compose.yml").write_text("")
    (checkout / "services" / "proxy").mkdir(parents=True)
    script = checkout / "scripts" / "install" / "download-models.sh"
    script.parent.mkdir(parents=True)
    shutil.copy(DOWNLOAD_MODELS, script)
    default = model_registry.for_tier("medium")
    registry = checkout / "atlas" / "commands" / "model_registry.py"
    registry.write_text(registry.read_text()
                        .replace(default.model_file, "registered.gguf")
                        .replace(default.sha256, hashlib.sha256(b"right bytes").hexdigest()))
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    present = models_dir / model_file
    present.write_bytes(content)
    present.chmod(0o600 if readable else 0)
    default_link = models_dir / "default.gguf"
    default_link.symlink_to("earlier.gguf")
    closed_port = "http://127.0.0.1:9"  # a defect must not start a download
    env = {**os.environ, "ATLAS_MODELS_DIR": str(models_dir), "ATLAS_MODEL_FILE": model_file,
           "ATLAS_MODEL_NAME": model_file.removesuffix(".gguf"),
           "HTTPS_PROXY": closed_port, "https_proxy": closed_port}

    run = subprocess.run(["bash", str(script)], cwd=checkout, env=env,
                         capture_output=True, text=True, timeout=60)

    assert run.returncode == expected_rc, run.stdout + run.stderr
    assert result in run.stdout
    assert os.readlink(default_link) == link
    present.chmod(0o600)
    assert present.read_bytes() == content
