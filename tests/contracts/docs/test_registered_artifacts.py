"""Every container image and model file named in registered reports or scripts is listed in registered-artifacts.md."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTRY_DOC = ROOT / "docs" / "reports" / "4.0" / "registered-artifacts.md"
PHASE0_REPORTS = (
    ROOT / "docs" / "reports" / "phase0-development-split.md",
    ROOT / "docs" / "reports" / "confirmation-split.md",
    ROOT / "docs" / "reports" / "p0-5-first-round.md",
    ROOT / "docs" / "reports" / "p0-5-prototype-acceptance.md",
)
SCRIPT_DIRS = (ROOT / "scripts" / "eval", ROOT / "scripts" / "research")
SCANNED_SUFFIXES = {".md", ".py", ".sh"}

IMAGE_DIGEST_RE = re.compile(r"\bsha256:[0-9a-f]{64}\b")
REGISTRY_IMAGE_RE = re.compile(
    r"\b(?:ghcr\.io|docker\.io|nvcr\.io|quay\.io)/[A-Za-z0-9._/-]+"
    r"(?:@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+)"
)
LOCAL_IMAGE_RE = re.compile(
    r"\b(?:atlas-(?:llama|sandbox|proxy|lens|v3)|phase0-(?:client|grader)"
    r"|verifier-test/[a-z0-9._-]+|registered-keep/[a-z0-9._/-]+)"
    r"(?:@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+)"
)
GGUF_FILE_RE = re.compile(r"(?<![A-Za-z0-9._$-])([A-Za-z0-9][A-Za-z0-9._-]*\.gguf)\b")
HF_REPO_RE = re.compile(
    r"\b(?:unsloth|fastino|MoritzLaurer|Qwen|mistralai|Alibaba-NLP|KRLabsOrg|meta-llama|google|deepseek-ai)"
    r"/[A-Za-z0-9._-]+"
)
HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")

PLACEHOLDER_GGUFS = {"model.gguf", "ATLAS_MODEL_NAME.gguf"}
MODEL_HASH_CONTEXT_RE = re.compile(
    r"(?:\bmodel\b|\.gguf\b|\btokenizer\b|\bQ4_K_M\b|\bQ8_0\b|\breplacement\b|\bsteering\b)",
    re.IGNORECASE,
)
IMAGE_HASH_CONTEXT_RE = re.compile(
    r"(?:\bimage manifest\b|\bruntime image\b|\bengine image\b|\bgrader image\b|\bclient image\b)",
    re.IGNORECASE,
)
NON_ARTIFACT_HASH_RE = re.compile(
    r"(?:calibration manifest|input manifest|manifest of|private request list|private rows|private result|"
    r"engine log|error reply|entrypoint|committed script|replacement suite|suite file)",
    re.IGNORECASE,
)


def scanned_files() -> list[Path]:
    """Return every report and script covered by the registered artifact list."""
    paths: list[Path] = []
    for path in sorted((ROOT / "docs" / "reports" / "4.0").glob("*.md")):
        if path != REGISTRY_DOC:
            paths.append(path)
    paths.extend(PHASE0_REPORTS)
    for folder in SCRIPT_DIRS:
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix in SCANNED_SUFFIXES:
                paths.append(path)
    return paths


def _pattern_identifiers(text: str) -> list[tuple[str, str]]:
    """Extract container image references, image digests, GGUF filenames, and HF repos."""
    items: list[tuple[str, str]] = []
    for digest in IMAGE_DIGEST_RE.findall(text):
        items.append(("container image digest", digest))
    for ref in REGISTRY_IMAGE_RE.findall(text):
        items.append(("container image reference", ref))
    for ref in LOCAL_IMAGE_RE.findall(text):
        items.append(("container image reference", ref))
    for gguf in GGUF_FILE_RE.findall(text):
        if gguf not in PLACEHOLDER_GGUFS:
            items.append(("model file", gguf))
    for repo in HF_REPO_RE.findall(text):
        items.append(("model repository", repo))
    return items


def _line_hash_identifiers(text: str) -> list[tuple[str, str]]:
    """Extract bare 64-hex SHA-256 digests on lines that name an image or model artifact."""
    items: list[tuple[str, str]] = []
    for line in text.splitlines():
        if NON_ARTIFACT_HASH_RE.search(line):
            continue
        kind = ""
        if IMAGE_HASH_CONTEXT_RE.search(line):
            kind = "container image digest"
        elif MODEL_HASH_CONTEXT_RE.search(line):
            kind = "model SHA-256"
        if kind:
            for digest in HEX64_RE.findall(line):
                items.append((kind, digest))
    return items


def extract_artifact_identifiers(text: str) -> list[tuple[str, str]]:
    """Extract unique (kind, identifier) pairs for container images and model files in text."""
    return list(dict.fromkeys(_pattern_identifiers(text) + _line_hash_identifiers(text)))


def find_unlisted_artifacts(documents: dict[str, str], registry_text: str) -> list[str]:
    """Return a human-readable error line for each artifact identifier missing from registry_text."""
    missing: list[str] = []
    for label, text in sorted(documents.items()):
        for kind, identifier in extract_artifact_identifiers(text):
            if identifier not in registry_text:
                missing.append(f"{label}: unlisted {kind} '{identifier}'")
    return missing


def test_registered_artifacts_file_exists():
    assert REGISTRY_DOC.is_file(), (
        "docs/reports/4.0/registered-artifacts.md is missing. "
        "It tracks every container image and model file named in registered reports and scripts."
    )


def test_registered_documents_and_scripts_match_the_artifact_list():
    registry_text = REGISTRY_DOC.read_text(encoding="utf-8")
    documents = {
        str(path.relative_to(ROOT)): path.read_text(encoding="utf-8")
        for path in scanned_files()
    }
    assert documents, "no registered documents or scripts were found to scan"
    missing = find_unlisted_artifacts(documents, registry_text)
    assert not missing, (
        "these registered documents or scripts name an unlisted container image or model file:\n  "
        + "\n  ".join(missing)
        + "\nFix: add each entry with its digest or SHA-256 to docs/reports/4.0/registered-artifacts.md."
    )


def test_unlisted_container_image_fails():
    registry_text = REGISTRY_DOC.read_text(encoding="utf-8")
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Engine image: `ghcr.io/inferstep/atlas-llama:sha-deadbee` "
            "with digest `sha256:0000000000000000000000000000000000000000000000000000000000000001`."
        )
    }
    missing = find_unlisted_artifacts(synthetic, registry_text)
    assert any("docs/reports/4.0/example.md" in line and "sha-deadbee" in line for line in missing)
    assert any("0000000000000000000000000000000000000000000000000000000000000001" in line for line in missing)


def test_unlisted_model_file_fails():
    registry_text = REGISTRY_DOC.read_text(encoding="utf-8")
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Model file: `unlisted-model-7b-Q4_K_M.gguf`, "
            "SHA-256 `1111111111111111111111111111111111111111111111111111111111111111`."
        )
    }
    missing = find_unlisted_artifacts(synthetic, registry_text)
    assert any("unlisted-model-7b-Q4_K_M.gguf" in line for line in missing)
    assert any("1111111111111111111111111111111111111111111111111111111111111111" in line for line in missing)


def test_listed_artifacts_pass():
    registry_text = REGISTRY_DOC.read_text(encoding="utf-8")
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Engine image: `ghcr.io/inferstep/atlas-llama@sha256:"
            "2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.\n"
            "Model file: `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 "
            "`b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`."
        )
    }
    assert find_unlisted_artifacts(synthetic, registry_text) == []
