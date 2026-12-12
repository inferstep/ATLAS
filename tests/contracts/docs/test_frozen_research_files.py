"""The research files that a report freezes keep the bytes whose SHA-256 the report publishes."""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / "docs" / "reports" / "4.0" / "client-fact-rules.md"
HEADING = "\n## Freeze\n"
FIT_REPORT = ROOT / "docs" / "reports" / "4.0" / "reasoning-loop-check-fit.md"
FIT_HEADING = "\n## Fit run\n"
FIT_PHRASE = "SHA-256 of the committed script"
FIT_SCRIPT = "scripts/research/reasoning_loop_fit.py"


def published_digests():
    """Each line of the Freeze section that gives a SHA-256 and a path: (digest, path)."""
    text = REPORT.read_text(encoding="utf-8")
    assert text.count(HEADING) == 1, "docs/reports/4.0/client-fact-rules.md must have the heading `## Freeze` once"
    section = re.split(r"^## ", text.split(HEADING, 1)[1], maxsplit=1, flags=re.M)[0]
    found = re.findall(r"^([0-9a-f]{64})  (\S+)$", section, re.M)
    assert found, "no digest was read from the Freeze section; the form of its lines has changed"
    return found


def published_fit_digest():
    """The SHA-256 that the Fit run section of the fit report gives for the fit script."""
    text = FIT_REPORT.read_text(encoding="utf-8")
    assert text.count(FIT_HEADING) == 1, (
        "docs/reports/4.0/reasoning-loop-check-fit.md must have the heading `## Fit run` once"
    )
    after_heading = text.split(FIT_HEADING, 1)[1]
    section = re.split(r"^## ", after_heading, maxsplit=1, flags=re.M)[0]
    assert section.count(FIT_PHRASE) == 1, f"the Fit run section must say `{FIT_PHRASE}` once"
    match = re.search(r"SHA-256 of the committed script \(`([^`]*)`\)", section)
    assert match, "the Fit run section must give the SHA-256 in parentheses and backticks after that phrase"
    digest = match.group(1)
    assert re.fullmatch(r"[0-9a-f]{64}", digest), "the value after that phrase must be 64 lowercase hex digits"
    return digest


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


def test_the_fit_script_has_the_sha256_that_the_fit_run_publishes():
    published = published_fit_digest()
    now = hashlib.sha256((ROOT / FIT_SCRIPT).read_bytes()).hexdigest()
    assert now == published, (
        f"{FIT_SCRIPT}: published {published}, now {now}\n"
        "The Fit run section of docs/reports/4.0/reasoning-loop-check-fit.md publishes the SHA-256 of this script."
        " Fix: put back the bytes of the committed script. For the recovery, see Freeze 1 in that report.")
