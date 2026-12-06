"""The two install scripts take HTTPS only, and they check each installer before it runs.

scripts/install/install.sh runs as root. scripts/atlas-bootstrap.sh runs its
system steps as root, with sudo when a normal user starts it. One test
reads both scripts and the bootstrap's checkout steps. The others run a function in bash, with
stand-ins for curl, sudo and the other commands that the function looks up.
So nothing is downloaded, installed or unpacked, and each run has a time limit.
"""
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.infrastructure.bootstrap.test_bootstrap_download_retry import LOGS, function, setting

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = [
    ROOT / "scripts" / "atlas-bootstrap.sh",
    ROOT / "scripts" / "install" / "install.sh",
    ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh",
]
PINS = ["CURL_NOT_A_NETWORK_ERROR", "DOCKER_INSTALL_COMMIT", "DOCKER_INSTALL_SHA256", "GO_VERSION", "GO_SHA256_AMD64",
        "GO_SHA256_ARM64", "EPEL9_RELEASE_URL", "EPEL9_RELEASE_SHA256", "NVIDIA_TOOLKIT_KEY_SHA256",
        "NVIDIA_TOOLKIT_LIST_SHA256", "NVIDIA_TOOLKIT_REPO_SHA256", "NVIDIA_CUDA_RHEL9_REPO_SHA256",
        "NVIDIA_CUDA_RHEL10_REPO_SHA256", "EPEL10_RELEASE_URL", "EPEL10_RELEASE_SHA256"]
DOWNLOADED = "the downloaded file\n"
DOWNLOADED_SHA256 = hashlib.sha256(DOWNLOADED.encode()).hexdigest()
pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="the bootstrap script is a bash script")


def curl_commands(path):
    """Each command of a script that runs curl, with its continued lines joined into one line."""
    text = path.read_text(encoding="utf-8").replace("\\\n", " ")
    code = [line.strip() for line in text.splitlines() if not line.lstrip().startswith("#")]
    # `command -v curl &>/dev/null` and `install -y curl` only name curl: no word other than `&>` follows it.
    return [line for line in code if re.search(r"\bcurl\s+[^&\s]", line)]


@pytest.mark.parametrize("path", SCRIPTS, ids=lambda path: path.name)
def test_every_curl_forces_https_and_no_download_goes_into_a_shell(path):
    commands = curl_commands(path)
    assert commands, f"no curl command was found in {path.name}, so this test reads the script wrongly"
    # `--proto '=https'` stops curl from following a redirect to plain HTTP.
    assert [command for command in commands if "--proto '=https' --tlsv1.2" not in command] == []
    assert [command for command in commands if re.search(r"\|\s*(\$SUDO\s+|sudo\s+)?(ba)?sh\b", command)] == []


def stand_in(folder, name, text):
    path = folder / name
    path.write_text("#!/bin/bash\n" + text, encoding="utf-8")
    path.chmod(0o755)


def curl_stand_in(folder, served=DOWNLOADED, status=0):
    """Serve the file named by the URL when present, or the default response."""
    (folder / "served.txt").write_text(served, encoding="utf-8")
    stand_in(folder, "curl", 'echo "$*" >> curl.calls\n'
                             'payload=served.txt\n'
                             'while [ $# -gt 0 ]; do\n'
                             '  case "$1" in\n'
                             '    -o) output=$2; shift ;;\n'
                             '    https://*) if [[ -f "${1##*/}" ]]; then payload=${1##*/}; fi ;;\n'
                             '  esac\n'
                             '  shift\n'
                             'done\n'
                             'cp "$payload" "$output" || exit 1\n'
                             f'exit {status}\n')


