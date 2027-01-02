"""Tests for atlas.commands.init (PC-054), the first-run install wizard.

The wizard composes tier + model_registry + model.install, so these tests
check the wizard's own behaviour: what it writes into .env and
the key folder, when it refuses, when it prompts, and which backend
it picks for each kind of GPU.
"""

import argparse
import errno
import grp
import hashlib
import json
import os
import stat
from dataclasses import replace

import pytest

from atlas import compose, endpoint_key
from atlas.commands import init, model_registry, tier
from atlas.commands import key as key_command

# A file of zeros, just over the 100 MiB that setup needs to see an installed model.
SPARSE_MODEL_SIZE = 101 * 1024 * 1024
SPARSE_MODEL_SHA256 = hashlib.sha256(bytes(SPARSE_MODEL_SIZE)).hexdigest()

# The end of the output for each backend that runs the engine in Docker.
NEXT_STEPS_WITH_DOCKER = (
    "  1. atlas tier fit --write     # size the runtime for this model + GPU (tier presets are VRAM-band defaults)\n"
    "  2. atlas serve                # start the endpoint and show the connection data\n"
    "  3. atlas connect opencode --write   # in a second terminal: connect a coding client\n"
    "  4. atlas doctor               # verify install health\n"
    "\n"
    "  See docs/guides/USE_WITH_A_CLIENT.md for the full walkthrough.\n"
)


# The wizard refuses on a CPU-only host (PC-054), and CI runners have no GPU.
# So every test starts from this GPU host; tests about other hardware patch
# tier.probe again.
@pytest.fixture(autouse=True)
def _mock_gpu_probe(monkeypatch):
    gpu_probe = tier.Probe(
        has_gpu=True, gpu_name="NVIDIA Test GPU", vram_gb=24.0, gpu_count=1,
        system_ram_gb=64.0, cpu_cores=16, disk_free_gb=500.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: gpu_probe)


@pytest.fixture
def atlas_root(tmp_path, monkeypatch):
    """A fake ATLAS checkout (docker-compose.yml and services/proxy), made the
    current directory so the wizard finds it."""
    root = tmp_path / "atlas_root"
    root.mkdir()
    (root / "docker-compose.yml").write_text("# fake compose for tests\n")
    (root / "services" / "proxy").mkdir(parents=True)
    monkeypatch.chdir(root)
    return root


def _single_gpu_probe(vendor, name, vram_gb, platform="linux", system_arch="x86_64"):
    """A host with one GPU, as tier.probe() reports it."""
    gpu = tier.GPUInfo(vendor=vendor, name=name, vram_gb=vram_gb,
                       compute_target=None, index=0)
    return tier.Probe(
        has_gpu=True, gpu_name=name, gpu_vendor=vendor, vram_gb=vram_gb,
        gpu_count=1, gpus=[gpu], system_ram_gb=64.0, cpu_cores=16,
        disk_free_gb=500.0, platform=platform, system_arch=system_arch)


# ---------------------------------------------------------------------------
# What a run writes
# ---------------------------------------------------------------------------

def test_yes_writes_every_env_key_the_stack_reads(atlas_root):
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 0
    body = (atlas_root / ".env").read_text()
    for key in ("ATLAS_MODELS_DIR", "ATLAS_MODEL_FILE", "ATLAS_MODEL_NAME",
                "ATLAS_CTX_SIZE", "ATLAS_GHCR_OWNER", "ATLAS_IMAGE_TAG",
                "ATLAS_LLAMA_PORT", "ATLAS_PARALLEL_SLOTS",
                "ATLAS_KV_TYPE_K", "ATLAS_KV_TYPE_V",
                "ATLAS_BACKEND", "ATLAS_GPU_VENDOR", "ATLAS_GPU_INDEX",
                "ATLAS_PROXY_UID", "ATLAS_PROXY_GID"):
        assert f"{key}=" in body, f"missing {key} in .env"
    # No key of the removed 3.x or lens services is written.
    assert "SANDBOX" not in body
    assert "GRAMMAR" not in body
    assert "ATLAS_LENS_PORT" not in body
    # The services run as the invoking user, so they can write host folders
    # (the image's baked-in uid 1001 can't).
    assert f"ATLAS_PROXY_UID={os.getuid()}" in body
    assert f"ATLAS_PROXY_GID={os.getgid()}" in body
    # A new install starts the endpoint, not the 3.x agent loop.
    assert "COMPOSE_PROFILES=endpoint" in body.splitlines()
    # Defaults. The models dir is written as ./models when it is atlas_root/models.
    assert "ATLAS_MODELS_DIR=./models" in body
    assert "ATLAS_IMAGE_TAG=latest" in body
    assert "ATLAS_GHCR_OWNER=inferstep" in body
    assert "ATLAS_MACOS_PREFIX=~/.atlas/macos" in body


def test_a_new_install_writes_two_keys_0600_in_a_0700_dir(atlas_root):
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 0
    secrets_dir = atlas_root / "secrets"
    assert oct(stat.S_IMODE(secrets_dir.stat().st_mode)) == "0o700"
    assert sorted(path.name for path in secrets_dir.iterdir()) == ["endpoint-key", "service-token"]
    assert oct(stat.S_IMODE((secrets_dir / "endpoint-key").stat().st_mode)) == "0o600"
    assert oct(stat.S_IMODE((secrets_dir / "service-token").stat().st_mode)) == "0o600"


@pytest.mark.parametrize("options", [[], ["--json"]])
def test_unattended_setup_keeps_secrets_out_of_both_streams(atlas_root, capsys, options):
    assert init.main(["--yes", "--skip-download", *options]) == 0
    output = capsys.readouterr()
    directory = atlas_root / "secrets"
    client = (directory / "endpoint-key").read_bytes()
    internal = (directory / "service-token").read_bytes().strip()
    assert len(client) >= 32
    assert client.strip() == client
    assert client != internal
    for value in (client.decode(), internal.decode()):
        assert value not in output.out + output.err
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert stat.S_IMODE((directory / "endpoint-key").stat().st_mode) == 0o600

    assert key_command.main([]) == 0
    assert capsys.readouterr().out.encode() == client
    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 0
    assert (directory / "endpoint-key").read_bytes() == client


