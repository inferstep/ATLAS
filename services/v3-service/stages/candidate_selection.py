"""The candidate record that the V3 pipeline selects on."""

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class CandidateInfo:
    """Minimal candidate info needed for selection.

    `energy` is None for a candidate the Lens did not score (the input
    exceeded the embedding server's physical batch, the Lens was
    unreachable). It is not a low energy and never ranks as one.
    """
    index: int
    code: str
    energy: Optional[float]
    passed: bool
    logprobs: Optional[List[float]] = None
