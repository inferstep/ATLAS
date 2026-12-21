"""Run the Import boundary check against a temporary Go module."""

import subprocess
import sys
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parents[3] / "scripts/ci/import_boundary.py"
PROXY = Path("services/proxy")
LEAF = PROXY / "internal/leaf/leaf.go"


@pytest.fixture
def checkout(tmp_path):
    files = {
        PROXY / "go.mod": "module example.org/proxy\n\ngo 1.20\n",
        PROXY / "cmd/atlas-endpoint/main.go": (
            'package main\nimport _ "example.org/proxy/internal/leaf"\nfunc main() {}\n'
        ),
        LEAF: "package leaf\n",
        PROXY / "internal/workspacefs/fs.go": "package workspacefs\n",
    }
    for path, content in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(content, encoding="utf-8")
    # An empty .git folder above the module, as a Codex sandbox makes in /tmp.
    (tmp_path / ".git").mkdir()
    return tmp_path


def run_check(checkout):
    return subprocess.run(
        [sys.executable, CHECK], cwd=checkout, capture_output=True, text=True, check=False,
    )


def test_a_clean_command_passes(checkout):
    result = run_check(checkout)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == ""


def test_a_forbidden_package_through_a_leaf_package_fails(checkout):
    (checkout / LEAF).write_text('package leaf\nimport _ "example.org/proxy/internal/workspacefs"\n')
    result = run_check(checkout)
    assert result.returncode == 1
    assert "cmd/atlas-endpoint depends on example.org/proxy/internal/workspacefs." in result.stdout


def test_a_broken_import_fails_with_the_message_of_go(checkout):
    (checkout / LEAF).write_text('package leaf\nimport _ "example.org/proxy/internal/missing"\n')
    result = run_check(checkout)
    assert result.returncode == 1
    assert "example.org/proxy/internal/missing" in result.stderr
