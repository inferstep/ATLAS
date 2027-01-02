"""Static contracts for runtime configuration shared across services."""

import json
import os
import re
import shutil
import subprocess

import pytest

from pathlib import Path

from atlas.config_schema import SCHEMA


ROOT = Path(__file__).resolve().parents[3]

# Every compose combination a real install runs. Overlay regressions
# (bad `!reset`, dangling service key) only surface when the overlay is
# actually merged onto the base file.
COMPOSE_COMBINATIONS = [
    ("docker-compose.yml",),
    ("docker-compose.yml", "deploy/compose/docker-compose.rocm.yml"),
    ("docker-compose.yml", "deploy/compose/docker-compose.vulkan.yml"),
    ("docker-compose.yml", "deploy/compose/docker-compose.vulkan.yml", "deploy/compose/docker-compose.cpu.yml"),
    ("docker-compose.yml", "deploy/compose/docker-compose.macos.yml"),
    ("docker-compose.yml", "deploy/compose/docker-compose.override.yml.example"),
]


def _docker_compose_available() -> bool:
    if shutil.which("docker") is None:
        return False
    completed = subprocess.run(
        ["docker", "compose", "version"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return completed.returncode == 0


def render_services(files, profile, project=None, compose_profiles="lens"):
    if not _docker_compose_available():
        if "CI" in os.environ:
            pytest.fail("docker compose is required to check the profiles in CI")
        pytest.skip("docker compose v2 not available")
    command = ["docker", "compose"]
    if profile is not None:
        command += ["--profile", profile]
    for f in files:
        assert (ROOT / f).exists(), f"missing compose file: {f}"
        command += ["-f", f]
    command += ["config", "--format", "json"]
    env = dict(
        os.environ,
        ATLAS_MODEL_FILE="placeholder.gguf",
        ATLAS_MODEL_NAME="placeholder",
        # The profile that an install's .env selects. --profile must replace it, not add to it.
        COMPOSE_PROFILES=compose_profiles,
    )
    if project is not None:
        env["ATLAS_PROJECT_DIR"] = str(project)
    completed = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, check=False
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)["services"]


@pytest.mark.parametrize("files", COMPOSE_COMBINATIONS, ids=lambda files: "+".join(files))
def test_endpoint_profile_keeps_the_project_outside_every_service(files, tmp_path):
    project = tmp_path.resolve()
    services = render_services(files, "endpoint", project)
    # The exact set: the profile has llama-server, v3-service and atlas-endpoint.
    assert set(services) == {"llama-server", "v3-service", "atlas-endpoint"}
    for name, service in services.items():
        for mount in service.get("volumes", []):
            if mount["type"] == "bind":
                source = Path(mount["source"]).resolve()
                assert not source.is_relative_to(project), (name, mount)
                assert not project.is_relative_to(source), (name, mount)
    assert list(services["atlas-endpoint"]["networks"]) == ["atlas"]


def test_all_services_declare_restart_policy():
    # Every service must survive a daemon restart / host reboot without a
    # manual `docker compose up`. Checked on the base file — overlays
    # inherit the restart policy through the compose merge.
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    services = compose["services"]
    assert "llama-server" in services
    for name, service in services.items():
        assert service.get("restart") == "unless-stopped", (
            f"service {name} missing 'restart: unless-stopped'"
        )


@pytest.mark.parametrize("service", ["v3-service", "atlas-endpoint"])
def test_the_services_that_read_the_token_run_as_the_installing_user(service):
    # `atlas init` makes the token file 0600 for the installing user and
    # writes that user's ids as ATLAS_PROXY_UID and ATLAS_PROXY_GID. A service
    # that runs as its image's own user cannot read the file, and stops.
    yaml = pytest.importorskip("yaml")
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    assert services[service]["user"] == "${ATLAS_PROXY_UID:-1000}:${ATLAS_PROXY_GID:-1000}"


def test_the_endpoint_mounts_the_folder_of_the_client_key_and_not_the_key_file():
    # `atlas key --new` renames a new file over the key. A bind mount of the
    # single file keeps the old file in the container, and so the old key.
    yaml = pytest.importorskip("yaml")
    endpoint = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]["atlas-endpoint"]
    assert endpoint["profiles"] == ["endpoint"]
    assert endpoint["user"] == "${ATLAS_PROXY_UID:-1000}:${ATLAS_PROXY_GID:-1000}"
    assert "ATLAS_ENDPOINT_KEY_FILE=/run/atlas-secrets/endpoint-key" in endpoint["environment"]
    secret_mounts = [volume for volume in endpoint["volumes"] if "/run/atlas-secrets" in volume]
    assert secret_mounts == ["${ATLAS_SECRETS_DIR:-./secrets}:/run/atlas-secrets:ro"]


