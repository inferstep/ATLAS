"""The deployment's memory maxima have to fit the machine.

A per-command ceiling stops one runaway command. It does not stop a deployment
whose configured maxima exceed the host: the sandbox was allowed eleven
gigabytes on a fifteen-gigabyte host where the inference server held nine with
no limit at all, so every process was inside its own bounds at the moment the
kernel went looking for something to kill.

These read docker-compose.yml as written. Nothing is applied and no container
is started.
"""

from __future__ import annotations

import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
COMPOSE = os.path.join(ROOT, "docker-compose.yml")

SUFFIX = {"k": 1 << 10, "m": 1 << 20, "g": 1 << 30}


def as_bytes(raw: str) -> int:
    raw = raw.strip().lower().rstrip("b")
    if not raw:
        return 0
    if raw[-1] in SUFFIX:
        return int(raw[:-1]) * SUFFIX[raw[-1]]
    return int(raw)


@pytest.fixture(scope="module")
def compose_text():
    with open(COMPOSE) as fh:
        return fh.read()


@pytest.fixture(scope="module")
def declared(compose_text):
    """Every mem_limit default, keyed by the variable that sets it."""
    out = {}
    for var, default in re.findall(r"mem_limit:\s*\$\{([A-Z0-9_]+):-([0-9a-zA-Z]+)\}",
                                   compose_text):
        out[var] = as_bytes(default)
    return out


def test_every_service_declares_a_memory_budget(declared):
    # ATLAS_PROXY_MEM is the limit of atlas-endpoint, which runs the atlas-proxy image.
    for var in ("ATLAS_LENS_MEM", "ATLAS_V3_MEM", "ATLAS_PROXY_MEM"):
        assert var in declared, f"{var} has no mem_limit default"
        assert declared[var] > 0
    # The inference service is the exception, deliberately: see below.
    assert declared.get("ATLAS_LLAMA_MEM") == 0


def test_the_inference_limit_ships_unset_pending_a_canary(compose_text, declared):
    """A limit below the peak is a certain kill, not reclaim.

    The obvious fix for the OOM victim was a cgroup limit, and the first draft
    of the compose file shipped one at 9.5 GiB. Measuring the deployed server
    showed that is below what it already uses: process peak RSS 10.31 GiB, an
    anonymous working set of 8.81 GiB once its swapped pages are counted back,
    and 16 MiB of reclaimable page cache to give back under pressure. So it
    stays unenforced until a real-model canary establishes a value with
    measured headroom.
    """
    assert declared["ATLAS_LLAMA_MEM"] == 0, (
        "an inference limit is enforced without canary evidence")
    llama = compose_text[compose_text.index("  llama-server:"):
                         compose_text.index("  geometric-lens:")]
    assert "canary" in llama, "the compose file does not say why it is unset"


# --- verification builds may not claim a deployable tag ----------------------


DEPLOYABLE_TAGS = ("ghcr.io/inferstep/atlas-proxy:dev",
                   "ghcr.io/inferstep/atlas-sandbox:dev",
                   "ghcr.io/inferstep/atlas-v3:dev")


def test_compose_build_writes_the_deployable_tag(compose_text):
    """A `docker compose build` claims the tag the running stack was started from.

    This is not a defect in compose; it is a fact an operator has to know. A
    verification build during development retagged `atlas-proxy:dev` while a
    container was still running the previous image, and that image had since
    been pruned — so the tag could not be put back, and the deployable name now
    points at something the running container is not. Verification builds
    belong under throwaway tags: `docker build -t atlas-proxy:<slice>-check`.
    """
    assert "image: ghcr.io/${ATLAS_GHCR_OWNER:-inferstep}/atlas-proxy:" in compose_text
    # The tag is a variable, so an operator CAN point a build somewhere else.
    assert "${ATLAS_IMAGE_TAG:-" in compose_text


def test_the_runbook_says_how_to_build_without_claiming_it():
    ops = os.path.join(ROOT, "docs", "guides", "OPERATIONS.md")
    with open(ops) as fh:
        text = fh.read()
    assert "Building for verification" in text, (
        "OPERATIONS.md does not tell an operator how to build for verification "
        "without overwriting the deployable tag")
    assert "ATLAS_IMAGE_TAG" in text
