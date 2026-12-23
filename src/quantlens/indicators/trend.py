"""Causal moving averages. Inputs run from the oldest session to the newest."""

from numbers import Integral

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_complex_dtype, is_numeric_dtype


def _inputs(close: pd.Series, period: int) -> tuple[np.ndarray, int]:
    """Reject bad data instead of dropping rows or changing the time axis."""
    if isinstance(period, bool) or not isinstance(period, Integral) or period < 2:
        raise ValueError("The period must be an integer of at least 2 sessions.")
    if not isinstance(close, pd.Series):
        raise TypeError("Pass a pandas Series, for example prices['close'].")
    if not close.index.is_monotonic_increasing or not close.index.is_unique:
        raise ValueError("Sessions must be unique and ordered oldest first.")
    dtype = close.dtype
    if not is_numeric_dtype(dtype) or is_bool_dtype(dtype) or is_complex_dtype(dtype):
        raise TypeError("Expected a real numeric series.")
    values = close.to_numpy(dtype=float, na_value=np.nan)
    if not np.isfinite(values).all():
        raise ValueError("All values must be finite. Check for missing or infinite data.")
    return values, int(period)


def sma(close: pd.Series, period: int = 20) -> pd.Series:
    """Equally weight the latest full window. Each update takes constant time."""
    values, n = _inputs(close, period)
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
    values, n = _inputs(close, period)
    result = np.full(len(values), np.nan)

    if len(values) >= n:
        alpha = 2.0 / (n + 1)
        result[n - 1] = sum(values[:n]) / n
        for i in range(n, len(values)):
            previous = result[i - 1]
            result[i] = previous + alpha * (values[i] - previous)

    return pd.Series(result, index=close.index, name=f"EMA_{n}")