def test_older_install_adds_only_the_endpoint_key(atlas_root, tmp_path, monkeypatch, capsys):
    directory = atlas_root / "secrets"
    directory.mkdir()
    directory.chmod(0o755)
    settings = atlas_root / ".env"
    settings.write_bytes(b"ATLAS_MODEL_FILE=custom.gguf\n")
    legacy = directory / "api-keys.json"
    legacy.write_bytes(b'{"old-client-key" : {"user": "local"}}\n')
    service = directory / "service-token"
    service.write_bytes(b"existing-service-token\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    client_config = tmp_path / "config" / "opencode" / "opencode.json"
    client_config.parent.mkdir(parents=True)
    client_config.write_bytes(b'{ "provider" : {} }\n')

    assert init.main([]) == 1
    refusal = capsys.readouterr().out
    assert ("Not writing endpoint-key into a loose secrets/ dir. "
            "Re-run with --yes to chmod to 0700, or chmod manually.") in refusal
    assert "api-keys.json" not in refusal
    assert not (directory / "endpoint-key").exists()
    assert stat.S_IMODE(directory.stat().st_mode) == 0o755

    assert init.main(["--yes"]) == 0
    client = (directory / "endpoint-key").read_bytes()
    assert client
    assert client != service.read_bytes().strip()
    assert settings.read_bytes() == b"ATLAS_MODEL_FILE=custom.gguf\n"
    assert legacy.read_bytes() == b'{"old-client-key" : {"user": "local"}}\n'
    assert service.read_bytes() == b"existing-service-token\n"
    assert client_config.read_bytes() == b'{ "provider" : {} }\n'
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert not list(atlas_root.rglob("*.bak"))


def test_hand_written_settings_recover_with_key_new(atlas_root, capsys):
    settings = atlas_root / ".env"
    settings.write_bytes(b"ATLAS_MODEL_FILE=hand-made.gguf\n")
    path = atlas_root / "secrets" / "endpoint-key"

    assert key_command.main([]) == 1
    error = capsys.readouterr().err
    assert f"No endpoint key at {path}. Run `atlas key --new`." in error
    assert "atlas init" not in error

    assert key_command.main(["--new"]) == 0
    client = path.read_bytes()
    assert client
    assert capsys.readouterr().out.encode() == client
    assert settings.read_bytes() == b"ATLAS_MODEL_FILE=hand-made.gguf\n"

    assert key_command.main([]) == 0
    assert capsys.readouterr().out.encode() == client


def test_key_new_writes_into_the_configured_folder_only(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_SECRETS_DIR=./private/keys\n")

    assert key_command.main(["--new"]) == 0

    key = (atlas_root / "private" / "keys" / "endpoint-key").read_text()
    assert (capsys.readouterr().out == key) is True  # a failure must not print the key
    assert not (atlas_root / "secrets").exists()


def test_reconfigure_keeps_the_configured_folder_and_writes_the_keys_there(atlas_root):
    (atlas_root / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 0

    keys = atlas_root / "keys"
    assert stat.S_IMODE(keys.stat().st_mode) == 0o700
    assert sorted(path.name for path in keys.iterdir()) == ["endpoint-key", "service-token"]
    assert "ATLAS_SECRETS_DIR=./keys" in (atlas_root / ".env").read_text().splitlines()
    assert not (atlas_root / "secrets").exists()


def test_reconfigure_writes_no_client_key_into_a_loose_configured_folder(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    keys = atlas_root / "keys"
    keys.mkdir()
    keys.chmod(0o755)

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 1

    assert f"Fix: chmod 700 {keys}" in capsys.readouterr().err
    assert not (keys / "endpoint-key").exists()
    assert stat.S_IMODE(keys.stat().st_mode) == 0o755


@pytest.mark.parametrize("mode", [0o555, 0o755])
def test_reconfigure_refuses_a_loose_configured_folder_before_it_touches_env(atlas_root, capsys, mode):
    """A configured key folder you cannot write: the refusal comes before .env is replaced, and the same command works at 0700."""
    env = atlas_root / ".env"
    env.write_text("ATLAS_SECRETS_DIR=./keys\nHAND_WRITTEN=keep-me\n")
    keys = atlas_root / "keys"
    keys.mkdir()
    keys.chmod(mode)

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 1

    assert f"Fix: chmod 700 {keys}" in capsys.readouterr().err
    assert env.read_text() == "ATLAS_SECRETS_DIR=./keys\nHAND_WRITTEN=keep-me\n"
    assert not (atlas_root / ".env.bak").exists()
    assert not (atlas_root / "secrets").exists()
    assert list(keys.iterdir()) == []
    assert stat.S_IMODE(keys.stat().st_mode) == mode

    keys.chmod(0o700)

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 0
    assert (atlas_root / ".env.bak").read_text() == "ATLAS_SECRETS_DIR=./keys\nHAND_WRITTEN=keep-me\n"


def test_reconfigure_names_the_chown_fix_for_a_configured_folder_of_another_owner(atlas_root, monkeypatch, capsys):
    """A configured folder of another uid, as Docker makes it: the refusal names the sudo chown and the chmod."""
    (atlas_root / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    keys = atlas_root / "keys"
    keys.mkdir()
    keys.chmod(0o555)
    uid = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: uid + 1)

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 1

    assert f"Fix: sudo chown -R {uid + 1}:{os.getgid()} {keys} && chmod 700 {keys}" in capsys.readouterr().err
    assert not (keys / "endpoint-key").exists()


def test_older_install_names_the_loose_configured_folder(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    keys = atlas_root / "keys"
    keys.mkdir()
    keys.chmod(0o755)
    (keys / "service-token").write_text("existing-service-token\n")

    assert init.main([]) == 1

    out = capsys.readouterr().out
    assert "Not writing endpoint-key into a loose keys/ dir." in out
    assert f"Fix: chmod 700 {keys}" in out
    assert not (keys / "endpoint-key").exists()
    assert stat.S_IMODE(keys.stat().st_mode) == 0o755


def test_key_new_names_the_chmod_fix_for_a_loose_secrets_dir_of_the_user(atlas_root, capsys):
    """A 0755 secrets/ of your own: the refusal ends with the chmod that corrects it, and no key is written."""
    secrets = atlas_root / "secrets"
    secrets.mkdir()
    secrets.chmod(0o755)

    assert key_command.main(["--new"]) == 1

    assert capsys.readouterr().err == (
        f"atlas key: {secrets} must be a private directory with mode 0700. Fix: chmod 700 {secrets}\n")
    assert not (secrets / "endpoint-key").exists()


def test_key_new_accepts_a_secrets_dir_with_the_setgid_bit(atlas_root, capsys):
    """A secrets/ made below a setgid folder has mode 2700. Its owner is the only user with access, so the key is written."""
    secrets = atlas_root / "secrets"
    secrets.mkdir()
    secrets.chmod(0o2700)
    assert stat.S_IMODE(secrets.stat().st_mode) == 0o2700

    assert key_command.main(["--new"]) == 0

    assert (secrets / "endpoint-key").exists()


def test_key_new_refuses_a_secrets_symlink_and_names_the_fix(atlas_root, capsys):
    """A secrets link to a 0700 folder: chmod would change the target, so the refusal names the fix instead."""
    target = atlas_root / "elsewhere"
    target.mkdir(mode=0o700)
    secrets = atlas_root / "secrets"
    secrets.symlink_to(target, target_is_directory=True)

    assert key_command.main(["--new"]) == 1

    assert capsys.readouterr().err == (
        f"atlas key: {secrets} must be a directory, not a symbolic link or a file. "
        "Fix: put a directory with mode 0700 in its place.\n")
    assert not (target / "endpoint-key").exists()


def test_key_new_refuses_a_secrets_file_and_keeps_its_content(atlas_root, capsys):
    """A regular file at secrets: the refusal names the fix, and the file is not changed."""
    secrets = atlas_root / "secrets"
    secrets.write_text("not a folder\n")

    assert key_command.main(["--new"]) == 1

    assert capsys.readouterr().err == (
        f"atlas key: {secrets} must be a directory, not a symbolic link or a file. "
        "Fix: put a directory with mode 0700 in its place.\n")
    assert secrets.read_text() == "not a folder\n"


def test_key_new_names_the_chown_fix_for_a_loose_secrets_dir_of_another_owner(
        atlas_root, monkeypatch, capsys):
    """A 0755 secrets/ of another uid, as Docker makes it: the refusal names the chown and chmod fix."""
    secrets = atlas_root / "secrets"
    secrets.mkdir()
    secrets.chmod(0o755)
    uid = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: uid + 1)

    assert key_command.main(["--new"]) == 1

    error = capsys.readouterr().err
    assert (f"Fix: sudo chown -R {uid + 1}:{os.getgid()} {secrets} && chmod 700 {secrets}") in error
    assert not (secrets / "endpoint-key").exists()


def test_key_new_names_the_chown_fix_for_a_private_folder_of_another_owner_you_cannot_enter(
        atlas_root, monkeypatch, capsys):
    """A 0700 folder of another uid: only its owner can enter it. The refusal names the fix, not a bare Permission denied."""
    (atlas_root / ".env").write_text("ATLAS_SECRETS_DIR=./keys\n")
    keys = atlas_root / "keys"
    keys.mkdir(mode=0o700)
    uid = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: uid + 1)
    monkeypatch.setattr(os, "access", lambda path, mode: False)

    assert key_command.main(["--new"]) == 1

    assert capsys.readouterr().err == (
        f"atlas key: {keys} must be a private directory with mode 0700. It belongs to uid {uid}. "
        f"Fix: sudo chown -R {uid + 1}:{os.getgid()} {keys} && chmod 700 {keys}\n")
    assert not (keys / "endpoint-key").exists()


def test_key_rotation_keeps_a_complete_key_on_failure(atlas_root, monkeypatch, capsys):
    assert init.main(["--yes", "--skip-download"]) == 0
    directory = atlas_root / "secrets"
    path = directory / "endpoint-key"
    original = path.read_bytes()
    service = (directory / "service-token").read_bytes()
    capsys.readouterr()

    assert key_command.main(["--new"]) == 0
    current = path.read_bytes()
    assert current != original
    assert capsys.readouterr().out.encode() == current
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert (directory / "service-token").read_bytes() == service

    def fail_replacement(source, destination):
        assert destination == path
        assert len(source.read_bytes()) == len(current)
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "replace", fail_replacement)
    assert key_command.main(["--new"]) == 1
    failure = capsys.readouterr()
    assert not failure.out
    assert "No space left on device" in failure.err
    assert key_command.main([]) == 0
    assert capsys.readouterr().out.encode() == current
    assert {child.name for child in directory.iterdir()} == {"endpoint-key", "service-token"}


def test_key_refuses_to_display_a_link_to_the_service_token(atlas_root, capsys):
    directory = atlas_root / "secrets"
    directory.mkdir(mode=0o700)
    service = directory / "service-token"
    service.write_bytes(b"private-service-token")
    (directory / "endpoint-key").symlink_to(service)

    assert key_command.main([]) == 1
    output = capsys.readouterr()
    assert not output.out
    assert "regular file" in output.err
    assert "private-service-token" not in output.err


def test_the_backend_help_names_the_setup_script_by_its_path(monkeypatch, capsys):
    monkeypatch.setenv("COLUMNS", "1000")  # argparse wraps at a hyphen, and the path has three
    with pytest.raises(SystemExit):
        init.main(["--help"])
    assert "./scripts/install/atlas-setup-macos.sh" in capsys.readouterr().out


def test_skip_download_does_not_create_models_dir(atlas_root, capsys):
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 0
    assert "Skipping download" in capsys.readouterr().out
    # The user places the gguf themselves.
    assert not (atlas_root / "models").exists()


def test_dry_run_touches_no_files(atlas_root, capsys):
    rc = init.main(["--yes", "--skip-download", "--dry-run", "--no-color"])
    assert rc == 0
    assert "(dry-run)" in capsys.readouterr().out
    assert sorted(os.listdir(atlas_root)) == ["docker-compose.yml", "services"]
    assert [path.name for path in (atlas_root / "services").rglob("*")] == ["proxy"]


def test_json_output_shape_is_stable(atlas_root, capsys):
    """The bootstrap script reads this JSON."""
    rc = init.main(["--yes", "--skip-download", "--no-color", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload.keys() == {"atlas_root", "tier", "model", "models_dir",
                              "env_path", "env_backup", "endpoint_key_path", "image_tag",
                              "ghcr_owner", "dry_run", "backend", "gpu"}
    assert payload["atlas_root"] == str(atlas_root)
    assert payload["dry_run"] is False
    assert payload["endpoint_key_path"] == str(atlas_root / "secrets" / "endpoint-key")
    assert "api_key" not in payload


def test_json_output_describes_the_selected_gpu(atlas_root, monkeypatch, capsys):
    amd = _single_gpu_probe("amd", "AMD Radeon RX 7900 XTX", 24.04)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: amd)

    rc = init.main(["--yes", "--skip-download", "--no-color", "--json"])

    assert rc == 0
    output = capsys.readouterr()
    payload = json.loads(output.out)
    assert payload["gpu"] == {"vendor": "amd", "name": "AMD Radeon RX 7900 XTX",
                              "vram_gb": 24.0, "index": 0, "compute_target": None}
    assert payload["backend"] == "rocm"
    assert NEXT_STEPS_WITH_DOCKER in output.err
    assert "docker compose" not in output.err


def test_json_output_without_a_gpu_list_has_no_gpu_and_an_unknown_backend(atlas_root, capsys):
    """The probe of the fixture reports a GPU but no GPU list, so the wizard selects none."""
    rc = init.main(["--yes", "--skip-download", "--no-color", "--json"])

    assert rc == 0
    output = capsys.readouterr()
    payload = json.loads(output.out)
    assert payload["gpu"] is None
    assert payload["backend"] == "unknown"
    assert NEXT_STEPS_WITH_DOCKER in output.err
    assert "docker compose" not in output.err


def test_the_backend_flag_decides_the_json_backend_and_the_next_steps(atlas_root, monkeypatch, capsys):
    nvidia = _single_gpu_probe("nvidia", "NVIDIA RTX 4090", 24.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: nvidia)

    rc = init.main(["--yes", "--skip-download", "--no-color", "--json", "--backend", "vulkan"])

    assert rc == 0
    output = capsys.readouterr()
    payload = json.loads(output.out)
    assert payload["backend"] == "vulkan"
    assert NEXT_STEPS_WITH_DOCKER in output.err
    assert "docker compose" not in output.err


def test_the_next_steps_for_metal_start_the_native_engine_before_the_endpoint(atlas_root, capsys):
    rc = init.main(["--yes", "--skip-download", "--no-color", "--json", "--backend", "metal"])

    assert rc == 0
    steps = capsys.readouterr().err
    assert "  1. atlas tier fit --write " in steps
    assert "  2. ./scripts/install/atlas-setup-macos.sh " in steps
    assert "  3. ./scripts/install/atlas-llama-macos.sh " in steps
    assert "  4. atlas serve " in steps
    assert "  5. atlas connect opencode --write " in steps
    assert "  6. atlas doctor " in steps
    assert steps.endswith("  See docs/guides/USE_WITH_A_CLIENT.md for the full walkthrough.\n")
    assert "docker compose" not in steps


def test_dry_run_prints_the_json_summary_but_not_the_next_steps(atlas_root, capsys):
    rc = init.main(["--yes", "--skip-download", "--no-color", "--json", "--dry-run"])

    assert rc == 0
    output = capsys.readouterr()
    payload = json.loads(output.out)
    assert payload["dry_run"] is True
    assert not (atlas_root / "secrets").exists()
    assert "Setup complete" not in output.err
    assert "Next:" not in output.err


def test_without_the_json_flag_the_run_ends_with_the_next_steps(atlas_root, capsys):
    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 0
    assert capsys.readouterr().out.endswith(NEXT_STEPS_WITH_DOCKER)


def test_image_tag_and_ghcr_owner_flags_land_in_env(atlas_root):
    rc = init.main(["--yes", "--skip-download", "--no-color",
                    "--image-tag", "v1.2.3", "--ghcr-owner", "myfork"])
    assert rc == 0
    body = (atlas_root / ".env").read_text()
    assert "ATLAS_IMAGE_TAG=v1.2.3" in body
    assert "ATLAS_GHCR_OWNER=myfork" in body


def test_models_dir_flag_lands_in_env_as_absolute_path(atlas_root, tmp_path):
    custom = tmp_path / "custom_models"
    custom.mkdir()
    rc = init.main(["--yes", "--skip-download", "--no-color",
                    "--models-dir", str(custom)])
    assert rc == 0
    body = (atlas_root / ".env").read_text()
    assert f"ATLAS_MODELS_DIR={custom}" in body
    assert "ATLAS_MODELS_DIR=./models" not in body


# ---------------------------------------------------------------------------
# An existing setup, and --reconfigure
# ---------------------------------------------------------------------------

def test_existing_env_is_kept_without_reconfigure(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_MODEL_FILE=hand-edited.gguf\n")
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "Already configured" in out
    assert "--reconfigure" in out
    assert (atlas_root / ".env").read_text() == "ATLAS_MODEL_FILE=hand-edited.gguf\n"


@pytest.mark.parametrize("token_before", [b"atlas-st-old-token\n", None], ids=["with-a-token", "without-a-token"])
def test_rotate_token_writes_a_new_token_and_changes_no_other_file(atlas_root, capsys, token_before):
    env = atlas_root / ".env"
    env.write_bytes(b"ATLAS_MODEL_FILE=custom.gguf\n")
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir(mode=0o700)
    endpoint = secrets_dir / "endpoint-key"
    endpoint.write_bytes(b"endpoint-fixture\n")
    keys = secrets_dir / "api-keys.json"
    keys.write_bytes(b'{"sk-old": {"user": "local"}}\n')
    token = secrets_dir / "service-token"
    if token_before is not None:
        token.write_bytes(token_before)

    assert init.main(["--rotate-token", "--yes", "--no-color"]) == 0

    out = capsys.readouterr().out
    lines = out.splitlines()
    assert token.read_bytes().startswith(b"atlas-st-")
    assert token.read_bytes() != token_before
    assert stat.S_IMODE(token.stat().st_mode) == 0o600
    assert token.read_text().strip() not in out
    assert "      atlas compose --profile endpoint restart" in lines
    assert "      ./scripts/install/atlas-llama-macos.sh" in lines
    assert env.read_bytes() == b"ATLAS_MODEL_FILE=custom.gguf\n"
    assert endpoint.read_bytes() == b"endpoint-fixture\n"
    assert keys.read_bytes() == b'{"sk-old": {"user": "local"}}\n'
    assert not list(atlas_root.rglob("*.bak"))
    # No temporary file is left in the folder.
    assert sorted(p.name for p in secrets_dir.iterdir()) == ["api-keys.json", "endpoint-key", "service-token"]


def test_rotate_token_loose_folder_refuses_a_real_write_and_previews_with_the_path(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_MODEL_FILE=custom.gguf\n")
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)
    token = secrets_dir / "service-token"
    token.write_bytes(b"atlas-st-old-token\n")
    token.chmod(0o600)

    assert init.main(["--rotate-token", "--dry-run", "--no-color"]) == 0
    assert f"(dry-run) would write {token}" in capsys.readouterr().out

    assert init.main(["--rotate-token", "--no-color"]) == 1
    assert "loose permissions" in capsys.readouterr().out
    assert token.read_bytes() == b"atlas-st-old-token\n"
    assert stat.S_IMODE(secrets_dir.stat().st_mode) == 0o755


def test_failed_rotation_keeps_the_old_token_and_leaves_no_temporary_file(atlas_root, monkeypatch, capsys):
    (atlas_root / ".env").write_text("ATLAS_MODEL_FILE=custom.gguf\n")
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir(mode=0o700)
    token = secrets_dir / "service-token"
    token.write_bytes(b"atlas-st-old-token\n")
    token.chmod(0o600)

    def failing_fsync(fd):
        raise OSError("simulated fsync failure")

    monkeypatch.setattr(init.os, "fsync", failing_fsync)

    assert init.main(["--rotate-token", "--yes", "--no-color"]) == 1

    assert "simulated fsync failure" in capsys.readouterr().err
    assert token.read_bytes() == b"atlas-st-old-token\n"
    assert sorted(p.name for p in secrets_dir.iterdir()) == ["service-token"]


@pytest.mark.parametrize("name", ["service-token", "endpoint-key"])
def test_a_new_file_that_cannot_get_mode_0600_keeps_the_old_file(atlas_root, monkeypatch, capsys, name):
    (atlas_root / ".env").write_text("ATLAS_MODEL_FILE=custom.gguf\n")
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir(mode=0o700)
    old_file = secrets_dir / name
    old_file.write_bytes(b"old-value\n")
    old_file.chmod(0o600)

    # A filesystem that ignores the mode change: the new file keeps mode 0400 from the umask.
    monkeypatch.setattr(os, "fchmod", lambda fd, mode: None)
    previous_umask = os.umask(0o200)
    try:
        if name == "service-token":
            exit_code = init.main(["--rotate-token", "--yes", "--no-color"])
        else:
            exit_code = key_command.main(["--new"])
    finally:
        os.umask(previous_umask)

    assert exit_code == 1
    assert "0o400, not 0600" in capsys.readouterr().err
    assert old_file.read_bytes() == b"old-value\n"
    assert sorted(p.name for p in secrets_dir.iterdir()) == [name]


def test_a_client_key_published_by_another_setup_during_the_write_stays(atlas_root, monkeypatch):
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir(mode=0o700)
    path = secrets_dir / "endpoint-key"

    def other_setup_publishes_its_key(fd):
        path.write_bytes(b"other-setup-key")
        path.chmod(0o600)

    monkeypatch.setattr(os, "fsync", other_setup_publishes_its_key)

    endpoint_key.write_key(path)

    assert path.read_bytes() == b"other-setup-key"
    assert sorted(p.name for p in secrets_dir.iterdir()) == ["endpoint-key"]


def test_rotate_token_refuses_a_token_that_is_a_link_and_changes_the_target_not(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_MODEL_FILE=custom.gguf\n")
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir(mode=0o700)
    target = atlas_root / "elsewhere-token"
    target.write_bytes(b"atlas-st-target-token\n")
    target.chmod(0o600)
    token = secrets_dir / "service-token"
    token.symlink_to(target)

    assert init.main(["--rotate-token", "--yes", "--no-color"]) == 1

    assert "symbolic link" in capsys.readouterr().err
    assert target.read_bytes() == b"atlas-st-target-token\n"
    assert token.is_symlink()


def test_rotate_token_dry_run_names_the_token_path_and_changes_nothing(atlas_root, capsys):
    (atlas_root / ".env").write_text("ATLAS_MODEL_FILE=custom.gguf\n")
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir(mode=0o700)
    token = secrets_dir / "service-token"
    token.write_bytes(b"atlas-st-old-token\n")
    token.chmod(0o600)

    assert init.main(["--rotate-token", "--dry-run", "--no-color"]) == 0

    assert f"(dry-run) would write {token}" in capsys.readouterr().out
    assert token.read_bytes() == b"atlas-st-old-token\n"


def test_reconfigure_backs_up_env_and_leaves_an_old_api_keys_file_alone(atlas_root, capsys):
    """Setup no longer writes api-keys.json. The file and its backup of an older installation stay as they are."""
    env = atlas_root / ".env"
    env.write_text("ATLAS_MODEL_FILE=old.gguf\n")
    keys = atlas_root / "secrets" / "api-keys.json"
    keys.parent.mkdir(mode=0o700)
    keys.write_text('{"sk-old-key": {"user": "alice"}}\n')
    keys.chmod(0o644)
    backup = atlas_root / "secrets" / "api-keys.json.bak"
    backup.write_text('{"sk-older-key": {"user": "alice"}}\n')
    backup.chmod(0o640)

    rc = init.main(["--yes", "--skip-download", "--no-color", "--reconfigure"])
    assert rc == 0
    assert (atlas_root / ".env.bak").read_text() == "ATLAS_MODEL_FILE=old.gguf\n"
    assert "generated by `atlas init`" in env.read_text()
    assert keys.read_text() == '{"sk-old-key": {"user": "alice"}}\n'
    assert stat.S_IMODE(keys.stat().st_mode) == 0o644
    assert backup.read_text() == '{"sk-older-key": {"user": "alice"}}\n'
    assert stat.S_IMODE(backup.stat().st_mode) == 0o640
    assert "api-keys" not in capsys.readouterr().out


def test_reconfigure_keeps_the_model_folder(atlas_root, tmp_path, monkeypatch):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    (atlas_root / ".env").write_text(f"ATLAS_MODELS_DIR={tmp_path}/big-disk\n")

    rc = init.main(["--yes", "--skip-download", "--no-color", "--reconfigure"])

    assert rc == 0
    assert f"ATLAS_MODELS_DIR={tmp_path}/big-disk" in (atlas_root / ".env").read_text().splitlines()


def test_reconfigure_moves_the_model_folder_only_when_the_flag_says_so(atlas_root, tmp_path, monkeypatch):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    (atlas_root / ".env").write_text(f"ATLAS_MODELS_DIR={tmp_path}/big-disk\n")

    rc = init.main(["--yes", "--skip-download", "--no-color", "--reconfigure", "--models-dir", "./models"])

    assert rc == 0
    assert "ATLAS_MODELS_DIR=./models" in (atlas_root / ".env").read_text().splitlines()


@pytest.mark.parametrize("line", [
    "ATLAS_SECRETS_DIR='./my #1 keys'",
    "ATLAS_SECRETS_DIR='./$HOME keys'",
    "ATLAS_SECRETS_DIR=./my keys",
    "ATLAS_SECRETS_DIR=./anna's keys",
    "ATLAS_SECRETS_DIR=${DATA:-/srv}/keys",
    "ATLAS_MODELS_DIR='/srv/my #1 models'",
    "ATLAS_MODELS_DIR='/srv/$HOME/models'",
])
def test_reconfigure_keeps_a_folder_with_special_characters(atlas_root, monkeypatch, line):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    (atlas_root / ".env").write_text(f"{line}\n")

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 0

    assert line in (atlas_root / ".env").read_text().splitlines()


@pytest.mark.parametrize("line, folder_after_setup", [
    ("ATLAS_SECRETS_DIR=./$KEY_GROUP/keys", "./team/keys"),
    ("ATLAS_SECRETS_DIR='./$KEY_GROUP/keys'", "./$KEY_GROUP/keys"),
])
def test_reconfigure_keeps_a_variable_for_the_variable_set_later(atlas_root, monkeypatch, line, folder_after_setup):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    monkeypatch.delenv("KEY_GROUP", raising=False)
    (atlas_root / ".env").write_text(f"{line}\n")

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 0
    assert line in (atlas_root / ".env").read_text().splitlines()

    monkeypatch.setenv("KEY_GROUP", "team")
    assert compose.read_env_file(str(atlas_root))["ATLAS_SECRETS_DIR"] == folder_after_setup


def test_reconfigure_keeps_an_image_tag_variable_for_compose(atlas_root, monkeypatch):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)

    assert init.main(["--yes", "--skip-download", "--reconfigure", "--image-tag", "$RELEASE_TAG"]) == 0

    assert "ATLAS_IMAGE_TAG=$RELEASE_TAG" in (atlas_root / ".env").read_text().splitlines()


def test_models_folder_ending_in_a_backslash_stays_unquoted(atlas_root, tmp_path, monkeypatch):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    folder = str(tmp_path / "cost$5\\")

    assert init.main(["--yes", "--skip-download", "--reconfigure", "--models-dir", folder]) == 0

    lines = (atlas_root / ".env").read_text().splitlines()
    assert f"ATLAS_MODELS_DIR={folder}" in lines
    assert compose.read_env_file(str(atlas_root))["ATLAS_MODELS_DIR"] == folder
    assert any(line.startswith("ATLAS_MODEL_FILE=") for line in lines)


def test_models_dir_option_replaces_an_old_home_variable(atlas_root, tmp_path, monkeypatch):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    (atlas_root / ".env").write_text("ATLAS_MODELS_DIR=$HOME/models\n")
    folder = str(home / "models")

    assert init.main(["--yes", "--skip-download", "--reconfigure", "--models-dir", folder]) == 0

    assert f"ATLAS_MODELS_DIR={folder}" in (atlas_root / ".env").read_text().splitlines()
    monkeypatch.setenv("HOME", str(tmp_path / "other_home"))
    assert compose.read_env_file(str(atlas_root))["ATLAS_MODELS_DIR"] == folder


def test_reconfigure_writes_a_relative_models_folder_as_a_full_path(atlas_root, monkeypatch):
    monkeypatch.delenv("ATLAS_MODELS_DIR", raising=False)
    (atlas_root / ".env").write_text("ATLAS_MODELS_DIR=models2\n")

    assert init.main(["--yes", "--skip-download", "--reconfigure"]) == 0

    assert f"ATLAS_MODELS_DIR={atlas_root / 'models2'}" in (atlas_root / ".env").read_text().splitlines()


def test_reconfigure_with_nothing_to_back_up_writes_no_backup(atlas_root):
    rc = init.main(["--yes", "--skip-download", "--no-color", "--reconfigure"])
    assert rc == 0
    assert (atlas_root / ".env").is_file()
    assert not (atlas_root / ".env.bak").exists()


# ---------------------------------------------------------------------------
# Refusals
# ---------------------------------------------------------------------------

def test_refuses_outside_an_atlas_checkout(tmp_path, monkeypatch, capsys):
    """No checkout in the current directory or any parent: refuse
    up front instead of writing .env into a random folder."""
    # pytest's tmp_path and its parents are no checkout.
    monkeypatch.chdir(tmp_path)
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert f"no ATLAS checkout found in {tmp_path}" in out
    assert "docker-compose.yml" in out
    assert "services/proxy" in out
    assert os.listdir(tmp_path) == []


def test_refuses_on_a_cpu_only_host(atlas_root, monkeypatch, capsys):
    """No GPU: refuse rather than recommend a model the host can't run."""
    cpu_probe = tier.Probe(
        has_gpu=False, gpu_name=None, vram_gb=0.0, gpu_count=0,
        system_ram_gb=8.0, cpu_cores=4, disk_free_gb=100.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: cpu_probe)
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "No GPU detected" in out
    assert "requires a CUDA, ROCm, or Metal-capable GPU" in out
    # The refusal comes before anything is written.
    assert not (atlas_root / ".env").exists()
    assert not (atlas_root / "secrets").exists()


def test_loose_secrets_dir_without_yes_reports_setup_incomplete(atlas_root, capsys):
    """secrets/ with loose permissions, no --yes and no TTY: the wizard must
    not report success while it skips the keys."""
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)  # whatever the umask is
    rc = init.main(["--skip-download", "--no-color"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "loose permissions" in out
    assert "Setup incomplete" in out
    assert "Setup complete" not in out
    assert not (secrets_dir / "endpoint-key").exists()


def test_loose_default_secrets_dir_is_refused_before_env_is_written(atlas_root, capsys):
    """A loose secrets/ and no --yes: the refusal comes before .env is written, and the same command works at 0700."""
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)

    assert init.main(["--skip-download", "--no-color"]) == 1

    out = capsys.readouterr().out
    assert "Setup incomplete: endpoint-key was not written." in out
    assert f"Fix: chmod 700 {secrets_dir}" in out
    assert not (atlas_root / ".env").exists()
    assert stat.S_IMODE(secrets_dir.stat().st_mode) == 0o755

    secrets_dir.chmod(0o700)

    assert init.main(["--skip-download", "--no-color"]) == 0


def test_your_own_secrets_dir_that_its_filesystem_will_not_set_to_0700_is_refused(atlas_root, monkeypatch, capsys):
    """A 0755 secrets/ of your own whose chmod to 0700 fails: the filesystem refused it. The wizard says so,
    writes no key, and reports the setup incomplete."""
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)
    real_chmod = os.chmod

    def chmod(path, mode, *args, **kwargs):
        if os.fspath(path) == str(secrets_dir):
            raise PermissionError(1, "Operation not permitted", os.fspath(path))
        return real_chmod(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "chmod", chmod)
    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 1
    out = capsys.readouterr().out
    assert f"{secrets_dir} is yours, with mode 0o755, but its filesystem refused the change to 0700" in out
    assert f"Fix: chmod 700 {secrets_dir} where the filesystem allows it" in out
    assert "chown" not in out
    assert "Setup incomplete" in out
    assert not (secrets_dir / "endpoint-key").exists()
    assert not (secrets_dir / "service-token").exists()


def test_a_0700_secrets_dir_root_owns_and_you_cannot_write_is_refused_with_its_owner_and_the_fix(
        atlas_root, monkeypatch, capsys):
    """A 0700 secrets/ that root owns, as Docker makes one it bind-mounts: the chmod fails and the folder is
    not writable. The wizard names the owner and the chown fix, writes no key, and reports the setup
    incomplete. Stand-ins answer for root's ownership and for your own uid, so
    this also holds when the suite runs as root."""
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o700)
    real_chmod, real_stat, real_access = os.chmod, os.stat, os.access

    def chmod(path, mode, *args, **kwargs):
        if os.fspath(path) == str(secrets_dir):
            raise PermissionError(1, "Operation not permitted", os.fspath(path))
        return real_chmod(path, mode, *args, **kwargs)

    def stat(path, *args, **kwargs):
        st = real_stat(path, *args, **kwargs)
        if os.fspath(path) != str(secrets_dir):
            return st
        return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, 0, 0, st.st_size,
                               int(st.st_atime), int(st.st_mtime), int(st.st_ctime)))

    def access(path, mode, *args, **kwargs):
        if os.fspath(path) == str(secrets_dir):
            return False
        return real_access(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "chmod", chmod)
    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(os, "access", access)
    monkeypatch.setattr(os, "getuid", lambda: 1000)
    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 1
    out = capsys.readouterr().out
    assert f"{secrets_dir} belongs to root (uid 0), with mode 0o700: atlas init cannot set it to 0700" in out
    assert "Docker makes a folder it bind-mounts as root" in out
    assert f"Fix: sudo chown -R {os.getuid()}:{os.getgid()} {secrets_dir}" in out
    assert "Setup incomplete" in out
    assert not (secrets_dir / "endpoint-key").exists()
    assert not (secrets_dir / "service-token").exists()


