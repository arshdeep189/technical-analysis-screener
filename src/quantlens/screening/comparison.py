"""Shared ordering for finite screening and breadth readings."""

from math import isclose


def compare(left: float, right: float, *, exact: bool = False) -> int:
    """Return -1, 0 or 1. Keep integer share counts exact even at large scales."""
    if not exact and isclose(left, right, rel_tol=1e-13, abs_tol=1e-12):
        return 0
    return int(left > right) - int(left < right)


def change_pct(close: float, prior: float) -> float:
    """Normalize arithmetic noise once so counts, movers and exports agree."""
    return 0.0 if compare(close, prior) == 0 else 100 * (close / prior - 1)
