"""Tests for compiled-binary execution path and permission-denied spawn errors."""

import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services" / "sandbox"))

from resource_contract import (
    OUTCOME_SPAWN_FAILED,
    ResourceContract,
    exec_binary_path,
    run_bounded,
)


def test_exec_binary_path_uses_gotmpdir_when_writable(tmp_path: Path, monkeypatch) -> None:
    exec_dir = tmp_path / "gobuild"
    exec_dir.mkdir()
    workspace = tmp_path / "ws_123"
    workspace.mkdir()
    monkeypatch.setenv("GOTMPDIR", str(exec_dir))

    assert exec_binary_path(workspace) == exec_dir / "program-ws_123"


def test_exec_binary_path_falls_back_to_workspace(tmp_path: Path, monkeypatch) -> None:
    workspace = tmp_path / "ws_123"
    workspace.mkdir()
    monkeypatch.delenv("GOTMPDIR", raising=False)

    assert exec_binary_path(workspace) == workspace / "program"


def test_run_bounded_permission_denied_is_actionable(tmp_path: Path) -> None:
    binary = tmp_path / "program"
    binary.write_text("#!/bin/sh\necho hi\n")
    binary.chmod(0o644)  # not executable -> PermissionError on exec

    contract = ResourceContract(
        wall_seconds=5,
        memory_bytes=256 * 1024 * 1024,
        max_processes=16,
        output_bytes=64 * 1024,
    )
    with patch("resource_contract._apply_child_limits", return_value=None):
        res = run_bounded([str(binary)], contract, cwd=tmp_path)

    assert res.outcome == OUTCOME_SPAWN_FAILED
    assert res.returncode == -1
    assert "permission denied" in res.stderr.lower()
    assert "noexec" in res.stderr.lower()
    assert "$GOTMPDIR" in res.stderr
