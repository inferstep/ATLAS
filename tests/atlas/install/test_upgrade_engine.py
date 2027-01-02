"""Upgrade/rollback engine — the restore-on-failure guarantee.

Uses a fake Steps that records calls and can be told to fail at a chosen
stage, plus a temp ATLAS root with a .env. No Docker, no registry, no
network — the orchestration and restore path are exercised directly.
"""

import json
import os

import pytest

from atlas import upgrade_engine as eng


@pytest.fixture(autouse=True)
def _no_shell_profile(monkeypatch):
    # A COMPOSE_PROFILES value in the shell decides whether .env is the .env of a 3.x install.
    monkeypatch.delenv("COMPOSE_PROFILES", raising=False)


def _root(tmp_path, tag="v1.0.0"):
    """A root with the .env of a 4.x install."""
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    (tmp_path / ".env").write_text(
        f"ATLAS_MODEL_FILE=m.gguf\nATLAS_IMAGE_TAG={tag}\nCOMPOSE_PROFILES=endpoint\nOTHER=keep\n")
    return str(tmp_path)


class FakeSteps:
    """Records the sequence of side-effects; fails on demand."""

    def __init__(self, fail_on=None, ready=True, smoke=True):
        self.calls = []
        self.fail_on = fail_on          # "verify" | "pull" | "up" | None
        self._ready = ready
        self._smoke = smoke
        self.tag_writes = []

    def as_steps(self, atlas_root):
        def set_tag(root, tag):
            self.calls.append(("set_env_tag", tag))
            self.tag_writes.append(tag)
            # mirror the real writer so read_env_tag reflects it
            _write_env_tag(root, tag)

        def pull(root):
            self.calls.append(("pull", eng.read_env_tag(root)))
            if self.fail_on == "pull":
                raise eng.UpgradeError("pull failed (simulated)")

        def up(root):
            self.calls.append(("up", eng.read_env_tag(root)))
            if self.fail_on == "up":
                raise eng.UpgradeError("up failed (simulated)")

        def verify(root, tag):
            self.calls.append(("verify", tag))
            if self.fail_on == "verify":
                raise eng.UpgradeError("bad signature (simulated)")

        def readiness(root):
            self.calls.append(("readiness", eng.read_env_tag(root)))
            return self._ready

        return eng.Steps(
            snapshot_digests=lambda root: {"atlas-proxy": "sha256:old"},
            set_env_tag=set_tag,
            pull=pull,
            up=up,
            readiness=readiness,
            smoke=lambda root: self._smoke,
            verify_signatures=verify,
            log=lambda m: self.calls.append(("log", m)),
        )


def _write_env_tag(root, tag):
    path = os.path.join(root, ".env")
    lines, found = [], False
    with open(path) as fh:
        for line in fh:
            if line.startswith("ATLAS_IMAGE_TAG="):
                lines.append(f"ATLAS_IMAGE_TAG={tag}\n")
                found = True
            else:
                lines.append(line)
    if not found:
        lines.append(f"ATLAS_IMAGE_TAG={tag}\n")
    with open(path, "w") as fh:
        fh.writelines(lines)


