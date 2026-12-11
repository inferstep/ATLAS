"""Each documented ATLAS_* variable has a reader in the core or in the terminal interface."""

import re

from tests.contracts.api.test_config_contract import READER_GLOBS, REPO, reader_corpus


def test_documented_atlas_vars_have_readers():
    """Every `ATLAS_*` table row in CONFIGURATION.md must be read
    somewhere in the repo — a documented knob with no reader is a
    silently-ignored setting."""
    doc = (REPO / "docs" / "guides" / "CONFIGURATION.md").read_text()
    corpus = reader_corpus([*READER_GLOBS, "clients/tui/**/*.go"])
    documented = set(re.findall(r"^\| `(ATLAS_[A-Z0-9_]+)`", doc,
                                flags=re.M))
    dead = {v for v in documented if v not in corpus}
    assert not dead, (
        f"CONFIGURATION.md documents vars nothing reads: {sorted(dead)}. "
        "Remove the row or wire the reader.")
