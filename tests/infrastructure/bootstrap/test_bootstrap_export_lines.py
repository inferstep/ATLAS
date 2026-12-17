"""The installer keeps the settings that the user wrote in .env."""
import os
import shutil
import subprocess

import pytest

from tests.infrastructure.bootstrap.test_bootstrap_download_retry import LOGS, function

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="the bootstrap script is a bash script")


def run_ensure_repo_and_env(folder, release=""):
    script = (
        LOGS
        + "log_step() { :; }\nload_checkout_steps() { :; }\n"
        + function("prepare_env_file")
        + function("ensure_repo_and_env")
        + "ensure_repo_and_env\n"
    )
    subprocess.run(
        ["bash", "-euo", "pipefail", "-c", script], cwd=folder, check=True, capture_output=True, text=True,
        env={"PATH": os.environ["PATH"], "TARGET_UID": str(os.getuid()), "ATLAS_BOOTSTRAP_REF": release})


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
        "export ATLAS_IMAGE_TAG=dev\n"
        "export PARALLEL_SLOTS=4\n"
        "export MY_VAR=1\n")

    run_ensure_repo_and_env(tmp_path, release="v4.0.0")

    assert (tmp_path / ".env").read_text() == (
        "# export ATLAS_PARALLEL_SLOTS=4\n"
        "ATLAS_MODELS_DIR=/data/models\n"
        "ATLAS_MODEL_FILE=mine.gguf\n"
        "ATLAS_MODEL_NAME=mine\n"
        "ATLAS_CTX_SIZE=32768\n"
        "ATLAS_IMAGE_TAG=dev\n"
        "PARALLEL_SLOTS=4\n"
        "export MY_VAR=1\n"
        "COMPOSE_PROFILES=reference-client\n")


def test_export_inside_a_quoted_multi_line_value_stays(tmp_path):
    (tmp_path / "docker-compose.yml").touch()
    (tmp_path / "services" / "proxy").mkdir(parents=True)
    (tmp_path / ".env.example").write_text("ATLAS_MODELS_DIR=./models\nATLAS_MODEL_FILE=\n")
    env_text = (
        "ATLAS_MODELS_DIR=/data/models\n"
        "ATLAS_MODEL_FILE='first line\n"
        "export MY_VAR=1\n"
        "last line'\n"
        'ESCAPED_QUOTES="a \\"word\\"\n'
        "export MY_VAR=1\n"
        'last line"\n'
        "SPACE_BEFORE_QUOTE= 'first line\n"
        "export MY_VAR=1\n"
        "last line'\n"
        "export ATLAS_CTX_SIZE=32768\n")
    (tmp_path / ".env").write_text(env_text)

    run_ensure_repo_and_env(tmp_path)

    assert (tmp_path / ".env").read_text() == (
        "ATLAS_MODELS_DIR=/data/models\n"
        "ATLAS_MODEL_FILE='first line\n"
        "export MY_VAR=1\n"
        "last line'\n"
        'ESCAPED_QUOTES="a \\"word\\"\n'
        "export MY_VAR=1\n"
        'last line"\n'
        "SPACE_BEFORE_QUOTE= 'first line\n"
        "export MY_VAR=1\n"
        "last line'\n"
        "ATLAS_CTX_SIZE=32768\n")


def test_last_setting_without_a_line_end_stays(tmp_path):
    (tmp_path / "docker-compose.yml").touch()
    (tmp_path / "services" / "proxy").mkdir(parents=True)
    (tmp_path / ".env.example").write_text("ATLAS_CTX_SIZE=65536\nCOMPOSE_PROFILES=reference-client\n")
    (tmp_path / ".env").write_text("ATLAS_CTX_SIZE=32768")

    run_ensure_repo_and_env(tmp_path, release="v4.0.0")

    assert (tmp_path / ".env").read_text() == (
        "ATLAS_CTX_SIZE=32768\n"
        "COMPOSE_PROFILES=reference-client\n"
        "ATLAS_IMAGE_TAG=4.0.0\n")


def test_env_that_needs_no_change_is_not_written_into_a_read_only_folder(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root can write into a read-only folder, so the case cannot fail")
    (tmp_path / "docker-compose.yml").touch()
    (tmp_path / "services" / "proxy").mkdir(parents=True)
    (tmp_path / ".env.example").write_text("ATLAS_MODELS_DIR=./models\nATLAS_MODEL_FILE=\n")
    settings_folder = tmp_path / "settings"
    settings_folder.mkdir()
    settings = settings_folder / "atlas.env"
    settings.write_text("ATLAS_MODELS_DIR=/data/models\nATLAS_MODEL_FILE=mine.gguf\n")
    (tmp_path / ".env").symlink_to(settings)

    settings_folder.chmod(0o555)
    try:
        run_ensure_repo_and_env(tmp_path)
    finally:
        settings_folder.chmod(0o755)

    assert settings.read_text() == "ATLAS_MODELS_DIR=/data/models\nATLAS_MODEL_FILE=mine.gguf\n"