def run(folder, body, **settings):
    """Record each sudo command. FAIL_SUDO_CALL makes the matching command fail."""
    (folder / "run").mkdir()
    script = ("set -euo pipefail\n" + LOGS + 'log_step() { echo "STEP $*"; }\n' + 'die() { echo "DIE $*"; exit 1; }\n'
              + f'sudo_stand_in() {{\n  echo "$*" >> "{folder}/sudo.calls"\n'
              + '  [[ "$*" != "${FAIL_SUDO_CALL:-}" ]]\n}\nSUDO=sudo_stand_in\n'
              + "".join(setting(name) for name in PINS) + function("retry_download")
              + function("download_checked_file") + body)
    env = {"PATH": f"{folder}:/usr/bin:/bin", "ATLAS_RUN_DIR": str(folder / "run"), "ATLAS_DOWNLOAD_WAIT_SECONDS": "0",
           **settings}
    return subprocess.run(["bash", "-c", script], cwd=folder, env=env, capture_output=True, text=True, timeout=20)


def test_a_docker_installer_that_does_not_match_its_sha256_does_not_run(tmp_path):
    # docker is on the path but has no compose plugin, so install_docker goes on to the download.
    stand_in(tmp_path, "docker", "exit 1\n")
    curl_stand_in(tmp_path)
    done = run(tmp_path, function("install_docker") + "install_docker\n")
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-1] == "DIE The Docker installer does not match DOCKER_INSTALL_SHA256, so it did not run."
    assert re.search(r"https://raw\.githubusercontent\.com/docker/docker-install/[0-9a-f]{40}/install\.sh",
                     (tmp_path / "curl.calls").read_text())
    assert not (tmp_path / "sudo.calls").exists()


def driver_with_existing_cuda_repo(tmp_path):
    """Give the driver step an existing CUDA repository so the tests reach the EPEL step."""
    repo = tmp_path / "cuda-rhel9.repo"
    repo.touch()
    return function("install_nvidia_driver_libs").replace("/etc/yum.repos.d/cuda-rhel9.repo", str(repo))


def test_rhel_9_rejects_an_epel_package_with_the_wrong_sha256(tmp_path):
    stand_in(tmp_path, "rpm", "exit 1\n")
    curl_stand_in(tmp_path, served="wrong package\n")
    done = run(tmp_path, function("install_rhel_epel_release") + driver_with_existing_cuda_repo(tmp_path)
               + "install_nvidia_driver_libs || exit $?\n",
               DISTRO_FAMILY="rhel", DISTRO_ID="rhel", DISTRO_VERSION_ID="9.7",
               FAIL_SUDO_CALL="dnf install -y epel-release")
    assert done.returncode == 1, done.stdout + done.stderr
    assert "The NVIDIA driver needs it." in done.stdout
    assert "https://docs.fedoraproject.org/en-US/epel/getting-started/" in done.stdout
    assert (tmp_path / "run" / "epel-release.rpm").read_text() == "wrong package\n"
    calls = (tmp_path / "sudo.calls").read_text().splitlines()
    assert [call for call in calls if call.startswith(("dnf install ", "dnf module install "))] == [
        "dnf install -y epel-release",
    ]


def test_rhel_9_installs_a_matching_epel_package_before_the_driver(tmp_path):
    stand_in(tmp_path, "rpm", "exit 1\n")
    curl_stand_in(tmp_path, served=DOWNLOADED)
    done = run(tmp_path, function("install_rhel_epel_release") + driver_with_existing_cuda_repo(tmp_path)
               + f"EPEL9_RELEASE_SHA256='{DOWNLOADED_SHA256}'\ninstall_nvidia_driver_libs || exit $?\n",
               DISTRO_FAMILY="rhel", DISTRO_ID="rhel", DISTRO_VERSION_ID="9.7",
               FAIL_SUDO_CALL="dnf install -y epel-release")
    assert done.returncode == 0, done.stdout + done.stderr
    pinned_url = setting("EPEL9_RELEASE_URL").split("'")[1]
    assert (tmp_path / "curl.calls").read_text().split()[-1] == pinned_url
    calls = (tmp_path / "sudo.calls").read_text().splitlines()
    assert [call for call in calls if call.startswith(("dnf install ", "dnf module install "))] == [
        "dnf install -y epel-release",
        f"dnf install -y {tmp_path / 'run' / 'epel-release.rpm'}",
        "dnf module install -y nvidia-driver:open-dkms",
    ]


