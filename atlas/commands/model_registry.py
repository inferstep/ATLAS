"""atlas model registry — the known models (PC-056, hardened in PC-056.1).

This module owns the model registry. It exposes the stable public API
(`for_tier`, `tier_for_model`, the Model record's name-compat fields)
that tier callers depend on, and each entry has its download metadata.

Schema notes:
- `download_url` is None for gated/missing upstreams. CLI must check
  before invoking `atlas model install`. **PC-056.1: URLs are pinned
  to a specific HF commit hash** (e.g.,
  `resolve/3885219b…/Qwen3.5-9B-Q6_K.gguf`) instead of `resolve/main/`,
  so the registered SHA256 stays valid even if upstream re-uploads
  with the same filename.
- `sha256` is the HuggingFace `x-linked-etag` value (the content-addressed
  storage hash) where available. **PC-056.1: actually verified during
  install** (was print-only in PC-056). Verifies download integrity,
  not provenance.

PC-056.1 install hardening (relative to PC-056):
- SHA256 enforced at download time (delete file + exit 1 on mismatch)
- Resume from .part file (Range: bytes=N-, append-write)
- HF_TOKEN env var honored (Authorization: Bearer header)
- New `atlas model verify` command for post-install integrity check
"""

import hashlib
import os
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Model:
    """A known model entry."""
    name: str                      # registry key, what `atlas model install` takes
    tier: str                      # 'cpu'|'small'|'medium'|'large'|'xlarge'
    model_file: str                # gguf filename — matches ATLAS_MODEL_FILE
    model_display: str             # human-friendly UI name
    model_size_gb: float           # on-disk size — informs disk-space messaging
    download_url: Optional[str] = None   # None = no known URL at all
    sha256: Optional[str] = None         # content hash (HF x-linked-etag) when known
    license: Optional[str] = None        # SPDX-ish identifier (Apache-2.0, etc.)
    # PC-056.1: True for upstream URLs that 401 anonymously. install
    # path checks HF_TOKEN before attempting. URL is still populated
    # so authenticated users can install; sha256 will typically be None
    # for these since we can't HEAD them anonymously to capture it.
    requires_hf_token: bool = False
    notes: str = ""

    def env_vars(self) -> Dict[str, str]:
        """The .env keys the wizard / installer would write for this model."""
        return {
            "ATLAS_MODEL_FILE": self.model_file,
            "ATLAS_MODEL_NAME": self.model_file.rsplit(".", 1)[0],
        }

    @property
    def can_install(self) -> bool:
        """True when we have *some* URL to attempt. Gated upstreams will
        still 401 without HF_TOKEN — that's a separate gate at runtime
        (`requires_hf_token` + `hf_token()` check), not a registry
        property. Returns False only for entries with no URL at all
        (e.g., a model whose upstream has been deleted)."""
        return self.download_url is not None


# PC-056.1: the unsloth/Qwen3.5-9B-GGUF URLs are pinned to this commit so a
# future upstream re-upload can't silently invalidate our recorded SHA256s.
# A commit id belongs to one repo: this one is the 9B repo's.
# Verified 2026-05-01 via HF HEAD x-repo-commit header.
_UNSLOTH_QWEN35_9B_COMMIT = "3885219b6810b007914f3a7950a8d1b469d598a5"

def _unsloth_qwen35_9b_url(file: str) -> str:
    return (f"https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/"
            f"{_UNSLOTH_QWEN35_9B_COMMIT}/{file}")


