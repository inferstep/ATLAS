"""The commit of the evaluation driver, for the records of a run (#275)."""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def driver_identity(run=subprocess.run) -> dict:
    """The driver's own commit, apart from the stack's, and whether its files
    differ from that commit."""
    head = run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
               capture_output=True, text=True, timeout=30)
    status = run(["git", "-C", str(REPO), "status", "--porcelain", "--", "scripts/eval"],
                 capture_output=True, text=True, timeout=30)
    return {"commit": (head.stdout or "").strip() if head.returncode == 0 else "",
            "dirty": bool((status.stdout or "").strip())}
