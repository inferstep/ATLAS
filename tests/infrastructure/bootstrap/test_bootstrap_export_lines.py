"""The installer keeps a setting that the user wrote with `export` in front of it in .env."""
import os
import shutil
import subprocess

import pytest

from tests.infrastructure.bootstrap.test_bootstrap_download_retry import LOGS, function

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="the bootstrap script is a bash script")


def test_settings_with_export_in_front_stay(tmp_path):
    (tmp_path / "docker-compose.yml").touch()
    (tmp_path / "services" / "proxy").mkdir(parents=True)
    (tmp_path / ".env.example").write_text(
        "ATLAS_MODELS_DIR=./models\nATLAS_MODEL_FILE=\nATLAS_MODEL_NAME=\n"
        "ATLAS_CTX_SIZE=65536\nCOMPOSE_PROFILES=reference-client\n")
    (tmp_path / ".env").write_text(
        "# export ATLAS_PARALLEL_SLOTS=4\n"
        "export ATLAS_MODELS_DIR=/data/models\n"
        "export ATLAS_MODEL_FILE=mine.gguf\n"
        "  export ATLAS_MODEL_NAME=mine\n"
        "export ATLAS_CTX_SIZE=32768\n"
        "export ATLAS_IMAGE_TAG=dev\n")
    script = (
        LOGS
        + "log_step() { :; }\nload_checkout_steps() { :; }\n"
        + function("ensure_repo_and_env")
        + "ensure_repo_and_env\n"
    )

    subprocess.run(
        ["bash", "-euo", "pipefail", "-c", script], cwd=tmp_path, check=True, capture_output=True, text=True,
        env={"PATH": os.environ["PATH"], "TARGET_UID": str(os.getuid()), "ATLAS_BOOTSTRAP_REF": "v4.0.0"})

    assert (tmp_path / ".env").read_text() == (
        "# export ATLAS_PARALLEL_SLOTS=4\n"
        "ATLAS_MODELS_DIR=/data/models\n"
        "ATLAS_MODEL_FILE=mine.gguf\n"
        "ATLAS_MODEL_NAME=mine\n"
        "ATLAS_CTX_SIZE=32768\n"
        "ATLAS_IMAGE_TAG=dev\n"
        "COMPOSE_PROFILES=reference-client\n")