@pytest.mark.parametrize(("distro", "version", "status", "message"), [
    ("fedora", "43", 0, "WARN EPEL install failed (continuing)"),
    ("rhel", "8", 1, "https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/"),
])
def test_other_releases_do_not_download_the_epel_9_package(tmp_path, distro, version, status, message):
    stand_in(tmp_path, "rpm", "exit 1\n")
    curl_stand_in(tmp_path)
    done = run(tmp_path, function("install_rhel_epel_release") + driver_with_existing_cuda_repo(tmp_path)
               + "install_nvidia_driver_libs || exit $?\n",
               DISTRO_FAMILY="rhel", DISTRO_ID=distro, DISTRO_VERSION_ID=version,
               FAIL_SUDO_CALL="dnf install -y epel-release")
    assert done.returncode == status, done.stdout + done.stderr
    assert message in done.stdout
    assert not (tmp_path / "curl.calls").exists()
    calls = (tmp_path / "sudo.calls").read_text().splitlines()
    assert ("dnf module install -y nvidia-driver:open-dkms" in calls) == (status == 0)


@pytest.mark.parametrize(("version", "repo_release"), [("8.10", 9), ("9.7", 9), ("10", 10), ("10.3", 10)])
def test_rhel_driver_repositories_and_packages_match_the_release(tmp_path, version, repo_release):
    stand_in(tmp_path, "uname", "echo x86_64\n")
    stand_in(tmp_path, "subscription-manager", "exit 0\n")
    stand_in(tmp_path, "rpm", "exit 1\n")
    curl_stand_in(tmp_path)
    driver = function("install_rhel10_nvidia_driver") + function("install_nvidia_driver_libs")
    body = (f"NVIDIA_CUDA_RHEL{repo_release}_REPO_SHA256='{DOWNLOADED_SHA256}'\n"
            + f"EPEL10_RELEASE_SHA256='{DOWNLOADED_SHA256}'\n"
            + driver.replace("/etc/yum.repos.d", str(tmp_path)) + "install_nvidia_driver_libs\n")
    done = run(tmp_path, body, DISTRO_FAMILY="rhel", DISTRO_ID="rhel", DISTRO_VERSION_ID=version)
    assert done.returncode == 0, done.stdout + done.stderr
    urls = [line.split()[-1] for line in (tmp_path / "curl.calls").read_text().splitlines()]
    cuda_repo = f"cuda-rhel{repo_release}.repo"
    cuda_url = f"https://developer.download.nvidia.com/compute/cuda/repos/rhel{repo_release}/x86_64/{cuda_repo}"
    calls = (tmp_path / "sudo.calls").read_text().splitlines()
    assert f"install -m 0644 {tmp_path / 'run' / cuda_repo} {tmp_path / cuda_repo}" in calls
    crb = f"--enable=codeready-builder-for-rhel-{repo_release}-x86_64-rpms"
    assert any(crb in call.split() for call in calls if call.startswith("subscription-manager repos "))
    packages = [call for call in calls if call.startswith(("dnf install ", "dnf module "))]
    if repo_release == 10:
        epel_url = setting("EPEL10_RELEASE_URL").split("'")[1]
        assert urls == [epel_url, cuda_url]
        assert "epel-release-10-" in epel_url
        assert packages == [f"dnf install -y {tmp_path / 'run' / epel_url.split('/')[-1]}",
                            "dnf install -y nvidia-open kernel-devel-matched kernel-headers"]
    else:
        assert urls == [cuda_url]
        assert packages == ["dnf install -y epel-release", "dnf module install -y nvidia-driver:open-dkms"]


def test_rhel_10_stops_before_installing_an_unverified_epel_package(tmp_path):
    stand_in(tmp_path, "uname", "echo x86_64\n")
    stand_in(tmp_path, "rpm", "exit 1\n")
    curl_stand_in(tmp_path, served="wrong package\n")
    done = run(tmp_path, function("install_rhel10_nvidia_driver") + "install_rhel10_nvidia_driver\n", DISTRO_ID="rhel")
    assert done.returncode == 1, done.stdout + done.stderr
    assert "against EPEL10_RELEASE_SHA256" in done.stdout
    assert "dnf install " not in (tmp_path / "sudo.calls").read_text()


