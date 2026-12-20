"""Tests for V3 Constraint Refinement (Feature 3B)."""

import json

import pytest

from stages.constraint_refinement import (
    ConstraintRefinementConfig,
    ConstraintRefinementEvent,
    ConstraintRefiner,
    RefinedHypothesis,
    RefinementResult,
    parse_hypotheses,
)
from stages.failure_analysis import FailureAnalysis


class MockLLM:
    """Stands in for the model: returns a fixed answer and records the settings of each call."""

    def __init__(self, response):
        self.response = response
        self.calls = []

    def __call__(self, prompt, temperature, max_tokens, seed):
        self.calls.append({"temperature": temperature, "max_tokens": max_tokens, "seed": seed})
        return self.response, 100, 50.0


FAILURE_ANALYSIS = FailureAnalysis(
    categories={0: "wrong_algorithm", 1: "edge_case_miss"},
    violated_constraints=["Must handle empty input"],
    common_pattern="All solutions assume non-empty input",
    new_constraints=["Check for empty input before processing"],
)

# A model answer in the format the refinement prompt asks for.
TWO_HYPOTHESES = (
    "HYPOTHESIS 1:\n"
    "APPROACH: Use dynamic programming with memoization\n"
    "RATIONALE: Avoids the exponential blowup from recursive approach\n"
    "CONSTRAINTS:\n"
    "- Must handle empty input\n"
    "- NEW: Use bottom-up DP to avoid stack overflow\n"
    "\n"
    "HYPOTHESIS 2:\n"
    "APPROACH: Sort first, then use two pointers\n"
    "RATIONALE: Sorting reduces the problem to linear scan\n"
    "CONSTRAINTS:\n"
    "- Must handle empty input\n"
    "- NEW: Sort the array first for O(n log n) complexity\n"
    "- NEW: Handle duplicate elements in the sorted array\n"
)


@pytest.fixture
def refiner(tmp_path):
    """An enabled refiner that writes its telemetry to tmp_path."""
    return ConstraintRefiner(ConstraintRefinementConfig(enabled=True), telemetry_dir=tmp_path)


# ---------------------------------------------------------------------------
# parse_hypotheses
# ---------------------------------------------------------------------------

def test_parse_hypotheses_reads_approach_rationale_and_constraints():
    hypotheses = parse_hypotheses(TWO_HYPOTHESES, ["Must handle empty input"])

    assert len(hypotheses) == 2
    first, second = hypotheses
    assert first.approach == "Use dynamic programming with memoization"
    assert first.rationale == "Avoids the exponential blowup from recursive approach"
    # Each hypothesis keeps the original constraints first, then adds its NEW ones.
    assert first.new_constraints == ["Use bottom-up DP to avoid stack overflow"]
    assert first.constraints == [
        "Must handle empty input",
        "Use bottom-up DP to avoid stack overflow",
    ]
    assert second.new_constraints == [
        "Sort the array first for O(n log n) complexity",
        "Handle duplicate elements in the sorted array",
    ]
    assert second.constraints == [
        "Must handle empty input",
        "Sort the array first for O(n log n) complexity",
        "Handle duplicate elements in the sorted array",
    ]


@pytest.mark.parametrize("response, approaches", [
    pytest.param("", [], id="empty answer: none"),
    pytest.param("Just some random text.", [], id="no HYPOTHESIS header: none"),
    pytest.param(
        "HYPOTHESIS 1:\n"
        "APPROACH: Brute force\n"
        "RATIONALE: Simple and correct\n"
        "CONSTRAINTS:\n"
        "- NEW: Check all pairs\n",
        ["Brute force"],
        id="one block: one hypothesis",
    ),
    pytest.param(
        "HYPOTHESIS 1:\n"
        "APPROACH: Brute force\n"
        "CONSTRAINTS:\n"
        "- NEW: Check all pairs\n",
        ["Brute force"],
        id="block without RATIONALE: one hypothesis",
    ),
])
def test_parse_hypotheses_finds_one_hypothesis_per_block(response, approaches):
    assert [h.approach for h in parse_hypotheses(response, [])] == approaches


@pytest.mark.parametrize("lines, new, constraints", [
    pytest.param("- new: Check all pairs\n", ["Check all pairs"], ["Check all pairs"], id="NEW in any case"),
    pytest.param("- NEW:\n- Check all pairs\n", [], ["Check all pairs"], id="an empty NEW is skipped"),
])
def test_parse_hypotheses_reads_each_constraint_line(lines, new, constraints):
    [h] = parse_hypotheses("HYPOTHESIS 1:\nAPPROACH: Brute force\nCONSTRAINTS:\n" + lines, [])
    assert h.new_constraints == new
    assert h.constraints == constraints


# ---------------------------------------------------------------------------
# ConstraintRefiner.refine
# ---------------------------------------------------------------------------

