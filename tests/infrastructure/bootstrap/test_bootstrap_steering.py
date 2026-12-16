"""The steering build runs as the user who owns the models folder, and reaches the GPU by the host's group numbers."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"
needs_getent = pytest.mark.skipif(shutil.which("getent") is None, reason="the bootstrap runs on Linux")


def shell_function(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", STEPS.read_text(), re.M | re.S).group()


def test_the_steering_build_runs_as_the_target_user():
    script = STEPS.read_text()
    start = script.index('docker run --rm "${gpu_run_args[@]}"')
    run = script[start:script.index("--entrypoint llama-cvector-generator")]

    assert '--user "$(id -u "$TARGET_USER"):$(id -g "$TARGET_USER")"' in run


def run_steering_build(folder: Path, generator_exit: int) -> subprocess.CompletedProcess[str]:
    script = r"""
set -euo pipefail
source "$1"
generator_exit=$2
ATLAS_INSTALL_DIR=$PWD
ATLAS_RUN_DIR=$PWD
GPU_VENDOR=nvidia
DOCKER_PREFIX=""
TARGET_USER=$(id -un)
calibration=services/geometric-lens/asa_calibration
mkdir -p "$calibration" models
touch "$calibration"/{generate_pairs,build_cvector_prompts}.py
echo '{}' > "$calibration/contrast_pairs.jsonl"

log_step() { :; }
log_info() { :; }
log_ok() { :; }
log_skip() { :; }
log_warn() { echo "warning: $*"; }
compose_files_args() { :; }
run_as_target() {
    echo positive > models/_asa_positive.txt
    echo negative > models/_asa_negative.txt
}
docker() {
    echo "$*" >> docker.log
    if [[ $1 == run ]]; then
        echo "generator output" > models/_ast_edit_steering.new.gguf
        return "$generator_exit"
    fi
}
build_asa_steering_vector
"""
    return subprocess.run(
        ["bash", "-c", script, "bash", STEPS, str(generator_exit)],
        cwd=folder, env={"PYTHONPATH": str(ROOT)}, capture_output=True, text=True,
    )


def test_the_build_installs_the_vector_and_its_model_name(tmp_path: Path):
    (tmp_path / ".env").write_text(
        "ATLAS_MODELS_DIR=./models # my disk\nATLAS_MODEL_FILE=old.gguf\n"
        "ATLAS_MODEL_FILE=weights.gguf\nATLAS_MODEL_NAME=test-model\n")
    models = tmp_path / "models"

    done = run_steering_build(tmp_path, generator_exit=0)

    assert done.returncode == 0, done.stderr
    assert (models / "ast_edit_steering.gguf").read_text() == "generator output\n"
    assert (models / "ast_edit_steering.gguf.model").read_text() == "test-model\n"
    assert not (models / "_asa_positive.txt").exists()
    assert not (models / "_asa_negative.txt").exists()
    calls = (tmp_path / "docker.log").read_text()
    assert calls.index("run --rm ") < calls.index("compose start llama-server\n")
    assert f"-v {models}:/models:rw " in calls
    assert "-m /models/weights.gguf " in calls


def test_the_build_discards_partial_output_and_warns_when_the_generator_fails(tmp_path: Path):
    (tmp_path / ".env").write_text("ATLAS_MODEL_FILE=weights.gguf\n")
    models = tmp_path / "models"

    done = run_steering_build(tmp_path, generator_exit=3)

    assert done.returncode == 0, done.stderr
    assert "warning: Local ASA build failed (exit 3)" in done.stdout
    assert not (models / "ast_edit_steering.gguf").exists()
    assert not (models / "_ast_edit_steering.new.gguf").exists()
    assert not (models / "_asa_positive.txt").exists()
    assert not (models / "_asa_negative.txt").exists()
    calls = (tmp_path / "docker.log").read_text()
    assert calls.index("run --rm ") < calls.index("compose start llama-server\n")


@needs_getent
def test_host_gid_gives_the_number_or_else_the_name():
    done = subprocess.run(["bash", "-c", f"{shell_function('host_gid')}\nhost_gid root; host_gid no-such-group"],
                          capture_output=True, text=True)

    assert done.stdout.split() == ["0", "no-such-group"]


def persist_backend(folder):
    functions = "\n".join(shell_function(name) for name in (
        "env_file_value", "set_env_file_value", "host_gid", "persist_backend_selection"))
    subprocess.run(["bash", "-c", f"TARGET_USER=root\nGPU_VENDOR=amd\nlog_ok() {{ :; }}\n{functions}\npersist_backend_selection"],
                   cwd=folder, env={**os.environ, "PYTHONPATH": str(ROOT)}, check=True)


@needs_getent
@pytest.mark.parametrize("value", ["rocm", '"rocm"', "rocm # my card"])
def test_an_env_that_already_names_a_backend_gets_the_numbers_and_keeps_its_account(tmp_path, value):
    (tmp_path / ".env").write_text(f"ATLAS_BACKEND={value}\n")

    persist_backend(tmp_path)

    body = (tmp_path / ".env").read_text()
    assert "ATLAS_VIDEO_GID=" in body
    assert "ATLAS_RENDER_GID=" in body
    assert "ATLAS_LLAMA_USER" not in body


@needs_getent
def test_a_first_bootstrap_records_the_backend_and_the_account(tmp_path):
    (tmp_path / ".env").write_text("")

    persist_backend(tmp_path)

    body = (tmp_path / ".env").read_text()
    assert "ATLAS_BACKEND=rocm" in body
    assert "ATLAS_VIDEO_GID=" in body
    assert "ATLAS_LLAMA_USER=0:0" in body


def test_the_prompt_builder_gets_the_token_file_of_the_install(tmp_path: Path):
    script = r"""
set -euo pipefail
source "$1"
SERVICE_TOKEN_FILE=keys/service-token
ATLAS_RUN_DIR=$PWD
asa=services/geometric-lens/asa_calibration
mkdir -p "$asa" models
echo '{}' > "$asa/contrast_pairs.jsonl"
log_info() { :; }
run_as_target() {
    echo "$*" >> calls.log
    echo positive > models/_asa_positive.txt
    echo negative > models/_asa_negative.txt
}
make_asa_prompt_files "$asa" models
"""
    subprocess.run(["bash", "-c", script, "bash", str(STEPS)], cwd=tmp_path, env={}, check=True,
                   capture_output=True, text=True)

    calls = (tmp_path / "calls.log").read_text()
    assert "env ATLAS_SERVICE_TOKEN_FILE=keys/service-token python3" in calls
