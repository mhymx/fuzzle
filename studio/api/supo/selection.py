# SupoClip 49af82b7, desktop extraction. See LICENSE and studio/UPSTREAM.md.
from typing import List
def _overlap_ratio(first: tuple[int, int], second: tuple[int, int]) -> float:
    """Overlap as a share of the shorter range (1.0 = one contains the other)."""
    shorter = min(first[1] - first[0], second[1] - second[0])
    if shorter <= 0:
        return 0.0
    overlap = min(first[1], second[1]) - max(first[0], second[0])
    return max(0, overlap) / shorter


def _covered_ratio(bounds: tuple[int, int], others: List[tuple[int, int]]) -> float:
    """Share of ``bounds`` that the other ranges, taken together, already show."""
    start, end = bounds
    if end <= start:
        return 0.0
    covered, cursor = 0, start
    for other_start, other_end in sorted(others):
        low, high = max(other_start, cursor), min(other_end, end)
        if high > low:
            covered += high - low
            cursor = high
    return covered / (end - start)


CANDIDATE_DEDUPE_OVERLAP_RATIO = 1 / 3
CANDIDATE_DEDUPE_COVERED_RATIO = 0.5
