"""The one-command install makes the service token as `atlas init` does, and the services can read it."""
import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
STEPS = ROOT / "scripts" / "install" / "bootstrap-checkout-steps.sh"


def shell_function(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", STEPS.read_text(), re.M | re.S).group()


FUNCTIONS = ("env_file_value", "set_env_file_value", "keep_or_set_env_file_value", "ensure_service_token")
STUBS = """log_ok() { echo "OK $*"; }
log_warn() { echo "WARN $*"; }
die() { echo "$*" >&2; exit 1; }
run_as_target() { "$@"; }
stat() { echo 1500; }
"""


def run_step(folder, before="", after=""):
    """The bootstrap's step, for an installing user of uid 1500, with what the case needs on each side."""
    functions = "\n".join(shell_function(name) for name in FUNCTIONS)
    script = f"TARGET_USER=installer\nTARGET_UID=1500\nTARGET_GID=1600\nSUDO=false\n{STUBS}{functions}\n{before}\nensure_service_token\n{after}"
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    env.pop("ATLAS_SECRETS_DIR", None)
    return subprocess.run(["bash", "-c", script], cwd=folder, env=env, capture_output=True, text=True)


def ensure_service_token(folder):
    run_step(folder).check_returncode()


def test_a_first_install_gets_a_token_only_its_owner_can_read(tmp_path):
    (tmp_path / ".env").write_text("")

    ensure_service_token(tmp_path)

    folder = tmp_path / "secrets"
    token = folder / "service-token"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert stat.S_IMODE(token.stat().st_mode) == 0o600
    assert re.fullmatch(r"atlas-st-[A-Za-z0-9_-]{43}\n", token.read_text())


def test_a_re_run_keeps_the_token(tmp_path):
    (tmp_path / ".env").write_text("")
    ensure_service_token(tmp_path)
    token = (tmp_path / "secrets" / "service-token").read_text()

    ensure_service_token(tmp_path)

    assert (tmp_path / "secrets" / "service-token").read_text() == token


def test_the_services_run_as_the_user_who_owns_the_token(tmp_path):
    (tmp_path / ".env").write_text("")

    ensure_service_token(tmp_path)

    body = (tmp_path / ".env").read_text()
    assert "ATLAS_PROXY_UID=1500\n" in body
    assert "ATLAS_PROXY_GID=1600\n" in body
    assert "ATLAS_SANDBOX_UID=1500\n" in body
    assert "ATLAS_SANDBOX_GID=1600\n" in body


def test_ids_already_in_env_stay(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_PROXY_UID=1234\n")

    ensure_service_token(tmp_path)

    body = (tmp_path / ".env").read_text()
    assert "ATLAS_PROXY_UID=1234\n" in body
    assert "ATLAS_PROXY_UID=1500" not in body


def test_a_new_token_is_marked_so_the_services_are_recreated(tmp_path):
    (tmp_path / ".env").write_text("")

    first = run_step(tmp_path, after='echo "new=[${SERVICE_TOKEN_IS_NEW:-}]"')
    second = run_step(tmp_path, after='echo "new=[${SERVICE_TOKEN_IS_NEW:-}]"')

    assert "new=[1]" in first.stdout
    assert "new=[]" in second.stdout


def test_a_new_token_recreates_the_running_services():
    assert "up_args+=(--force-recreate)" in shell_function("start_compose")


def test_a_secrets_folder_that_docker_made_as_root_is_taken_over(tmp_path):
    (tmp_path / ".env").write_text("")
    (tmp_path / "secrets").mkdir()
    taken = 'stat() { echo 0; }\nowner() { echo "$*" > took; }\nSUDO=owner'

    done = run_step(tmp_path, before=taken)

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "took").read_text() == "chown -R 1500:1600 secrets\n"


def test_without_sudo_the_stop_names_the_fix(tmp_path):
    (tmp_path / ".env").write_text("")
    (tmp_path / "secrets").mkdir()

    done = run_step(tmp_path, before="stat() { echo 0; }")

    assert done.returncode == 1
    assert "sudo chown -R 1500:1600 secrets" in done.stderr


def test_a_root_login_is_warned_that_the_services_run_as_root(tmp_path):
    (tmp_path / ".env").write_text("")

    done = run_step(tmp_path, before="TARGET_UID=0\nTARGET_GID=0")

    assert "WARN Installing from a root login" in done.stdout
    assert "ATLAS_PROXY_UID=0\n" in (tmp_path / ".env").read_text()


def test_a_normal_user_gets_no_root_warning(tmp_path):
    (tmp_path / ".env").write_text("")

    done = run_step(tmp_path)

    assert "WARN" not in done.stdout


def test_a_configured_folder_gets_the_token_and_no_secrets_folder(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")

    first = run_step(tmp_path)
    token = (tmp_path / "keys" / "service-token").read_text()
    second = run_step(tmp_path)

    assert first.returncode == 0, first.stderr
    assert stat.S_IMODE((tmp_path / "keys").stat().st_mode) == 0o700
    assert stat.S_IMODE((tmp_path / "keys" / "service-token").stat().st_mode) == 0o600
    assert "keys/service-token" in first.stdout
    assert not (tmp_path / "secrets").exists()
    assert second.returncode == 0, second.stderr
    assert (tmp_path / "keys" / "service-token").read_text() == token
    assert "keys/service-token (kept)" in second.stdout


def test_a_token_in_the_configured_folder_is_kept_and_the_services_are_not_recreated(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "service-token").write_text("atlas-st-kept\n")

    done = run_step(tmp_path, after='echo "new=[${SERVICE_TOKEN_IS_NEW:-}]"')

    assert done.returncode == 0, done.stderr
    assert "new=[]" in done.stdout
    assert (tmp_path / "keys" / "service-token").read_text() == "atlas-st-kept\n"
    assert not (tmp_path / "secrets").exists()


def test_a_configured_folder_of_another_user_keeps_its_owner_and_mode(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys").chmod(0o755)
    owned_by_root = 'stat() { echo 0; }\nowner() { echo "$*" > took; }\nSUDO=owner'

    done = run_step(tmp_path, before=owned_by_root)

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "keys" / "service-token").is_file()
    assert stat.S_IMODE((tmp_path / "keys").stat().st_mode) == 0o755
    assert not (tmp_path / "took").exists()


def test_a_configured_path_that_is_a_file_stops_the_step(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    (tmp_path / "keys").write_text("not a folder\n")

    done = run_step(tmp_path)

    assert done.returncode == 1
    assert "keys/service-token" in done.stderr
    assert "ATLAS_SECRETS_DIR" in done.stderr
    assert "Wrote" not in done.stdout


# Through sudo, Compose gets the home folder of root and no value of this shell, so it needs the full path.
@pytest.mark.parametrize("docker_prefix, compose_prefix", [
    ("sudo", "sudo --preserve-env=ATLAS_SECRETS_DIR"),
    ("", ""),
])
@pytest.mark.parametrize("env_line, shell_line, folder", [
    ("ATLAS_SECRETS_DIR=~/keys", "", "home/keys"),
    ("ATLAS_SECRETS_DIR=./keys", "", "keys"),
    ("", 'export ATLAS_SECRETS_DIR="$HOME/my keys"', "home/my keys"),
])
def test_compose_gets_the_full_path_of_the_token_folder(
        tmp_path, env_line, shell_line, folder, docker_prefix, compose_prefix):
    (tmp_path / ".env").write_text(f"{env_line}\n")
    before = f'export HOME="{tmp_path}/home"\n{shell_line}\nDOCKER_PREFIX="{docker_prefix}"'

    done = run_step(tmp_path, before=before, after='echo "prefix=[$DOCKER_PREFIX]"; printenv ATLAS_SECRETS_DIR')

    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[-2:] == [f"prefix=[{compose_prefix}]", f"{tmp_path}/{folder}"]
    assert (tmp_path / folder / "service-token").is_file()


def test_the_default_folder_leaves_the_docker_command_as_it_is(tmp_path):
    (tmp_path / ".env").write_text("")

    done = run_step(tmp_path, before="DOCKER_PREFIX=sudo", after='echo "[$DOCKER_PREFIX][${ATLAS_SECRETS_DIR-unset}]"')

    assert done.stdout.splitlines()[-1] == "[sudo][unset]"


def test_an_install_without_python_stops_and_does_not_change_env(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_MODEL_FILE=mine.gguf\n")
    script = f"{STUBS}{shell_function('env_file_value')}\n{shell_function('ensure_default_model_selected')}\nensure_default_model_selected"

    done = subprocess.run(["/bin/bash", "-euc", script], cwd=tmp_path, env={"PATH": "/nowhere"}, capture_output=True, text=True)

    assert done.returncode == 1
    assert "Install Python 3.9 or later" in done.stderr
    assert (tmp_path / ".env").read_text() == "ATLAS_MODEL_FILE=mine.gguf\n"