def test_rhel_10_stops_when_the_release_9_cuda_repository_is_enabled(tmp_path):
    stand_in(tmp_path, "uname", "echo x86_64\n")
    stand_in(tmp_path, "dnf", 'echo "$*" >> dnf.calls\necho "cuda-rhel9-x86_64 CUDA"\n')
    done = run(tmp_path, function("install_rhel10_nvidia_driver") + 'SUDO=""\ninstall_rhel10_nvidia_driver\n',
               DISTRO_ID="rhel")
    assert done.returncode == 1, done.stdout + done.stderr
    assert "Disable the release 9 CUDA repository" in done.stdout
    assert (tmp_path / "dnf.calls").read_text().splitlines() == ["-q repolist --enabled"]


@pytest.mark.skipif(Path("/dev/kfd").exists(), reason="the AMD driver is loaded on this host, so no hint is shown")
@pytest.mark.parametrize(("family", "version", "shows_release_9_package"), [
    ("rhel", "9.7", True),
    ("rhel", "10.3", False),
    ("rhel", "10", False),
    ("rhel", "8.10", False),
    ("rhel", "43", False),  # Fedora 43 reports the rhel family
    ("debian", "12", False),
])
def test_the_amd_driver_hint_names_the_release_9_package_only_on_release_9(tmp_path, family, version,
                                                                           shows_release_9_package):
    done = run(tmp_path, function("install_rocm_setup") + "install_rocm_setup\n",
               HAS_AMD="1", DISTRO_FAMILY=family, DISTRO_VERSION_ID=version)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "DIE" in done.stdout
    if shows_release_9_package:
        assert "el9.noarch.rpm" in done.stdout
    else:
        assert "https://rocm.docs.amd.com/projects/install-on-linux/en/latest/" in done.stdout
        assert "el9" not in done.stdout


def go_stand_ins(folder):
    # The machine is x86_64, so the amd64 pin applies. Its Go is too old, so install_go installs one.
    stand_in(folder, "uname", "echo x86_64\n")
    stand_in(folder, "go", 'echo "go version go1.20 linux/amd64"\n')
    curl_stand_in(folder)


@pytest.mark.parametrize("settings", [
    pytest.param({}, id="the-pinned-sha256"),
    pytest.param({"ATLAS_GO_SHA256": "0" * 64}, id="atlas-go-sha256"),
])
def test_a_go_archive_that_does_not_match_its_sha256_is_removed_and_not_unpacked(tmp_path, settings):
    go_stand_ins(tmp_path)
    done = run(tmp_path, function("install_go") + 'install_go || echo "install_go returned $?"\n', **settings)
    assert done.stdout.splitlines()[-1] == "install_go returned 1", done.stdout + done.stderr
    assert ".linux-amd64.tar.gz does not match the SHA-256" in done.stdout
    assert not (tmp_path / "run" / "atlas-go.tar.gz").exists()
    # Nothing ran as root: /usr/local/go was not removed, and the archive was not unpacked.
    assert not (tmp_path / "sudo.calls").exists()


def test_another_go_version_without_atlas_go_sha256_stops_before_the_download(tmp_path):
    go_stand_ins(tmp_path)
    done = run(tmp_path, function("install_go") + 'install_go || echo "install_go returned $?"\n', ATLAS_GO_VERSION="1.27.3")
    assert done.stdout.splitlines()[-1] == "install_go returned 1", done.stdout + done.stderr
    assert ("Fix: set ATLAS_GO_SHA256 to the SHA-256 of go1.27.3.linux-amd64.tar.gz from https://go.dev/dl/"
            in done.stdout)
    assert not (tmp_path / "curl.calls").exists()