def test_successful_upgrade_finalizes_on_target(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps()
    res = eng.run_upgrade(root, "v2.0.0", fake.as_steps(root), "stamp1")
    assert res["status"] == "upgraded"
    assert eng.read_env_tag(root) == "v2.0.0"
    # a restore point was recorded pointing back to v1.0.0
    point = eng.read_restore_point(root)
    assert point["previous_tag"] == "v1.0.0"
    assert point["target_tag"] == "v2.0.0"


def test_failed_pull_restores_previous_release(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(fail_on="pull")
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_upgrade(root, "v2.0.0", steps, "stamp2")
    assert "Automatically restored" in str(ei.value)
    # .env is back on the previous tag
    assert eng.read_env_tag(root) == "v1.0.0"


def test_failed_readiness_restores(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(ready=False)
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError):
        eng.run_upgrade(root, "v2.0.0", steps, "stamp3")
    assert eng.read_env_tag(root) == "v1.0.0"
    # the last up() during restore ran on the previous tag
    up_tags = [tag for (call, tag) in fake.calls if call == "up"]
    assert up_tags[-1] == "v1.0.0"


def test_failed_smoke_restores(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(smoke=False)
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_upgrade(root, "v2.0.0", steps, "stamp4")
    assert "smoke" in str(ei.value)
    assert eng.read_env_tag(root) == "v1.0.0"


def test_env_backup_preserves_other_keys(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(fail_on="up")
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError):
        eng.run_upgrade(root, "v2.0.0", steps, "stamp5")
    # restore brought back the full .env, not just the tag
    env = (tmp_path / ".env").read_text()
    assert "OTHER=keep" in env
    assert "ATLAS_IMAGE_TAG=v1.0.0" in env


def test_noop_when_already_on_target(tmp_path):
    root = _root(tmp_path, "v2.0.0")
    fake = FakeSteps()
    res = eng.run_upgrade(root, "v2.0.0", fake.as_steps(root), "stamp6")
    assert res["status"] == "noop"
    # no pull/up attempted
    assert not [c for c in fake.calls if c[0] in ("pull", "up")]


def test_rollback_to_restore_point(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps()
    eng.run_upgrade(root, "v2.0.0", fake.as_steps(root), "stamp7")
    assert eng.read_env_tag(root) == "v2.0.0"
    # now roll back
    fake2 = FakeSteps()
    res = eng.run_rollback(root, fake2.as_steps(root))
    assert res["status"] == "rolled-back"
    assert res["target_tag"] == "v1.0.0"
    assert eng.read_env_tag(root) == "v1.0.0"


def test_rollback_to_explicit_tag(tmp_path):
    root = _root(tmp_path, "v2.0.0")
    fake = FakeSteps()
    res = eng.run_rollback(root, fake.as_steps(root), target_tag="v1.5.0")
    assert res["status"] == "rolled-back"
    assert eng.read_env_tag(root) == "v1.5.0"
    # The signatures of the target tag are verified before anything is
    # pulled or started.
    assert [c for c in fake.calls if c[0] != "log"] == [
        ("verify", "v1.5.0"), ("set_env_tag", "v1.5.0"), ("pull", "v1.5.0"), ("up", "v1.5.0"), ("readiness", "v1.5.0")]


def test_rollback_with_a_bad_signature_changes_nothing(tmp_path):
    root = _root(tmp_path, "v2.0.0")
    fake = FakeSteps(fail_on="verify")
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_rollback(root, steps, target_tag="v1.5.0")
    assert "bad signature (simulated)" in str(ei.value)
    assert [c for c in fake.calls if c[0] != "log"] == [("verify", "v1.5.0")]
    assert eng.read_env_tag(root) == "v2.0.0"


def test_the_rollback_command_hands_the_engine_the_real_signature_step(tmp_path, monkeypatch):
    from atlas.commands import rollback, upgrade
    root = _root(tmp_path, "v2.0.0")
    monkeypatch.setattr(rollback.cli_env, "atlas_root", lambda: root)
    given = {}

    def run_rollback(atlas_root, steps, target_tag=None):
        given["steps"], given["tag"] = steps, target_tag
        return {"status": "rolled-back", "target_tag": target_tag}

    monkeypatch.setattr(rollback.eng, "run_rollback", run_rollback)
    assert rollback.main(["--to", "1.5.0", "--yes"]) == 0
    assert given["tag"] == "1.5.0"
    assert given["steps"].verify_signatures is upgrade._verify_signatures


@pytest.mark.parametrize("cosign_says, words", [
    pytest.param("Error: no signatures found",
                 "cosign found no signature it can read for ghcr.io/inferstep/atlas-proxy:3.1.6. "
                 "Install cosign 3 or newer and try again", id="no signature it can read: install cosign 3"),
    pytest.param("Error: none of the expected identities matched",
                 "signature verification failed for ghcr.io/inferstep/atlas-proxy:3.1.6", id="another failed check"),
])
def test_a_failed_signature_check_refuses_with_words_that_fit_it(tmp_path, monkeypatch, cosign_says, words):
    from atlas.commands import upgrade
    root = _root(tmp_path, "v2.0.0")
    cosign = tmp_path / "bin" / "cosign"
    cosign.parent.mkdir()
    cosign.write_text(f"#!/bin/sh\necho '{cosign_says}' >&2\nexit 1\n")
    cosign.chmod(0o755)
    monkeypatch.setenv("PATH", f"{cosign.parent}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("ATLAS_UPGRADE_SKIP_VERIFY", raising=False)
    monkeypatch.setattr(upgrade, "_target_images", lambda root, tag: [f"ghcr.io/inferstep/atlas-proxy:{tag}"])
    with pytest.raises(eng.UpgradeError) as ei:
        upgrade._verify_signatures(root, "3.1.6")
    assert str(ei.value).startswith(words)


def test_rollback_without_point_errors(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps()
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_rollback(root, steps)
    assert "no restore point" in str(ei.value)


def test_bad_signature_aborts_and_restores(tmp_path):
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(fail_on="verify")
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_upgrade(root, "v2.0.0", steps, "stampV")
    assert "Automatically restored" in str(ei.value)
    # never advanced past verify: no pull/up of the target
    up_target = [t for (c, t) in fake.calls if c == "up" and t == "v2.0.0"]
    assert not up_target
    assert eng.read_env_tag(root) == "v1.0.0"


def test_same_mutable_tag_refreshes_instead_of_noop(tmp_path):
    # `atlas upgrade` on the default install is latest -> latest; the
    # registry tag can move, so the staged flow must still run.
    root = _root(tmp_path, "latest")
    fake = FakeSteps()
    res = eng.run_upgrade(root, "latest", fake.as_steps(root), "stampR")
    assert res["status"] == "refreshed"
    assert ("pull", "latest") in fake.calls


def test_same_release_tag_noops(tmp_path):
    root = _root(tmp_path, "v2.0.0")
    fake = FakeSteps()
    res = eng.run_upgrade(root, "v2.0.0", fake.as_steps(root), "stampN")
    assert res["status"] == "noop"
    assert not [c for c in fake.calls if c[0] == "pull"]


def test_tag_mutability_classification():
    assert eng.tag_is_mutable("latest")
    assert eng.tag_is_mutable("dev")
    assert not eng.tag_is_mutable("v2.0.0")
    assert not eng.tag_is_mutable("v2.0.0-rc.1")


def test_restore_never_pulls_the_previous_tag(tmp_path):
    # A mutable previous tag could have moved; restore must come up on
    # the locally cached images, not re-pull.
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(ready=False)
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError):
        eng.run_upgrade(root, "v2.0.0", steps, "stampP")
    pulls = [t for (c, t) in fake.calls if c == "pull"]
    assert pulls == ["v2.0.0"]  # target staged once; no pull during restore
    assert eng.read_env_tag(root) == "v1.0.0"


def test_failed_restore_reports_both_failures(tmp_path):
    # fail_on="up" fails the upgrade's up AND the restore's up: the
    # error must carry the original cause and flag the failed restore,
    # not swallow either.
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(fail_on="up")
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_upgrade(root, "v2.0.0", steps, "stampF")
    msg = str(ei.value)
    assert "up failed (simulated)" in msg
    assert "ALSO failed" in msg


def test_rollback_to_missing_tag_restores_env(tmp_path):
    # A typo'd --to tag whose pull fails must not leave .env pointing
    # at it (every later compose up would fail).
    root = _root(tmp_path, "v1.0.0")
    fake = FakeSteps(fail_on="pull")
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_rollback(root, steps, target_tag="v9.9.9")
    assert eng.read_env_tag(root) == "v1.0.0"
    assert "restored to the previous tag" in str(ei.value)


def test_real_set_env_tag_appends_newline_first(tmp_path):
    # .env whose last line lacks a trailing newline: the appended tag
    # must not be glued onto it.
    from atlas.commands.upgrade import _set_env_tag
    root = _root(tmp_path, "v1.0.0")
    env = os.path.join(root, ".env")
    with open(env, "w") as fh:
        fh.write("ATLAS_CTX_SIZE=131072")  # no trailing newline, no tag
    _set_env_tag(root, "v2.0.0")
    with open(env) as fh:
        content = fh.read()
    assert "ATLAS_CTX_SIZE=131072\n" in content
    assert "ATLAS_IMAGE_TAG=v2.0.0\n" in content
    assert eng.read_env_tag(root) == "v2.0.0"


def test_normalize_image_tag_strips_v_from_semver():
    # Registry semver tags carry no leading v (git tag v3.1.3 publishes
    # atlas-*:3.1.3).
    assert eng.normalize_image_tag("v3.1.3") == "3.1.3"
    assert eng.normalize_image_tag("v3.1.3-rc.1") == "3.1.3-rc.1"
    assert eng.normalize_image_tag("3.1.3") == "3.1.3"
    assert eng.normalize_image_tag("latest") == "latest"
    assert eng.normalize_image_tag("dev") == "dev"
    assert eng.normalize_image_tag("sha-abc1234") == "sha-abc1234"


def test_unprefixed_semver_is_immutable():
    # The form the registry actually serves must be treated as a release
    # tag, or same-tag re-runs would refresh instead of noop.
    assert not eng.tag_is_mutable("3.1.3")
    assert not eng.tag_is_mutable("v3.1.3")
    assert eng.tag_is_mutable("latest")


@pytest.mark.parametrize("compose_says, digests", [
    pytest.param('{"Service": "proxy", "ID": "sha256:a"}\n{"Service": "v3", "ID": "sha256:b"}\n',
                 {"proxy": "sha256:a", "v3": "sha256:b"}, id="one-object-a-line"),
    pytest.param('[{"Service": "proxy", "ID": "sha256:a"}, {"Service": "v3", "ID": "sha256:b"}]\n',
                 {"proxy": "sha256:a", "v3": "sha256:b"}, id="one-array"),
    pytest.param('{"Service": "proxy", "Repository": "r1", "ID": "sha256:a", "Digest": "sha256:z"}\n'
                 '{"Repository": "r2", "Digest": "sha256:b"}\n',
                 {"proxy": "sha256:a", "r2": "sha256:b"}, id="service-and-id-first-then-repository-and-digest"),
    pytest.param('{"Service": "proxy", "ID": "sha256:a"}\n{"Service": "proxy", "ID": "sha256:b"}\n',
                 {"proxy": "sha256:b"}, id="a-service-on-two-lines-keeps-the-last"),
    # A blank line, a line that is not JSON, an entry that is not an object, and
    # entries with no service or no digest are skipped.
    pytest.param('\nnot json\n["proxy", {"Service": "v3"}, {"ID": "sha256:d"}]\n{"Service": "llama", "ID": "sha256:c"}\n',
                 {"llama": "sha256:c"}, id="what-is-skipped"),
])
def test_the_restore_point_reads_each_services_digest_from_compose(tmp_path, monkeypatch, compose_says, digests):
    from atlas.commands import upgrade
    monkeypatch.setattr(upgrade.compose_config, "command", lambda root, args: ["docker", "compose", *args])
    monkeypatch.setattr(upgrade.subprocess, "check_output", lambda cmd, **kwargs: compose_says)
    assert upgrade._snapshot_digests(str(tmp_path)) == digests


@pytest.mark.parametrize("digests, digest_lines", [
    pytest.param({"v3": "sha256:b", "proxy": "sha256:a"},
                 ["  current image digests:", "    proxy: sha256:a", "    v3: sha256:b"], id="digests-in-order"),
    pytest.param({}, ["  (no running images to diff against)"], id="no-running-images"),
])
def test_a_dry_run_prints_the_plan_and_changes_nothing(tmp_path, monkeypatch, capsys, digests, digest_lines):
    from atlas.commands import upgrade
    root = _root(tmp_path, "3.1.6")
    monkeypatch.setattr(upgrade.cli_env, "atlas_root", lambda: root)
    monkeypatch.setattr(upgrade, "_snapshot_digests", lambda atlas_root: digests)
    assert upgrade.main(["--dry-run", "--to", "4.0.0"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "upgrade plan: 3.1.6 → 4.0.0",
        *digest_lines,
        "  target digests resolve on `docker compose pull` at apply.",
        "  steps: verify signatures → record restore point → pull → up → readiness → smoke → finalize (auto-restore on failure).",
        "  (dry run — nothing changed)",
    ]
    assert eng.read_env_tag(root) == "3.1.6"


@pytest.mark.parametrize("result, last_line", [
    pytest.param({"status": "noop", "detail": "already on 4.0.0"}, "already on 4.0.0", id="nothing-to-do"),
    pytest.param({"status": "refreshed", "target_tag": "latest"},
                 "Refreshed latest. For reversible upgrades, pin release tags (--to vX.Y.Z).", id="refreshed"),
    pytest.param({"status": "upgraded", "target_tag": "4.0.0"},
                 "Upgraded to 4.0.0. Roll back with: atlas rollback", id="upgraded"),
])
def test_the_upgrade_says_what_it_did(tmp_path, monkeypatch, capsys, result, last_line):
    from atlas.commands import upgrade
    root = _root(tmp_path, "3.1.6")
    monkeypatch.setattr(upgrade.cli_env, "atlas_root", lambda: root)
    monkeypatch.setattr(upgrade.eng, "run_upgrade", lambda *args, **kwargs: result)
    assert upgrade.main(["--to", "4.0.0", "--yes"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == last_line


ALL_SERVICES = "llama-server\nextra-service\nv3-service\natlas-endpoint\n"
ENDPOINT_SERVICES = "llama-server\nv3-service\natlas-endpoint\n"


def _record_compose(monkeypatch, upgrade, selected_services, rm_exit=0):
    """Replace Compose: it answers the two service lists, and returns each command that it gets."""
    commands = []

    def check_output(cmd, **kwargs):
        commands.append(cmd)
        return ALL_SERVICES if "--profile" in cmd else selected_services

    def call(cmd, **kwargs):
        commands.append(cmd)
        return rm_exit if "rm" in cmd else 0

    monkeypatch.setattr(upgrade.compose_config, "command", lambda root, args: ["docker", "compose", *args])
    monkeypatch.setattr(upgrade.subprocess, "check_output", check_output)
    monkeypatch.setattr(upgrade.subprocess, "call", call)
    return commands


def test_the_up_step_first_removes_the_containers_of_the_profile_that_is_not_selected(tmp_path, monkeypatch):
    from atlas.commands import upgrade
    commands = _record_compose(monkeypatch, upgrade, selected_services=ENDPOINT_SERVICES)

    upgrade._default_steps().up(str(tmp_path))

    assert commands == [
        ["docker", "compose", "--profile", "*", "config", "--services"],
        ["docker", "compose", "config", "--services"],
        ["docker", "compose", "rm", "--stop", "--force", "extra-service"],
        ["docker", "compose", "up", "-d", "--remove-orphans"],
    ]


def test_the_up_step_removes_nothing_when_each_service_is_selected(tmp_path, monkeypatch):
    from atlas.commands import upgrade
    commands = _record_compose(monkeypatch, upgrade, selected_services=ALL_SERVICES)

    upgrade._default_steps().up(str(tmp_path))

    assert commands == [
        ["docker", "compose", "--profile", "*", "config", "--services"],
        ["docker", "compose", "config", "--services"],
        ["docker", "compose", "up", "-d", "--remove-orphans"],
    ]


def test_a_failed_removal_stops_the_up_step_before_the_start(tmp_path, monkeypatch):
    from atlas.commands import upgrade
    commands = _record_compose(monkeypatch, upgrade, selected_services=ENDPOINT_SERVICES, rm_exit=1)
    steps = upgrade._default_steps()
    root = str(tmp_path)

    with pytest.raises(eng.UpgradeError):
        steps.up(root)

    assert commands[-1] == ["docker", "compose", "rm", "--stop", "--force", "extra-service"]


# The .env that `atlas init` of 3.1.8 writes: no COMPOSE_PROFILES line.
ENV_OF_3_1_8 = "ATLAS_MODEL_FILE=m.gguf\nATLAS_IMAGE_TAG=3.1.8\nOTHER=keep\n"


@pytest.mark.parametrize("env_text, shell_profiles, is_3x", [
    pytest.param("ATLAS_IMAGE_TAG=3.1.8\n", None, True, id="no-line"),
    pytest.param("COMPOSE_PROFILES=\n", None, True, id="empty-value"),
    pytest.param("COMPOSE_PROFILES=reference-client\n", None, True, id="reference-client"),
    pytest.param("COMPOSE_PROFILES=endpoint\n", None, False, id="endpoint"),
    pytest.param("ATLAS_IMAGE_TAG=3.1.8\n", "endpoint", False, id="endpoint-in-the-shell"),
])
def test_which_env_is_the_env_of_a_3x_install(tmp_path, monkeypatch, env_text, shell_profiles, is_3x):
    if shell_profiles:
        monkeypatch.setenv("COMPOSE_PROFILES", shell_profiles)
    (tmp_path / ".env").write_text(env_text)
    assert eng.is_3x_env(str(tmp_path / ".env")) is is_3x


@pytest.mark.parametrize("env_text, expected", [
    pytest.param("ATLAS_IMAGE_TAG=3.1.8\nOTHER=keep",
                 "ATLAS_IMAGE_TAG=4.0.0\nOTHER=keep\nCOMPOSE_PROFILES=endpoint\n", id="no-line-and-no-last-newline"),
    pytest.param("ATLAS_IMAGE_TAG=3.1.8\nCOMPOSE_PROFILES=\nOTHER=keep\n",
                 "ATLAS_IMAGE_TAG=4.0.0\nCOMPOSE_PROFILES=endpoint\nOTHER=keep\n", id="empty-value"),
    pytest.param("ATLAS_IMAGE_TAG=3.1.8\nCOMPOSE_PROFILES=reference-client\nOTHER=keep\n",
                 "ATLAS_IMAGE_TAG=4.0.0\nCOMPOSE_PROFILES=endpoint\nOTHER=keep\n", id="reference-client"),
])
def test_an_upgrade_of_a_3x_install_selects_the_endpoint_after_the_restore_point(tmp_path, env_text, expected):
    root = _root(tmp_path)
    (tmp_path / ".env").write_text(env_text)
    fake = FakeSteps()
    eng.run_upgrade(root, "4.0.0", fake.as_steps(root), "stamp3x")
    assert (tmp_path / ".env").read_text() == expected
    assert ("log", "set COMPOSE_PROFILES=endpoint in .env") in fake.calls
    backup = tmp_path / eng.read_restore_point(root)["env_backup"]
    assert backup.read_text() == env_text


def test_a_failed_upgrade_of_a_3x_install_puts_env_back_and_starts_nothing(tmp_path):
    root = _root(tmp_path)
    (tmp_path / ".env").write_text(ENV_OF_3_1_8)
    fake = FakeSteps(ready=False)
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_upgrade(root, "4.0.0", steps, "stampF3x")
    assert str(ei.value) == f"services did not become ready. {eng.CHECKOUT_TEXT}"
    # The only up is the one of the upgrade; no up and no tag write come after the failure.
    assert [c for c in fake.calls if c[0] != "log"] == [
        ("verify", "4.0.0"), ("set_env_tag", "4.0.0"), ("pull", "4.0.0"), ("up", "4.0.0"), ("readiness", "4.0.0")]
    backup = tmp_path / eng.read_restore_point(root)["env_backup"]
    assert (tmp_path / ".env").read_bytes() == backup.read_bytes() == ENV_OF_3_1_8.encode()


def test_a_read_only_env_of_a_3x_install_is_put_back(tmp_path):
    # A .env that root wrote (the bootstrap does this) can be read but not written by the user.
    # The upgrade replaces it through a temp file, and so does the put-back.
    root = _root(tmp_path)
    env = tmp_path / ".env"
    env.write_text(ENV_OF_3_1_8)
    env.chmod(0o444)
    steps = FakeSteps(fail_on="verify").as_steps(root)
    with pytest.raises(eng.UpgradeError):
        eng.run_upgrade(root, "4.0.0", steps, "stampR3x")
    assert env.read_text() == ENV_OF_3_1_8


def test_a_rollback_to_the_restore_point_of_a_3x_install_puts_env_back_and_starts_nothing(tmp_path):
    root = _root(tmp_path)
    (tmp_path / ".env").write_text(ENV_OF_3_1_8)
    eng.run_upgrade(root, "4.0.0", FakeSteps().as_steps(root), "stampB3x")
    fake = FakeSteps()
    steps = fake.as_steps(root)
    with pytest.raises(eng.UpgradeError) as ei:
        eng.run_rollback(root, steps)
    assert eng.CHECKOUT_TEXT in str(ei.value)
    assert [c for c in fake.calls if c[0] != "log"] == []
    assert (tmp_path / ".env").read_text() == ENV_OF_3_1_8


def test_a_restore_point_that_names_a_file_outside_its_folder_gives_no_3x_backup(tmp_path):
    (tmp_path / ".env.old").write_text(ENV_OF_3_1_8)
    assert eng.env_backup_of_3x_install(str(tmp_path), {"env_backup": ".env.old"}) is None


def test_a_rollback_does_not_copy_a_file_outside_the_restore_folder_to_env(tmp_path):
    root = _root(tmp_path, "4.0.0")
    env_before = (tmp_path / ".env").read_bytes()
    (tmp_path / "other.env").write_text("ATLAS_IMAGE_TAG=4.0.0\nCOMPOSE_PROFILES=endpoint\nOTHER=changed\n")
    (tmp_path / eng.RESTORE_DIR).mkdir()
    (tmp_path / eng.RESTORE_DIR / eng.RESTORE_POINT).write_text(
        json.dumps({"previous_tag": "4.0.0", "target_tag": "4.0.1", "env_backup": "other.env"}))
    fake = FakeSteps()

    result = eng.run_rollback(root, fake.as_steps(root))

    assert result == {"status": "rolled-back", "target_tag": "4.0.0"}
    assert (tmp_path / ".env").read_bytes() == env_before
    assert [c for c in fake.calls if c[0] != "log"] == [
        ("set_env_tag", "4.0.0"), ("up", "4.0.0"), ("readiness", "4.0.0")]


def test_the_rollback_command_puts_back_the_env_of_a_3x_install(tmp_path, monkeypatch, capsys):
    from atlas.commands import rollback
    root = _root(tmp_path)
    (tmp_path / ".env").write_text(ENV_OF_3_1_8)
    eng.run_upgrade(root, "4.0.0", FakeSteps().as_steps(root), "stampC3x")
    fake = FakeSteps()
    monkeypatch.setattr(rollback.cli_env, "atlas_root", lambda: root)
    monkeypatch.setattr(rollback, "_default_steps", lambda: fake.as_steps(root))
    assert rollback.main(["--yes"]) == 1
    assert eng.CHECKOUT_TEXT in capsys.readouterr().err
    # No signature check, no pull, no up and no readiness.
    assert [c for c in fake.calls if c[0] != "log"] == []
    backup = tmp_path / eng.read_restore_point(root)["env_backup"]
    assert (tmp_path / ".env").read_bytes() == backup.read_bytes() == ENV_OF_3_1_8.encode()


def test_a_rollback_to_a_3x_tag_refuses_before_any_change(tmp_path, monkeypatch, capsys):
    from atlas.commands import rollback
    root = _root(tmp_path, "4.0.0")
    env_before = (tmp_path / ".env").read_bytes()
    monkeypatch.setattr(rollback.cli_env, "atlas_root", lambda: root)
    monkeypatch.setattr(rollback, "_default_steps", lambda: FakeSteps().as_steps(root))
    assert rollback.main(["--to", "v3.1.8", "--yes"]) == 1
    assert capsys.readouterr().err.splitlines()[-1] == f"atlas rollback: cannot roll back to 3.1.8. {eng.CHECKOUT_TEXT}"
    assert (tmp_path / ".env").read_bytes() == env_before


@pytest.mark.parametrize("args", [
    pytest.param(["--dry-run"], id="dry-run"),
    pytest.param(["--yes"], id="yes"),
    pytest.param([], id="before-the-prompt"),
])
def test_on_a_3x_install_the_upgrade_first_prints_the_checkout_text(tmp_path, monkeypatch, capsys, args):
    from atlas.commands import upgrade
    root = _root(tmp_path)
    (tmp_path / ".env").write_text(ENV_OF_3_1_8)
    monkeypatch.setattr(upgrade.cli_env, "atlas_root", lambda: root)
    monkeypatch.setattr(upgrade, "_snapshot_digests", lambda atlas_root: {})
    monkeypatch.setattr("builtins.input", lambda prompt: "n")

    def run_upgrade(*args, **kwargs):
        print("the engine runs")
        return {"status": "upgraded", "target_tag": "4.0.0"}

    monkeypatch.setattr(upgrade.eng, "run_upgrade", run_upgrade)
    upgrade.main(["--to", "4.0.0", *args])
    out = capsys.readouterr().out.splitlines()
    assert out[0] == eng.CHECKOUT_TEXT
    assert len(out) > 1
    assert not [line for line in out if "auto-restore" in line]
