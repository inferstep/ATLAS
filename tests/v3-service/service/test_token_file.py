"""A service token file that exists but cannot be read stops the service and names the cause.
When the file is absent, the loader returns an empty string and disables the service token check."""
import os
from pathlib import Path

import pytest

import adapters
from stages import llm_client

REPO = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("load, who", [
    pytest.param(adapters._load_service_token, "the V3 service", id="the V3 service"),
    pytest.param(llm_client._service_token, "this", id="the V3 model client"),
])
def test_a_token_file_that_cannot_be_read_stops_it_and_one_that_is_not_there_is_no_token(tmp_path, monkeypatch, load, who):
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(tmp_path / "not-there"))
    assert load() == ""

    if os.geteuid() == 0:
        pytest.skip("root reads a file of mode 000, so the case of a file that cannot be read needs a user that is not root")
    unreadable = tmp_path / "service-token"
    unreadable.write_text("a-stand-in-token\n")
    unreadable.chmod(0)
    monkeypatch.setenv("ATLAS_SERVICE_TOKEN_FILE", str(unreadable))
    with pytest.raises(SystemExit) as stop:
        load()
    assert f"the service token file {unreadable} cannot be read (Permission denied), so {who} stops" in str(stop.value)


def test_the_model_client_falls_back_to_the_checkouts_secrets_folder(monkeypatch):
    # With no token file named and no container mount, the client reads the
    # checkout's own secrets/service-token, at the root of the repository.
    monkeypatch.delenv("ATLAS_SERVICE_TOKEN_FILE", raising=False)
    tried = []

    def not_there(path, *args, **kwargs):
        tried.append(path)
        raise FileNotFoundError(path)

    monkeypatch.setattr(llm_client, "open", not_there, raising=False)
    assert llm_client._service_token() == ""
    assert tried == ["/run/atlas-secrets/service-token", str(REPO / "secrets" / "service-token")]
