"""Black-box checks for the macOS Bash 3.2 launcher."""

import os
import pathlib
import shutil
import subprocess

import pytest


ROOT = pathlib.Path(__file__).resolve().parents[3]
LAUNCHER = ROOT / "scripts" / "install" / "atlas-llama-macos.sh"


def test_launcher_accepts_disabled_asa_on_macos_bash(tmp_path):
    prefix = tmp_path / "native"
    bin_dir = prefix / "bin"
    bin_dir.mkdir(parents=True)
    binary = bin_dir / "llama-server-metal"
    binary.write_text("#!/bin/bash\nprintf '%s\\n' \"$@\"\n")
    binary.chmod(0o755)
    model = tmp_path / "fixture.gguf"
    model.write_bytes(b"GGUF")

    env = os.environ.copy()
    env.update({
        "ATLAS_MACOS_PREFIX": str(prefix),
        "ATLAS_MODELS_DIR": str(tmp_path),
        "ATLAS_MODEL_FILE": model.name,
        "ATLAS_MODEL_NAME": "fixture-model",
        "ATLAS_CONTROL_VECTOR": str(tmp_path / "missing-vector.gguf"),
        "ATLAS_CTX_SIZE": "4096",
        "ATLAS_PARALLEL_SLOTS": "2",
        "PARALLEL_SLOTS": "9",  # each older name loses to its ATLAS_ name
        "ATLAS_KV_TYPE_K": "q8_0",
        "KV_CACHE_TYPE_K": "f16",
        "ATLAS_KV_TYPE_V": "q4_0",
        "KV_CACHE_TYPE_V": "f16",
        "ATLAS_BATCH": "512",
        "ATLAS_UBATCH": "256",
        # The launcher keeps its slots in $TMPDIR/atlas-slots.
        "TMPDIR": str(tmp_path),
    })
    result = subprocess.run(
        ["/bin/bash", str(LAUNCHER)],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
    )

    assert result.returncode == 0, result.stderr
    assert "ASA steering:         disabled" in result.stdout
    assert "Parallel slots:       2" in result.stdout
    assert "KV cache K / V:       q8_0 / q4_0" in result.stdout
    assert "Batch / micro-batch:  256 / 256" in result.stdout  # 512 capped
    assert "--control-vector-scaled" not in result.stdout


def test_launcher_leaves_steering_off_when_no_vector_is_set(tmp_path):
    prefix = tmp_path / "native"
    bin_dir = prefix / "bin"
    bin_dir.mkdir(parents=True)
    binary = bin_dir / "llama-server-metal"
    binary.write_text("#!/bin/bash\nprintf '%s\\n' \"$@\"\n")
    binary.chmod(0o755)
    (tmp_path / "fixture.gguf").write_bytes(b"GGUF")
    # A vector with a matching marker at the old default place.
    (tmp_path / "ast_edit_steering.gguf").write_bytes(b"GGUF")
    (tmp_path / "ast_edit_steering.gguf.model").write_text("fixture-model\n")

    env = os.environ.copy()
    env.pop("ATLAS_CONTROL_VECTOR", None)
    env.update({
        "ATLAS_MACOS_PREFIX": str(prefix),
        "ATLAS_MODELS_DIR": str(tmp_path),
        "ATLAS_MODEL_FILE": "fixture.gguf",
        "ATLAS_MODEL_NAME": "fixture-model",
        "TMPDIR": str(tmp_path),
    })
    result = subprocess.run(
        ["/bin/bash", str(LAUNCHER)],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
    )

    assert result.returncode == 0, result.stderr
    assert "ASA steering:         off" in result.stdout
    assert "--control-vector-scaled" not in result.stdout
    assert "--control-vector-layer-range" not in result.stdout


def test_launcher_applies_a_set_vector_with_a_matching_marker(tmp_path):
    prefix = tmp_path / "native"
    bin_dir = prefix / "bin"
    bin_dir.mkdir(parents=True)
    binary = bin_dir / "llama-server-metal"
    binary.write_text("#!/bin/bash\nprintf '%s\\n' \"$@\"\n")
    binary.chmod(0o755)
    (tmp_path / "fixture.gguf").write_bytes(b"GGUF")
    vector = tmp_path / "ast_edit_steering.gguf"
    vector.write_bytes(b"GGUF")
    (tmp_path / "ast_edit_steering.gguf.model").write_text("fixture-model\n")

    env = os.environ.copy()
    env.update({
        "ATLAS_MACOS_PREFIX": str(prefix),
        "ATLAS_MODELS_DIR": str(tmp_path),
        "ATLAS_MODEL_FILE": "fixture.gguf",
        "ATLAS_MODEL_NAME": "fixture-model",
        # The container path: the launcher maps /models/ to ATLAS_MODELS_DIR.
        "ATLAS_CONTROL_VECTOR": "/models/ast_edit_steering.gguf",
        "TMPDIR": str(tmp_path),
    })
    result = subprocess.run(
        ["/bin/bash", str(LAUNCHER)],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
    )

    assert result.returncode == 0, result.stderr
    # The stand-in server prints one argument on each line.
    assert f"--control-vector-scaled\n{vector}:0.5\n" in result.stdout


