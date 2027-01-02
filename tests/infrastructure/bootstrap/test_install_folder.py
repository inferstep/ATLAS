"""The scripts of scripts/install/ work from that folder, and the two that gate a deploy refuse.

The bootstrap makes and updates the install folder from a git repository.

No test here reaches a real stack. A test that runs a whole script runs a copy in
pytest's own folder, with stand-ins for `docker` and `curl` first on the path.
"""
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
INSTALL = ROOT / "scripts" / "install"


def git(folder, *command):
    """Run git in the folder with no settings of this machine, and return its output."""
    done = subprocess.run(["git", "-C", str(folder), "-c", "user.name=test", "-c", "user.email=test@example.invalid", *command],
                          env={"PATH": os.environ["PATH"], "HOME": str(folder)},
                          check=True, capture_output=True, text=True, timeout=30)
    return done.stdout.strip()


def run_checkout_step(folder, **settings):
    """Load the bootstrap without its last line, which starts the install, and run only its checkout step."""
    bootstrap = (ROOT / "scripts" / "atlas-bootstrap.sh").read_text(encoding="utf-8")
    script = bootstrap.removesuffix('main "$@"\n') + 'SUDO=""\nload_checkout_steps() { :; }\nensure_repo_and_env\n'
    return subprocess.run(["bash", "-c", script], cwd=folder, capture_output=True, text=True, timeout=30,
                          env={"PATH": os.environ["PATH"], "HOME": str(folder), "TMPDIR": str(folder),
                               "ATLAS_BOOTSTRAP_NO_SUDO": "1", **settings})


def test_the_bootstrap_clones_a_branch_and_a_second_run_gets_the_new_commit(tmp_path):
    repository = tmp_path / "repository"
    repository.mkdir()
    git(repository, "init", "-q", "-b", "main")
    (repository / ".env.example").write_text("ATLAS_CTX_SIZE=65536\n", encoding="utf-8")
    git(repository, "add", ".env.example")
    git(repository, "commit", "-q", "-m", "first")
    first_commit = git(repository, "rev-parse", "HEAD")
    install = tmp_path / "install"

    first_run = run_checkout_step(tmp_path, ATLAS_REPO_URL=str(repository), ATLAS_INSTALL_DIR=str(install))

    assert first_run.returncode == 0, first_run.stdout + first_run.stderr
    assert git(install, "rev-parse", "HEAD") == first_commit
    assert git(install, "branch", "--show-current") == "main"

    git(repository, "commit", "-q", "--allow-empty", "-m", "second")
    second_commit = git(repository, "rev-parse", "HEAD")

    second_run = run_checkout_step(tmp_path, ATLAS_REPO_URL=str(repository), ATLAS_INSTALL_DIR=str(install))

    assert second_run.returncode == 0, second_run.stdout + second_run.stderr
    assert git(install, "rev-parse", "HEAD") == second_commit


def test_the_bootstrap_clones_at_a_tag_and_a_second_run_stays_at_the_tag(tmp_path):
    repository = tmp_path / "repository"
    repository.mkdir()
    git(repository, "init", "-q", "-b", "main")
    (repository / ".env.example").write_text("ATLAS_CTX_SIZE=65536\n", encoding="utf-8")
    git(repository, "add", ".env.example")
    git(repository, "commit", "-q", "-m", "release")
    git(repository, "tag", "v1.0.0")
    tagged_commit = git(repository, "rev-parse", "HEAD")
    git(repository, "commit", "-q", "--allow-empty", "-m", "after the release")
    install = tmp_path / "install"

    first_run = run_checkout_step(tmp_path, ATLAS_REPO_URL=str(repository), ATLAS_INSTALL_DIR=str(install),
                                  ATLAS_BOOTSTRAP_REF="v1.0.0")

    assert first_run.returncode == 0, first_run.stdout + first_run.stderr
    assert git(install, "rev-parse", "HEAD") == tagged_commit

    second_run = run_checkout_step(tmp_path, ATLAS_REPO_URL=str(repository), ATLAS_INSTALL_DIR=str(install))

    assert second_run.returncode == 0, second_run.stdout + second_run.stderr
    assert f"Existing checkout at {install} is pinned (v1.0.0); keeping it." in second_run.stdout
    assert git(install, "rev-parse", "HEAD") == tagged_commit


