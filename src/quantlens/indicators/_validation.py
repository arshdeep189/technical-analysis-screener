"""Input checks shared by trend and momentum indicators."""

from numbers import Integral

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_complex_dtype, is_numeric_dtype


def validate_series(close: pd.Series, period: int) -> tuple[np.ndarray, int]:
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


def validate_hlc(
    high: pd.Series, low: pd.Series, close: pd.Series, period: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Reject misaligned or impossible candles before computing any differences."""
    h, n = validate_series(high, period)
    low_values, _ = validate_series(low, n)
    c, _ = validate_series(close, n)
    if not high.index.equals(close.index) or not low.index.equals(close.index):
        raise ValueError("High, low and close must have identical session indexes.")
    if np.any(h < low_values) or np.any(c > h) or np.any(c < low_values):
        raise ValueError("Each candle must satisfy low <= close <= high.")
    return h, low_values, c, n
