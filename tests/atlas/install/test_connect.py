"""Tests for atlas connect: the print path, the write, the removal and the refusals.

Each test works in a fake ATLAS install with a stub endpoint and a fake home folder. HOME and
XDG_CONFIG_HOME point into the test folder, so no test reads or changes the
real configuration of a client.
"""

import io
import json
import shutil
import stat
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from atlas.commands import connect

REPO = Path(__file__).resolve().parents[3]
KEY = "test-endpoint-key-0123456789"
OTHER_SECRETS = ("sk-other-secret", "header-secret-value")

# A user file with tabs, CRLF line ends, a member with no spaces, a key spelled
# with a \u escape, escaped quotes and slashes, text that is not ASCII, other
# top-level keys and another provider with two secrets.
ORIGINAL = r"""{
    "$schema": "https:\/\/opencode.ai\/config.json",
    "provider": {
        "other": {"npm":"@ai-sdk/openai-compatible","options":{"baseURL":"http://example.test/v1","apiKey":"sk-other-secret","headers":{"X-Token":"header-secret-value"}}}
    },
    "sh\u0061re": "manual",
    "instructions": ["Say \"hello\" in Café text."],
    "model": "other/model"
}
""".replace("    ", "\t").replace("\n", "\r\n").encode("utf-8")
# The end of the other provider: the ATLAS entry goes in at this place.
INSERT_AT = ORIGINAL.index(b"\r\n\t},")


class StubEndpoint(BaseHTTPRequestHandler):
    """Gives the context limit of the server in GET /v1/models to a request with the key."""

    def do_GET(self):
        accepted = self.path == "/v1/models" and self.headers.get("Authorization") == f"Bearer {KEY}"
        self.send_response(200 if accepted else 401)
        self.end_headers()
        if accepted:
            models = {"data": [{"id": "engine-model", "meta": {"n_ctx": self.server.context_limit}}]}
            self.wfile.write(json.dumps(models).encode())

    def log_message(self, *args):
        """Keep the test output free of request lines."""


@pytest.fixture
def endpoint():
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubEndpoint)
    server.context_limit = 32768
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()  # a stop waits one poll
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def install(tmp_path, monkeypatch, endpoint):
    """A fake ATLAS install on the port of the stub endpoint, made the current directory."""
    root = tmp_path / "atlas"
    root.mkdir()
    (root / "docker-compose.yml").write_text("# fake compose for tests\n")
    (root / ".env").write_text(f"ATLAS_MODEL_NAME=test-model\nATLAS_PROXY_PORT={endpoint.server_port}\n")
    (root / "secrets").mkdir()
    (root / "secrets").chmod(0o700)
    (root / "secrets" / "endpoint-key").write_text(KEY)
    (root / "secrets" / "endpoint-key").chmod(0o600)
    shutil.copytree(REPO / connect.PROFILES, root / connect.PROFILES)
    monkeypatch.chdir(root)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.delenv("ATLAS_PROXY_PORT", raising=False)
    return root


@pytest.fixture
def destination(tmp_path):
    return tmp_path / "config" / "opencode" / "opencode.json"


def atlas_entry(install, endpoint):
    return {
        "npm": "@ai-sdk/openai-compatible",
        "name": "ATLAS",
        "options": {
            "baseURL": f"http://127.0.0.1:{endpoint.server_port}/v1",
            "apiKey": "{file:" + str(install / "secrets" / "endpoint-key") + "}",
        },
        "models": {"test-model": {"name": "test-model",
                                  "limit": {"context": endpoint.context_limit, "output": 4096}}},
    }


def run_connect(capsys, *args):
    """Runs the command. Checks that no output holds the key or a secret of the other provider."""
    code = connect.main(list(args))
    out, err = capsys.readouterr()
    for secret in (KEY, *OTHER_SECRETS):
        assert secret not in out + err
    return code, out, err


