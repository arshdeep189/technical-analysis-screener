"""Wilder's True Range, ATR, directional indicators and ADX, in session order."""

import numpy as np
import pandas as pd

from quantlens.indicators._validation import validate_series


def _inputs(high, low, close, period):
    """Reject misaligned or impossible candles before computing any differences."""
    h, n = validate_series(high, period)
    low_values, _ = validate_series(low, n)
    c, _ = validate_series(close, n)
    if not high.index.equals(close.index) or not low.index.equals(close.index):
        raise ValueError("High, low and close must have identical session indexes.")
    if np.any(h < low_values) or np.any(c > h) or np.any(c < low_values):
        raise ValueError("Each candle must satisfy low <= close <= high.")
    return h, low_values, c, n


def _ranges(high, low, close):
    # The first session has no previous close. Leave its range missing.
    tr = np.full(len(close), np.nan)
    tr[1:] = np.maximum.reduce(
        [
            high[1:] - low[1:],
            np.abs(high[1:] - close[:-1]),
            np.abs(low[1:] - close[:-1]),
        ]
    )
    return tr


def _wilder_mean(values, n, start):
    """Seed from n observations beginning at start, then weight each new one by 1/n."""
    result = np.full(len(values), np.nan)
    first = start + n - 1
    if first < len(values):
        result[first] = np.mean(values[start : first + 1])
        for i in range(first + 1, len(values)):
            result[i] = ((n - 1) * result[i - 1] + values[i]) / n
    return result


def _directional_sum(values, n):
    """Match TA-Lib's directional movement initialization, distinct from the ATR seed."""
    result = np.full(len(values), np.nan)
    # Accumulate the first n-1 changes, then smooth in the nth and all later changes.
    total = np.sum(values[1:n])
    for i in range(n, len(values)):
        total = total - total / n + values[i]
        result[i] = total
    return result


def _ratio(numerator, denominator):
    """A flat window scores zero. Missing denominators stay missing during warm-up."""
    out = np.full(len(numerator), np.nan)
    out[denominator == 0] = 0.0
    np.divide(numerator, denominator, out=out, where=denominator > 0)
    return 100.0 * out


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """Return gap-aware ranges, beginning on the second session."""
    h, lows, c, _ = _inputs(high, low, close, 2)
    return pd.Series(_ranges(h, lows, c), index=close.index, name="TR")


def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Average True Range in price units. First valid on session period + 1."""
    h, lows, c, n = _inputs(high, low, close, period)
    result = _wilder_mean(_ranges(h, lows, c), n, start=1)
    return pd.Series(result, index=close.index, name=f"ATR_{n}")


def directional_details(
    high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
) -> pd.DataFrame:
    """Compute ATR and the directional system together, sharing one True Range array."""
    h, lows, c, n = _inputs(high, low, close, period)
    tr = _ranges(h, lows, c)
    average = _wilder_mean(tr, n, start=1)

    up = np.diff(h)
    down = -np.diff(lows)
    plus_dm = np.full(len(c), np.nan)
    minus_dm = np.full(len(c), np.nan)
    # Only the larger positive extension counts. An exact tie contributes neither.
    plus_dm[1:] = np.where((up > 0) & (up > down), up, 0.0)
    minus_dm[1:] = np.where((down > 0) & (down > up), down, 0.0)

    tr_sum = _directional_sum(tr, n)
    plus_sum = _directional_sum(plus_dm, n)
    minus_sum = _directional_sum(minus_dm, n)
    plus_di = _ratio(plus_sum, tr_sum)
    minus_di = _ratio(minus_sum, tr_sum)
    dx = _ratio(np.abs(plus_di - minus_di), plus_di + minus_di)
    strength = _wilder_mean(dx, n, start=n)

    return pd.DataFrame(
        {
            "tr": tr,
            "atr": average,
            "plus_dm": plus_dm,
            "minus_dm": minus_dm,
            "tr_sum": tr_sum,
            "plus_sum": plus_sum,
            "minus_sum": minus_sum,
            "plus_di": plus_di,
            "minus_di": minus_di,
            "dx": dx,
            "adx": strength,
        },
        index=close.index,
    )


def adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Trend strength, independent of direction. First valid on session 2 * period."""
    return directional_details(high, low, close, period)["adx"].rename(f"ADX_{period}")
