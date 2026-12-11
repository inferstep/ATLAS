"""The recreate of the Docker workspace binds keeps the compose overlays of the backend."""

from types import SimpleNamespace

from atlas import runtime


def _metal_root(tmp_path):
    """A checkout on the Metal backend, so compose needs the macOS overlay."""
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    (tmp_path / "deploy" / "compose").mkdir(parents=True)
    (tmp_path / "deploy/compose/docker-compose.macos.yml").write_text("services: {}\n")
    (tmp_path / ".env").write_text("ATLAS_BACKEND=metal\n")
    return str(tmp_path)


def test_workspace_recreate_keeps_macos_overlay(monkeypatch, tmp_path):
    root = _metal_root(tmp_path)
    calls = []

    def capture(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(runtime.subprocess, "run", capture)
    monkeypatch.setattr(runtime, "_check_url", lambda *args, **kwargs: True)
    assert runtime._recreate_docker_proxy(root, str(tmp_path / "project")) is True
    assert calls[0][:6] == [
        "docker", "compose", "-f", "docker-compose.yml", "-f",
        "deploy/compose/docker-compose.macos.yml",
    ]
    assert "llama-server" not in calls[0]