def test_a_0700_secrets_dir_on_a_filesystem_that_refuses_chmod_is_written(atlas_root, monkeypatch):
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o700)
    real_chmod = os.chmod

    def chmod(path, mode, *args, **kwargs):
        if os.fspath(path) == str(secrets_dir):
            raise PermissionError(1, "Operation not permitted", os.fspath(path))
        return real_chmod(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "chmod", chmod)
    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 0
    assert (secrets_dir / "endpoint-key").exists()


def test_yes_tightens_a_loose_secrets_dir_and_writes_the_key(atlas_root, capsys):
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)

    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 0
    assert "loose permissions" not in capsys.readouterr().out
    assert oct(stat.S_IMODE(secrets_dir.stat().st_mode)) == "0o700"
    assert (secrets_dir / "endpoint-key").exists()


def test_a_yes_answer_at_the_prompt_tightens_a_loose_secrets_dir(atlas_root, monkeypatch, capsys):
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    answers = iter(["", "y"])  # Enter at the model prompt, then y at the chmod prompt
    monkeypatch.setattr("builtins.input", lambda *a, **kw: next(answers))

    rc = init.main(["--skip-download", "--no-color"])

    assert rc == 0
    assert "secrets/ exists with loose permissions (0o755)." in capsys.readouterr().out
    assert oct(stat.S_IMODE(secrets_dir.stat().st_mode)) == "0o700"
    assert (secrets_dir / "endpoint-key").exists()


