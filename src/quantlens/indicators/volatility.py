"""Bollinger Bands and their two dimensionless measures, %B and BandWidth."""

from math import isfinite
from numbers import Real

import numpy as np
import pandas as pd

from quantlens.indicators.trend import sma


def bollinger_details(close: pd.Series, period: int = 20, multiplier: float = 2.0) -> pd.DataFrame:
    """Use the same trailing closes for the SMA and population standard deviation.

    %B is a ratio, so 1.0 is the upper band. BandWidth is in percentage points.
    Keep unavailable values missing, including ratios with a zero denominator.
    """
    if (
        isinstance(multiplier, bool)
        or not isinstance(multiplier, Real)
        or not isfinite(multiplier)
        or multiplier <= 0
    ):
        raise ValueError("The band multiplier must be a finite positive number.")

    # sma() also verifies the period, order, uniqueness and values of the input.
    middle = sma(close, period).to_numpy(copy=True)
    values = close.to_numpy(dtype=float)
    n = int(period)
    std = np.full(len(close), np.nan)
    if len(values) >= n:
        # Each entry in 'means' represents one full window. Accumulate one
        # position from every window at a time, without copying a window matrix.
        means = middle[n - 1 :]
        first = values[: len(means)]
        flat = np.ones(len(means), dtype=bool)
        squared = np.zeros(len(means))
        for offset in range(n):
            sample = values[offset : offset + len(means)]
            squared += (sample - means) ** 2
            flat &= sample == first

        # A tiny rounding error in a rolling total must not create a nonzero
        # band around identical closes, especially on decimal-priced stocks.
        means[flat] = first[flat]
        squared[flat] = 0.0
        std[n - 1 :] = np.sqrt(squared / n)

    distance = float(multiplier) * std
    upper = middle + distance
    lower = middle - distance
    width = upper - lower
    percent_b = np.full(len(close), np.nan)
    bandwidth_pct = np.full(len(close), np.nan)
    np.divide(values - lower, width, out=percent_b, where=width > 0)
    np.divide(100 * width, middle, out=bandwidth_pct, where=middle != 0)

    return pd.DataFrame(
        {
            "middle": middle,
            "std": std,
            "upper": upper,
            "lower": lower,
            "percent_b": percent_b,
            "bandwidth_pct": bandwidth_pct,
        },
        index=close.index,
    )


def bollinger_bands(close: pd.Series, period: int = 20, multiplier: float = 2.0) -> pd.DataFrame:
    """Return upper, middle and lower bands, starting at the first complete window."""
    return bollinger_details(close, period, multiplier)[["upper", "middle", "lower"]]
