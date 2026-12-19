"""V3 Budget Forcing (Feature 1C) — Extended Reasoning via Token Budget Control.

Controls model thinking depth by tier: each tier maps to a system prompt
(direct vs. think-step-by-step) and a max-token budget.

Paper: Muennighoff et al., Stanford (arxiv:2501.19393)

Budget Tiers:
  nothink  — 0 thinking tokens (thinking disabled via the shared client)
  light    — up to 1024 thinking tokens
  standard — up to 2048 thinking tokens
  hard     — up to 4096 thinking tokens
  extreme  — up to 8192 thinking tokens
"""

from typing import Dict


# ---------------------------------------------------------------------------
# Budget tier definitions
# ---------------------------------------------------------------------------
# inject_wait / wait_threshold are currently unread — nothing performs Wait
# injection. Retained pending the tier-table review.

BUDGET_TIERS: Dict[str, Dict] = {
    "nothink": {
        "max_thinking": 0,
        "inject_wait": False,
        "wait_threshold": 0,
    },
    "light": {
        "max_thinking": 1024,
        "inject_wait": False,
        "wait_threshold": 0,
    },
    "standard": {
        "max_thinking": 2048,
        "inject_wait": True,
        "wait_threshold": 512,
    },
    "hard": {
        "max_thinking": 4096,
        "inject_wait": True,
        "wait_threshold": 1024,
    },
    "extreme": {
        "max_thinking": 8192,
        "inject_wait": True,
        "wait_threshold": 2048,
    },
}

# System prompts per tier category. Thinking is controlled model-agnostically
# by the shared client (`enable_thinking` chat-template kwarg) rather than by an
# in-prompt directive, so no `/nothink` token here — these are plain English.
# COUPLING: v3_runner's LLMAdapter derives enable_thinking from think-language
# in the system prompt ("Think step by step" / "Think carefully" / "Think
# through") because the LLMCallable contract has no tier parameter. Reword
# these prompts and the adapter's marker list together.
_CODE_CONTRACT_SUFFIX = (
    " When the user asks for code, treat every explicitly requested public "
    "name and declaration as immutable. Copy spelling, capitalization, "
    "parameter order and kinds (including / and * markers), defaults, and "
    "type annotations exactly; do not substitute aliases. Implement "
    "behavioral contracts such as laziness, stopping conditions, ordering, "
    "and error behavior literally. Return one complete, syntactically valid "
    "requested artifact; never import that artifact from itself, and do not "
    "add demos, tests, or main blocks unless requested. Before answering, "
    "verify the artifact parses and every requested declaration still matches."
)

_SYSTEM_PROMPT_NOTHINK = (
    "You are an expert programmer. Respond directly and concisely."
    + _CODE_CONTRACT_SUFFIX
)
_SYSTEM_PROMPT_THINK = (
    "You are an expert programmer. Think step by step about the problem "
    "before writing code."
    + _CODE_CONTRACT_SUFFIX
)


# ---------------------------------------------------------------------------
# Core functions (stateless, usable without class)
# ---------------------------------------------------------------------------

def get_max_tokens(tier: str) -> int:
    """Return the max token budget for a tier (thinking + output).

    Adds a 4096-token buffer for code output on top of the thinking budget.
    """
    tier_config = BUDGET_TIERS.get(tier, BUDGET_TIERS["standard"])
    if tier == "nothink":
        return 4096  # Code output only, no thinking overhead
    return tier_config["max_thinking"] + 4096


def get_system_prompt(tier: str) -> str:
    """Return the system prompt for a given budget tier."""
    if tier == "nothink":
        return _SYSTEM_PROMPT_NOTHINK
    return _SYSTEM_PROMPT_THINK


# ---------------------------------------------------------------------------
# Main class
# ---------------------------------------------------------------------------

class BudgetForcing:
    """Budget Forcing controller for V3 extended reasoning.

    Formats the prompt of each budget tier and gives its token budget.
    """

    # -- Public API ---------------------------------------------------------

    def format_chatml(self, user_content: str, tier: str) -> str:
        """Format a ChatML prompt with the appropriate system prompt for the tier.

        The returned ChatML string is normalized by the shared client
        (`chatml_to_messages` -> `/v1/chat/completions`), so the model's OWN
        template applies. Thinking on/off is handled model-agnostically by the
        client's `enable_thinking` kwarg, NOT by a pre-filled `<think>` block
        (that pre-fill was Qwen-specific and breaks other templates). We
        therefore emit a clean trailing assistant cue regardless of tier; the
        normalizer drops the empty assistant turn.

        Args:
            user_content: The user's message content.
            tier: Budget tier name.

        Returns:
            Full ChatML-formatted prompt string.
        """
        system = get_system_prompt(tier)
        return (
            f"<|im_start|>system\n{system}<|im_end|>\n"
            f"<|im_start|>user\n{user_content}<|im_end|>\n"
            f"<|im_start|>assistant\n"
        )

    def get_max_tokens(self, tier: str) -> int:
        """Return the max token budget for a tier. Delegates to the
        module-level get_max_tokens()."""
        return get_max_tokens(tier)
