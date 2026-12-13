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
    r"(?<!://)(?<!\w)(?:localhost|[a-z0-9-]+(?:\.[a-z0-9-]+)+)/(?:[a-z0-9._-]+/)+[a-z0-9._-]+"
    r"(?:@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+)"
)
MODEL_FILE_RE = re.compile(r"(?<![A-Za-z0-9._$-])([A-Za-z0-9][A-Za-z0-9._-]*\.(?:gguf|safetensors|onnx))\b")
GGUF_REPO_RE = re.compile(r"(?<![A-Za-z0-9._/-])([A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9._-]+-GGUF)\b", re.IGNORECASE)
BACKTICK_IMAGE_TAG_RE = re.compile(r"`([a-z0-9][a-z0-9._/-]*:[A-Za-z0-9._-]+)`")
CLI_IMAGE_FLAG_RE = re.compile(r"--(?:[a-z]+-)?image[= ]+([a-z0-9][a-z0-9._/-]*:[A-Za-z0-9._-]+)")
BACKTICK_REPO_RE = re.compile(r"`([A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*)`")
HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")

IMAGE_CONTEXT_RE = re.compile(r"\bimage\b", re.IGNORECASE)
MODEL_REPO_CONTEXT_RE = re.compile(r"\b(?:model|critic|tokenizer|revision|template|classifier)\b", re.IGNORECASE)
DATASET_CONTEXT_RE = re.compile(r"\bdataset\b", re.IGNORECASE)
MODEL_HASH_CONTEXT_RE = re.compile(
    r"(?:\bmodel\b|\.(?:gguf|safetensors|onnx|jinja)\b|\btokenizer\.json\b|\bglove\.6B\b|"
    r"\bQ4_K_M\b|\bQ8_0\b|\breplacement\b|\bsteering\b|\bweights\b|\bconfig\.json\b)",
    re.IGNORECASE,
)
NON_ARTIFACT_CLAUSE_RE = re.compile(
    r"(?:calibration manifest|input manifest|manifest of|private request list|private rows|private result|"
    r"engine log|error reply|entrypoint|committed script|replacement suite|suite file|script of)",
    re.IGNORECASE,
)

PLACEHOLDER_MODELS = {"model.gguf", "ATLAS_MODEL_NAME.gguf"}
LOCAL_DIR_PREFIXES = {
    "docs", "scripts", "services", "tests", "deploy", "atlas", "clients",
    "internal", "cmd", "driver", "calibration-replay", "onnx", "models", "etc", "tmp", "var", "usr",
}
FILE_SUFFIXES = (
    ".py", ".md", ".sh", ".json", ".jsonl", ".txt", ".yaml", ".yml",
    ".go", ".js", ".ts", ".toml", ".tmpl", ".csv", ".gguf", ".safetensors", ".onnx",
)
NON_IMAGE_PREFIXES = ("sha256:", "http:", "https:", "file:", "localhost:", "127.0.0.1:", "0.0.0.0:")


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


def _is_model_repo(token: str) -> bool:
    """Return True when a slash token looks like a model repository rather than a local path."""
    owner, name = token.split("/", 1)
    if owner.lower() in LOCAL_DIR_PREFIXES or name.lower().endswith(FILE_SUFFIXES):
        return False
    return token != "inferstep/ATLAS"


def _extract_global_identifiers(text: str) -> list[tuple[str, str]]:
    """Extract unconditional image digests, registry refs, model files, GGUF repos, and CLI image flags."""
    items: list[tuple[str, str]] = []
    items.extend(("container image digest", digest) for digest in IMAGE_DIGEST_RE.findall(text))
    items.extend(("container image reference", ref) for ref in REGISTRY_IMAGE_RE.findall(text))
    items.extend(("model file", name) for name in MODEL_FILE_RE.findall(text) if name not in PLACEHOLDER_MODELS)
    items.extend(("model repository", repo) for repo in GGUF_REPO_RE.findall(text))
    items.extend(
        ("container image reference", ref)
        for ref in CLI_IMAGE_FLAG_RE.findall(text)
        if not ref.startswith(NON_IMAGE_PREFIXES)
    )
    return items


