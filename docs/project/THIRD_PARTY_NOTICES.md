# Third-Party Notices

ATLAS itself is AGPL-3.0-or-later (see LICENSE). It builds on the
following third-party work. Versions/revisions are pinned in the files
cited; this document records identity and license.

## Inference engine

| Component | License | Where pinned |
|---|---|---|
| llama.cpp (ggml-org) | MIT | `LLAMA_CPP_REV` in all `services/inference/Dockerfile*` (CI verifies that the Dockerfiles agree on the pinned rev) |

The default images build llama.cpp at the pinned revision with no change to
its source. ATLAS carries one patch against this MIT-licensed code
(`services/inference/patches/expose-hidden-states.patch`, per-layer
hidden-state extraction). Only the research build applies it; the research
image is not a release image.

## Go dependencies

Charm stack — `bubbletea`, `bubbles`, `lipgloss`, `glamour`, `x/*`,
`colorprofile` (MIT); `chroma` (MIT); `atotto/clipboard` (BSD-3);
`go-osc52` (MIT); `douceur` (MIT). Full pinned list: `clients/tui/go.mod` /
`clients/tui/go.sum`.

The endpoint checks tool arguments with `github.com/santhosh-tekuri/jsonschema/v6` (Apache-2.0).
That library uses `golang.org/x/text` (BSD-3-Clause).
The proxy module records both versions in `services/proxy/go.mod` and their digests in `services/proxy/go.sum`.

## Python dependencies (service images)

`fastapi`, `uvicorn`, `pydantic`, `httpx`, `pyyaml`
(lens/sandbox — MIT/BSD/Apache-2.0); `numpy` (BSD-3); `xgboost` /
`xgboost-cpu` (Apache-2.0); `scikit-learn` (BSD-3); `jinja2` (BSD-3,
the sandbox's template check); `torch` (BSD-style,
the lens image and the `train` extra); `defusedxml` (PSF);
`tree-sitter` + grammar packages (MIT); `python-multipart`
(Apache-2.0); `gguf` (MIT); `huggingface_hub`
(Apache-2.0); `psutil` (BSD-3); `pytest`, `ruff`, `mypy`, `requests`
(sandbox verify helpers — MIT/Apache-2.0). Pinned in the per-service
`requirements*.txt` files and `pyproject.toml` extras. The core CLI is
stdlib-only by design.

## Infrastructure images

Pinned in the Dockerfiles/compose, by digest. For the ROCm/Vulkan
community-backend bases the default tag carries the digest; a tag the user
sets (`ATLAS_ROCM_TAG`, `ATLAS_UBUNTU_TAG`) is a bare tag. The images:
`python:3.13-slim` (PSF + Debian), `golang:alpine` + `alpine` (BSD/MIT),
`nvidia/cuda:*-rockylinux9` (NVIDIA Deep Learning Container License +
Rocky), `rocm/dev-ubuntu` (AMD/Canonical), `ubuntu` (Canonical, for the
Vulkan build), `alpine/socat` (GPL-2.0 — macOS compose overlay only,
where it stands in for the containerized llama-server slot).

## Code copied into the repository

| Component | License | Where |
|---|---|---|
| cognitive_complexity 1.3.0 (Ilya Lebedev) | MIT | `scripts/ci/cognitive_complexity/`, with its `LICENSE`. Copied from the PyPI sdist (sha256 `a0cfbd47dee0b19f4056f892389f501694b205c3af69fb703cc744541e03dde5`, released 2022-08-09), as released but for two changes that keep every score: an unused lint marker removed, and three branches of the same body made one. The code-health check measures Python's cognitive complexity with it |

## Models

Model weights are **not** distributed with ATLAS; the registry records
license identity per entry and the installer surfaces it:

| Family | License | Notes |
|---|---|---|
| Qwen3.5 (7B/9B/14B/32B GGUF) | Apache-2.0 | Registry-pinned URLs + SHA-256 where anonymously obtainable |
| Gemma 4 (12B) | Gemma Terms of Use | Manual download; ToU is not an OSI license — users accept it upstream |

## Lens / ASA artifacts

Published ATLAS artifacts (cost fields, G(x) bundles, ASA vectors) are
trained by the maintainer on benchmark-derived data (LiveCodeBench —
see its dataset license/terms) against the models above; each bundle's
`model_identity.json` binds it to its backbone. Hosted on Hugging Face
under `itigges22/*`, hash-pinned in the registry.

## Research implementations

ATLAS implements techniques from published research (clean-room, from
the papers): PlanSearch, budget forcing, activation steering,
speculative-decode-era patches, and others — the full citation list
with arXiv links is
`docs/reference/SOURCES.md`. No third-party research *code* is vendored.

## Benchmarks

LiveCodeBench, HumanEval, MBPP/EvalPlus, GPQA, SciCode task sets are
fetched at benchmark time under their own licenses/terms; revisions are
recorded in benchmark run metadata. The in-repo custom task set
(`benchmark/custom/`) is original and covered by the repo license.