def test_the_bootstrap_installs_a_missing_git_before_the_clone(tmp_path):
    repository = tmp_path / "repository"
    repository.mkdir()
    git(repository, "init", "-q", "-b", "main")
    (repository / ".env.example").write_text("ATLAS_CTX_SIZE=65536\n", encoding="utf-8")
    git(repository, "add", ".env.example")
    git(repository, "commit", "-q", "-m", "first")
    # Only these commands are on the path, so git is missing until the stand-in for apt-get adds it.
    commands = tmp_path / "commands"
    commands.mkdir()
    for name in ("bash", "chown", "cp", "id", "ln", "mkdir", "mktemp", "rm", "rmdir", "stat"):
        (commands / name).symlink_to(shutil.which(name))
    apt_get = commands / "apt-get"
    apt_get.write_text(f'#!/bin/bash\nif [[ "$*" == "install -y git" ]]; then ln -s {shutil.which("git")} {commands}/git; fi\n',
                       encoding="utf-8")
    apt_get.chmod(0o755)
    install = tmp_path / "install"

    done = run_checkout_step(tmp_path, ATLAS_REPO_URL=str(repository), ATLAS_INSTALL_DIR=str(install),
                             PATH=str(commands), DISTRO_FAMILY="debian", PKG="apt-get")

    assert done.returncode == 0, done.stdout + done.stderr
    assert git(install, "rev-parse", "HEAD") == git(repository, "rev-parse", "HEAD")


def test_the_bootstrap_stops_and_names_git_when_git_cannot_be_installed(tmp_path):
    commands = tmp_path / "commands"
    commands.mkdir()
    for name in ("bash", "id", "mktemp", "rm", "rmdir"):
        (commands / name).symlink_to(shutil.which(name))
    (commands / "apt-get").write_text("#!/bin/bash\nexit 100\n", encoding="utf-8")
    (commands / "apt-get").chmod(0o755)

    done = run_checkout_step(tmp_path, ATLAS_INSTALL_DIR=str(tmp_path / "install"),
                             PATH=str(commands), DISTRO_FAMILY="debian", PKG="apt-get")

    assert done.returncode == 1, done.stdout + done.stderr
    assert "Could not install git." in done.stderr
    assert not (tmp_path / "install").exists()


def test_the_install_check_stops_when_the_cluster_does_not_answer(tmp_path):
    kubeconfig = tmp_path / "kubeconfig"
    kubeconfig.touch()
    # A function, because the script puts /usr/local/bin first on the path and a real kubectl can be there.
    script = f'kubectl() {{ return 1; }}\nexport -f kubectl\nbash "{INSTALL / "verify-install.sh"}"\n'

    done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30,
                          env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "KUBECONFIG": str(kubeconfig),
                               "ATLAS_CONFIG_FILE": str(ROOT / "atlas.conf.example")})

    assert done.returncode == 1, done.stdout + done.stderr
    assert "Cannot connect to cluster" in done.stdout
    assert "GPU:" not in done.stdout  # no later check ran


