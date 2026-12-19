"""The allocation record of the V3 pipeline: how many candidates a round
generates (k) and at which tier, with the floor that the pipeline uses."""

from dataclasses import dataclass

# The floor. `k=3` is what the pipeline allocates today for every task whose
# probe failed; the gate never goes below it, so `standard` is the lowest
# reachable tier even when C(x) calls the task trivial.
K_FLOOR = 3
FLOOR_TIER = "standard"


@dataclass(frozen=True)
class Allocation:
    """One allocation decision, with the reasoning that produced it."""
    k: int
    tier: str
    base_tier: str
    gx_escalation: int
    capped_from: str = ""   # tier before the budget cap ("" = not capped)
    reason: str = "gated"   # gated | uncalibrated | budget_capped

    def to_dict(self) -> dict:
        return {
            "k": self.k,
            "tier": self.tier,
            "base_tier": self.base_tier,
            "gx_escalation": self.gx_escalation,
            "capped_from": self.capped_from,
            "reason": self.reason,
        }
