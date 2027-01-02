"""What the bootstrap does with the docker group, and what it says about Docker, the graphics card and its end state.

Each test that runs a step loads the real scripts. The commands that would change this machine are stand-ins,
which come first on the path. The stand-in for usermod writes its arguments to usermod.calls.
"""
import hashlib
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BOOTSTRAP = ROOT / "scripts" / "atlas-bootstrap.sh"
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"
SETUP = ROOT / "docs" / "guides" / "SETUP.md"


def stand_in(folder, name, body):
    (folder / name).write_text(f"#!/bin/bash\n{body}\n")
    (folder / name).chmod(0o755)


def run_step(folder, step, **settings):
    """Load both scripts without the last line, which starts the install. Then run one step for the user walker."""
    bootstrap = BOOTSTRAP.read_text().removesuffix('main "$@"\n')
    user = 'SUDO=""\nTARGET_USER=walker\nrun_as_target() { "$@"; }\n'
    return subprocess.run(["bash", "-c", f'{bootstrap}source "{STEPS}"\n{user}{step}\n'], cwd=folder,
                          env={"PATH": f"{folder}:/usr/bin:/bin", "HOME": str(folder), "TMPDIR": str(folder),
                               "ATLAS_BOOTSTRAP_NO_SUDO": "1", **settings},
                          capture_output=True, text=True, timeout=30)


def test_a_new_docker_adds_the_target_user_to_the_group_when_user_is_not_set(tmp_path):
    installer = "touch docker-installed\n"
    stand_in(tmp_path, "curl", f"printf '{installer}' > \"${{@: -1}}\"")
    stand_in(tmp_path, "docker", '[[ "$1" != info && -e docker-installed ]]')
    stand_in(tmp_path, "systemctl", "exit 0")
    stand_in(tmp_path, "id", "echo walker sudo")
    stand_in(tmp_path, "usermod", 'echo "$*" >> usermod.calls')
    installer_sha256 = hashlib.sha256(installer.encode()).hexdigest()

    done = run_step(tmp_path, f"DOCKER_INSTALL_SHA256={installer_sha256}\ninstall_docker")

    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "usermod.calls").read_text() == "-aG docker walker\n"
    assert "Added walker to the docker group." in done.stdout


def test_a_docker_that_is_already_there_adds_a_user_who_cannot_use_it(tmp_path):
    stand_in(tmp_path, "docker", '[[ "$1" != info ]]')
    stand_in(tmp_path, "id", "echo walker sudo")
    stand_in(tmp_path, "usermod", 'echo "$*" >> usermod.calls')

    done = run_step(tmp_path, "install_docker")

    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "usermod.calls").read_text() == "-aG docker walker\n"
    assert "Added walker to the docker group." in done.stdout


@pytest.mark.parametrize("groups, docker_info, step, settings", [
    pytest.param("walker docker", "exit 1", "install_docker", {}, id="already-in-the-group"),
    pytest.param("walker", "exit 0", "install_docker", {}, id="can-use-docker"),
    pytest.param("root", "exit 1", "TARGET_USER=root\ninstall_docker", {}, id="root"),
    pytest.param("walker", "exit 1", "install_docker", {"ATLAS_BOOTSTRAP_SKIP_DOCKER": "1"}, id="docker-step-skipped"),
])
def test_the_group_does_not_change_without_a_need(tmp_path, groups, docker_info, step, settings):
    stand_in(tmp_path, "docker", f'if [[ "$1" == info ]]; then {docker_info}; fi')
    stand_in(tmp_path, "id", f"echo {groups}")
    stand_in(tmp_path, "usermod", 'echo "$*" >> usermod.calls')

    done = run_step(tmp_path, step, **settings)

    assert done.returncode == 0, done.stdout + done.stderr
    assert not (tmp_path / "usermod.calls").exists()
    assert "to the docker group" not in done.stdout


def test_a_failed_group_change_gives_the_command_and_the_install_goes_on(tmp_path):
    stand_in(tmp_path, "docker", '[[ "$1" != info ]]')
    stand_in(tmp_path, "id", "echo walker sudo")
    stand_in(tmp_path, "usermod", "exit 1")

    done = run_step(tmp_path, "install_docker\necho 'the install goes on'")

    assert "Added walker" not in done.stdout
    assert "run: sudo usermod -aG docker walker" in done.stdout
    assert done.stdout.endswith("the install goes on\n")


def test_the_one_group_command_is_followed_by_the_root_level_warning():
    script = BOOTSTRAP.read_text().splitlines()

    (command,) = [number for number, line in enumerate(script) if "$SUDO usermod -aG docker" in line]
    warning = script[command + 1]

    assert 'log_warn "Added $TARGET_USER to the docker group.' in warning
    assert "The docker group grants root-level privileges." in warning
    assert "ATLAS_BOOTSTRAP_SKIP_DOCKER=1" in warning


def test_the_setup_guide_gives_the_root_level_warning_and_the_opt_out():
    guide = SETUP.read_text()

    assert "root-level privileges" in guide
    assert "ATLAS_BOOTSTRAP_SKIP_DOCKER=1" in guide


def test_without_a_graphics_card_only_the_stop_message_names_the_setting(tmp_path):
    # No command that finds a graphics card is on the path.
    step = 'PATH=/no-such-folder\ndetect_gpu\necho "the install goes on"'

    stopped = run_step(tmp_path, step)
    skipped = run_step(tmp_path, step, ATLAS_BOOTSTRAP_SKIP_GPU="1")

    assert stopped.returncode == 1
    assert "Re-run with ATLAS_BOOTSTRAP_SKIP_GPU=1" in stopped.stderr
    assert "the install goes on" in skipped.stdout
    assert "ATLAS_BOOTSTRAP_SKIP_GPU" not in skipped.stdout + skipped.stderr


def test_step_3_shows_a_skip_line_outside_the_rhel_family(tmp_path):
    done = run_step(tmp_path, "configure_rhel_extras", DISTRO_FAMILY="debian")

    assert done.returncode == 0, done.stdout + done.stderr
    assert "⊘ Step 3: RHEL-family extras" in done.stdout


def test_the_banner_says_ready_when_the_services_were_started(tmp_path):
    done = run_step(tmp_path, "print_ready_banner", ATLAS_INSTALL_DIR="/opt/atlas")

    assert "ATLAS is ready." in done.stdout
    assert "atlas-bootstrap.sh" not in done.stdout
    assert "log out and log in again" in done.stdout


def test_the_banner_gives_the_start_command_when_the_services_were_skipped(tmp_path):
    done = run_step(tmp_path, "print_ready_banner", ATLAS_INSTALL_DIR="/opt/atlas",
                    ATLAS_BOOTSTRAP_SKIP_COMPOSE="1", ATLAS_BOOTSTRAP_SKIP_DOCKER="1", ATLAS_BOOTSTRAP_SKIP_GPU="1")

    assert "ATLAS is ready" not in done.stdout
    assert "ATLAS is installed, but not started." in done.stdout
    # The next run keeps the choices about Docker and the graphics card.
    assert ("cd /opt/atlas && ATLAS_BOOTSTRAP_SKIP_DOCKER=1 ATLAS_BOOTSTRAP_SKIP_GPU=1 "
            "ATLAS_BOOTSTRAP_SKIP_COMPOSE=0 ./scripts/atlas-bootstrap.sh\n") in done.stdout
    assert "log out and log in again" in done.stdout