@pytest.mark.parametrize("name, root_line", [
    ("atlas-llama-macos.sh", "ATLAS_ROOT="),
    ("atlas-setup-macos.sh", "ATLAS_ROOT="),
    ("build-containers.sh", "REPO_ROOT="),
    ("download-models.sh", "REPO_ROOT="),
    ("deploy-gated.sh", 'cd "$(dirname "$0")'),
    ("verify-deployed.sh", 'cd "$(dirname "$0")'),
    ("install.sh", "repo_root="),
])
def test_a_moved_script_finds_the_repo_root(tmp_path, name, root_line):
    script = INSTALL / name
    lines = script.read_text(encoding="utf-8").splitlines()
    (found,) = [line.strip() for line in lines if line.strip().startswith(root_line)]

    # The script's own line, with the two names it relies on set as the script sets them.
    shell = f'SCRIPT_DIR="{INSTALL}"\n{found}\necho "${{ATLAS_ROOT:-${{REPO_ROOT:-${{repo_root:-$PWD}}}}}}"\n'
    done = subprocess.run(["bash", "-c", shell, str(script)], capture_output=True, text=True, timeout=30,
                          cwd=tmp_path, env={"PATH": os.environ["PATH"]})

    assert done.stdout.strip() == str(ROOT), done.stderr


@pytest.mark.parametrize("name", ["build-containers.sh", "generate-manifests.sh", "install.sh", "uninstall.sh", "verify-install.sh"])
def test_a_moved_script_loads_the_shared_library_from_its_folder(name):
    assert 'source "$SCRIPT_DIR/../lib/config.sh"' in (INSTALL / name).read_text(encoding="utf-8")


def test_install_runs_the_build_script_in_its_folder(tmp_path):
    assert (INSTALL / "build-containers.sh").stat().st_mode & stat.S_IXUSR
    stand_in = tmp_path / "build-containers.sh"
    stand_in.write_text('#!/bin/bash\necho "the build ran"\n', encoding="utf-8")
    stand_in.chmod(0o755)
    install = (INSTALL / "install.sh").read_text(encoding="utf-8")
    build_images = install[install.index("build_images() {"):install.index("# Process templates")]

    # install.sh runs main when it is loaded, so only its build step runs here.
    script = f'SCRIPT_DIR="{tmp_path}"\nFORCE_BUILD=true\nlog_info() {{ :; }}\n{build_images}\nbuild_images\n'
    done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)

    assert done.returncode == 0, done.stderr
    assert done.stdout == "the build ran\n"


def test_a_deploy_refuses_a_checkout_with_uncommitted_changes(tmp_path):
    checkout = tmp_path / "checkout"
    script = checkout / "scripts" / "install" / "deploy-gated.sh"
    script.parent.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(checkout)], check=True)
    subprocess.run(["git", "-C", str(checkout), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                    "commit", "-q", "--allow-empty", "-m", "first"], check=True)
    shutil.copy(INSTALL / "deploy-gated.sh", script)  # untracked, so the checkout has a change
    stand_ins = tmp_path / "bin"
    stand_ins.mkdir()
    called = tmp_path / "docker-was-called"
    (stand_ins / "docker").write_text(f'#!/bin/bash\ntouch "{called}"\n', encoding="utf-8")
    (stand_ins / "docker").chmod(0o755)
    record = tmp_path / "record"

    done = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=30,
                          env={**os.environ, "PATH": f"{stand_ins}:{os.environ['PATH']}",
                               "ATLAS_DEPLOY_DIR": str(record)})

    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-1] == "NOT DEPLOYED: the checkout has uncommitted changes"
    assert not (record / "DEPLOYED_SHA").exists()
    assert not called.exists()


