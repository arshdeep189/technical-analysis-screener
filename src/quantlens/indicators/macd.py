"""MACD with aligned EMA seeds and a complete, consistently timed output."""

from numbers import Integral

import pandas as pd

from quantlens.indicators.trend import ema


def macd_details(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """Include the early EMA spread used to seed the signal line.

    The fast and slow EMA windows first end on the same session. This matches
    the default TA-Lib MACD convention. The existing ema() validates the closes.
    """
    for name, n in (("fast", fast), ("slow", slow), ("signal", signal)):
        if isinstance(n, bool) or not isinstance(n, Integral) or n < 2:
            raise ValueError(f"The {name} period must be an integer of at least 2.")
    if fast >= slow:
        raise ValueError("The fast period must be smaller than the slow period.")
    fast, slow, signal = int(fast), int(slow), int(signal)

    slow_ema = ema(close, slow)
    # With 12/26, sessions 15 to 26 seed the fast EMA on session 26.
    fast_ema = ema(close.iloc[slow - fast :], fast).reindex(close.index)
    spread = fast_ema - slow_ema

    # Only actual spreads count towards the signal seed. Do not pad with zeros.
    signal_line = ema(spread.iloc[slow - 1 :], signal).reindex(close.index)
    line = spread.where(signal_line.notna())
    return pd.DataFrame(
        {
            "fast_ema": fast_ema,
            "slow_ema": slow_ema,
            "spread": spread,
            "macd": line,
            "signal": signal_line,
            "histogram": line - signal_line,
        },
        index=close.index,
    )


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """Return the three lines from session slow + signal - 1, with earlier rows NaN."""
    return macd_details(close, fast, slow, signal)[["macd", "signal", "histogram"]]
