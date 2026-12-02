"""Guard that keeps the local 4.0 plan folder out of git history."""

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PLAN_DIR = "docs/project/plan-4.0"


def test_no_tracked_plan_4_0_files():
    tracked = subprocess.check_output(
        ["git", "ls-files", PLAN_DIR],
        cwd=REPO,
        text=True,
    ).splitlines()
    assert not tracked, (
        f"{PLAN_DIR} stays local and must not be tracked in git:\n  "
        + "\n  ".join(tracked)
    )