def test_compose_has_only_the_three_services_and_v3_depends_only_on_llama():
    yaml = pytest.importorskip("yaml")
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]

    assert set(services) == {"llama-server", "v3-service", "atlas-endpoint"}
    endpoint_profile_services = {
        name for name, cfg in services.items()
        if not cfg.get("profiles") or "endpoint" in cfg["profiles"]
    }
    assert endpoint_profile_services == {"llama-server", "v3-service", "atlas-endpoint"}
    assert services["v3-service"]["depends_on"] == {
        "llama-server": {"condition": "service_healthy"},
    }


def test_compose_renders_the_three_services_with_old_endpoint_lens_profiles():
    services = render_services(("docker-compose.yml",), profile=None, compose_profiles="endpoint,lens")
    assert set(services) == {"llama-server", "v3-service", "atlas-endpoint"}


def test_atlas_endpoint_gets_no_removed_setting_and_does_not_depend_on_v3():
    # The endpoint warns about each removed setting that it gets, so a normal start must give it none.
    yaml = pytest.importorskip("yaml")
    endpoint = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]["atlas-endpoint"]
    names = {entry.split("=", 1)[0] for entry in endpoint["environment"]}

    assert not [name for name in names if name in SCHEMA and SCHEMA[name].deprecated]
    assert "v3-service" not in endpoint["depends_on"]


def test_engine_and_endpoint_share_the_saved_starts_in_memory():
    # The files hold the system text of the user: no disk, and no other account can read them.
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    engine, endpoint = compose["services"]["llama-server"], compose["services"]["atlas-endpoint"]

    volume = compose["volumes"]["saved-starts"]["driver_opts"]
    assert (volume["type"], volume["device"]) == ("tmpfs", "tmpfs")
    assert "mode=0700,uid=${ATLAS_PROXY_UID:-1000},gid=${ATLAS_PROXY_GID:-1000}" in volume["o"]
    assert "saved-starts:/run/atlas-slots" in engine["volumes"]
    assert "saved-starts:/run/atlas-slots" in endpoint["volumes"]
    assert "SLOT_SAVE_PATH=/run/atlas-slots" in engine["environment"]
    assert "ATLAS_SAVED_START_FOLDER=/run/atlas-slots" in endpoint["environment"]
    assert "ATLAS_SAVED_START=${ATLAS_SAVED_START:-}" in endpoint["environment"]


def test_each_published_port_is_on_the_loopback_address():
    yaml = pytest.importorskip("yaml")
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]

    ports = [port for service in services.values() for port in service.get("ports", [])]

    assert ports
    assert [port for port in ports if not port.startswith("127.0.0.1:")] == []


def test_the_session_settings_reach_the_endpoint_of_compose_and_of_k3s():
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]["atlas-endpoint"]["environment"]
    template = (ROOT / "deploy/k3s/atlas-endpoint-deployment.yaml.tmpl").read_text()
    deployment = next(yaml.safe_load_all(template))
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    k3s = {row["name"]: row["value"] for row in container["env"]}

    for name in ("ATLAS_SESSION_STORE", "ATLAS_SESSION_RETENTION_DAYS"):
        assert f"{name}=${{{name}:-}}" in compose
        assert k3s[name] == f"${{{name}}}"


