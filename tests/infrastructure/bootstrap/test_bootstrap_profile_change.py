"""The one-command install removes the containers of the profile that .env does not select, then starts ATLAS."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"

# A docker that writes each command to the file "commands" and answers the two service lists.
STUBS = """log_step() { :; }
log_info() { :; }
log_ok() { :; }
log_err() { echo "$*" >&2; }
die() { echo "$*" >&2; exit 1; }
compose_files_args() { :; }
DOCKER_PREFIX=""
GPU_VENDOR=nvidia
ATLAS_RUN_DIR=.
docker() {
    echo "$*" >> commands
    case "$*" in
        *"--profile * config --services") printf '%s\\n' llama-server sandbox atlas-proxy atlas-endpoint scratch-sandbox ;;
        *"config --services") printf '%s\\n' $SELECTED_SERVICES ;;
    esac
}
"""


def commands_of_start_compose(folder, selected_services):
    start_compose = re.search(r"^start_compose\(\) \{.*?^\}", STEPS.read_text(), re.M | re.S).group()
    script = f"set -euo pipefail\nSELECTED_SERVICES='{selected_services}'\n{STUBS}{start_compose}\nstart_compose"
    subprocess.run(["bash", "-c", script], cwd=folder, capture_output=True, text=True, check=True)
    return (folder / "commands").read_text().splitlines()


def test_the_containers_of_the_profile_that_is_not_selected_are_removed_before_the_start(tmp_path):
    commands = commands_of_start_compose(tmp_path, "llama-server atlas-endpoint scratch-sandbox")

    assert commands == [
        "compose pull",
        "compose --profile * config --services",
        "compose config --services",
        "compose rm --stop --force atlas-proxy sandbox",
        "compose up -d --remove-orphans",
    ]


def test_nothing_is_removed_when_each_service_is_selected(tmp_path):
    commands = commands_of_start_compose(
        tmp_path, "llama-server sandbox atlas-proxy atlas-endpoint scratch-sandbox")

    assert commands == [
        "compose pull",
        "compose --profile * config --services",
        "compose config --services",
        "compose up -d --remove-orphans",
    ]
