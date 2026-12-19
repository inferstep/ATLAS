"""A candidate the Lens could not score is unscored, never neutral.

One candidate in the r4 acquisition was 2,055 tokens against a 2,048-token
physical batch. llama-server refused the embedding with HTTP 500, the Lens
answered with its error defaults (energy 0.0, normalized 0.5, gx 0.5), and
the candidate entered selection carrying the LOWEST energy in the pool: the
min-energy selector reads 0.0 as the best code it has ever seen.

The Lens now reports that as a typed failure. This file pins what the lens
client of V3 does with it: the answer has no energy and carries the failure.
"""

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "services" / "v3-service"))

import scoring

# Candidate bytes. The marker decides what the fake Lens answers.
SCORED_A = "def a():  # ENERGY=3.0\n    return 1\n"
LONG = "def long_one():  # TOO-LONG\n    return 3\n"

CAPACITY_FAILURE = {
    "kind": "embed_capacity", "input_tokens": 2055, "capacity_tokens": 2048,
    "detail": "input (2055 tokens) is too large to process. increase the "
              "physical batch size (current batch size: 2048)",
}


def _energy_of(text):
    marker = "# ENERGY="
    if marker in text:
        return float(text.split(marker, 1)[1].split("\n", 1)[0])
    return 5.0


def _gx_score_payload(text, shape):
    if "TOO-LONG" in text:
        if shape == "typed":
            return {"enabled": True, "scored": False, "cx_energy": None,
                    "cx_normalized": None, "cx_calibrated": False,
                    "gx_score": None, "gx_available": False,
                    "verdict": "unscored", "failure": dict(CAPACITY_FAILURE),
                    "error": "EmbeddingCapacityError: combined evaluation failed"}
        # The shape a Lens without the typed boundary answers with.
        return {"cx_energy": 0.0, "cx_normalized": 0.5, "cx_calibrated": False,
                "gx_score": 0.5, "verdict": "error", "enabled": True,
                "gx_available": False,
                "error": "HTTPError: combined evaluation failed (see service log)"}
    e = _energy_of(text)
    return {"enabled": True, "scored": True, "cx_energy": e,
            "cx_normalized": e / 10.0, "cx_calibrated": True,
            "gx_score": 0.8, "gx_available": True, "verdict": "likely_correct",
            "thresholds": {"off_rails": 0.3, "low": 0.4, "severe": 0.2,
                           "severe_mean": 0.5}}


def _per_step_payload(text, shape):
    if "TOO-LONG" in text:
        if shape == "typed":
            return {"enabled": True, "scored": False, "gx_available": False,
                    "per_step": [], "aggregate": {}, "n_tokens": 0,
                    "failure": dict(CAPACITY_FAILURE),
                    "error": "EmbeddingCapacityError: per-step evaluation failed"}
        return {"enabled": True, "gx_available": False, "per_step": [],
                "aggregate": {}, "n_tokens": 0,
                "error": "HTTPError: per-step evaluation failed (see service log)"}
    return {"enabled": True, "scored": True, "gx_available": True,
            "n_tokens": 12, "latency_ms": 1.0,
            "thresholds": {"off_rails": 0.3, "low": 0.4, "severe": 0.2,
                           "severe_mean": 0.5},
            "aggregate": {"first_off_rails_idx": -1, "gx_score_min": 0.6,
                          "gx_score_mean": 0.7, "cx_norm_max": 0.4,
                          "cx_norm_mean": 0.3}}


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _install_fake_lens(monkeypatch, shape="typed", per_step_shape=None):
    """Answer V3's two Lens calls from the request body, by candidate."""
    per_step_shape = per_step_shape or shape

    def fake_urlopen(req, timeout=None):
        text = json.loads(req.data.decode())["text"]
        url = req.full_url
        if url.endswith("/internal/lens/gx-score"):
            payload = _gx_score_payload(text, shape)
        elif url.endswith("/internal/lens/score-per-step"):
            payload = _per_step_payload(text, per_step_shape)
        else:
            raise AssertionError(f"unexpected lens call {url}")
        return _Response(json.dumps(payload).encode())
    monkeypatch.setattr(scoring.urllib.request, "urlopen", fake_urlopen)


# --- the client --------------------------------------------------------------------------

