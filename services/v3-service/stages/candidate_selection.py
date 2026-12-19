"""The candidate record that the V3 pipeline selects on."""

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class CandidateInfo:
    """Minimal candidate info needed for selection."""
    index: int
    code: str
    passed: bool
    logprobs: Optional[List[float]] = None