def test_a_0700_secrets_dir_is_used_without_yes_and_without_a_question(atlas_root, capsys):
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o700)

    rc = init.main(["--skip-download", "--no-color"])

    assert rc == 0
    assert "loose permissions" not in capsys.readouterr().out
    assert (secrets_dir / "endpoint-key").exists()


def test_dry_run_with_a_loose_secrets_dir_and_no_yes_is_refused_before_the_dry_run_line(atlas_root, capsys):
    """The check of the folder's permissions comes before the dry-run lines, and a dry run fails as the real run does."""
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)

    rc = init.main(["--skip-download", "--no-color", "--dry-run"])

    assert rc == 1
    out = capsys.readouterr().out
    assert "Not writing endpoint-key into a loose secrets/ dir." in out
    assert f"Fix: chmod 700 {secrets_dir}" in out
    assert "(dry-run)" not in out
    assert oct(stat.S_IMODE(secrets_dir.stat().st_mode)) == "0o755"
    assert sorted(os.listdir(atlas_root)) == ["docker-compose.yml", "secrets", "services"]
    assert os.listdir(secrets_dir) == []


def test_the_service_token_is_made_0600_where_the_filesystem_refuses_chmod(atlas_root, monkeypatch, capsys):
    """The file gets its mode when it is made, so a chmod that fails afterwards changes nothing."""
    token = atlas_root / "secrets" / "service-token"

    def refused_fchmod(fd, mode):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(os, "fchmod", refused_fchmod)
    old_umask = os.umask(0)  # with no umask, only the mode given at creation keeps the file private
    try:
        rc = init.main(["--yes", "--skip-download", "--no-color"])
    finally:
        os.umask(old_umask)

    assert rc == 0
    assert oct(stat.S_IMODE(token.stat().st_mode)) == "0o600"
    assert f"Wrote {token} (mode 0600)" in capsys.readouterr().out


