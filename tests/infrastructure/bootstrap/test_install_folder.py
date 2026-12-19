"""The scripts of scripts/install/ work from that folder, and the two that gate a deploy refuse.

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

    assert [name for name, _, _ in entries] == ["atlas-llama", "atlas-lens", "atlas-proxy", "atlas-v3"]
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
