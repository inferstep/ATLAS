"""The research files that a report freezes keep the bytes whose SHA-256 the report publishes."""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "docs" / "reports" / "4.0" / "client-fact-rules.md"
HEADING = "\n## Freeze\n"


def published_digests():
    """Each line of the Freeze section that gives a SHA-256 and a path: (digest, path)."""
    text = REPORT.read_text(encoding="utf-8")
    assert text.count(HEADING) == 1, "docs/reports/4.0/client-fact-rules.md must have the heading `## Freeze` once"
    section = re.split(r"^## ", text.split(HEADING, 1)[1], maxsplit=1, flags=re.M)[0]
    found = re.findall(r"^([0-9a-f]{64})  (\S+)$", section, re.M)
    assert found, "no digest was read from the Freeze section; the form of its lines has changed"
    return found


def test_each_frozen_research_file_has_the_sha256_that_the_report_publishes():
    changed = []
    for digest, path in published_digests():
        now = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        if now != digest:
            changed.append(f"{path}: published {digest}, now {now}")
    assert not changed, (
        "these frozen files changed after the freeze:\n  " + "\n  ".join(changed)
        + "\nThe Freeze section of docs/reports/4.0/client-fact-rules.md publishes their SHA-256, and the report"
        " says that they do not change. Fix: put back their bytes from the freeze commit 87ba8988. When a lint rule"
        " asks for the change, exempt the file from that rule in pyproject.toml instead.")
