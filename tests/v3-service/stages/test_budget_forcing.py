"""Tests for V3 Budget Forcing (Feature 1C)."""

import pytest

from stages.budget_forcing import (
    BUDGET_TIERS,
    BudgetForcing,
    get_system_prompt,
)


# ---------------------------------------------------------------------------
# Tier budgets
# ---------------------------------------------------------------------------

def test_there_are_five_tiers():
    assert set(BUDGET_TIERS) == {"nothink", "light", "standard", "hard", "extreme"}


@pytest.mark.parametrize("tier, max_thinking, wait_threshold, wait_text, max_tokens", [
    # max_tokens is the thinking budget plus 4096 tokens for the code itself.
    pytest.param("nothink", 0, 0, "", 4096, id="nothink"),
    pytest.param("light", 1024, 0, "", 1024 + 4096, id="light"),
    pytest.param("standard", 2048, 512, "\n\nWait,", 2048 + 4096, id="standard"),
    pytest.param("hard", 4096, 1024, "\n\nWait,", 4096 + 4096, id="hard"),
    pytest.param("extreme", 8192, 2048, "\n\nWait,", 8192 + 4096, id="extreme"),
])
def test_tier_budget(tier, max_thinking, wait_threshold, wait_text, max_tokens):
    assert BUDGET_TIERS[tier] == {
        "max_thinking": max_thinking, "wait_threshold": wait_threshold, "wait_text": wait_text}
    assert BudgetForcing().get_max_tokens(tier) == max_tokens


def test_tiers_that_inject_wait_do_it_before_the_thinking_budget_ends():
    for tier in ["standard", "hard", "extreme"]:
        assert 0 < BUDGET_TIERS[tier]["wait_threshold"] < BUDGET_TIERS[tier]["max_thinking"]


# ---------------------------------------------------------------------------
# System prompt and ChatML
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["nothink", "light", "standard", "hard", "extreme"])
def test_system_prompt_of_every_tier_carries_the_code_contract(tier):
    prompt = get_system_prompt(tier)
    # Thinking is switched by the shared client's enable_thinking, not by a token in the prompt.
    assert "/nothink" not in prompt
    assert "explicitly requested public name and declaration as immutable" in prompt
    assert "spelling, capitalization" in prompt
    assert "parameter order and kinds (including / and * markers)" in prompt
    assert "defaults, and type annotations exactly" in prompt
    assert "do not substitute aliases" in prompt
    assert "laziness, stopping conditions, ordering" in prompt
    assert "complete, syntactically valid requested artifact" in prompt
    assert "never import that artifact from itself" in prompt
    assert "verify the artifact parses" in prompt
    assert "do not add demos, tests, or main blocks unless requested" in prompt


def test_nothink_system_prompt_asks_for_a_direct_answer():
    assert get_system_prompt("nothink").startswith(
        "You are an expert programmer. Respond directly and concisely.")


def test_thinking_tiers_ask_the_model_to_think_step_by_step():
    for tier in ["light", "standard", "hard", "extreme"]:
        assert "step by step" in get_system_prompt(tier).lower()


@pytest.mark.parametrize("tier", ["nothink", "hard"])
def test_format_chatml(tier):
    budget_forcing = BudgetForcing()

    chatml = budget_forcing.format_chatml("Solve this", tier)

    assert chatml == (
        f"<|im_start|>system\n{get_system_prompt(tier)}<|im_end|>\n"
        "<|im_start|>user\nSolve this<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
    # No /nothink directive and no <think> prefill: both were specific to one model family.
    assert "/nothink" not in chatml
    assert "<think>" not in chatml