def snapshot(folder):
    """Each path under folder with its mode and, for a file, its bytes."""
    return {str(path): (path.lstat().st_mode, path.read_bytes() if path.is_file() else None)
            for path in sorted(folder.rglob("*"))}


def backups(folder):
    return sorted(folder.glob("opencode.json.atlas-backup-*"))


class Terminal(io.StringIO):
    """Answers that the user types on a terminal."""

    def isatty(self):
        return True


class Interrupted(Terminal):
    """A terminal where the user presses Ctrl+C."""

    def readline(self, *args):
        raise KeyboardInterrupt


# ---------------------------------------------------------------------------
# The profile
# ---------------------------------------------------------------------------

def test_profile_version_is_the_pinned_client_version():
    profile = json.loads((REPO / connect.PROFILES / "opencode.json").read_text())
    lock = json.loads((REPO / "scripts/eval/phase0-client/package-lock.json").read_text())
    assert profile["version"] == lock["packages"]["node_modules/@opencode/cli"]["version"]


def test_crush_configuration_is_written_from_its_profile(install, endpoint, tmp_path, capsys):
    expected = (Path(__file__).parent / "crush-expected.json").read_text()
    expected = expected.replace("<port>", str(endpoint.server_port))
    expected = expected.replace("<key-path>", str(install / "secrets" / "endpoint-key"))

    code, out, _ = run_connect(capsys, "crush", "--write", "--yes", "--set-default")

    written = (tmp_path / "config" / "crush" / "crush.json").read_text()
    assert code == 0
    assert written == expected
    assert list(json.loads(expected)) == ["providers"]
    assert out.count("Select the ATLAS model in the client.") == 1
    assert KEY not in written


def test_crush_print_path_has_no_default_model(install, capsys):
    _, text, _ = run_connect(capsys, "crush")
    _, out, _ = run_connect(capsys, "crush", "--json")

    assert "default model" not in text
    assert "2." not in text
    assert json.loads(out)["default_model"] is None


def test_crush_preview_shows_a_key_command_and_masks_a_raw_key(install, tmp_path, capsys):
    reference = "$(cat '/other/place/endpoint-key')"
    config = tmp_path / "config" / "crush" / "crush.json"
    config.parent.mkdir(parents=True)

    config.write_text(json.dumps({"providers": {"atlas": {"api_key": reference}}}))
    _, with_reference, _ = run_connect(capsys, "crush", "--write", "--json")
    config.write_text(json.dumps({"providers": {"atlas": {"api_key": "sk-old-literal-key"}}}))
    _, with_raw_key, _ = run_connect(capsys, "crush", "--write", "--json")

    assert json.loads(with_reference)["changes"][0]["before"] == {"api_key": reference}
    assert json.loads(with_raw_key)["changes"][0]["before"] == {"api_key": "********"}
    assert "sk-old-literal-key" not in with_raw_key


def test_crush_remove_takes_out_the_entry_and_keeps_the_models_of_the_user(install, tmp_path, capsys):
    models = '"models": {"large": {"model":"test-model",   "provider": "atlas"}}'
    config = tmp_path / "config" / "crush" / "crush.json"
    config.parent.mkdir(parents=True)
    config.write_text('{\n  "providers": {"atlas": {"name": "ATLAS"}},\n  ' + models + '\n}\n')

    code, _, _ = run_connect(capsys, "crush", "--remove", "--yes")

    assert code == 0
    assert config.read_text() == '{\n  "providers": {},\n  ' + models + '\n}\n'


# ---------------------------------------------------------------------------
# The print path
# ---------------------------------------------------------------------------

def test_print_path_shows_the_block_and_writes_nothing(install, endpoint, destination, tmp_path, capsys):
    before = snapshot(tmp_path)

    code, out, _ = run_connect(capsys, "opencode")

    assert code == 0
    assert snapshot(tmp_path) == before
    assert str(destination) in out
    assert '"apiKey": "{file:' + str(install / "secrets" / "endpoint-key") + '}"' in out
    assert f'"baseURL": "http://127.0.0.1:{endpoint.server_port}/v1"' in out
    assert '"model": "atlas/test-model"' in out
    assert "Optional" in out