# Single source of truth. The entries are in tier order (cpu → xlarge). In a
# tier the default comes first, because for_tier() takes the first entry of
# the tier.
#
# 7B / 14B / 32B have no download source: unsloth has no public GGUF repo of
# these sizes. Listed so users know what's missing.
REGISTRY: List[Model] = [
    Model(
        name="Qwen3.5-7B-Q4_K_M",
        tier="small",
        model_file="Qwen3.5-7B-Q4_K_M.gguf",
        model_display="Qwen3.5 7B (Q4_K_M)",
        model_size_gb=4.4,
        download_url=None,
        sha256=None,
        license="Apache-2.0",
        notes="unsloth has no public repo unsloth/Qwen3.5-7B-GGUF, so "
              "ATLAS has no download source for this model.",
    ),
    # The default of the medium tier, and the model file of the 4.0
    # measurements (docs/reports/4.0/model-file-selection.md).
    Model(
        name="gemma-4-12b-it-Q4_K_M",
        tier="medium",
        model_file="gemma-4-12b-it-Q4_K_M.gguf",
        model_display="gemma-4-12b-it-Q4_K_M",
        model_size_gb=6.63,
        # Selected by docs/reports/4.0/model-file-selection.md; size and
        # etag checked 2026-12-13.
        download_url=(
            "https://huggingface.co/unsloth/gemma-4-12b-it-GGUF/resolve/"
            "fc034cfff751157913579611efad8462ac1be606/"
            "gemma-4-12b-it-Q4_K_M.gguf"
        ),
        sha256="0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42",
        # Gemma 4 is Apache-2.0: https://ai.google.dev/gemma/docs/gemma_4_license
        license="Apache-2.0",
        notes="The download is pinned to the selected upload.",
    ),
    Model(
        name="Qwen3.5-9B-Q4_K_M",
        tier="medium",
        model_file="Qwen3.5-9B-Q4_K_M.gguf",
        model_display="Qwen3.5 9B (Q4_K_M)",
        # PC-056.1 verified 2026-05-01: Content-Length = 5680522464 bytes.
        model_size_gb=5.29,
        download_url=_unsloth_qwen35_9b_url("Qwen3.5-9B-Q4_K_M.gguf"),
        sha256="03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8",
        license="Apache-2.0",
        notes="Smaller-than-Q6 9B variant.",
    ),
    Model(
        name="Qwen3.5-9B-Q6_K",
        tier="medium",
        model_file="Qwen3.5-9B-Q6_K.gguf",
        model_display="Qwen3.5 9B (Q6_K)",
        # PC-056 verified 2026-05-01: Content-Length = 7458301152 bytes.
        model_size_gb=6.94,
        # PC-056.1: pinned to commit hash (was resolve/main/...).
        download_url=_unsloth_qwen35_9b_url("Qwen3.5-9B-Q6_K.gguf"),
        # HuggingFace x-linked-etag (content-addressed storage SHA256).
        # Verifies download integrity, not provenance.
        sha256="91898433cf5ce0a8f45516a4cc3e9343b6e01d052d01f684309098c66a326c59",
        license="Apache-2.0",
    ),
    Model(
        name="Qwen3.5-9B-Q8_0",
        tier="medium",
        model_file="Qwen3.5-9B-Q8_0.gguf",
        model_display="Qwen3.5 9B (Q8_0)",
        # PC-056.1 verified 2026-05-01: Content-Length = 9527502048 bytes.
        model_size_gb=8.87,
        download_url=_unsloth_qwen35_9b_url("Qwen3.5-9B-Q8_0.gguf"),
        sha256="809626574d0cb43d4becfa56169980da2bb448f2299270f7be443cb89d0a6ae4",
        license="Apache-2.0",
        notes="Higher-quality 9B variant for hosts with 24+ GB VRAM.",
    ),
    Model(
        name="Qwen3.5-14B-Q5_K_M",
        tier="large",
        model_file="Qwen3.5-14B-Q5_K_M.gguf",
        model_display="Qwen3.5 14B (Q5_K_M)",
        model_size_gb=10.5,
        download_url=None,
        sha256=None,
        license="Apache-2.0",
        notes="unsloth has no public repo unsloth/Qwen3.5-14B-GGUF, so "
              "ATLAS has no download source for this model.",
    ),
    Model(
        name="Qwen3.5-32B-Q5_K_M",
        tier="xlarge",
        model_file="Qwen3.5-32B-Q5_K_M.gguf",
        model_display="Qwen3.5 32B (Q5_K_M)",
        model_size_gb=23.0,
        download_url=None,
        sha256=None,
        license="Apache-2.0",
        notes="unsloth has no public repo unsloth/Qwen3.5-32B-GGUF, so "
              "ATLAS has no download source for this model.",
    ),
]


# ---------------------------------------------------------------------------
# Lookups — the public API doctor/tier/model consume
# ---------------------------------------------------------------------------

def for_tier(tier_name: str) -> Optional[Model]:
    """Return the default model of a tier: the first registry entry of the tier.

    Returns None for tier names not in the registry (e.g., 'cpu',
    or unknown tiers). Caller decides how to render that.
    """
    for m in REGISTRY:
        if m.tier == tier_name:
            return m
    return None