def test_serve_compose_env_renders_env_file_settings_when_shell_vars_are_empty(tmp_path):
    if not _docker_compose_available():
        if "CI" in os.environ:
            pytest.fail("docker compose is required to check the rendered settings in CI")
        pytest.skip("docker compose v2 not available")
    from atlas.commands import serve

    env_file = tmp_path / ".env"
    env_file.write_text(
        "ATLAS_MODEL_FILE=placeholder.gguf\n"
        "ATLAS_MODEL_NAME=placeholder\n"
        "ATLAS_SAVED_START=false\n"
        "ATLAS_SESSION_STORE=false\n"
        "ATLAS_SESSION_RETENTION_DAYS=3\n"
        "LLAMA_ARG_LOG_VERBOSITY=3\n"
        "ATLAS_V3_PORT=18070\n"
    )
    caller_env = dict(
        os.environ,
        ATLAS_SAVED_START="",
        ATLAS_SESSION_STORE="",
        ATLAS_SESSION_RETENTION_DAYS="",
        ATLAS_V3_PORT="",
    )
    completed = subprocess.run(
        [
            "docker", "compose", "--profile", "endpoint",
            "--env-file", str(env_file), "-f", "docker-compose.yml",
            "config", "--format", "json",
        ],
        cwd=ROOT,
        env=serve.compose_env(caller_env),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    services = json.loads(completed.stdout)["services"]
    endpoint = services["atlas-endpoint"]["environment"]
    assert endpoint["ATLAS_SAVED_START"] == "false"
    assert endpoint["ATLAS_SESSION_STORE"] == "false"
    assert endpoint["ATLAS_SESSION_RETENTION_DAYS"] == "3"
    assert services["llama-server"]["environment"]["LLAMA_ARG_LOG_VERBOSITY"] == "3"
    assert str(services["v3-service"]["ports"][0]["published"]) == "18070"


@pytest.mark.parametrize("overlay", ["deploy/compose/docker-compose.rocm.yml", "deploy/compose/docker-compose.vulkan.yml"])
def test_the_gpu_overlays_take_the_host_group_numbers(overlay):
    # A name in group_add resolves in the image, and the device nodes belong
    # to the host's numbers. Read as text: these files use compose's !reset.
    text = (ROOT / overlay).read_text()
    assert "- ${ATLAS_VIDEO_GID:-video}\n      - ${ATLAS_RENDER_GID:-render}\n" in text


@pytest.mark.parametrize("overlay", ["deploy/compose/docker-compose.rocm.yml", "deploy/compose/docker-compose.vulkan.yml"])
def test_the_gpu_overlays_keep_root_until_the_user_is_written(overlay):
    # A .env from before 4.0.0 has no group numbers, and a non-root account
    # would lose the GPU.
    assert 'user: "${ATLAS_LLAMA_USER:-0:0}"' in (ROOT / overlay).read_text()


def test_the_cpu_stack_runs_as_the_installing_user():
    # It layers on the Vulkan overlay. A !reset would leave no user, and the
    # image declares none, so this must name the account.
    text = (ROOT / "deploy" / "compose" / "docker-compose.cpu.yml").read_text()
    assert 'user: "${ATLAS_PROXY_UID:-1000}:${ATLAS_PROXY_GID:-1000}"' in text


def test_v3_has_a_home_that_its_user_can_write():
    # The image's HOME belongs to its own user (1001); /tmp is 1777.
    yaml = pytest.importorskip("yaml")
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    assert "HOME=/tmp" in services["v3-service"]["environment"]


def test_the_folder_that_the_endpoint_writes_on_a_named_volume_is_writable_through_its_group():
    # A new named volume takes the owner and mode of the image's folder, and
    # the service runs as the installing user, not as the image's own user.
    # The folder belongs to group 1001, which compose adds to the service, and
    # no other user may write it.
    yaml = pytest.importorskip("yaml")
    config = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]["atlas-endpoint"]
    assert "endpoint-data:/data/endpoint" in config["volumes"]
    assert config["group_add"] == ["1001"]
    image = (ROOT / "services" / "proxy" / "Dockerfile").read_text()
    assert "addgroup -g 1001 -S atlas" in image
    assert "chown atlas:atlas /data/endpoint && chmod 770 /data/endpoint" in image


def test_legacy_runtime_keys_are_upgrade_fallbacks_only():
    compose = (ROOT / "docker-compose.yml").read_text()

    assert (
        "PARALLEL_SLOTS=${ATLAS_PARALLEL_SLOTS:-${PARALLEL_SLOTS:-2}}"
        in compose
    )
    assert (
        "KV_CACHE_TYPE_K=${ATLAS_KV_TYPE_K:-${KV_CACHE_TYPE_K:-f16}}"
        in compose
    )
    assert (
        "KV_CACHE_TYPE_V=${ATLAS_KV_TYPE_V:-${KV_CACHE_TYPE_V:-f16}}"
        in compose
    )
    assert (
        "ATLAS_PARALLEL_SLOTS=${ATLAS_PARALLEL_SLOTS:-${PARALLEL_SLOTS:-2}}"
        in compose
    )


def test_v3_service_gets_the_slot_count_llama_server_gets():
    yaml = pytest.importorskip("yaml")
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]

    assert (
        "ATLAS_PARALLEL_SLOTS=${ATLAS_PARALLEL_SLOTS:-${PARALLEL_SLOTS:-2}}"
        in services["v3-service"]["environment"]
    )
    assert (
        "PARALLEL_SLOTS=${ATLAS_PARALLEL_SLOTS:-${PARALLEL_SLOTS:-2}}"
        in services["llama-server"]["environment"]
    )


