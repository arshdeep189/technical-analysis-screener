"""Causal moving averages. Inputs run from the oldest session to the newest."""

import numpy as np
import pandas as pd

from quantlens.indicators._validation import validate_series


def sma(close: pd.Series, period: int = 20) -> pd.Series:
    """Equally weight the latest full window. Each update takes constant time."""
    values, n = validate_series(close, period)
    result = np.full(len(values), np.nan)

    if len(values) >= n:
        total = sum(values[:n])
        result[n - 1] = total / n
        for i in range(n, len(values)):
            # Add today's close and remove the one leaving the window.
            total += values[i] - values[i - n]
            result[i] = total / n

    return pd.Series(result, index=close.index, name=f"SMA_{n}")


def ema(close: pd.Series, period: int = 20) -> pd.Series:
    """Seed with the first full SMA, then update from the previous EMA."""
    values, n = validate_series(close, period)
    result = np.full(len(values), np.nan)

    if len(values) >= n:
        alpha = 2.0 / (n + 1)
        # A flat window must seed both EMA periods identically, even at large prices.
        seed = values[:n]
        result[n - 1] = seed[0] if np.all(seed == seed[0]) else sum(seed) / n
        for i in range(n, len(values)):
            previous = result[i - 1]
            result[i] = previous + alpha * (values[i] - previous)

    return pd.Series(result, index=close.index, name=f"EMA_{n}")