def first_installable() -> Optional[Model]:
    """The first registry model that has a download source. `atlas model
    recommend` and `atlas init` offer it when the tier default has none."""
    for m in REGISTRY:
        if m.can_install:
            return m
    return None


def tier_for_model(model_file: str) -> Optional[str]:
    """Reverse lookup: which tier owns a given gguf filename?"""
    for m in REGISTRY:
        if m.model_file == model_file:
            return m.tier
    return None


def by_name(name: str) -> Optional[Model]:
    """Look up a model by its registry name (the key
    `atlas model install` takes)."""
    for m in REGISTRY:
        if m.name == name:
            return m
    return None


def all_models() -> List[Model]:
    """Return all known models (defensive copy of REGISTRY)."""
    return list(REGISTRY)


def by_model_file(model_file: str) -> Optional[Model]:
    """Look up a model by its gguf filename. Tolerates a full path
    (basename is compared) and case differences — callers pass whatever
    llama-server's /props reported as the loaded model."""
    base = str(model_file or "").replace("\\", "/").rsplit("/", 1)[-1].casefold()
    if not base:
        return None
    for m in REGISTRY:
        if m.model_file.casefold() == base:
            return m
    return None


# ---------------------------------------------------------------------------
# Install-state probe
# ---------------------------------------------------------------------------

def is_installed(model: Model, models_dir: str) -> bool:
    """Return True if the model's gguf file is present in models_dir
    AND larger than 100 MB (sanity threshold — guards against the
    "left an empty file from an aborted download" failure mode).

    SHA verification is intentionally NOT done here — it'd require
    reading the whole file every time `atlas model list` runs. Doctor's
    check_model_file can opt into SHA verification when registry has
    a sha256 to compare against (PC-056.1 / PC-058 follow-up).
    """
    path = os.path.join(models_dir, model.model_file)
    try:
        st = os.stat(path)
    except (FileNotFoundError, OSError):
        return False
    return st.st_size > 100 * 1024 * 1024


def installed_size_gb(model: Model, models_dir: str) -> Optional[float]:
    """Return the on-disk size in GB if installed, else None.
    Useful for doctor's storage diagnostics."""
    path = os.path.join(models_dir, model.model_file)
    try:
        return os.stat(path).st_size / (1024 ** 3)
    except (FileNotFoundError, OSError):
        return None


def as_dict(model: Model) -> Dict:
    """Serializer for JSON output."""
    return asdict(model)


# ---------------------------------------------------------------------------
# SHA verification (PC-056.1)
# ---------------------------------------------------------------------------

def compute_sha256(path: str, chunk_size: int = 4 * 1024 * 1024) -> str:
    """Stream-hash a file and return the lowercase-hex SHA256.

    4 MiB chunks balance throughput vs. memory — for a 7 GB model file
    this reads ~1750 chunks total. Used by both install (verify after
    download) and `atlas model verify` (post-install integrity check).
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            buf = f.read(chunk_size)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def verify_installed(model: Model, models_dir: str) -> Dict:
    """Compute the installed file's SHA256 and compare to the registered
    one. Returns a dict suitable for JSON / human display:

        {
          "installed": bool,                # is the file even there?
          "actual_sha256": str | None,      # what we computed
          "expected_sha256": str | None,    # from registry
          "match": "ok" | "mismatch" | "no-expected" | "missing",
          "actual_size_gb": float | None,
        }

    `match` semantics:
      - "ok"          : file exists, expected SHA known, hashes match
      - "mismatch"    : file exists, expected SHA known, hashes differ
      - "no-expected" : file exists but registry has no SHA to compare
      - "missing"     : no file on disk
    """
    path = os.path.join(models_dir, model.model_file)
    out: Dict = {"installed": False, "actual_sha256": None,
                 "expected_sha256": model.sha256, "match": "missing",
                 "actual_size_gb": None}
    if not os.path.exists(path):
        return out
    out["installed"] = True
    try:
        out["actual_size_gb"] = os.stat(path).st_size / (1024 ** 3)
    except OSError:
        return out
    if model.sha256 is None:
        out["match"] = "no-expected"
        return out
    out["actual_sha256"] = compute_sha256(path)
    out["match"] = "ok" if out["actual_sha256"] == model.sha256 else "mismatch"
    return out
