"""Model-registry contract check.

Every registry entry must be installable or say in its notes why not;
every download must be hash-pinned.
"""

import re

from atlas.commands import model_registry


def test_entries_have_identity_fields():
    for m in model_registry.REGISTRY:
        assert m.name, m
        assert m.tier, m
        assert m.model_file, m
        assert m.model_display, m


def test_every_download_is_hash_pinned():
    """An entry with a download URL carries its SHA-256, which the
    installer checks; a download without one would go unchecked."""
    for m in model_registry.REGISTRY:
        if m.download_url:
            assert m.sha256, f"{m.name}: download_url without a sha256 of 64 hex characters"
            assert re.fullmatch(r"[0-9a-f]{64}", m.sha256), f"{m.name}: download_url without a sha256 of 64 hex characters"


def test_an_entry_without_a_download_says_why():
    for m in model_registry.REGISTRY:
        if m.download_url is None:
            assert m.notes, f"{m.name}: uninstallable with no explanation"