def test_print_path_json_is_one_object(install, endpoint, destination, capsys):
    code, out, _ = run_connect(capsys, "opencode", "--json")

    assert code == 0
    assert json.loads(out) == {
        "destination": str(destination),
        "block": {"provider": {"atlas": atlas_entry(install, endpoint)}},
        "default_model": {"model": "atlas/test-model"},
    }


def test_the_default_port_is_8090(install):
    (install / ".env").write_text("ATLAS_MODEL_NAME=test-model\n")

    assert connect.connection_values(install)[connect.BASE_URL] == "http://127.0.0.1:8090/v1"


@pytest.mark.parametrize("context_limit", [32768, 16384])
def test_the_printed_block_and_the_file_hold_the_served_context_limit(install, endpoint, destination, capsys,
                                                                      context_limit):
    endpoint.context_limit = context_limit

    code, out, _ = run_connect(capsys, "opencode")

    assert code == 0
    assert f'"context": {context_limit}' in out
    assert '"output": 4096' in out

    code, _, _ = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 0
    written = json.loads(destination.read_bytes())
    assert written["provider"]["atlas"]["models"]["test-model"]["limit"] == {
        "context": context_limit, "output": 4096}


@pytest.mark.parametrize("options", [[], ["--write", "--yes"]], ids=["print", "write"])
def test_without_the_endpoint_nothing_is_printed_or_written(install, endpoint, destination, tmp_path, capsys, options):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    before = snapshot(tmp_path)
    endpoint.shutdown()
    endpoint.server_close()

    code, out, err = run_connect(capsys, "opencode", *options)

    assert code == 1
    assert out == ""
    assert "Start ATLAS with atlas serve, then run this command again." in err
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("xdg_config_home", ["", "relative/config"])
def test_destination_is_in_home_without_an_absolute_xdg_config_home(install, tmp_path, monkeypatch, capsys,
                                                                    xdg_config_home):
    monkeypatch.setenv("XDG_CONFIG_HOME", xdg_config_home)

    code, out, _ = run_connect(capsys, "opencode", "--json")

    assert code == 0
    assert json.loads(out)["destination"] == str(tmp_path / "home" / ".config" / "opencode" / "opencode.json")


def test_unknown_client_lists_the_known_clients(install, capsys):
    code, _, err = run_connect(capsys, "editor")

    assert code == 1
    assert "Known clients: crush, opencode" in err


@pytest.mark.parametrize("client", ["../opencode", "clients/opencode", "/opencode"])
def test_client_name_with_a_path_is_refused(install, capsys, client):
    code, _, err = run_connect(capsys, client)

    assert code == 1
    assert "No client profile" in err


@pytest.mark.parametrize("member, value", [("config_file", "../../opencode.json"), ("subdirectory", "..")])
def test_profile_path_outside_the_config_directory_is_refused(install, capsys, tmp_path, member, value):
    profile_path = install / connect.PROFILES / "opencode.json"
    profile = json.loads(profile_path.read_text())
    if member == "config_file":
        profile["connect"]["config_file"] = value
    else:
        profile["connect"]["config_directory"]["subdirectory"] = value
    profile_path.write_text(json.dumps(profile))

    code, _, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "outside" in err
    assert not (tmp_path / "opencode.json").exists()


def test_missing_key_names_the_fix(install, tmp_path, capsys):
    (install / "secrets" / "endpoint-key").unlink()
    before = snapshot(tmp_path)

    code, _, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "atlas key --new" in err
    assert snapshot(tmp_path) == before


def test_missing_model_name_names_the_fix(install, tmp_path, capsys):
    (install / ".env").write_text("ATLAS_PROXY_PORT=8090\n")
    before = snapshot(tmp_path)

    code, _, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "atlas init" in err
    assert snapshot(tmp_path) == before


