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
size_engine_for_gpu() { echo "size the engine" >> commands; }
DOCKER_PREFIX=""
GPU_VENDOR=nvidia
ATLAS_RUN_DIR=.
docker() {
    echo "$*" >> commands
    case "$*" in
        *"--profile * config --services") printf '%s\\n' llama-server sandbox atlas-proxy atlas-endpoint ;;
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
    commands = commands_of_start_compose(tmp_path, "llama-server atlas-endpoint")

    assert commands == [
        "size the engine",
        "compose pull",
        "compose --profile * config --services",
        "compose config --services",
        "compose rm --stop --force atlas-proxy sandbox",
        "compose up -d --remove-orphans",
    ]


def test_nothing_is_removed_when_each_service_is_selected(tmp_path):
    commands = commands_of_start_compose(
        tmp_path, "llama-server sandbox atlas-proxy atlas-endpoint")

    assert commands == [
        "size the engine",
        "compose pull",
        "compose --profile * config --services",
        "compose config --services",
        "compose up -d --remove-orphans",
    ]


# The helpers of the install script that wait_for_healthy calls; the script gets DIM and NC from atlas-bootstrap.sh.
WAIT_STUBS = """log_step() { :; }
log_info() { :; }
log_ok() { echo "$*"; }
log_err() { echo "$*" >&2; }
log_skip() { :; }
sleep() { :; }
compose_files_args() { :; }
DOCKER_PREFIX=""
DIM=""
NC=""
"""


def wait_for_healthy_of(fake_docker):
    wait = re.search(r"^wait_for_healthy\(\) \{.*?^\}", STEPS.read_text(), re.M | re.S).group()
    script = f"{WAIT_STUBS}{fake_docker}\n{wait}\nwait_for_healthy"
    result = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    return result.returncode, result.stdout + result.stderr


def test_the_wait_ends_healthy_for_the_services_that_compose_lists():
    status, output = wait_for_healthy_of("""docker() {
    case "$*" in
        *"config --services") printf '%s\\n' llama-server geometric-lens v3-service atlas-endpoint scratch-sandbox ;;
        *" ps "*) printf '%s running healthy\\n' llama-server geometric-lens v3-service atlas-endpoint scratch-sandbox ;;
    esac
}""")

    assert status == 0
    assert "All 5 services healthy" in output


def test_the_wait_fails_when_compose_lists_no_service():
    status, output = wait_for_healthy_of("docker() { :; }")

    assert status != 0
    assert "healthy after" not in output