def test_typed_capacity_failure_yields_no_energy(monkeypatch):
    _install_fake_lens(monkeypatch)
    out = scoring.score_candidate_combined(LONG)
    assert out["cx_energy"] is None
    assert out["cx_normalized"] is None
    assert out["gx_score"] is None
    assert out["gx_available"] is False
    assert out["cx_calibrated"] is False
    assert out["verdict"] == "unscored"
    assert out["failure"]["kind"] == "embed_capacity"
    assert out["failure"]["input_tokens"] == 2055
    assert out["failure"]["capacity_tokens"] == 2048
    assert scoring.score_candidate(LONG) == (None, None, False)


def test_a_lens_error_answer_without_the_typed_fields_is_still_unscored(monkeypatch):
    """`verdict: "error"` with numbers attached is not a score either."""
    _install_fake_lens(monkeypatch, shape="untyped")
    out = scoring.score_candidate_combined(LONG)
    assert out["cx_energy"] is None
    assert out["verdict"] == "unscored"
    assert out["failure"]["kind"] == "lens_error"


def test_per_step_typed_failure_is_reported_not_dropped(monkeypatch):
    _install_fake_lens(monkeypatch)
    out = scoring.score_candidate_per_step(LONG)
    assert "n_tokens" not in out
    assert out["failure"]["kind"] == "embed_capacity"
    assert out["failure"]["input_tokens"] == 2055


def test_per_step_untyped_error_answer_is_unscored(monkeypatch):
    _install_fake_lens(monkeypatch, shape="untyped")
    out = scoring.score_candidate_per_step(LONG)
    assert "n_tokens" not in out
    assert out["failure"]["kind"] == "lens_error"


# The lens is required (docs/adr/0011-the-lens-is-required.md). A lens that
# cannot score stops the run with the reason; it never answers neutral
# scores and is never an unscored candidate. An input the lens declines is.

def test_a_lens_http_error_means_the_lens_is_unavailable(monkeypatch):
    def raise_500(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "boom", {}, io.BytesIO(b"{}"))
    monkeypatch.setattr(scoring.urllib.request, "urlopen", raise_500)
    with pytest.raises(scoring.LensUnavailable) as err:
        scoring.score_candidate_combined(SCORED_A)
    assert "500" in err.value.reason
    with pytest.raises(scoring.LensUnavailable):
        scoring.score_candidate_per_step(SCORED_A)


def test_an_unreachable_lens_is_unavailable(monkeypatch):
    def refuse(req, timeout=None):
        raise urllib.error.URLError("connection refused")
    monkeypatch.setattr(scoring.urllib.request, "urlopen", refuse)
    with pytest.raises(scoring.LensUnavailable) as err:
        scoring.score_candidate_combined(SCORED_A)
    assert "lens_unreachable" in err.value.reason
    with pytest.raises(scoring.LensUnavailable):
        scoring.score_candidate_per_step(SCORED_A)


def test_a_disabled_lens_is_unavailable_not_neutral(monkeypatch):
    def disabled(req, timeout=None):
        return _Response(json.dumps({"enabled": False}).encode())
    monkeypatch.setattr(scoring.urllib.request, "urlopen", disabled)
    with pytest.raises(scoring.LensUnavailable):
        scoring.score_candidate_combined(SCORED_A)
    with pytest.raises(scoring.LensUnavailable):
        scoring.score_candidate_per_step(SCORED_A)


@pytest.mark.parametrize("kind", sorted(scoring.LENS_DOWN_KINDS))
def test_a_model_server_fault_is_the_lens_being_unavailable(monkeypatch, kind):
    """The lens names why it could not score. A fault of the lens or of its
    model server stops the run; only a declined input is an unscored
    candidate (the embed_capacity tests above)."""
    answer = {"enabled": True, "scored": False,
              "failure": {"kind": kind, "detail": "down"}}

    def reply(req, timeout=None):
        return _Response(json.dumps(answer).encode())
    monkeypatch.setattr(scoring.urllib.request, "urlopen", reply)
    with pytest.raises(scoring.LensUnavailable) as err:
        scoring.score_candidate_combined(SCORED_A)
    assert kind in err.value.reason
    with pytest.raises(scoring.LensUnavailable):
        scoring.score_candidate_per_step(SCORED_A)