def test_a_container_on_an_older_build_fails_the_check(tmp_path):
    script = tmp_path / "scripts" / "install" / "verify-deployed.sh"
    script.parent.mkdir(parents=True)
    shutil.copy(INSTALL / "verify-deployed.sh", script)
    stand_ins = tmp_path / "bin"
    stand_ins.mkdir()
    (stand_ins / "docker").write_text("""#!/bin/bash
case "$*" in
  "compose ps -q atlas-endpoint") echo a-container ;;
  *"{{.Config.Image}}"*) echo atlas-proxy:dev ;;
  *"{{.Image}}"*) echo sha256:0000000000000000 ;;
  "images -q atlas-proxy:dev") echo 1111111111111111 ;;
esac
""", encoding="utf-8")
    (stand_ins / "curl").write_text("#!/bin/bash\nexit 7\n", encoding="utf-8")
    for stand_in in stand_ins.iterdir():
        stand_in.chmod(0o755)

    done = subprocess.run(["bash", str(script), "atlas-endpoint"], capture_output=True, text=True, timeout=30,
                          env={**os.environ, "PATH": f"{stand_ins}:{os.environ['PATH']}"})

    assert done.returncode == 1, done.stdout + done.stderr
    assert "[STALE] atlas-endpoint" in done.stdout
    assert "Fix:   docker compose up -d --force-recreate atlas-endpoint --no-deps" in done.stdout


# Both scripts render the K3s manifests from one folder of templates. With a
# folder that is not there, generate-manifests.sh warns and exits 0, and
# install.sh applies whatever manifests an earlier install left, so a wrong
# path has to fail here.
@pytest.mark.parametrize("script, setting", [("install/install.sh", "local template_dir="),
                                             ("install/generate-manifests.sh", "TEMPLATES_DIR=")])
def test_the_k3s_templates_are_in_the_folder_each_script_reads(script, setting):
    text = (ROOT / "scripts" / script).read_text(encoding="utf-8")
    (line,) = [line.strip() for line in text.splitlines() if line.strip().startswith(setting)]
    folder = line.removeprefix(setting).strip('"').removeprefix("$K8S_DIR/")
    assert sorted((ROOT / folder).glob("*.yaml.tmpl")), f"scripts/{script} reads K3s templates from {folder}/, which holds none"


# build-containers.sh checks only that the Dockerfile exists, so a wrong build folder fails only in the build.
def test_each_image_of_the_build_script_has_its_build_folder_and_dockerfile():
    text = (INSTALL / "build-containers.sh").read_text(encoding="utf-8")
    block = text.split("declare -a IMAGES=(", 1)[1].split(")", 1)[0]
    entries = [line.strip().strip('"').split("|") for line in block.strip().splitlines()]

    assert [name for name, _, _ in entries] == ["atlas-llama", "atlas-proxy", "atlas-v3"]
    for name, folder, dockerfile in entries:
        assert (ROOT / folder).is_dir(), f"{name}: no build folder {folder}"
        assert (ROOT / dockerfile).is_file(), f"{name}: no Dockerfile {dockerfile}"


@pytest.mark.parametrize("installed_marker, need_build", [
    pytest.param("abc123\n", "1", id="patched build of an older script: the SHA alone"),
    pytest.param("abc123 stock\n", "0", id="stock build"),
])
def test_macos_setup_replaces_a_patched_llama_build_once(tmp_path, installed_marker, need_build):
    text = (INSTALL / "atlas-setup-macos.sh").read_text(encoding="utf-8")
    server = tmp_path / "llama-server-metal"
    server.write_text("#!/bin/sh\n", encoding="utf-8")
    server.chmod(0o755)
    (tmp_path / ".llama_cpp_rev").write_text(installed_marker, encoding="utf-8")

    # The script's own decision lines, with the names it relies on set as the script sets them.
    decision = text[text.index("NEED_BUILD=1\n"):text.index("# Step 5")]
    shell = (f'green() {{ :; }}; yellow() {{ :; }}\nLLAMA_CPP_REV=abc123\nREBUILD=0\n'
             f'LLAMA_BIN_DIR="{tmp_path}"\nLLAMA_SERVER="{server}"\n{decision}\necho "$NEED_BUILD"\n')
    done = subprocess.run(["bash", "-c", shell], capture_output=True, text=True, timeout=30)

    assert done.stdout.strip() == need_build, done.stderr
    # The marker that the script compares is the marker that it writes after a build.
    assert '''printf '%s\\n' "$BUILD_MARKER" > "$INSTALL_STAGE/.llama_cpp_rev"''' in text