def test_another_go_version_is_unpacked_when_it_matches_atlas_go_sha256(tmp_path):
    go_stand_ins(tmp_path)
    done = run(tmp_path, function("install_go") + "ensure_target_profile_path() { :; }\ninstall_go\n",
               ATLAS_GO_VERSION="1.27.3", ATLAS_GO_SHA256=DOWNLOADED_SHA256)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "https://go.dev/dl/go1.27.3.linux-amd64.tar.gz" in (tmp_path / "curl.calls").read_text()
    archive = tmp_path / "run" / "atlas-go.tar.gz"
    assert (tmp_path / "sudo.calls").read_text().splitlines() == ["rm -rf /usr/local/go", f"tar -C /usr/local -xzf {archive}"]


@pytest.mark.parametrize(("distro", "pin"), [
    ("debian", "NVIDIA_TOOLKIT_KEY_SHA256"),
    ("debian", "NVIDIA_TOOLKIT_LIST_SHA256"),
    ("rhel", "NVIDIA_TOOLKIT_REPO_SHA256"),
])
def test_a_wrong_toolkit_file_stops_before_installing_the_key_or_repository(tmp_path, distro, pin):
    stand_in(tmp_path, "docker", "exit 1\n")
    curl_stand_in(tmp_path)
    # To reach the Debian sources list, the preceding key must pass its check.
    key_pin = DOWNLOADED_SHA256 if pin == "NVIDIA_TOOLKIT_LIST_SHA256" else "0" * 64
    done = run(tmp_path, function("install_nvidia_toolkit")
               + f"NVIDIA_TOOLKIT_KEY_SHA256='{key_pin}'\ninstall_nvidia_toolkit\n",
               HAS_NVIDIA="1", DOCKER_PREFIX="", DISTRO_FAMILY=distro)
    assert done.returncode == 1, done.stdout + done.stderr
    assert f"against {pin}. Check your connection and retry." in done.stdout
    assert not (tmp_path / "sudo.calls").exists()


@pytest.mark.parametrize(("curl_status", "sha256"), [
    pytest.param(22, DOWNLOADED_SHA256, id="a-failed-download"),
    pytest.param(0, "0" * 64, id="a-sha256-mismatch"),
])
def test_an_unverified_cuda_repository_returns_failure_before_dnf_uses_it(tmp_path, curl_status, sha256):
    curl_stand_in(tmp_path, status=curl_status)
    # The host may already have a CUDA repository. Give the function an absent destination.
    driver = function("install_nvidia_driver_libs").replace(
        "/etc/yum.repos.d/cuda-rhel9.repo", str(tmp_path / "cuda-rhel9.repo"))
    done = run(tmp_path, driver + f"NVIDIA_CUDA_RHEL9_REPO_SHA256='{sha256}'\n"
               + 'install_nvidia_driver_libs || echo "driver returned $?"\n', DISTRO_FAMILY="rhel", DISTRO_VERSION_ID="9")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "against NVIDIA_CUDA_RHEL9_REPO_SHA256. Check your connection and retry." in done.stdout
    assert done.stdout.splitlines()[-1] == "driver returned 1"
    assert not (tmp_path / "sudo.calls").exists()
    assert not (tmp_path / "cuda-rhel9.repo").exists()


def test_a_matching_toolkit_repository_is_installed_before_its_package(tmp_path):
    curl_stand_in(tmp_path)
    stand_in(tmp_path, "docker", "test -f sudo.calls\n")
    stand_in(tmp_path, "sleep", "exit 0\n")
    done = run(tmp_path, function("install_nvidia_toolkit") + "install_nvidia_driver_libs() { :; }\n"
               + f"NVIDIA_TOOLKIT_REPO_SHA256='{DOWNLOADED_SHA256}'\ninstall_nvidia_toolkit\n",
               HAS_NVIDIA="1", DOCKER_PREFIX="", DISTRO_FAMILY="rhel", PKG="dnf")
    assert done.returncode == 0, done.stdout + done.stderr
    repo = "nvidia-container-toolkit.repo"
    assert f"https://nvidia.github.io/libnvidia-container/stable/rpm/{repo}" in (tmp_path / "curl.calls").read_text()
    assert (tmp_path / "sudo.calls").read_text().splitlines()[:2] == [
        f"install -m 0644 {tmp_path / 'run' / repo} /etc/yum.repos.d/{repo}",
        "dnf install -y nvidia-container-toolkit",
    ]


