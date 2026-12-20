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
    r"(?<!://)(?<!\w)(?:localhost|[a-z0-9-]+(?:\.[a-z0-9-]+)+)(?::\d+)?/"
    r"(?:[a-z0-9._-]+/)*[a-z0-9._-]+(?:@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+)"
)
MODEL_FILE_RE = re.compile(
    r"(?<![A-Za-z0-9._$-])("
    r"[A-Za-z0-9][A-Za-z0-9._-]*\.(?:gguf|safetensors|onnx|jinja)"
    r"|glove\.[A-Za-z0-9._-]+\.(?:zip|txt)"
    r")\b"
)
GGUF_REPO_RE = re.compile(r"(?<![A-Za-z0-9._/-])([A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9._-]+-GGUF)\b", re.IGNORECASE)
FROM_PRETRAINED_RE = re.compile(
    r"""(?:from_pretrained|hf_hub_download)\(\s*["']([A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]+)["']"""
)
BACKTICK_IMAGE_REF_RE = re.compile(
    r"`([a-z0-9][a-z0-9._/-]*(?::\d+)?(?:/[a-z0-9._-]+)*(?:@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+))`"
)
CLI_IMAGE_FLAG_RE = re.compile(
    r"""(?:--(?:[a-z]+-)?image[= ]+|docker\s+build\b[^|\n]*?\s(?:-t|--tag)[= ]+|docker\s+pull\s+)"""
    r"""["']?([a-z0-9][a-z0-9._/-]*(?::\d+)?(?:/[a-z0-9._-]+)*(?:@sha256:[0-9a-f]{64}|:[A-Za-z0-9._-]+))["']?"""
)
BACKTICK_REPO_RE = re.compile(r"`([A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*)`")
CLASSIFIER_NAME_RE = re.compile(r"\bclassifier\s*\(([A-Za-z0-9][A-Za-z0-9._-]+)\)", re.IGNORECASE)
HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")

IMAGE_CONTEXT_RE = re.compile(r"\bimage\b", re.IGNORECASE)
MODEL_REPO_CONTEXT_RE = re.compile(r"\b(?:model|critic|tokenizer|revision|template|classifier)\b", re.IGNORECASE)
MODEL_OVERRIDE_RE = re.compile(r"\b(?:model|critic|tokenizer|classifier)\b", re.IGNORECASE)
DATASET_CONTEXT_RE = re.compile(r"\bdataset\b", re.IGNORECASE)
DATASET_REPO_TYPE_RE = re.compile(r"""repo_type\s*=\s*["']dataset["']""")
MODEL_HASH_CONTEXT_RE = re.compile(
    r"(?:\bmodel\b|\.(?:gguf|safetensors|onnx|jinja)\b|\btokenizer\b|\bglove\.6B\b|"
    r"\bQ4_K_M\b|\bQ8_0\b|\breplacement\b|\bsteering\b|\bweights\b|\bconfig\.json\b)",
    re.IGNORECASE,
)
NON_ARTIFACT_CLAUSE_RE = re.compile(
    r"(?:calibration manifest|input manifest|manifest of|private request list|private rows|private result|"
    r"engine log|error reply|entrypoint|committed script|replacement suite|suite file|script of|"
    r"tensor data|^(?!.*\.jinja\b).*chat template)",  # a .jinja template file stays in scope
    re.IGNORECASE,
)

