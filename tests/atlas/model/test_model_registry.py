"""Tests for atlas.commands.model_registry (PC-056).

Covers:
  - REGISTRY contents
  - for_tier / tier_for_model / by_name / by_model_file lookups
  - is_installed / installed_size_gb / verify_installed file probes
"""

import re

import pytest

from atlas.commands import model_registry


# ---------------------------------------------------------------------------
# Registry contents: the truth today
# ---------------------------------------------------------------------------

def test_registry_has_known_qwen_entries():
    """PC-056 shipped with 4 tier presets; PC-056.1 added Q4_K_M and
    Q8_0 variants of the 9B; PC-215 added gemma-4-12b for a total of 7.
    Adding more is a deliberate scope change and should be a separate
    ticket — flag it loudly here."""
    assert len(model_registry.REGISTRY) == 7
    names = {m.name for m in model_registry.REGISTRY}
    assert names == {"Qwen3.5-7B-Q4_K_M",
                     "Qwen3.5-9B-Q4_K_M", "Qwen3.5-9B-Q6_K", "Qwen3.5-9B-Q8_0",
                     "Qwen3.5-14B-Q5_K_M", "Qwen3.5-32B-Q5_K_M",
                     "gemma-4-12b-it-Q4_K_M"}


def test_installable_models():
    """The three 9B quants and the pinned Gemma 4 file have a download
    source."""
    installable = {m.name for m in model_registry.REGISTRY if m.can_install}
    assert installable == {"Qwen3.5-9B-Q4_K_M", "Qwen3.5-9B-Q6_K",
                           "Qwen3.5-9B-Q8_0", "gemma-4-12b-it-Q4_K_M"}


def test_9b_has_verified_download_metadata():
    """The 9B entry has a Hugging Face download URL, a sensible size,
    and the SHA256 we captured from HF's x-linked-etag."""
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    assert m.download_url.startswith("https://huggingface.co/")
    assert 6.0 < m.model_size_gb < 8.0  # 6.94 GB observed
    assert len(m.sha256) == 64


def test_download_urls_are_pinned_to_a_commit():
    """download_urls must NOT include `/main/` (PC-056 mistake): a pinned
    commit keeps the SHA256 valid even if upstream re-uploads a file
    with the same name."""
    for m in model_registry.REGISTRY:
        if m.download_url is None:
            continue
        assert "/main/" not in m.download_url, m.name
        assert re.search(r"/resolve/[0-9a-f]{40}/", m.download_url), m.name


def test_9b_needs_no_hf_token():
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    assert m.requires_hf_token is False


# ---------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "tier, default_name, default_has_download_source",
    [
        ("medium", "gemma-4-12b-it-Q4_K_M", True),
        ("xlarge", "Qwen3.5-32B-Q5_K_M", False),
    ],
)
def test_the_offered_model_is_the_tier_default_or_the_first_with_a_download_source(
        tier, default_name, default_has_download_source):
    """`atlas model recommend` and `atlas init` offer the tier default when
    ATLAS can download it. If not, they offer first_installable()."""
    default = model_registry.for_tier(tier)

    assert default.name == default_name
    assert default.can_install is default_has_download_source
    assert model_registry.first_installable().name == "gemma-4-12b-it-Q4_K_M"


def test_every_model_is_found_by_its_name_and_its_file():
    for m in model_registry.REGISTRY:
        assert model_registry.by_name(m.name) is m
        assert model_registry.tier_for_model(m.model_file) == m.tier


def test_by_model_file_ignores_the_folder_and_the_case():
    gemma = model_registry.by_name("gemma-4-12b-it-Q4_K_M")
    assert model_registry.by_model_file("/models/gemma-4-12b-it-Q4_K_M.gguf") is gemma
    assert model_registry.by_model_file("GEMMA-4-12B-IT-q4_k_m.GGUF") is gemma


@pytest.mark.parametrize(
    "lookup, unknown",
    [
        (model_registry.for_tier, "colossal"),
        (model_registry.for_tier, "cpu"),  # no model is registered for cpu
        (model_registry.tier_for_model, "not-a-real-file.gguf"),
        (model_registry.by_name, "Llama-Made-Up"),
        (model_registry.by_model_file, "not-a-registered-model.gguf"),
        (model_registry.by_model_file, ""),
    ],
    ids=["for_tier-unknown", "for_tier-cpu", "tier_for_model", "by_name",
         "by_model_file", "by_model_file-empty"],
)
def test_lookup_of_an_unknown_value_returns_none(lookup, unknown):
    assert lookup(unknown) is None


# ---------------------------------------------------------------------------
# Install-state probes
# ---------------------------------------------------------------------------

def test_a_missing_model_file_is_not_installed(tmp_path):
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    assert model_registry.is_installed(m, str(tmp_path)) is False
    assert model_registry.installed_size_gb(m, str(tmp_path)) is None
    r = model_registry.verify_installed(m, str(tmp_path))
    assert r["match"] == "missing"
    assert r["installed"] is False
    assert r["actual_sha256"] is None


@pytest.mark.parametrize(
    "size, installed",
    [(1024, False), (101 * 1024 * 1024, True)],
    ids=["1-KB-aborted-download", "just-over-100-MB"],
)
def test_is_installed_needs_a_file_over_100_mb(tmp_path, size, installed):
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    with open(tmp_path / m.model_file, "wb") as f:
        f.truncate(size)  # a sparse file: this size, without the disk use
    assert model_registry.is_installed(m, str(tmp_path)) is installed


def test_installed_size_gb_reads_the_file_size(tmp_path):
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    with open(tmp_path / m.model_file, "wb") as f:
        f.truncate(2 * 1024 ** 3)  # sparse 2 GB
    assert model_registry.installed_size_gb(m, str(tmp_path)) == 2.0


def test_compute_sha256_matches_known_value(tmp_path):
    p = tmp_path / "h.txt"
    p.write_bytes(b"hello world")
    assert model_registry.compute_sha256(str(p)) == (
        "b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9")


def test_verify_installed_without_an_expected_hash_says_no_expected(tmp_path):
    """Entries with sha256=None (e.g., gated ones we couldn't HEAD)
    can't be verified end-to-end."""
    m = model_registry.by_name("Qwen3.5-7B-Q4_K_M")
    with open(tmp_path / m.model_file, "wb") as f:
        f.truncate(101 * 1024 * 1024)
    r = model_registry.verify_installed(m, str(tmp_path))
    assert r["match"] == "no-expected"
    assert r["installed"] is True


def test_verify_installed_detects_a_corrupt_file(tmp_path):
    m = model_registry.by_name("Qwen3.5-9B-Q6_K")
    with open(tmp_path / m.model_file, "wb") as f:
        f.truncate(101 * 1024 * 1024)  # zeros, not the real model
    r = model_registry.verify_installed(m, str(tmp_path))
    assert r["match"] == "mismatch"
    assert r["actual_sha256"] is not None
    assert r["actual_sha256"] != r["expected_sha256"]