INSTALL_SH_TEXT = SCRIPTS[1].read_text(encoding="utf-8")
INSTALL_SH_PINS = ["K3S_VERSION", "K3S_INSTALL_SHA256", "HELM_VERSION", "HELM_SHA256_AMD64",
                   "HELM_SHA256_ARM64", "GPU_OPERATOR_VERSION", "GPU_OPERATOR_CHART_SHA256"]
K3S_INSTALLER = 'echo "INSTALL_K3S_VERSION=$INSTALL_K3S_VERSION $*" > installer.ran\n'


def install_sh_pin(name):
    found = re.search(rf"""^{name}=['"]([^'"\n]+)['"]$""", INSTALL_SH_TEXT, re.M)
    assert found, f"{name} is not set in scripts/install/install.sh"
    return found.group(1)


def install_sh_function(name):
    found = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", INSTALL_SH_TEXT, re.M | re.S)
    assert found, f"{name}() is not in scripts/install/install.sh"
    return found.group(0)


def run_install_sh(folder, body, tmpdir_name="tmp"):
    """Run `body` in bash after install.sh's pins. The run finds only the commands in `folder`."""
    # k3s and helm are not on this path, so the functions install them.
    for name in ["bash", "sh", "cp", "grep", "gzip", "mktemp", "rm", "sha256sum", "tar"]:
        (folder / name).symlink_to(shutil.which(name))
    tmpdir = folder / tmpdir_name
    tmpdir.mkdir()
    script = ("set -euo pipefail\n" + 'log_info() { echo "INFO $*"; }\nlog_error() { echo "ERROR $*"; }\n'
              + "".join(f"{name}='{install_sh_pin(name)}'\n" for name in INSTALL_SH_PINS) + body)
    # Give mktemp a separate folder so the tests can check cleanup.
    env = {"PATH": str(folder), "TMPDIR": str(tmpdir)}
    return subprocess.run(["bash", "-c", script], cwd=folder, env=env, capture_output=True, text=True, timeout=20)


@pytest.mark.parametrize(("curl_status", "sha256"), [
    # curl writes a matching file and then fails, so only the failed download can stop the step.
    pytest.param(22, hashlib.sha256(K3S_INSTALLER.encode()).hexdigest(), id="a-failed-download"),
    pytest.param(0, "0" * 64, id="a-sha256-mismatch"),
])
def test_a_k3s_installer_that_did_not_download_or_does_not_match_its_sha256_does_not_run(tmp_path, curl_status, sha256):
    curl_stand_in(tmp_path, served=K3S_INSTALLER, status=curl_status)
    done = run_install_sh(tmp_path, install_sh_function("install_k3s")
                          + f"SKIP_K3S=false\nK3S_INSTALL_SHA256='{sha256}'\ninstall_k3s\n")
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-1] == ("ERROR The K3s installer did not download, or it does not match "
                                            "K3S_INSTALL_SHA256. It did not run.")
    assert not (tmp_path / "installer.ran").exists()
    assert list((tmp_path / "tmp").iterdir()) == []


