"""Run the Name guard against a Git checkout with a local Go dependency."""

import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[3] / "scripts/ci/name_guard.py"
PROXY = Path("services/proxy")
HANDLER = PROXY / "internal/endpoint/chat.go"
SHARED = PROXY / "internal/shared/header.go"


@pytest.fixture
def checkout(tmp_path):
    files = {
        PROXY / "go.mod": "module example.org/proxy\n\ngo 1.20\n",
        HANDLER: 'package endpoint\nimport _ "example.org/proxy/internal/protocol"\n',
        PROXY / "internal/protocol/wire.go": (
            'package protocol\nimport _ "example.org/proxy/internal/shared"\n'
        ),
        SHARED: 'package shared\nconst authorized = "request initialized"\n',
        HANDLER.with_name("chat_test.go"): 'package endpoint\nconst client = "OpenCode"\n',
        PROXY / "profiles/clients/opencode.json": '{"name":"OpenCode"}\n',
        Path("tests/conformance/opencode/request.json"): '{"user":"OpenCode"}\n',
        Path("compose.yml"): "services: {active-service: {image: active-service}}\n",
        Path("scripts/ci/retired_names.txt"): "# One literal name per line\nold-service\n",
    }
    for path, content in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(content, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    return tmp_path


def run_guard(checkout):
    return subprocess.run(
        [sys.executable, GUARD], cwd=checkout, capture_output=True, text=True, check=False,
    )


def test_profiles_and_recorded_tests_may_name_clients(checkout):
    result = run_guard(checkout)
    assert result.returncode == 0, result.stdout + result.stderr


def test_names_in_handler_and_transitive_dependency_fail(checkout):
    with (checkout / HANDLER).open("a") as handler:
        handler.write("// OpenCode, Crush, Goose, Zed, Qwen Code, Cline, Aider, Codex CLI\n")
    (checkout / SHARED).write_text('package shared\nconst isOpenCode = "x-qwen-code-id"\n')
    result = run_guard(checkout)
    assert result.returncode == 1
    for client in ("OpenCode", "Crush", "Goose", "Zed", "Qwen Code", "Cline", "Aider", "Codex CLI"):
        assert f"{HANDLER}:3: client name {client}" in result.stdout.splitlines()
    assert f"{SHARED}:2: client name OpenCode" in result.stdout.splitlines()
    assert f"{SHARED}:2: client name qwen-code" in result.stdout.splitlines()


def test_endpoint_command_is_checked_when_present(checkout):
    command = PROXY / "cmd/atlas-endpoint/main.go"
    (checkout / command).parent.mkdir(parents=True)
    (checkout / command).write_text('package main\nfunc main() { println("Zed") }\n')
    result = run_guard(checkout)
    assert result.returncode == 1
    assert f"{command}:2: client name Zed" in result.stdout


def test_retirement_applies_to_all_tracked_files_including_recordings(checkout):
    recording = Path("tests/conformance/opencode/request.json")
    (checkout / recording).write_text('{"service":"old-service"}\n')
    result = run_guard(checkout)
    assert result.returncode == 1
    assert f"{recording}: retired name old-service" in result.stdout


def test_history_files_may_name_a_retired_part(checkout):
    for history in ("CHANGELOG.md", "docs/adr/0001-old.md", "docs/reports/4.0/old.md"):
        (checkout / history).parent.mkdir(parents=True, exist_ok=True)
        (checkout / history).write_text("Release 4.0 removed old-service.\n")
    subprocess.run(["git", "add", "."], cwd=checkout, check=True)
    result = run_guard(checkout)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_canary_list_may_name_a_retired_part(checkout):
    canary = checkout / ".github/canary.json"
    canary.parent.mkdir()
    canary.write_text('{"path": "old-service/canary.go"}\n')
    subprocess.run(["git", "add", ".github/canary.json"], cwd=checkout, check=True)
    result = run_guard(checkout)
    assert result.returncode == 0, result.stdout + result.stderr


def test_an_incomplete_dependency_scan_fails(checkout):
    (checkout / SHARED).write_text('package shared\nimport _ "example.org/proxy/missing"\n')
    result = run_guard(checkout)
    assert result.returncode != 0
    assert "example.org/proxy/missing" in result.stderr


def test_a_failed_tracked_file_scan_fails(checkout):
    (checkout / ".git").rename(checkout / "saved-git")
    result = run_guard(checkout)
    assert result.returncode != 0
    assert "git" in result.stderr