def test_the_k3s_v3_template_gets_the_slot_count_llama_server_gets():
    v3 = (ROOT / "deploy" / "k3s" / "v3-service-deployment.yaml.tmpl").read_text()
    llama = (ROOT / "deploy" / "k3s" / "llama-deployment.yaml.tmpl").read_text()

    assert '{name: ATLAS_PARALLEL_SLOTS, value: "${ATLAS_PARALLEL_SLOTS}"}' in v3
    assert '{name: PARALLEL_SLOTS,  value: "${ATLAS_PARALLEL_SLOTS}"}' in llama


def _sandbox(compose):
    return compose["services"]["sandbox"]


# The sandbox left the stack with the 3.x services (#1146). Its block lives on for the sandbox tests.
SANDBOX_COMPOSE = ROOT / "tests" / "infrastructure" / "sandbox" / "compose.yml"


def test_go_run_has_an_exec_permitted_link_directory():
    """`go run` links the program into GOTMPDIR and then executes it.

    Docker mounts every tmpfs noexec unless told otherwise, and the sandbox
    runs on a read-only rootfs, so GOTMPDIR's default (/tmp) made `go run`
    fail with "fork/exec ...: permission denied" on every invocation.
    Measured across four benchmark runs: 22 permission-denied results,
    every one of them a Go build, each followed by the model re-sending the
    identical command.

    So GOTMPDIR must point at a tmpfs that actually permits exec.
    """
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load(SANDBOX_COMPOSE.read_text())
    sandbox = _sandbox(compose)

    env = dict(
        item.split("=", 1) for item in sandbox["environment"] if "=" in item
    )
    gotmpdir = env.get("GOTMPDIR")
    assert gotmpdir, "sandbox must set GOTMPDIR away from the noexec default"

    matching = [t for t in sandbox["tmpfs"] if t.split(":", 1)[0] == gotmpdir]
    assert matching, f"GOTMPDIR={gotmpdir} has no tmpfs declaration"
    assert "exec" in matching[0].split(":", 1)[1].split(","), (
        f"GOTMPDIR={gotmpdir} is mounted noexec, so `go run` cannot execute "
        f"what it just linked: {matching[0]}"
    )


def test_tmp_stays_noexec():
    """The exec grant is scoped to one path on purpose.

    /workspace is a bind mount and already permits exec, so this adds no
    capability the sandbox lacked; it makes the Go toolchain's own default
    path work. /tmp, which is where untrusted downloads and build scratch
    land, must not pick up exec along the way.
    """
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load(SANDBOX_COMPOSE.read_text())
    for entry in _sandbox(compose)["tmpfs"]:
        path, _, opts = entry.partition(":")
        if path == "/tmp":
            assert "exec" not in opts.split(","), f"/tmp must stay noexec: {entry}"
            return
    raise AssertionError("sandbox declares no /tmp tmpfs")


# The bootstrap starts the stack with the overlays that compose_files_args
# names. A path that is not in the tree fails only at a user's ROCm, Vulkan or
# CPU install, so it has to fail here.
def test_every_compose_file_the_bootstrap_names_is_in_the_tree():
    script = (ROOT / "scripts" / "atlas-bootstrap.sh").read_text(encoding="utf-8")
    body = script.split("compose_files_args() {", 1)[1].split("\n}\n", 1)[0]
    named = sorted(set(re.findall(r"-f (\S+\.yml)", body)))
    assert len(named) >= 4, named
    for path in named:
        assert (ROOT / path).is_file(), f"compose_files_args in scripts/atlas-bootstrap.sh names {path}, which is not in the tree"


# The bootstrap knows it runs inside a checkout by two paths. One that is not in
# the tree sends it to clone `main` into /opt/atlas, and the required bootstrap
# checks then test `main`'s code and not the change, so it has to fail here.
def test_the_paths_that_tell_the_bootstrap_it_is_in_a_checkout_are_in_the_tree():
    script = (ROOT / "scripts" / "atlas-bootstrap.sh").read_text(encoding="utf-8")
    body = script.split("ensure_repo_and_env() {", 1)[1].split("\n}\n", 1)[0]
    check = next(line for line in body.splitlines() if line.strip().startswith("if [[ ! -f"))  # the first test of the function
    paths = re.findall(r'! -([fd]) "\./([^"]+)"', check)
    assert len(paths) == 2, check
    for kind, path in paths:
        there = (ROOT / path).is_file() if kind == "f" else (ROOT / path).is_dir()
        assert there, f"ensure_repo_and_env in scripts/atlas-bootstrap.sh knows a checkout by ./{path}, which is not in the tree"
