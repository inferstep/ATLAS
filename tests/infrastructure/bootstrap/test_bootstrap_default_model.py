"""The default model of the one-command install: its selection, and the stop when it does not fit."""
import os
import re
import subprocess
from pathlib import Path

from atlas.commands import model_registry

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"
DOWNLOAD_MODELS = ROOT / "scripts" / "install" / "download-models.sh"


def shell_function(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", STEPS.read_text(), re.M | re.S).group()


def test_an_empty_env_gets_the_registry_default_of_the_medium_tier(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("")
    script = "\n".join([
        "log_info() { :; }",
        "log_ok() { :; }",
        'die() { echo "$*" >&2; exit 1; }',
        shell_function("env_file_value"),
        shell_function("set_env_file_value"),
        shell_function("ensure_default_model_selected"),
        "ensure_default_model_selected",
    ])

    subprocess.run(["bash", "-c", script], cwd=tmp_path, check=True)

    default = model_registry.for_tier("medium")
    lines = env_file.read_text().splitlines()
    assert f"ATLAS_MODEL_FILE={default.model_file}" in lines
    assert f"ATLAS_MODEL_NAME={default.name}" in lines
    assert f"ATLAS_GRAMMAR_MODE={default.grammar_mode}" in lines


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
