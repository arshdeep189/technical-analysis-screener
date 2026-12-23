"""Stochastic oscillator with trailing high/low windows and configurable SMA smoothing."""

from collections import deque
from numbers import Integral

import numpy as np
import pandas as pd

from quantlens.indicators._validation import validate_hlc
from quantlens.indicators.trend import sma


def _extremes(high: np.ndarray, low: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Keep session indexes in decreasing high and increasing low order."""
    upper = np.full(len(high), np.nan)
    lower = np.full(len(low), np.nan)
    peaks: deque[int] = deque()
    troughs: deque[int] = deque()

    for i in range(len(high)):
        # Expire old sessions at the front. The new session is in today's window.
        while peaks and peaks[0] <= i - n:
            peaks.popleft()
        while troughs and troughs[0] <= i - n:
            troughs.popleft()

        # A newer equal or more extreme price can represent all future windows
        # that might have used the older price. Each index enters and leaves once.
        while peaks and high[peaks[-1]] <= high[i]:
            peaks.pop()
        while troughs and low[troughs[-1]] >= low[i]:
            troughs.pop()
        peaks.append(i)
        troughs.append(i)

        if i >= n - 1:
            upper[i] = high[peaks[0]]
            lower[i] = low[troughs[0]]
    return upper, lower


def _smooth(values: pd.Series, start: int, period: int) -> pd.Series:
    """Skip only the known leading warm-up rows. A period of 1 passes through."""
    if period == 1:
        return values.copy()
    result = sma(values.iloc[start:], period).reindex(values.index)
    # The average of bounded scores can drift a few ulps beyond the endpoints.
    return result.clip(0.0, 100.0)


def stochastic_details(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    lookback: int = 14,
    smooth_k: int = 3,
    smooth_d: int = 3,
) -> pd.DataFrame:
    """Expose the range, raw %K and both smoothed lines as each becomes available."""
    h, lows, c, n = validate_hlc(high, low, close, lookback)
    for label, period in (("smooth_k", smooth_k), ("smooth_d", smooth_d)):
        if isinstance(period, bool) or not isinstance(period, Integral) or period < 1:
            raise ValueError(f"{label} must be a positive integer.")
    k, d = int(smooth_k), int(smooth_d)

    upper, lower = _extremes(h, lows, n)
    width = upper - lower
    raw = np.full(len(c), np.nan)
    # TA-Lib uses 0 for a completed window with no spread. Missing history stays NaN.
    raw[width == 0] = 0.0
    np.divide(c - lower, width, out=raw, where=width > 0)
    raw_k = pd.Series(100.0 * raw, index=close.index)
    slow_k = _smooth(raw_k, n - 1, k)
    slow_d = _smooth(slow_k, n + k - 2, d)

    return pd.DataFrame(
        {
            "highest_high": upper,
            "lowest_low": lower,
            "raw_k": raw_k,
            "slow_k": slow_k,
            "slow_d": slow_d,
        },
        index=close.index,
    )


def stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    lookback: int = 14,
    smooth_k: int = 3,
    smooth_d: int = 3,
) -> pd.DataFrame:
    """Return the aligned slow %K and %D pair, following TA-Lib STOCH timing."""
    steps = stochastic_details(high, low, close, lookback, smooth_k, smooth_d)
    pair = steps[["slow_k", "slow_d"]].copy()
    pair["slow_k"] = pair["slow_k"].where(pair["slow_d"].notna())
    return pair