def test_a_k3s_installer_that_matches_its_sha256_runs_with_the_pinned_version(tmp_path):
    curl_stand_in(tmp_path, served=K3S_INSTALLER)
    stand_in(tmp_path, "kubectl", "exit 0\n")
    stand_in(tmp_path, "sleep", "exit 0\n")
    sha256 = hashlib.sha256(K3S_INSTALLER.encode()).hexdigest()
    done = run_install_sh(tmp_path, install_sh_function("install_k3s")
                          + f"SKIP_K3S=false\nK3S_INSTALL_SHA256='{sha256}'\ninstall_k3s\n")
    assert done.returncode == 0, done.stdout + done.stderr
    k3s_version = install_sh_pin("K3S_VERSION")
    assert (f"https://raw.githubusercontent.com/k3s-io/k3s/{k3s_version}/install.sh"
            in (tmp_path / "curl.calls").read_text())
    assert (tmp_path / "installer.ran").read_text() == f"INSTALL_K3S_VERSION={k3s_version} --write-kubeconfig-mode 644\n"
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("tmpdir_name", ["temp dir", "temp\ndir"], ids=["space", "line-break"])
def test_k3s_runs_with_whitespace_in_tmpdir(tmp_path, tmpdir_name):
    curl_stand_in(tmp_path, served=K3S_INSTALLER)
    stand_in(tmp_path, "kubectl", "exit 0\n")
    stand_in(tmp_path, "sleep", "exit 0\n")
    sha256 = hashlib.sha256(K3S_INSTALLER.encode()).hexdigest()

    done = run_install_sh(tmp_path, install_sh_function("install_k3s")
                          + f"SKIP_K3S=false\nK3S_INSTALL_SHA256='{sha256}'\ninstall_k3s\n", tmpdir_name)

    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "installer.ran").is_file()
    assert list((tmp_path / tmpdir_name).iterdir()) == []


def test_k3s_removes_the_installer_when_it_fails(tmp_path):
    installer = "exit 23\n"
    curl_stand_in(tmp_path, served=installer)
    sha256 = hashlib.sha256(installer.encode()).hexdigest()
    done = run_install_sh(tmp_path, install_sh_function("install_k3s")
                          + f"SKIP_K3S=false\nK3S_INSTALL_SHA256='{sha256}'\ninstall_k3s\n")
    assert done.returncode == 23, done.stdout + done.stderr
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize(("curl_status", "sha256"), [
    pytest.param(22, DOWNLOADED_SHA256, id="a-failed-download"),
    pytest.param(0, "0" * 64, id="a-sha256-mismatch"),
])
def test_a_failed_helm_download_or_wrong_hash_stops_before_extraction(tmp_path, curl_status, sha256):
    curl_stand_in(tmp_path, status=curl_status)
    stand_in(tmp_path, "uname", "echo x86_64\n")
    stand_in(tmp_path, "install", ": > install.called\n")
    done = run_install_sh(tmp_path, install_sh_function("install_helm")
                          + f"HELM_SHA256_AMD64='{sha256}'\ninstall_helm\n")
    assert done.returncode == 1, done.stdout + done.stderr
    assert "The Helm archive did not download or did not match its pinned SHA-256" in done.stdout
    assert not (tmp_path / "install.called").exists()
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("tmpdir_name", ["temp dir", "temp\ndir"], ids=["space", "line-break"])
def test_helm_installs_with_whitespace_in_tmpdir(tmp_path, tmpdir_name):
    release = tmp_path / "linux-amd64"
    release.mkdir()
    (release / "helm").write_text("test helm binary\n")
    archive = tmp_path / f"helm-{install_sh_pin('HELM_VERSION')}-linux-amd64.tar.gz"
    subprocess.run(["tar", "-czf", archive, "-C", tmp_path, release.name], check=True)
    sha256 = hashlib.sha256(archive.read_bytes()).hexdigest()
    curl_stand_in(tmp_path)
    stand_in(tmp_path, "uname", "echo x86_64\n")
    stand_in(tmp_path, "install", 'cp "$3" installed-helm\n')

    done = run_install_sh(tmp_path, install_sh_function("install_helm")
                          + f"HELM_SHA256_AMD64='{sha256}'\ninstall_helm\n", tmpdir_name)

    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "installed-helm").read_text() == "test helm binary\n"
    assert list((tmp_path / tmpdir_name).iterdir()) == []