@pytest.mark.parametrize(
    ("setting", "folder"),
    [
        ("", "atlas/secrets"),
        ("ATLAS_SECRETS_DIR=./keys", "atlas/./keys"),
        ("ATLAS_SECRETS_DIR=~/keys", "home/keys"),
        ("ATLAS_SECRETS_DIR=$HOME/keys", "home/keys"),
        ('ATLAS_SECRETS_DIR="${HOME}/keys"', "home/keys"),
        ("ATLAS_SECRETS_DIR='$HOME/keys'", "atlas/$HOME/keys"),
        ("ATLAS_SECRETS_DIR=./keys # note", "atlas/./keys"),
        ('ATLAS_SECRETS_DIR="./my # keys"', "atlas/./my # keys"),
        ("ATLAS_SECRETS_DIR=./old\nATLAS_SECRETS_DIR=./keys", "atlas/./keys"),
    ],
    ids=["no-setting", "relative", "home", "variable", "quoted-variable", "single-quoted-variable",
         "comment", "hash-between-quotes", "last-line-wins"],
)
def test_launcher_gives_the_engine_the_token_file_of_the_key_folder(tmp_path, setting, folder):
    root = tmp_path / "atlas"
    launcher = root / "scripts" / "install" / LAUNCHER.name
    launcher.parent.mkdir(parents=True)
    shutil.copy(LAUNCHER, launcher)
    (root / "atlas").symlink_to(ROOT / "atlas")  # the launcher reads .env with atlas/compose.py
    (root / "models").mkdir()
    (root / "models" / "fixture.gguf").write_bytes(b"GGUF")
    (root / ".env").write_text(f"ATLAS_MODEL_FILE=fixture.gguf\n{setting}\n")
    token = f"{tmp_path}/{folder}/service-token"
    pathlib.Path(token).parent.mkdir(parents=True)
    pathlib.Path(token).write_text("fixture-token\n")
    binary = tmp_path / "home" / ".atlas" / "macos" / "bin" / "llama-server-metal"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/bash\nprintf '%s\\n' \"$@\"\n")
    binary.chmod(0o755)

    # Only these variables: a setting in the shell of the developer would win over .env.
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "TMPDIR": str(tmp_path)}
    result = subprocess.run(["/bin/bash", str(launcher)], env=env, capture_output=True, text=True, timeout=10)

    assert result.returncode == 0, result.stderr
    assert f"--api-key-file\n{token}\n" in result.stdout


@pytest.mark.parametrize("setting", ["~/models", "$HOME/models"])
def test_launcher_finds_the_model_in_the_home_folder(tmp_path, setting):
    root = tmp_path / "atlas"
    launcher = root / "scripts" / "install" / LAUNCHER.name
    launcher.parent.mkdir(parents=True)
    shutil.copy(LAUNCHER, launcher)
    (root / "atlas").symlink_to(ROOT / "atlas")  # the launcher reads .env with atlas/compose.py
    (root / ".env").write_text(f"ATLAS_MODEL_FILE=fixture.gguf\nATLAS_MODELS_DIR={setting}\n")
    home = tmp_path / "home"
    (home / "models").mkdir(parents=True)
    (home / "models" / "fixture.gguf").write_bytes(b"GGUF")
    binary = home / ".atlas" / "macos" / "bin" / "llama-server-metal"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/bash\nprintf '%s\\n' \"$@\"\n")
    binary.chmod(0o755)

    env = {"PATH": os.environ["PATH"], "HOME": str(home), "TMPDIR": str(tmp_path)}
    result = subprocess.run(["/bin/bash", str(launcher)], env=env, capture_output=True, text=True, timeout=10)

    assert result.returncode == 0, result.stderr
    assert f"\n{home}/models/fixture.gguf\n" in result.stdout