def _extract_clause_hashes(line: str) -> list[tuple[str, str]]:
    """Extract bare 64-hex digests from image or model clauses on one line."""
    items: list[tuple[str, str]] = []
    for clause in re.split(r"(?<=[.;])\s+", line):
        if NON_ARTIFACT_CLAUSE_RE.search(clause):
            continue
        kind = ""
        if IMAGE_CONTEXT_RE.search(clause):
            kind = "container image digest"
        elif MODEL_HASH_CONTEXT_RE.search(clause):
            kind = "model SHA-256"
        if kind:
            items.extend((kind, digest) for digest in HEX64_RE.findall(clause))
    return items


def _extract_line_identifiers(line: str) -> list[tuple[str, str]]:
    """Extract context-dependent image tags, model repositories, and bare SHA-256 digests from one line."""
    items: list[tuple[str, str]] = []
    if IMAGE_CONTEXT_RE.search(line):
        items.extend(
            ("container image reference", tag)
            for tag in BACKTICK_IMAGE_TAG_RE.findall(line)
            if not tag.startswith(NON_IMAGE_PREFIXES)
        )
    if MODEL_REPO_CONTEXT_RE.search(line) and not DATASET_CONTEXT_RE.search(line):
        items.extend(
            ("model repository", repo)
            for repo in BACKTICK_REPO_RE.findall(line)
            if _is_model_repo(repo)
        )
    items.extend(_extract_clause_hashes(line))
    return items


def extract_artifact_identifiers(text: str) -> list[tuple[str, str]]:
    """Extract unique (kind, identifier) pairs for container images and model files in text."""
    items = _extract_global_identifiers(text)
    for line in text.splitlines():
        items.extend(_extract_line_identifiers(line))
    return list(dict.fromkeys(items))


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
            "Engine image: `vllm/vllm-openai:v0.35.0`, base image `python:3.12-bookworm`, "
            "client image `phase1-client:abc-verified`, and `localhost/atlas-nightly/proxy:night`.\n"
            "| Image ID | `0000000000000000000000000000000000000000000000000000000000000001` |"
        )
    }
    missing = find_unlisted_artifacts(synthetic, registry_text)
    for expected in (
        "vllm/vllm-openai:v0.35.0",
        "python:3.12-bookworm",
        "phase1-client:abc-verified",
        "localhost/atlas-nightly/proxy:night",
        "0000000000000000000000000000000000000000000000000000000000000001",
    ):
        assert any("docs/reports/4.0/example.md" in line and expected in line for line in missing), missing


def test_unlisted_model_file_fails():
    registry_text = REGISTRY_DOC.read_text(encoding="utf-8")
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Model `AcmeOrg/custom-critic-4b` at revision `deadbeef` and `bartowski/Foo-7B-GGUF`.\n"
            "| Custom weights | `weights.safetensors` | "
            "`1111111111111111111111111111111111111111111111111111111111111111` |\n"
            "The model SHA-256 is `2222222222222222222222222222222222222222222222222222222222222222`. "
            "The manifest of the round is `3333333333333333333333333333333333333333333333333333333333333333`."
        )
    }
    missing = find_unlisted_artifacts(synthetic, registry_text)
    for expected in (
        "AcmeOrg/custom-critic-4b",
        "bartowski/Foo-7B-GGUF",
        "weights.safetensors",
        "1111111111111111111111111111111111111111111111111111111111111111",
        "2222222222222222222222222222222222222222222222222222222222222222",
    ):
        assert any("docs/reports/4.0/example.md" in line and expected in line for line in missing), missing
    assert not any("3333333333333333333333333333333333333333333333333333333333333333" in line for line in missing)


def test_listed_artifacts_pass():
    registry_text = REGISTRY_DOC.read_text(encoding="utf-8")
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Engine image: `ghcr.io/inferstep/atlas-llama@sha256:"
            "2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.\n"
            "Model `OpenHands/openhands-critic-4b-v1.0` at revision `80369c1468c5f0cad30f3cd8e9b8b7371e9d9b41`.\n"
            "Model file: `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 "
            "`b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`."
        )
    }
    assert find_unlisted_artifacts(synthetic, registry_text) == []