def test_helm_removes_the_temporary_directory_when_extraction_fails(tmp_path):
    archive = "not a gzip archive\n"
    curl_stand_in(tmp_path, served=archive)
    stand_in(tmp_path, "uname", "echo x86_64\n")
    sha256 = hashlib.sha256(archive.encode()).hexdigest()
    done = run_install_sh(tmp_path, install_sh_function("install_helm")
                          + f"HELM_SHA256_AMD64='{sha256}'\ninstall_helm\n")
    assert done.returncode != 0, done.stdout + done.stderr
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize(("machine", "arch"), [("x86_64", "amd64"), ("aarch64", "arm64")])
def test_a_matching_helm_archive_installs_and_runs_the_pinned_gpu_chart(tmp_path, machine, arch):
    curl_stand_in(tmp_path)
    helm_version = install_sh_pin("HELM_VERSION")
    archive = tmp_path / f"helm-{helm_version}-linux-{arch}.tar.gz"
    release = tmp_path / f"linux-{arch}"
    release.mkdir()
    stand_in(release, "helm", 'printf "%s\\n" "$@" >> helm.calls\ncp "$3" installed-chart\n')
    subprocess.run(["tar", "-czf", archive, "-C", tmp_path, release.name], check=True)
    sha256 = hashlib.sha256(archive.read_bytes()).hexdigest()

    stand_in(tmp_path, "uname", f"echo {machine}\n")
    # Check the real destination and permissions, then install inside the test directory.
    stand_in(tmp_path, "install", '[[ $1 == -m && $2 == 0755 && $4 == /usr/local/bin/helm ]] || exit 1\n'
                                  'exec /usr/bin/install -m "$2" "$3" helm\n')
    stand_in(tmp_path, "kubectl", "[ -e helm.calls ] && echo '\"nvidia.com/gpu\"'\n")
    done = run_install_sh(tmp_path, install_sh_function("install_helm") + install_sh_function("check_gpu_available")
                          + install_sh_function("install_gpu_operator")
                          + f"SKIP_GPU=false\nHELM_SHA256_{arch.upper()}='{sha256}'\n"
                          + f"GPU_OPERATOR_CHART_SHA256='{DOWNLOADED_SHA256}'\ninstall_gpu_operator\n")
    assert done.returncode == 0, done.stdout + done.stderr
    helm_download, chart_download = (tmp_path / "curl.calls").read_text().splitlines()
    assert f"https://get.helm.sh/{archive.name}" in helm_download
    version = install_sh_pin("GPU_OPERATOR_VERSION")
    assert f"https://helm.ngc.nvidia.com/nvidia/charts/gpu-operator-{version}.tgz" in chart_download
    command, release_name, chart, *flags = (tmp_path / "helm.calls").read_text().splitlines()
    assert (command, release_name) == ("install", "gpu-operator")
    assert f"-o {chart} " in chart_download
    assert flags == ["--namespace", "gpu-operator", "--set", "driver.enabled=false", "--wait", "--timeout", "10m"]
    assert (tmp_path / "installed-chart").read_text() == DOWNLOADED
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize(("curl_status", "sha256"), [
    pytest.param(22, DOWNLOADED_SHA256, id="a-failed-download"),
    pytest.param(0, "0" * 64, id="a-sha256-mismatch"),
])
def test_an_unverified_gpu_chart_stops_before_helm_runs(tmp_path, curl_status, sha256):
    curl_stand_in(tmp_path, status=curl_status)
    stand_in(tmp_path, "helm", "echo called >> helm.calls\n")
    stand_in(tmp_path, "kubectl", "exit 1\n")
    done = run_install_sh(tmp_path, install_sh_function("check_gpu_available")
                          + install_sh_function("install_gpu_operator")
                          + f"SKIP_GPU=false\nGPU_OPERATOR_CHART_SHA256='{sha256}'\ninstall_gpu_operator\n")
    assert done.returncode == 1, done.stdout + done.stderr
    assert "against GPU_OPERATOR_CHART_SHA256. Check your connection and retry." in done.stdout
    assert not (tmp_path / "helm.calls").exists()
    assert list((tmp_path / "tmp").iterdir()) == []
