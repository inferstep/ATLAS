"""An install through sudo gives .env to the user who owns the install, and runs the code of the checkout as that user.

Each case runs one function of the bootstrap in bash. The stand-in for run_as_target writes each command that it gets
to as-user.log. As sudo does, it does not pass on the variables of the shell.
"""
import os
import re
import subprocess

import pytest

from tests.infrastructure.bootstrap.test_bootstrap_download_retry import LOGS, STEPS, function

STAND_INS = LOGS + """log_step() { :; }
load_checkout_steps() { :; }
die() { echo "$*" >&2; exit 1; }
run_as_target() { echo "$*" >> as-user.log; env -i PATH="$PATH" "$@"; }
"""


def write_python3(folder, text):
    path = folder / "python3"
    path.write_text(f"#!/bin/bash\n{text}\n")
    path.chmod(0o755)


def run_bash(folder, script, **settings):
    return subprocess.run(["bash", "-euo", "pipefail", "-c", STAND_INS + script], cwd=folder,
                          env={"PATH": f"{folder}:/usr/bin:/bin", **settings}, capture_output=True, text=True, timeout=20)


def test_a_new_env_file_is_made_as_the_user(tmp_path):
    (tmp_path / "docker-compose.yml").touch()
    (tmp_path / "services" / "proxy").mkdir(parents=True)
    (tmp_path / ".env.example").write_text("ATLAS_CTX_SIZE=65536\n")

    done = run_bash(tmp_path, function("ensure_repo_and_env") + "ensure_repo_and_env\n", TARGET_UID=str(os.getuid()))

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "as-user.log").read_text() == "cp .env.example .env\n"
    assert (tmp_path / ".env").read_text() == "ATLAS_CTX_SIZE=65536\n"


def test_an_env_file_of_another_owner_goes_to_the_user_before_the_first_write(tmp_path):
    (tmp_path / ".env").write_text("export ATLAS_CTX_SIZE=65536\n")
    another_uid = str(os.getuid() + 1)
    chown = 'chown() { echo "chown $*"; echo "at that time: $(cat .env)"; }\n'

    done = run_bash(tmp_path, chown + function("prepare_env_file") + "prepare_env_file\n",
                    SUDO="", TARGET_UID=another_uid, TARGET_GID="1600")

    assert done.returncode == 0, done.stderr
    assert done.stdout == f"chown -h {another_uid}:1600 .env\nat that time: export ATLAS_CTX_SIZE=65536\n"
    assert (tmp_path / ".env").read_text() == "ATLAS_CTX_SIZE=65536\n"


def test_an_env_file_of_the_user_gets_no_chown(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_CTX_SIZE=65536\n")
    chown = 'chown() { echo "chown $*"; }\n'

    done = run_bash(tmp_path, chown + function("prepare_env_file") + "prepare_env_file\n",
                    SUDO="", TARGET_UID=str(os.getuid()), TARGET_GID="1600")

    assert done.returncode == 0, done.stderr
    assert done.stdout == ""


def test_a_chown_that_fails_stops_the_install_with_the_command_that_repairs_it(tmp_path):
    (tmp_path / ".env").write_text("export ATLAS_CTX_SIZE=65536\n")
    another_uid = str(os.getuid() + 1)
    chown = "chown() { return 1; }\n"

    done = run_bash(tmp_path, chown + function("prepare_env_file") + "prepare_env_file\necho 'the install goes on'\n",
                    SUDO="", TARGET_UID=another_uid, TARGET_GID="1600")

    assert done.returncode == 1
    assert "the install goes on" not in done.stdout
    assert f"Fix: sudo chown -h {another_uid}:1600 .env" in done.stderr
    assert (tmp_path / ".env").read_text() == "export ATLAS_CTX_SIZE=65536\n"


def test_a_value_of_the_env_file_is_read_as_the_user(tmp_path):
    write_python3(tmp_path, "echo mine.gguf")

    done = run_bash(tmp_path, function("env_file_value") + "env_file_value ATLAS_MODEL_FILE\n")

    assert done.stdout == "mine.gguf\n"
    assert (tmp_path / "as-user.log").read_text().startswith("python3 -B -c ")


def test_the_engine_sizing_runs_as_the_user_and_its_failure_does_not_stop_the_install(tmp_path):
    (tmp_path / ".env").write_text("ATLAS_CTX_SIZE=65536\n")
    (tmp_path / ".env.example").write_text("ATLAS_CTX_SIZE=65536\n")
    write_python3(tmp_path, "exit 1")

    done = run_bash(tmp_path, function("size_engine_for_gpu") + "size_engine_for_gpu\necho 'the install goes on'\n")

    assert (tmp_path / "as-user.log").read_text() == "python3 -m atlas tier fit --write\n"
    assert "WARN The engine keeps the default layout of .env." in done.stdout
    assert done.stdout.endswith("the install goes on\n")


def test_the_doctor_runs_as_the_user_and_its_failure_does_not_stop_the_install(tmp_path):
    write_python3(tmp_path, "echo 'FAIL docker: permission denied'; exit 1")

    done = run_bash(tmp_path, function("run_doctor") + "run_doctor\necho 'the install goes on'\n")

    assert (tmp_path / "as-user.log").read_text() == "env python3 -m atlas doctor --quick --no-color\n"
    assert "ERR atlas doctor reported failures:\n      FAIL docker: permission denied\n" in done.stdout
    assert done.stdout.endswith("the install goes on\n")


@pytest.mark.parametrize("settings, seen", [
    pytest.param({"ATLAS_SECRETS_DIR": "/data/my keys"}, "[/data/my keys]", id="set"),
    pytest.param({"ATLAS_SECRETS_DIR": ""}, "[]", id="set-to-an-empty-value"),
    pytest.param({}, "not set", id="not-set"),
])
def test_the_doctor_gets_the_secrets_folder_only_when_the_shell_sets_it(tmp_path, settings, seen):
    write_python3(tmp_path, 'if [[ -v ATLAS_SECRETS_DIR ]]; then echo "WARN [$ATLAS_SECRETS_DIR]"; else echo "WARN not set"; fi')

    done = run_bash(tmp_path, function("run_doctor") + "run_doctor\n", **settings)

    assert done.returncode == 0, done.stderr
    assert f"      WARN {seen}\n" in done.stdout
    assert (tmp_path / "as-user.log").exists()


def test_each_line_that_runs_code_of_the_checkout_goes_through_run_as_target():
    lines = STEPS.read_text(encoding="utf-8").replace("\\\n", " ").splitlines()
    # The code of `python3 -c` can start on the next line, so each `python3 -c` counts as code of the checkout.
    runs_checkout_code = re.compile(r"python3 .*(-c |-m atlas\b)|pip install .*-e |\./scripts/")
    only_text_or_a_file_test = re.compile(r"\s*(#|log_|die |echo |if \[\[)")

    found = [line.strip() for line in lines
             if runs_checkout_code.search(line) and not only_text_or_a_file_test.match(line)]

    assert found, "the test finds no line that runs code of the checkout, so its patterns are out of date"
    as_root = [line for line in found if "run_as_target " not in line]
    assert not as_root, "these lines run code of the checkout as root in an install through sudo:\n" + "\n".join(as_root)