def test_outside_an_install_names_the_fix(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    code, _, err = run_connect(capsys, "opencode")

    assert code == 1
    assert "atlas init" in err


# ---------------------------------------------------------------------------
# The preview
# ---------------------------------------------------------------------------

def test_write_without_terminal_shows_the_changes_and_writes_nothing(install, destination, tmp_path, monkeypatch,
                                                                    capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    before = snapshot(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO(""))

    code, out, _ = run_connect(capsys, "opencode", "--write")

    assert code == 0
    assert snapshot(tmp_path) == before
    assert "(it exists)" in out
    assert "provider.atlas" in out
    assert "atlas/test-model" in out
    assert "--yes" in out
    # The preview shows only the changed members, not the rest of the file.
    assert "manual" not in out


def test_write_json_without_yes_is_one_object_with_secrets_masked(install, endpoint, destination, tmp_path, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_text(json.dumps({"provider": {"atlas": {
        "options": {"apiKey": "sk-old-literal-key", "headers": {"X-Ref": "{env:TOKEN}", "X-Raw": "raw-header"}},
    }}}))
    before = snapshot(tmp_path)

    code, out, _ = run_connect(capsys, "opencode", "--write", "--json")

    assert code == 0
    assert snapshot(tmp_path) == before
    preview = json.loads(out)
    assert preview["written"] is False
    assert preview["exists"] is True
    entry_change, model_change = preview["changes"]
    assert entry_change["before"] == {"options": {"apiKey": "********",
                                                  "headers": {"X-Ref": "{env:TOKEN}", "X-Raw": "********"}}}
    assert entry_change["after"] == atlas_entry(install, endpoint)
    assert model_change == {"member": ["model"], "before": None, "after": "atlas/test-model", "own_question": True,
                            "written": False}
    assert "sk-old-literal-key" not in out
    assert "raw-header" not in out


# ---------------------------------------------------------------------------
# The write and the removal
# ---------------------------------------------------------------------------

def test_write_then_remove_gives_back_the_original_bytes(install, endpoint, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    destination.chmod(0o644)

    code, out, _ = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 0
    written = destination.read_bytes()
    assert written.startswith(ORIGINAL[:INSERT_AT])
    assert written.endswith(ORIGINAL[INSERT_AT:])
    expected = json.loads(ORIGINAL)
    expected["provider"]["atlas"] = atlas_entry(install, endpoint)
    assert json.loads(written) == expected
    assert stat.S_IMODE(destination.stat().st_mode) == 0o644
    [first_backup] = backups(destination.parent)
    assert str(first_backup) in out
    assert first_backup.read_bytes() == ORIGINAL
    assert stat.S_IMODE(first_backup.stat().st_mode) == 0o600

    code, out, _ = run_connect(capsys, "opencode", "--remove", "--yes")

    assert code == 0
    assert destination.read_bytes() == ORIGINAL
    assert stat.S_IMODE(destination.stat().st_mode) == 0o644
    [second_backup] = [path for path in backups(destination.parent) if path != first_backup]
    assert second_backup.read_bytes() == written
    assert stat.S_IMODE(second_backup.stat().st_mode) == 0o600


def test_set_default_then_remove_gives_back_the_original_model(install, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    record = install / "secrets" / "connect-opencode-default-model.json"

    code, _, _ = run_connect(capsys, "opencode", "--write", "--yes", "--set-default")

    assert code == 0
    assert json.loads(destination.read_bytes())["model"] == "atlas/test-model"
    assert json.loads(record.read_text()) == {
        "destination": str(destination), "previous": "other/model", "set": "atlas/test-model"}
    assert stat.S_IMODE(record.stat().st_mode) == 0o600

    code, _, _ = run_connect(capsys, "opencode", "--remove", "--yes")

    assert code == 0
    assert destination.read_bytes() == ORIGINAL
    assert not record.exists()


def test_the_record_of_the_default_model_is_beside_the_key_in_a_moved_folder(install, destination, capsys):
    (install / "secrets").rename(install / "keys")
    with (install / ".env").open("a") as settings:
        settings.write("ATLAS_SECRETS_DIR=./keys\n")
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)

    assert run_connect(capsys, "opencode", "--write", "--yes", "--set-default")[0] == 0

    record = install / "keys" / "connect-opencode-default-model.json"
    assert json.loads(record.read_text())["previous"] == "other/model"
    assert not (install / "secrets").exists()

    assert run_connect(capsys, "opencode", "--remove", "--yes")[0] == 0

    assert destination.read_bytes() == ORIGINAL
    assert not record.exists()


def test_set_default_then_remove_deletes_a_model_that_was_absent(install, destination, capsys):
    original = ORIGINAL.replace(b',\r\n\t"model": "other/model"', b"")
    destination.parent.mkdir(parents=True)
    destination.write_bytes(original)

    assert run_connect(capsys, "opencode", "--write", "--yes", "--set-default")[0] == 0
    assert run_connect(capsys, "opencode", "--remove", "--yes")[0] == 0

    assert destination.read_bytes() == original


def test_terminal_yes_then_no_writes_the_entry_but_not_the_model(install, endpoint, destination, monkeypatch, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    monkeypatch.setattr("sys.stdin", Terminal("yes\nno\n"))

    code, out, _ = run_connect(capsys, "opencode", "--write")

    assert code == 0
    data = json.loads(destination.read_bytes())
    assert data["provider"]["atlas"] == atlas_entry(install, endpoint)
    assert data["model"] == "other/model"
    assert not (install / "secrets" / "connect-opencode-default-model.json").exists()
    assert "ATLAS did not change the member model" in out


def test_write_yes_without_set_default_reports_the_model_as_not_written(install, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)

    code, out, _ = run_connect(capsys, "opencode", "--write", "--yes", "--json")

    assert code == 0
    assert json.loads(destination.read_bytes())["model"] == "other/model"
    report = json.loads(out)
    assert report["written"] is True
    entry_change, model_change = report["changes"]
    assert entry_change["written"] is True
    assert model_change == {"member": ["model"], "before": "other/model", "after": "atlas/test-model",
                            "own_question": True, "written": False}


def test_terminal_yes_twice_sets_the_model(install, destination, monkeypatch, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    monkeypatch.setattr("sys.stdin", Terminal("yes\nyes\n"))

    code, _, _ = run_connect(capsys, "opencode", "--write")

    assert code == 0
    assert json.loads(destination.read_bytes())["model"] == "atlas/test-model"
    assert (install / "secrets" / "connect-opencode-default-model.json").exists()


def test_hand_edits_between_the_commands_stay(install, destination, capsys):
    def hand_edit(content):
        content = content.replace(b'"X-Token":"header-secret-value"',
                                  b'"X-Token":"header-secret-value","X-Team":"blue"')
        return content.replace(b'"other/model"\r\n}', b'"other/model",\r\n\t"autoupdate": false\r\n}')

    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    assert run_connect(capsys, "opencode", "--write", "--yes")[0] == 0
    destination.write_bytes(hand_edit(destination.read_bytes()))

    code, out, _ = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 0
    assert "already current" in out
    assert len(backups(destination.parent)) == 1

    assert run_connect(capsys, "opencode", "--remove", "--yes")[0] == 0

    assert destination.read_bytes() == hand_edit(ORIGINAL)


def test_provider_key_spelled_with_an_escape_gets_the_entry(install, endpoint, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b'{"provid\\u0065r": {"other": {}}}')

    code, _, _ = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 0
    written = destination.read_bytes()
    assert written.count(b'"provid') == 1
    assert json.loads(written) == {"provider": {"other": {}, "atlas": atlas_entry(install, endpoint)}}


def test_write_without_a_file_makes_a_private_file_with_only_the_atlas_data(install, endpoint, destination, capsys):
    code, out, _ = run_connect(capsys, "opencode", "--write", "--yes", "--set-default")

    assert code == 0
    assert json.loads(destination.read_bytes()) == {
        "provider": {"atlas": atlas_entry(install, endpoint)}, "model": "atlas/test-model"}
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    assert stat.S_IMODE(destination.parent.stat().st_mode) == 0o700
    assert backups(destination.parent) == []
    assert "Backup" not in out


@pytest.mark.parametrize("options", [["--yes"], []], ids=["yes", "no terminal"])
def test_current_entry_writes_nothing_and_names_set_default(install, endpoint, destination, monkeypatch, capsys,
                                                                    options):
    destination.parent.mkdir(parents=True)
    destination.write_text(json.dumps({"provider": {"atlas": atlas_entry(install, endpoint)}}))
    before = destination.read_bytes()
    monkeypatch.setattr("sys.stdin", io.StringIO(""))

    code, out, _ = run_connect(capsys, "opencode", "--write", *options)

    assert code == 0
    assert "Nothing written." in out
    # Only the default model is left to change, and --yes alone does not change it.
    assert "--yes --set-default" in out
    assert destination.read_bytes() == before
    assert backups(destination.parent) == []


def test_two_changes_in_one_second_get_two_backups(install, destination, monkeypatch, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    one_second = time.gmtime(1_800_000_000)
    monkeypatch.setattr(connect.time, "gmtime", lambda: one_second)

    assert run_connect(capsys, "opencode", "--write", "--yes")[0] == 0
    assert run_connect(capsys, "opencode", "--remove", "--yes")[0] == 0

    assert [path.name for path in backups(destination.parent)] == [
        "opencode.json.atlas-backup-20270115T080000Z",
        "opencode.json.atlas-backup-20270115T080000Z-2",
    ]


def test_remove_without_an_entry_writes_nothing(install, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)

    code, out, _ = run_connect(capsys, "opencode", "--remove", "--yes")

    assert code == 0
    assert "no ATLAS entry" in out
    assert destination.read_bytes() == ORIGINAL
    assert backups(destination.parent) == []


def test_remove_needs_no_model_name_and_no_endpoint(install, endpoint, destination, capsys):
    endpoint.shutdown()
    endpoint.server_close()
    destination.parent.mkdir(parents=True)
    destination.write_text(json.dumps({"provider": {"atlas": {"name": "ATLAS"}}}))
    (install / ".env").write_text("")

    code, _, _ = run_connect(capsys, "opencode", "--remove", "--yes")

    assert code == 0
    assert json.loads(destination.read_bytes()) == {"provider": {}}


def test_remove_keeps_an_atlas_model_that_has_no_record(install, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_text(json.dumps({"provider": {"atlas": {"name": "ATLAS"}}, "model": "atlas/test-model"}))
    before = destination.read_bytes()

    code, _, err = run_connect(capsys, "opencode", "--remove", "--yes")

    assert code == 1
    assert "no record" in err
    assert destination.read_bytes() == before
    assert backups(destination.parent) == []


# ---------------------------------------------------------------------------
# Cancellation and failure
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("terminal", [Terminal("no\n"), Terminal(""), Interrupted("")],
                         ids=["no", "end of input", "interrupt"])
def test_cancel_changes_nothing(install, destination, tmp_path, monkeypatch, capsys, terminal):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    before = snapshot(tmp_path)
    monkeypatch.setattr("sys.stdin", terminal)

    code, _, err = run_connect(capsys, "opencode", "--write")

    assert code == 1
    assert "Cancelled" in err
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("old_record", [
    None,
    b'{"destination": "/elsewhere/opencode.json", "previous": "a/b", "set": "atlas/old"}',
], ids=["no record", "record of another file"])
@pytest.mark.parametrize("failing", ["replace", "fsync", "replace of the file"])
def test_failed_write_keeps_the_file_and_the_record(install, destination, monkeypatch, capsys, failing, old_record):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    destination.chmod(0o640)
    record = install / "secrets" / "connect-opencode-default-model.json"
    if old_record is not None:
        record.write_bytes(old_record)
    real_replace = connect.os.replace

    def fail(*args):
        raise OSError(28, "No space left on device")

    def fail_for_the_file(source, target):
        if Path(target) == destination:
            fail()
        real_replace(source, target)

    if failing == "replace of the file":
        # The record is written first, so it must go back as it was.
        monkeypatch.setattr(connect.os, "replace", fail_for_the_file)
    else:
        monkeypatch.setattr(connect.os, failing, fail)

    code, _, err = run_connect(capsys, "opencode", "--write", "--yes", "--set-default")

    assert code == 1
    assert "The write failed" in err
    assert "No space left on device" in err
    assert destination.read_bytes() == ORIGINAL
    assert stat.S_IMODE(destination.stat().st_mode) == 0o640
    assert [path.name for path in destination.parent.iterdir() if path.name.startswith(".")] == []
    if old_record is None:
        assert not record.exists()
    else:
        assert record.read_bytes() == old_record


# ---------------------------------------------------------------------------
# Refusals
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("content, reason", [
    (b'{\n  // a comment\n  "model": "x"\n}\n', "comments"),
    (b'{"model": "x",}', "trailing commas"),
    (b'{"model": ', "not plain JSON"),
    (b'{"model": "caf\xe9"}', "not UTF-8"),
    (b'["model"]', "not a JSON object"),
    (b'{"model": "x", "m\\u006fdel": "y"}', "A key repeats"),
    (b'{"provider": {"atlas": {}, "atlas": {}}}', "A key repeats"),
    (b'{"provider": []}', "provider has a type"),
    (b'{"provider": {"atlas": "ATLAS"}}', "provider.atlas has a type"),
    (b'{"model": 3}', "model has a type"),
    (b'{"model": null}', "model has a type"),
    (b'{"x": Infinity}', "holds Infinity"),
    (b'{"x": NaN}', "holds NaN"),
])
def test_file_that_atlas_cannot_edit_is_refused(install, destination, capsys, content, reason):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(content)
    destination.chmod(0o640)

    code, out, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert reason in err
    assert destination.read_bytes() == content
    assert stat.S_IMODE(destination.stat().st_mode) == 0o640
    assert backups(destination.parent) == []
    assert '"apiKey": "{file:' in out


def test_symbolic_link_is_refused(install, destination, tmp_path, capsys):
    target = tmp_path / "elsewhere.json"
    target.write_bytes(ORIGINAL)
    destination.parent.mkdir(parents=True)
    destination.symlink_to(target)

    code, out, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "symbolic link" in err
    assert destination.is_symlink()
    assert target.read_bytes() == ORIGINAL
    assert '"apiKey": "{file:' in out


def test_directory_in_place_of_the_file_is_refused(install, destination, capsys):
    destination.mkdir(parents=True)

    code, out, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "not a regular file" in err
    assert destination.is_dir()
    assert '"apiKey": "{file:' in out


def test_other_config_file_of_the_client_is_refused(install, destination, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    (destination.parent / "opencode.jsonc").write_text("{}")

    code, out, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "opencode.jsonc" in err
    assert destination.read_bytes() == ORIGINAL
    assert backups(destination.parent) == []
    assert '"apiKey": "{file:' in out


def test_edit_that_does_not_parse_to_the_intended_data_is_refused(install, destination, monkeypatch, capsys):
    destination.parent.mkdir(parents=True)
    destination.write_bytes(ORIGINAL)
    # A broken splice that leaves the text as it is.
    monkeypatch.setattr(connect, "_put", lambda text, path, value: text)

    code, out, err = run_connect(capsys, "opencode", "--write", "--yes")

    assert code == 1
    assert "does not give the old data plus the ATLAS change" in err
    assert destination.read_bytes() == ORIGINAL
    assert backups(destination.parent) == []
    assert '"apiKey": "{file:' in out