def test_disabled_refiner_does_nothing(tmp_path):
    refiner = ConstraintRefiner(ConstraintRefinementConfig(enabled=False), telemetry_dir=tmp_path)
    llm = MockLLM(TWO_HYPOTHESES)

    result = refiner.refine(
        problem="test", failure_analysis=FAILURE_ANALYSIS,
        original_constraints=["Must sort"], llm_call=llm, task_id="t1",
    )

    assert result.hypotheses == []
    assert result.total_generated == 0
    assert llm.calls == []
    assert not (tmp_path / "constraint_refinement_events.jsonl").exists()


def test_refine_without_an_llm_returns_no_hypotheses(refiner):
    result = refiner.refine(
        problem="test", failure_analysis=FAILURE_ANALYSIS, original_constraints=[],
    )
    assert result.hypotheses == []


def test_refine_turns_the_model_answer_into_hypotheses(refiner):
    llm = MockLLM(TWO_HYPOTHESES)

    result = refiner.refine(
        problem="Find two sum", failure_analysis=FAILURE_ANALYSIS,
        original_constraints=["Must handle empty input"], llm_call=llm,
    )

    # One call, with no seed so that repeated refinements give different hypotheses.
    assert llm.calls == [{"temperature": 0.5, "max_tokens": 2048, "seed": None}]
    assert result.total_generated == 2
    assert result.refinement_time_ms > 0
    assert len(result.hypotheses) == 2
    for hypothesis in result.hypotheses:
        assert "Must handle empty input" in hypothesis.constraints
        assert hypothesis.new_constraints
        assert hypothesis.approach
        assert hypothesis.rationale


# ---------------------------------------------------------------------------
# Telemetry
# ---------------------------------------------------------------------------

def test_refine_with_a_task_id_appends_one_event_per_call(refiner, tmp_path):
    for task_id in ["LCB_001", "LCB_002"]:
        refiner.refine(
            problem="test", failure_analysis=FAILURE_ANALYSIS,
            original_constraints=["c1"], llm_call=MockLLM(TWO_HYPOTHESES), task_id=task_id,
        )

    lines = (tmp_path / "constraint_refinement_events.jsonl").read_text().splitlines()
    events = [json.loads(line) for line in lines]
    assert [event["task_id"] for event in events] == ["LCB_001", "LCB_002"]
    assert events[0]["num_hypotheses_generated"] == 2
    assert events[0]["num_hypotheses_viable"] == 2
    assert "refinement_time_ms" in events[0]
    assert "timestamp" in events[0]


def test_refine_without_a_task_id_writes_no_event(refiner, tmp_path):
    refiner.refine(
        problem="test", failure_analysis=FAILURE_ANALYSIS,
        original_constraints=[], llm_call=MockLLM(TWO_HYPOTHESES),
    )
    assert not (tmp_path / "constraint_refinement_events.jsonl").exists()


def test_refine_without_a_telemetry_dir_still_works():
    refiner = ConstraintRefiner(ConstraintRefinementConfig(enabled=True), telemetry_dir=None)
    result = refiner.refine(
        problem="test", failure_analysis=FAILURE_ANALYSIS,
        original_constraints=[], llm_call=MockLLM(TWO_HYPOTHESES), task_id="t1",
    )
    assert len(result.hypotheses) == 2


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

def test_refined_hypothesis_to_dict():
    hypothesis = RefinedHypothesis(
        constraints=["c1", "c2", "new_c"],
        new_constraints=["new_c"],
        approach="Dynamic programming",
        rationale="Avoids exponential blowup",
    )
    assert hypothesis.to_dict() == {
        "num_constraints": 3,
        "num_new_constraints": 1,
        "approach": "Dynamic programming",
        "rationale": "Avoids exponential blowup",
    }


def test_refinement_result_to_dict():
    result = RefinementResult(
        hypotheses=[RefinedHypothesis(approach="a")],
        total_generated=2, refinement_time_ms=100.0,
    )
    assert result.to_dict() == {
        "num_hypotheses": 1,
        "total_generated": 2,
        "refinement_time_ms": 100.0,
    }


def test_event_to_dict():
    event = ConstraintRefinementEvent(
        task_id="t1", num_hypotheses_generated=3,
        num_hypotheses_viable=2,
        refinement_time_ms=200.0,
    )
    as_dict = event.to_dict()
    assert as_dict["task_id"] == "t1"
    assert as_dict["num_hypotheses_generated"] == 3
    assert as_dict["num_hypotheses_viable"] == 2
    assert "timestamp" in as_dict


def test_config_defaults():
    config = ConstraintRefinementConfig()
    assert config.enabled is False
    assert config.num_hypotheses == 3
    assert config.refinement_temperature == 0.5
    assert config.refinement_max_tokens == 2048