def test_a_missing_secrets_dir_is_made_0700_where_the_filesystem_refuses_chmod(atlas_root, monkeypatch):
    """The folder gets its mode when it is made, so a chmod that fails afterwards changes nothing."""
    secrets_dir = atlas_root / "secrets"
    real_chmod = os.chmod

    def chmod(path, mode, *args, **kwargs):
        if os.fspath(path) == str(secrets_dir):
            raise PermissionError(1, "Operation not permitted", os.fspath(path))
        return real_chmod(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "chmod", chmod)

    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 0
    assert oct(stat.S_IMODE(secrets_dir.stat().st_mode)) == "0o700"
    assert (secrets_dir / "endpoint-key").exists()


def test_a_full_disk_during_the_token_write_is_the_error_the_caller_gets(tmp_path, monkeypatch):
    """The cleanup after the failed write must not hide the first error, and it leaves no temporary file."""
    def fsync_on_a_full_disk(fd):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "fsync", fsync_on_a_full_disk)
    (tmp_path / "secrets").mkdir(mode=0o700)

    with pytest.raises(OSError) as raised:
        init._step_write_service_token(str(tmp_path), init._parse_args(["--yes"]))

    assert raised.value.errno == errno.ENOSPC
    assert list((tmp_path / "secrets").iterdir()) == []