TABLE_SEPARATOR_RE = re.compile(r"^\s*\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
SENTENCE_END_RE = re.compile(r"[.!?;]\s*$")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s")

PLACEHOLDER_MODELS = {"model.gguf", "your-model.gguf", "ATLAS_MODEL_NAME.gguf"}
LOCAL_DIR_PREFIXES = {
    "docs", "scripts", "services", "tests", "deploy", "atlas", "clients",
    "internal", "cmd", "driver", "calibration-replay", "onnx", "models", "etc", "tmp", "var", "usr",
}
FILE_SUFFIXES = (
    ".py", ".md", ".sh", ".json", ".jsonl", ".txt", ".yaml", ".yml",
    ".go", ".js", ".ts", ".toml", ".tmpl", ".csv", ".gguf", ".safetensors", ".onnx", ".jinja",
)
NON_IMAGE_PREFIXES = ("sha256:", "http:", "https:", "file:", "127.0.0.1:", "0.0.0.0:")

# Fixed minimal list for synthetic unit tests so valid additions to the real list never break negative tests.
SAMPLE_REGISTRY = """
- `ghcr.io/inferstep/atlas-llama@sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`
- `sha256:2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`
- `atlas-proxy@sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac`
- `sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac`
- `phase0-client:gf258-verified` (`phase0-client:2.2.7`)
- `OpenHands/openhands-critic-4b-v1.0` (`chat_template.jinja`)
- `gemma-4-12b-it-Q4_K_M.gguf` `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`
- `ModernBERT-large` `glove.6B.50d.txt` `d8f717f8dd4b545cb7f418ef9f3d0c3e6e68a6f48b97d32f8b7aae40cb31f96f`
"""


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


def _is_image_ref(token: str) -> bool:
    """Return True when a tag or digest token looks like a container image reference."""
    if token.startswith(NON_IMAGE_PREFIXES):
        return False
    return not (token.startswith("localhost:") and "/" not in token)


def _is_dataset_mention(clause: str, match_start: int) -> bool:
    """Return True when the text before a repository introduces a dataset rather than a model."""
    prefix = clause[:match_start]
    if not DATASET_CONTEXT_RE.search(prefix):
        return False
    after_dataset = prefix[prefix.lower().rfind("dataset"):]
    return not MODEL_OVERRIDE_RE.search(after_dataset)


def _extract_global_identifiers(text: str) -> list[tuple[str, str]]:
    """Extract unconditional image digests, registry refs, model files, GGUF repos, CLI flags, and classifiers."""
    items: list[tuple[str, str]] = []
    items.extend(("container image digest", digest) for digest in IMAGE_DIGEST_RE.findall(text))
    items.extend(("container image reference", ref) for ref in REGISTRY_IMAGE_RE.findall(text) if _is_image_ref(ref))
    items.extend(("model file", name) for name in MODEL_FILE_RE.findall(text) if name not in PLACEHOLDER_MODELS)
    items.extend(("model repository", repo) for repo in GGUF_REPO_RE.findall(text))
    items.extend(("container image reference", ref) for ref in CLI_IMAGE_FLAG_RE.findall(text) if _is_image_ref(ref))
    items.extend(("model classifier", name) for name in CLASSIFIER_NAME_RE.findall(text))
    return items


def _extract_clause_repos(clause: str) -> list[tuple[str, str]]:
    """Extract backticked model repositories from one clause while skipping dataset mentions."""
    if not MODEL_REPO_CONTEXT_RE.search(clause):
        return []
    items: list[tuple[str, str]] = []
    for match in BACKTICK_REPO_RE.finditer(clause):
        repo = match.group(1)
        if _is_model_repo(repo) and not _is_dataset_mention(clause, match.start()):
            items.append(("model repository", repo))
    return items


def _hash_context_kind(text: str) -> str:
    """Return the kind of bare SHA-256 digest that text introduces, or "" when it introduces none."""
    if NON_ARTIFACT_CLAUSE_RE.search(text):
        return ""
    if IMAGE_CONTEXT_RE.search(text):
        return "container image digest"
    if MODEL_HASH_CONTEXT_RE.search(text):
        return "model SHA-256"
    return ""


def _is_table_row(stripped: str) -> bool:
    """Return True when a stripped line is a Markdown table row."""
    return stripped.startswith("|") and stripped.endswith("|")


def _next_wrapped_kind(line: str, wrapped_kind: str) -> str:
    """Return the digest kind that the next line inherits when this line does not end its sentence."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or _is_table_row(stripped) or SENTENCE_END_RE.search(stripped):
        return ""
    clauses = re.split(r"(?<=[.;])\s+", stripped)
    last_clause = clauses[-1]
    if NON_ARTIFACT_CLAUSE_RE.search(last_clause):
        return ""
    return _hash_context_kind(last_clause) or (wrapped_kind if len(clauses) == 1 else "")


def _extract_clause_hashes(line: str, table_kind: str, wrapped_kind: str) -> list[tuple[str, str]]:
    """Extract bare 64-hex digests from image or model clauses, starting from the table or wrapped label."""
    items: list[tuple[str, str]] = []
    line_kind = table_kind
    for index, clause in enumerate(re.split(r"(?<=[.;])\s+", line)):
        if NON_ARTIFACT_CLAUSE_RE.search(clause):
            continue
        line_kind = _hash_context_kind(clause) or line_kind
        active_kind = line_kind or (wrapped_kind if index == 0 else "")
        if active_kind:
            items.extend((active_kind, digest) for digest in HEX64_RE.findall(clause))
    return items


def _extract_line_identifiers(line: str, table_kind: str, wrapped_kind: str) -> list[tuple[str, str]]:
    """Extract context-dependent image refs, model repositories, script calls, and bare SHA-256 digests."""
    items: list[tuple[str, str]] = []
    if IMAGE_CONTEXT_RE.search(line):
        items.extend(
            ("container image reference", ref)
            for ref in BACKTICK_IMAGE_REF_RE.findall(line)
            if _is_image_ref(ref)
        )
    if not DATASET_REPO_TYPE_RE.search(line):
        items.extend(
            ("model repository", repo)
            for repo in FROM_PRETRAINED_RE.findall(line)
            if _is_model_repo(repo)
        )
    for clause in re.split(r"(?<=[.;])\s+", line):
        items.extend(_extract_clause_repos(clause))
    items.extend(_extract_clause_hashes(line, table_kind, wrapped_kind))
    return items


def _wrapped_kinds(lines: list[str]) -> list[str]:
    """Return the digest kind that each Markdown line inherits from an unfinished label on the line before it."""
    kinds: list[str] = []
    wrapped_kind = ""
    in_fence = False
    for line in lines:
        if line.strip().startswith("```"):
            in_fence = not in_fence
        if _is_table_row(line.strip()) or LIST_ITEM_RE.match(line):
            wrapped_kind = ""
        kinds.append(wrapped_kind)
        wrapped_kind = "" if in_fence else _next_wrapped_kind(line, wrapped_kind)
    return kinds


def extract_artifact_identifiers(text: str, markdown: bool) -> list[tuple[str, str]]:
    """Extract unique (kind, identifier) pairs for container images and model files in text."""
    items = _extract_global_identifiers(text)
    lines = text.splitlines()
    # Only Markdown prose wraps a label onto the next line; code fences and scripts do not.
    wrapped_kinds = _wrapped_kinds(lines) if markdown else [""] * len(lines)
    table_kind = ""
    for index, line in enumerate(lines):
        if _is_table_row(line.strip()):
            if index + 1 < len(lines) and TABLE_SEPARATOR_RE.match(lines[index + 1]):
                table_kind = _hash_context_kind(line)
        else:
            table_kind = ""
        items.extend(_extract_line_identifiers(line, table_kind, wrapped_kinds[index]))
    return list(dict.fromkeys(items))


def _contains_identifier(registry_text: str, identifier: str) -> bool:
    """Return True only when identifier appears as a complete token in registry_text."""
    if HEX64_RE.fullmatch(identifier):
        return bool(re.search(rf"(?<![0-9a-f]){identifier}(?![0-9a-f])", registry_text))
    return bool(re.search(rf"(?<![A-Za-z0-9._/@:-]){re.escape(identifier)}(?![A-Za-z0-9._/@:-])", registry_text))


def find_unlisted_artifacts(documents: dict[str, str], registry_text: str) -> list[str]:
    """Return a human-readable error line for each artifact identifier missing from registry_text."""
    missing: list[str] = []
    for label, text in sorted(documents.items()):
        for kind, identifier in extract_artifact_identifiers(text, label.endswith(".md")):
            if not _contains_identifier(registry_text, identifier):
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
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Engine image: `vllm/vllm-openai:v0.35.0`, base image `python:3.12-bookworm`, "
            "client image `phase1-client:abc-verified`, prefix tag image `phase0-client:gf258`, "
            "renamed image `other-proxy@sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac`, "
            "`localhost/atlas-nightly/proxy:night`, and `registry.local:5000/team/engine:v2`.\n"
            "docker build -t phase0-client:2.2.8 scripts/eval/phase0-client\n"
            'python3 run.py --image "custom-img:v9"\n'
            "| Image ID | `0000000000000000000000000000000000000000000000000000000000000001` |"
        )
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    for expected in (
        "vllm/vllm-openai:v0.35.0",
        "python:3.12-bookworm",
        "phase1-client:abc-verified",
        "phase0-client:gf258",
        "other-proxy@sha256:2129be2ed0a8f50c436e24f713404130d56248bb1c55827850e3bd3870977bac",
        "localhost/atlas-nightly/proxy:night",
        "registry.local:5000/team/engine:v2",
        "phase0-client:2.2.8",
        "custom-img:v9",
        "0000000000000000000000000000000000000000000000000000000000000001",
    ):
        assert any("docs/reports/4.0/example.md" in line and expected in line for line in missing), missing


def test_unlisted_model_file_fails():
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Model `AcmeOrg/custom-critic-4b` at revision `deadbeef` and `bartowski/Foo-7B-GGUF`.\n"
            "The dataset `nebius/SWE-agent-trajectories` was scored by model `NewOrg/NewModel` at revision `abcd`.\n"
            "| A small public classifier (FooBERT-large) | 0.500 |\n"
            "| Custom weights | `weights.safetensors` | "
            "`1111111111111111111111111111111111111111111111111111111111111111` |\n"
            "Vectors `glove.6B.100d.txt` and template `other_template.jinja`.\n"
        ),
        "scripts/eval/example.py": (
            'tok = AutoTokenizer.from_pretrained("NewPublisher/NewTokenizer", revision="deadbeef")\n'
        ),
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    for expected in (
        "AcmeOrg/custom-critic-4b",
        "bartowski/Foo-7B-GGUF",
        "NewOrg/NewModel",
        "FooBERT-large",
        "weights.safetensors",
        "1111111111111111111111111111111111111111111111111111111111111111",
        "glove.6B.100d.txt",
        "other_template.jinja",
    ):
        assert any("docs/reports/4.0/example.md" in line and expected in line for line in missing), missing
    assert any("scripts/eval/example.py" in line and "NewPublisher/NewTokenizer" in line for line in missing), missing
    assert not any("nebius/SWE-agent-trajectories" in line for line in missing), missing


def test_unlisted_table_row_and_tokenizer_checksums_fail():
    abcd = "abcd" * 16
    ef01 = "ef01" * 16
    synthetic = {
        "docs/reports/4.0/table.md": (
            f"| Model | Gemma 4 12B IT, Q4_K_M, steering off. SHA-256 of the file: `{abcd}` |\n"
            f"| SHA-256 of the tokenizer file | `{ef01}` |\n"
            "The model SHA-256 is `2222222222222222222222222222222222222222222222222222222222222222`. "
            "The manifest of the round is `3333333333333333333333333333333333333333333333333333333333333333`."
        )
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    for expected in (abcd, ef01, "2222222222222222222222222222222222222222222222222222222222222222"):
        assert any("docs/reports/4.0/table.md" in line and expected in line for line in missing), missing
    assert not any("3333333333333333333333333333333333333333333333333333333333333333" in line for line in missing)


def test_listed_artifacts_pass():
    synthetic = {
        "docs/reports/4.0/example.md": (
            "Engine image: `ghcr.io/inferstep/atlas-llama@sha256:"
            "2fd1b288cf52b067b797df8746964d358296ec9ba9f74719122131d2d9069033`.\n"
            "Client image: `phase0-client:gf258-verified`.\n"
            "Model `OpenHands/openhands-critic-4b-v1.0` with `chat_template.jinja`.\n"
            "Classifier (ModernBERT-large) and `glove.6B.50d.txt`.\n"
            "Model file: `gemma-4-12b-it-Q4_K_M.gguf`, SHA-256 "
            "`b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e`."
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_unlisted_checksum_in_model_table_row_fails():
    digest = "1111" * 16
    synthetic = {
        "docs/reports/4.0/table-row.md": (
            "| Model | Size | SHA-256 |\n"
            "| --- | --- | --- |\n"
            f"| Gemma 4 12B IT | 7 GB | `{digest}` |\n"
        )
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    assert any("docs/reports/4.0/table-row.md" in line and digest in line for line in missing), missing


def test_unlisted_checksum_on_wrapped_line_after_replacement_label_fails():
    digest = "2222" * 16
    synthetic = {
        "docs/reports/4.0/wrapped.md": (
            "The replacement file has this SHA-256 checksum:\n"
            f"`{digest}`.\n"
        )
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    assert any("docs/reports/4.0/wrapped.md" in line and digest in line for line in missing), missing


def test_checksum_after_finished_sentence_passes():
    digest = "3333" * 16
    synthetic = {
        "docs/reports/4.0/sentence.md": (
            "The model file is tracked in the registry.\n"
            f"SHA-256 of the prompt cache: `{digest}`\n"
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_checksum_after_non_artifact_clause_on_wrapped_line_passes():
    digest = "4444" * 16
    synthetic = {
        "docs/reports/4.0/engine.md": (
            "The engine log for the model run is saved as:\n"
            f"`{digest}`.\n"
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_second_sentence_on_wrapped_line_passes():
    digest = "5555" * 16
    synthetic = {
        "docs/reports/4.0/second.md": (
            "The model file is\n"
            f"listed in the registry. Its SHA-256 checksum is `{digest}`.\n"
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_non_artifact_row_in_model_table_passes():
    model_digest = "6666" * 16
    engine_digest = "7777" * 16
    synthetic = {
        "docs/reports/4.0/rows.md": (
            "| Model | SHA-256 |\n"
            "| --- | --- |\n"
            f"| Gemma 4 12B IT | `{model_digest}` |\n"
            f"| Engine log | `{engine_digest}` |\n"
        )
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    assert any(model_digest in line for line in missing), missing
    assert not any(engine_digest in line for line in missing), missing


def test_checksum_in_next_list_item_passes():
    digest = "8888" * 16
    synthetic = {
        "docs/reports/4.0/list.md": (
            "- Model file: `gemma-4-12b-it-Q4_K_M.gguf`\n"
            f"- Suite fingerprint: `{digest}`\n"
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_checksum_on_next_script_line_passes():
    digest = "9999" * 16
    synthetic = {
        "scripts/eval/example.py": (
            'MODEL_FILE = "gemma-4-12b-it-Q4_K_M.gguf"\n'
            f'SUITE = "{digest}"\n'
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_checksum_on_next_line_in_code_fence_passes():
    digest = "aaaa" * 16
    synthetic = {
        "docs/reports/4.0/fence.md": (
            "```sh\n"
            "docker run -v x:/models/gemma-4-12b-it-Q4_K_M.gguf \\\n"
            f"  --suite {digest}\n"
            "```\n"
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []


def test_unlisted_checksum_of_chat_template_file_fails():
    digest = "bbbb" * 16
    synthetic = {
        "docs/reports/4.0/template.md": (
            f"The SHA-256 of the chat template file `chat_template.jinja` is `{digest}`.\n"
        )
    }
    missing = find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY)
    assert any("docs/reports/4.0/template.md" in line and digest in line for line in missing), missing


def test_checksum_after_wrapped_non_artifact_line_passes():
    digest = "cccc" * 16
    synthetic = {
        "docs/reports/4.0/chain.md": (
            "The model run wrote the\n"
            "engine log, saved as\n"
            f"`{digest}`.\n"
        )
    }
    assert find_unlisted_artifacts(synthetic, SAMPLE_REGISTRY) == []
