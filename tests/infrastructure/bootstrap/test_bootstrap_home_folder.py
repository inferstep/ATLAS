"""The installer writes the home folder of the user into .env, so Compose, run as root, mounts the same folder."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"


def test_configure_checkout_writes_the_home_folder_into_env(tmp_path: Path):
    (tmp_path / ".env").write_text(
        "ATLAS_MODELS_DIR=~/models\n"
        'ATLAS_LENS_MODELS="$HOME/lens"\n'
        "ATLAS_PROJECT_DIR='${HOME}/code'\n"
        "ATLAS_SECRETS_DIR=./~/keys\n"
        "# ATLAS_MACOS_PREFIX=~/.atlas/macos\n"
    )
    script = r"""
set -euo pipefail
source "$1"
target_home_dir() { echo /home/person; }
migrate_legacy_ghcr_owner() { :; }
ensure_default_model_selected() { :; }
persist_backend_selection() { :; }
ensure_service_token() { :; }
install_atlas_cli() { :; }
configure_checkout
"""
    subprocess.run(["bash", "-c", script, "bash", str(STEPS)], cwd=tmp_path, check=True,
                   capture_output=True, text=True)

    assert (tmp_path / ".env").read_text() == (
        "ATLAS_MODELS_DIR=/home/person/models\n"
        'ATLAS_LENS_MODELS="/home/person/lens"\n'
        "ATLAS_PROJECT_DIR='/home/person/code'\n"
        "ATLAS_SECRETS_DIR=./~/keys\n"
        "# ATLAS_MACOS_PREFIX=~/.atlas/macos\n"
    )
