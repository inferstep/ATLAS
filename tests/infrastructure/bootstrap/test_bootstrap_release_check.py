"""The first install checks the signatures of the release images before it touches the checkout.

Each test runs the complete script. `cosign`, `git`, `docker` and `curl` are
stand-ins, so no run reaches the network or installs anything.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

from atlas.commands import upgrade

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "atlas-bootstrap.sh"
IMAGES = ["atlas-proxy", "atlas-v3", "atlas-llama", "atlas-llama-vulkan"]
PASSES = 'printf "%s\\n" "$*" >> "$CALLS/cosign"\n'
FAILS = PASSES + 'echo "Error: no matching signatures" >&2\nexit 1\n'
SKIPS = {f"ATLAS_BOOTSTRAP_SKIP_{step}": "1" for step in ("DOCKER", "GPU", "MODELS", "COMPOSE")}

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="the bootstrap script is a bash script")


def run_script(folder, cosign, **settings):
    """The complete script, with the stand-ins first on a PATH that has no real cosign."""
    bin_dir = folder / "bin"
    bin_dir.mkdir()
    (folder / "install" / ".git").mkdir(parents=True)
    # Each stand-in records its calls. The run of a passing case stops in the checkout,
    # because the empty install folder has no checkout steps.
    stand_ins = {"git": 'echo "$*" >> "$CALLS/git"\n', "docker": "exit 0\n", "curl": "exit 1\n"}
    if cosign is not None:
        stand_ins["cosign"] = cosign
    for name, body in stand_ins.items():
        (bin_dir / name).write_text("#!/bin/sh\n" + body)
        (bin_dir / name).chmod(0o755)
    # The system commands that the script needs, and no other command of this machine.
    for name in ("bash", "cat", "date", "grep", "id", "mktemp", "rm", "rmdir", "stat", "timeout", "uname"):
        (bin_dir / name).symlink_to(shutil.which(name))
    env = {
        "PATH": str(bin_dir),
        "HOME": str(folder),
        "TMPDIR": str(folder),
        "CALLS": str(folder),
        "ATLAS_INSTALL_DIR": str(folder / "install"),
        "ATLAS_BOOTSTRAP_NO_SUDO": "1",
        **SKIPS,
        **settings,
    }
    return subprocess.run(["bash", str(SCRIPT)], cwd=folder, env=env, capture_output=True, text=True, timeout=30)


def calls(folder, name):
    recorded = folder / name
    return recorded.read_text().splitlines() if recorded.exists() else []


def test_a_failed_check_stops_the_install_before_git_runs(tmp_path):
    done = run_script(tmp_path, FAILS, ATLAS_BOOTSTRAP_REF="v4.0.0")

    assert done.returncode == 1, done.stdout + done.stderr
    assert calls(tmp_path, "git") == []
    assert "ghcr.io/inferstep/atlas-proxy:4.0.0" in done.stderr
    assert "ATLAS_UPGRADE_SKIP_VERIFY=1" in done.stderr


def test_a_passed_check_asks_for_the_four_images_and_the_install_goes_on(tmp_path):
    done = run_script(tmp_path, PASSES, ATLAS_BOOTSTRAP_REF="v4.0.0")

    assert [call.split()[-1] for call in calls(tmp_path, "cosign")] == [
        f"ghcr.io/inferstep/{image}:4.0.0" for image in IMAGES]
    assert calls(tmp_path, "git") != [], done.stdout + done.stderr
    assert "image signatures of v4.0.0" in done.stdout


def test_the_check_asks_for_the_identity_and_the_issuer_of_atlas_upgrade(tmp_path):
    run_script(tmp_path, PASSES, ATLAS_BOOTSTRAP_REF="v4.0.0")

    first_call = calls(tmp_path, "cosign")[0].split()
    assert first_call[:-1] == [
        "verify",
        "--certificate-identity-regexp", upgrade._cosign_identity("inferstep"),
        "--certificate-oidc-issuer", upgrade._COSIGN_ISSUER,
    ]


@pytest.mark.parametrize("cosign, settings, reason", [
    pytest.param(None, {}, "cosign is not installed", id="no-cosign"),
    pytest.param(None, {"ATLAS_UPGRADE_SKIP_VERIFY": "1"}, "ATLAS_UPGRADE_SKIP_VERIFY=1", id="no-cosign-and-skip"),
    pytest.param(FAILS, {"ATLAS_UPGRADE_SKIP_VERIFY": "1"}, "ATLAS_UPGRADE_SKIP_VERIFY=1", id="skip-with-cosign"),
])
def test_without_a_check_the_output_says_so_and_the_install_goes_on(tmp_path, cosign, settings, reason):
    done = run_script(tmp_path, cosign, ATLAS_BOOTSTRAP_REF="v4.0.0", **settings)

    assert f"The image signatures of v4.0.0 are not checked: {reason}" in done.stdout
    assert "✓ The image signatures" not in done.stdout
    assert calls(tmp_path, "cosign") == []
    assert calls(tmp_path, "git") != [], done.stdout + done.stderr


@pytest.mark.parametrize("ref, followed", [
    pytest.param("", "the newest commit of main", id="no-ref"),
    pytest.param("dev", "dev", id="branch"),
    pytest.param("c4504a69", "c4504a69", id="commit"),
])
def test_without_a_release_the_first_lines_say_that_nothing_checks_the_install(tmp_path, ref, followed):
    done = run_script(tmp_path, FAILS, ATLAS_BOOTSTRAP_REF=ref)

    first_lines = done.stdout.split("Supported distributions")[0]
    assert "No release is selected, so nothing checks this install." in first_lines
    assert f"A new install follows {followed} and the image tag latest." in first_lines
    assert calls(tmp_path, "cosign") == []