def test_colour_marks_the_header_the_loose_folder_and_the_incomplete_setup(atlas_root, monkeypatch, capsys):
    secrets_dir = atlas_root / "secrets"
    secrets_dir.mkdir()
    secrets_dir.chmod(0o755)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = init.main(["--skip-download"])

    assert rc == 1
    out = capsys.readouterr().out
    assert out.startswith(f"{init.BOLD}atlas init{init.RESET} — first-run wizard")
    assert f"  {init.YELLOW}secrets/ exists with loose permissions (0o755).{init.RESET}\n" in out
    assert f"  {init.RED}Setup incomplete: endpoint-key was not written.{init.RESET}\n" in out


def test_a_tier_with_no_installable_model_is_refused_in_red(atlas_root, monkeypatch, capsys):
    monkeypatch.setattr(init, "_step_select_model", lambda *a, **kw: None)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)

    rc = init.main(["--yes", "--skip-download"])

    assert rc == 1
    out = capsys.readouterr().out
    assert f"  {init.RED}No installable model found for tier=" in out
    assert out.endswith(f".{init.RESET}\n")
    assert not (atlas_root / ".env").exists()


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("flags, stdin_is_tty", [
    (["--yes"], True),
    ([], False),
], ids=["yes-flag-on-a-tty", "stdin-not-a-tty"])
def test_no_prompt_with_yes_or_without_a_tty(atlas_root, monkeypatch, flags, stdin_is_tty):
    """--yes, or a stdin that is not a TTY (CI, piped input), takes the
    defaults without calling input(); a prompt there would hang CI."""
    monkeypatch.setattr("sys.stdin.isatty", lambda: stdin_is_tty)

    def fail_on_prompt(*args, **kwargs):
        raise AssertionError("the wizard called input()")
    monkeypatch.setattr("builtins.input", fail_on_prompt)

    rc = init.main([*flags, "--skip-download", "--no-color"])
    assert rc == 0
    assert (atlas_root / ".env").is_file()


@pytest.mark.parametrize("answer, expected_rc, files_written", [
    ("n", 1, False),
    ("", 0, True),
], ids=["n-declines-and-writes-nothing", "enter-accepts-the-default"])
def test_answer_at_the_model_prompt(atlas_root, monkeypatch, answer, expected_rc, files_written):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *a, **kw: answer)
    rc = init.main(["--skip-download", "--no-color"])
    assert rc == expected_rc
    assert (atlas_root / ".env").is_file() is files_written
    assert (atlas_root / "secrets").is_dir() is files_written


@pytest.fixture
def model_install_calls(monkeypatch):
    """Records each `atlas model install` call instead of downloading."""
    calls = []

    def record(argv):
        calls.append(argv)
        return 0
    monkeypatch.setattr(init.model, "main", record)
    return calls


# The fallback model of the medium tier needs 9.6 GiB by the estimate.
# An 8 GB card has 8.0 GiB and an 8 GB Mac has 5.3 GiB of graphics memory.
@pytest.mark.parametrize("vendor, name, vram_gb, platform, system_arch, fits", [
    ("nvidia", "NVIDIA RTX 3050 8GB", 8.0, "linux", "x86_64", False),
    ("apple", "Apple M2 8GB", 8.0, "darwin", "aarch64", False),
    ("nvidia", "NVIDIA RTX 3080 10GB", 10.0, "linux", "x86_64", True),
    ("apple", "Apple M2 16GB", 16.0, "darwin", "aarch64", True),
    ("nvidia", "NVIDIA RTX 4090", 24.0, "linux", "x86_64", True),
], ids=["nvidia-8", "apple-8", "nvidia-10", "apple-16", "nvidia-24"])
def test_yes_stops_before_the_download_of_a_model_that_does_not_fit(
        atlas_root, monkeypatch, capsys, model_install_calls,
        vendor, name, vram_gb, platform, system_arch, fits):
    gpu = _single_gpu_probe(vendor, name, vram_gb, platform=platform, system_arch=system_arch)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: gpu)

    rc = init.main(["--yes", "--no-color"])

    assert rc == (0 if fits else 1)
    out = capsys.readouterr().out
    assert ("most likely does not fit" in out) is (not fits)
    assert ("Model not selected" in out) is (not fits)
    assert "User declined" not in out
    assert bool(model_install_calls) is fits
    assert (atlas_root / ".env").is_file() is fits
    assert (atlas_root / "secrets").exists() is fits


@pytest.mark.parametrize("answer, expected_rc, files_written", [
    ("", 1, False),
    ("y", 0, True),
], ids=["enter-keeps-the-default-no", "y-continues"])
def test_an_8_gb_card_asks_once_and_defaults_to_no(
        atlas_root, monkeypatch, model_install_calls, answer, expected_rc, files_written):
    gpu = _single_gpu_probe("nvidia", "NVIDIA RTX 3050 8GB", 8.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: gpu)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    prompts = []

    def answer_prompt(prompt, *args, **kwargs):
        prompts.append(prompt)
        return answer
    monkeypatch.setattr("builtins.input", answer_prompt)

    rc = init.main(["--no-color"])

    assert rc == expected_rc
    assert prompts == ["  Use gemma-4-12b-it-Q4_K_M? [y/N] "]
    assert (atlas_root / ".env").is_file() is files_written


@pytest.mark.parametrize("expected_sha, expected_rc, result", [
    pytest.param(SPARSE_MODEL_SHA256, 0, "  verified (sha256)", id="match"),
    pytest.param("f" * 64, 1, "SHA256 mismatch", id="mismatch"),
    pytest.param(None, 0, "  not verified", id="no-expected-hash"),
])
def test_an_installed_model_is_checked_before_its_reuse(
        atlas_root, monkeypatch, capsys, model_install_calls, expected_sha, expected_rc, result):
    entry = replace(model_registry.first_installable(), sha256=expected_sha)
    monkeypatch.setattr(model_registry, "REGISTRY", [entry])
    model_file = atlas_root / "models" / entry.model_file
    model_file.parent.mkdir()
    with model_file.open("wb") as stream:
        stream.truncate(SPARSE_MODEL_SIZE)

    rc = init.main(["--yes", "--no-color"])

    assert rc == expected_rc
    assert result in capsys.readouterr().out
    assert model_install_calls == []
    assert model_file.stat().st_size == SPARSE_MODEL_SIZE
    assert (atlas_root / ".env").is_file() is (expected_rc == 0)


def test_an_installed_model_that_cannot_be_read_stops_the_setup(
        atlas_root, monkeypatch, capsys, model_install_calls):
    model_file = atlas_root / "models" / model_registry.first_installable().model_file
    model_file.parent.mkdir()
    with model_file.open("wb") as stream:
        stream.truncate(SPARSE_MODEL_SIZE)

    def refuse(path):
        raise PermissionError("permission denied")
    monkeypatch.setattr(model_registry, "compute_sha256", refuse)

    rc = init.main(["--yes", "--no-color"])

    assert rc == 1
    assert f"not verified: cannot read {model_file}: permission denied" in capsys.readouterr().out
    assert model_install_calls == []
    assert model_file.stat().st_size == SPARSE_MODEL_SIZE
    assert not (atlas_root / ".env").exists()


def test_a_dry_run_does_not_read_an_installed_model(atlas_root, monkeypatch, capsys):
    model_file = atlas_root / "models" / model_registry.first_installable().model_file
    model_file.parent.mkdir()
    with model_file.open("wb") as stream:
        stream.truncate(SPARSE_MODEL_SIZE)

    def no_hashing(path):
        raise AssertionError("a dry run must not read the model file")
    monkeypatch.setattr(model_registry, "compute_sha256", no_hashing)

    rc = init.main(["--yes", "--dry-run", "--no-color"])

    out = capsys.readouterr().out
    assert rc == 0
    assert "Already installed" in out
    assert "verified" not in out


def test_skip_download_writes_the_settings_on_an_8_gb_card(atlas_root, monkeypatch, capsys, model_install_calls):
    gpu = _single_gpu_probe("nvidia", "NVIDIA RTX 3050 8GB", 8.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: gpu)

    rc = init.main(["--yes", "--skip-download", "--no-color"])

    assert rc == 0
    assert "most likely does not fit" in capsys.readouterr().out
    assert model_install_calls == []
    assert (atlas_root / ".env").is_file()


@pytest.mark.parametrize("options", [[], ["--yes", "--gpu-position", "2"]])
def test_the_selected_gpu_goes_into_env(atlas_root, monkeypatch, options):
    """On a host with two GPUs the wizard offers the largest as the default.
    The user picks position 2, so .env names that GPU."""
    big = tier.GPUInfo(vendor="nvidia", name="NVIDIA RTX 4090", vram_gb=24.0, index=0)
    small = tier.GPUInfo(vendor="nvidia", name="NVIDIA RTX 3060", vram_gb=12.0, index=1)
    two_gpus = tier.Probe(
        has_gpu=True, gpu_name=big.name, gpu_vendor="nvidia", vram_gb=24.0,
        gpu_count=2, gpus=[big, small], system_ram_gb=64.0, cpu_cores=16,
        disk_free_gb=500.0, platform="linux")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: two_gpus)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    answers = iter([] if options else ["2", ""])
    monkeypatch.setattr("builtins.input", lambda *a, **kw: next(answers))

    rc = init.main(["--skip-download", "--no-color", *options])

    assert rc == 0
    settings = (atlas_root / ".env").read_text()
    assert "ATLAS_GPU_INDEX=1" in settings
    assert "# Tier: medium " in settings


def test_unavailable_gpu_position_stops_before_setup(atlas_root, capsys):
    assert init.main(["--yes", "--skip-download", "--gpu-position", "3"]) == 1
    assert "No GPU at position 3" in capsys.readouterr().err
    assert not (atlas_root / ".env").exists()


@pytest.mark.parametrize("env, picked", [
    pytest.param({}, "NVIDIA RTX 4090", id="the-largest-without-an-override"),
    pytest.param({"ATLAS_GPU_VENDOR": "amd"}, "AMD Radeon RX 7600", id="the-vendor-named"),
    pytest.param({"ATLAS_GPU_INDEX": "1"}, "NVIDIA RTX 3060", id="the-index-named"),
    pytest.param({"ATLAS_GPU_INDEX": "one"}, "NVIDIA RTX 4090", id="an-index-that-is-not-a-number-is-ignored"),
])
def test_the_gpu_named_in_the_environment_is_picked(monkeypatch, env, picked):
    monkeypatch.delenv("ATLAS_GPU_VENDOR", raising=False)
    monkeypatch.delenv("ATLAS_GPU_INDEX", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    three_gpus = tier.Probe(has_gpu=True, gpu_count=3, gpus=[
        tier.GPUInfo(vendor="nvidia", name="NVIDIA RTX 4090", vram_gb=24.0, index=0),
        tier.GPUInfo(vendor="nvidia", name="NVIDIA RTX 3060", vram_gb=12.0, index=1),
        tier.GPUInfo(vendor="amd", name="AMD Radeon RX 7600", vram_gb=8.0, index=0),
    ])

    gpu = init._pick_gpu(three_gpus, argparse.Namespace(yes=True, gpu_position=None))

    assert gpu.name == picked


# ---------------------------------------------------------------------------
# Backend choice per GPU (ROCm, Metal #32, Vulkan PC-114, arm64 #115)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("system_arch, expected_backend, rocm_note_shown, color", [
    ("x86_64", "rocm", False, False),
    ("aarch64", "vulkan", True, False),
    ("aarch64", "vulkan", True, True),
], ids=["x86_64-gets-rocm", "aarch64-falls-back-to-vulkan", "aarch64-with-color"])
def test_amd_gpu_backend_depends_on_the_cpu_architecture(
        atlas_root, monkeypatch, capsys, system_arch, expected_backend, rocm_note_shown, color):
    """ROCm has no arm64 release, so an AMD GPU on aarch64 gets Vulkan
    (Mesa RADV is multi-arch) and a note that says why."""
    amd_probe = _single_gpu_probe("amd", "AMD Radeon RX 7900 XTX", 24.0,
                                  system_arch=system_arch)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: amd_probe)
    monkeypatch.setattr(tier, "vulkan_available", lambda: True)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    rc = init.main(["--yes", "--skip-download", *([] if color else ["--no-color"])])
    assert rc == 0
    out = capsys.readouterr().out
    assert ("ROCm has no aarch64 release" in out) is rocm_note_shown
    assert (f"{init.YELLOW}Note: ROCm" in out) is color
    assert (f"aarch64 release.{init.RESET}" in out) is color
    body = (atlas_root / ".env").read_text()
    assert f"ATLAS_BACKEND={expected_backend}" in body
    assert "ATLAS_GPU_VENDOR=amd" in body
    assert "ATLAS_GPU_INDEX=0" in body
    # The .env header names the compose override file the backend needs.
    assert f"docker-compose.{expected_backend}.yml" in body


@pytest.mark.parametrize("flags, banner_shown, color", [
    ([], True, False),
    (["--backend", "metal"], False, False),
    ([], True, True),
], ids=["auto-detected", "forced-with-backend-metal", "auto-detected-with-color"])
def test_apple_silicon_gets_the_hybrid_metal_env(
        atlas_root, monkeypatch, capsys, flags, banner_shown, color):
    """Apple Silicon gets native llama-server (Metal) + Docker for the rest.
    Auto-detection shows a recommendation banner that --yes accepts;
    --backend metal skips the banner and writes the same .env."""
    apple = _single_gpu_probe("apple", "Apple M3 Max 32GB", 32.0,
                              platform="darwin", system_arch="aarch64")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: apple)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    rc = init.main(["--yes", "--skip-download", *([] if color else ["--no-color"]), *flags])
    assert rc == 0
    out = capsys.readouterr().out
    assert ("Apple Silicon detected" in out) is banner_shown
    assert (f"{init.GREEN}Apple Silicon detected" in out) is color
    # The setup-script prerequisite and its docs are pointed to.
    assert "scripts/install/atlas-setup-macos.sh" in out
    assert "SETUP_MACOS.md" in out
    body = (atlas_root / ".env").read_text()
    assert "ATLAS_BACKEND=metal" in body
    # The .env header explains the two-step start: native launcher, then `atlas serve`.
    assert body.index("./scripts/install/atlas-llama-macos.sh") < body.index("atlas serve")
    assert "docker-compose" not in body


def test_apple_silicon_declining_the_metal_setup_writes_nothing(
        atlas_root, monkeypatch, capsys):
    apple = _single_gpu_probe("apple", "Apple M3 Max 18GB", 18.0,
                              platform="darwin", system_arch="aarch64")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: apple)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *a, **kw: "n")
    rc = init.main(["--skip-download", "--no-color"])  # no --yes, so it asks
    assert rc == 1
    out = capsys.readouterr().out
    # The refusal names the setup script, and no model is offered.
    assert "Run ./scripts/install/atlas-setup-macos.sh, then run `atlas init` again." in out
    assert "--backend vulkan" not in out
    assert "Recommended:" not in out
    assert not (atlas_root / ".env").exists()


@pytest.mark.parametrize("probe", [
    _single_gpu_probe("apple", "Apple M3 Max 18GB", 18.0, platform="linux", system_arch="aarch64"),
    _single_gpu_probe("nvidia", "NVIDIA RTX 4090", 24.0, platform="darwin"),
], ids=["an-apple-gpu-off-macos", "another-gpu-on-macos"])
def test_only_an_apple_gpu_on_macos_gets_the_metal_setup_banner(atlas_root, monkeypatch, capsys, probe):
    """The native Metal setup is for an Apple GPU on macOS only."""
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: probe)
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 0
    assert "Apple Silicon detected" not in capsys.readouterr().out


@pytest.mark.parametrize("vulkan_on_host, answer, written, color", [
    (True, "", True, False),
    (True, "n", False, False),
    (False, "", False, False),
    (True, "", True, True),
], ids=["vulkan-accepted", "vulkan-declined", "no-vulkan-on-the-host", "vulkan-with-color"])
def test_a_gpu_without_a_packaged_backend_is_offered_vulkan(
        atlas_root, monkeypatch, capsys, vulkan_on_host, answer, written, color):
    """Intel Arc's SYCL backend is not packaged yet. The wizard says so and
    offers Vulkan when the host has it. Without Vulkan, or when the user
    declines it, the wizard stops before the model prompt and writes nothing."""
    intel = _single_gpu_probe("intel", "Intel Arc A770", 16.0)
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: intel)
    monkeypatch.setattr(tier, "vulkan_available", lambda: vulkan_on_host)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *a, **kw: answer)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True)
    rc = init.main(["--skip-download", *([] if color else ["--no-color"])])
    out = capsys.readouterr().out
    assert "which is not yet packaged" in out
    assert (f"{init.YELLOW}Selected GPU vendor" in out) is color
    assert ("Vulkan universal backend is available" in out) is vulkan_on_host
    assert (f"{init.GREEN}Vulkan universal backend" in out) is color
    assert ("Recommended:" in out) is written
    assert rc == (0 if written else 1)
    assert (atlas_root / ".env").exists() is written


@pytest.mark.parametrize("probe", [
    _single_gpu_probe("nvidia", "NVIDIA RTX 4090", 24.0),
    _single_gpu_probe("intel", "Intel Arc A770", 16.0),
], ids=["nvidia-has-cuda", "intel-sycl-not-packaged"])
def test_backend_vulkan_flag_wins_over_the_gpu_vendor(atlas_root, monkeypatch, capsys, probe):
    """On a GPU of a Linux host, --backend vulkan writes the Vulkan .env.
    It skips the vendor's own backend and the not-yet-packaged refusal
    (Intel's SYCL)."""
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: probe)
    rc = init.main(["--yes", "--skip-download", "--no-color", "--backend", "vulkan"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "--backend vulkan requested" in out
    body = (atlas_root / ".env").read_text()
    assert "ATLAS_BACKEND=vulkan" in body
    # Without the override file in the header, an operator could start the
    # stack with the base file alone, which runs the CUDA image.
    assert "deploy/compose/docker-compose.vulkan.yml" in body


@pytest.mark.parametrize("backend_args, written", [(["--backend", "vulkan"], True), ([], False)],
                         ids=["vulkan", "cuda"])
def test_the_host_group_numbers_go_into_env_for_a_gpu_overlay(atlas_root, monkeypatch, backend_args, written):
    monkeypatch.setattr(init, "_host_group_ids", lambda: {"ATLAS_VIDEO_GID": "44", "ATLAS_RENDER_GID": "992"})

    assert init.main(["--yes", "--skip-download", "--no-color", *backend_args]) == 0

    body = (atlas_root / ".env").read_text()
    assert ("ATLAS_VIDEO_GID=44\nATLAS_RENDER_GID=992\n" in body) is written
    assert (f"ATLAS_LLAMA_USER={os.getuid()}:{os.getgid()}\n" in body) is written


def test_a_group_the_host_does_not_have_stays_out_of_the_group_numbers(monkeypatch):
    def getgrnam(name):
        if name == "render":
            raise KeyError(name)
        return grp.struct_group(("video", "x", 44, []))
    monkeypatch.setattr(grp, "getgrnam", getgrnam)

    assert init._host_group_ids() == {"ATLAS_VIDEO_GID": "44"}


@pytest.mark.parametrize("vulkaninfo_on_path, has_dev_dri, platform, expected", [
    (True, False, "linux", True),
    (False, True, "linux", True),
    (False, False, "darwin", False),
    (False, False, "linux", False),
], ids=["vulkaninfo-on-path", "dev-dri-exists", "macos-alone", "no-signal"])
def test_vulkan_available(monkeypatch, vulkaninfo_on_path, has_dev_dri, platform, expected):
    """True on any sign that Vulkan can run: vulkaninfo on PATH or /dev/dri
    (the Mesa drivers in the image do the rest). A Mac alone is no sign,
    because Docker on macOS cannot use the GPU. With no sign and no detected
    GPU it is False, so the wizard refuses instead of writing a .env that
    can't boot."""
    monkeypatch.setattr("shutil.which",
                        lambda name: "/usr/bin/vulkaninfo" if vulkaninfo_on_path else None)
    monkeypatch.setattr("os.path.exists", lambda path: has_dev_dri and path == "/dev/dri")
    monkeypatch.setattr("sys.platform", platform)
    monkeypatch.setattr(tier, "detect_gpu", lambda: [])
    assert tier.vulkan_available() is expected


@pytest.mark.parametrize("backend", ["vulkan", "cuda", "rocm"])
def test_a_docker_backend_is_refused_on_a_mac(atlas_root, monkeypatch, capsys, backend):
    """Docker on macOS cannot use the GPU. A Docker backend stops the wizard
    before it writes any file, and the output names the Metal setup."""
    apple = _single_gpu_probe("apple", "Apple M3 Max 18GB", 18.0,
                              platform="darwin", system_arch="aarch64")
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: apple)
    rc = init.main(["--yes", "--skip-download", "--no-color", "--backend", backend])
    assert rc == 1
    out = capsys.readouterr().out
    assert f"--backend {backend} does not work on a Mac" in out
    assert "docs/guides/SETUP_MACOS.md" in out
    assert not (atlas_root / ".env").exists()


@pytest.mark.parametrize("probe, arch_line_shown", [
    (_single_gpu_probe("nvidia", "NVIDIA GB10", 128.0, system_arch="aarch64"), True),
    (_single_gpu_probe("nvidia", "NVIDIA RTX 5060 Ti", 16.0), False),
], ids=["dgx-spark-aarch64", "rtx-on-x86_64"])
def test_probe_names_the_architecture_only_off_x86_64(
        atlas_root, monkeypatch, capsys, probe, arch_line_shown):
    """arm64 users get a line that points to SETUP.md#arm64; on the common
    x86_64 host that line would be noise."""
    monkeypatch.setattr(tier, "probe", lambda install_dir=None: probe)
    rc = init.main(["--yes", "--skip-download", "--no-color"])
    assert rc == 0  # CUDA on DGX Spark (aarch64) is supported
    out = capsys.readouterr().out
    assert ("Architecture:" in out) is arch_line_shown
    assert ("Architecture: aarch64 (see docs/guides/SETUP.md#arm64" in out) is arch_line_shown
