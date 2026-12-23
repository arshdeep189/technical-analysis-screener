"""On-Balance Volume and daily Relative Volume for completed equity sessions."""

import numpy as np
import pandas as pd

from quantlens.indicators._validation import validate_series
from quantlens.indicators.trend import sma


def _volume_values(volume: pd.Series, period: int) -> tuple[np.ndarray, int]:
    """NSE equity volumes count shares. Accept whole-valued numeric columns."""
    values, n = validate_series(volume, period)
    if np.any(values < 0) or np.any(values != np.floor(values)):
        raise ValueError("Volume must contain non-negative whole numbers of shares.")
    return values, n


def _balance(close: pd.Series, volume: pd.Series, amounts: np.ndarray) -> pd.DataFrame:
    prices, _ = validate_series(close, 2)
    if not close.index.equals(volume.index):
        raise ValueError("Close and volume must have identical session indexes.")

    changes = np.full(len(prices), np.nan)
    changes[1:] = np.diff(prices)
    signed = np.sign(changes) * amounts
    # The initial volume sets the starting level. There is no previous close on row 1.
    totals = signed.copy()
    if len(totals):
        totals[0] = amounts[0]
    return pd.DataFrame(
        {"change": changes, "signed_volume": signed, "obv": np.cumsum(totals)},
        index=close.index,
    )


def _relative(volume: pd.Series, amounts: np.ndarray, n: int) -> pd.DataFrame:
    # Shift the trailing average by one session to exclude the bar being scored.
    prior = sma(volume, n).shift(1)
    baseline = prior.to_numpy()
    ratios = np.full(len(amounts), np.nan)
    np.divide(amounts, baseline, out=ratios, where=baseline > 0)
    return pd.DataFrame({"avg_volume": prior, "rvol": ratios}, index=volume.index)


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """Start at the first session's volume, then add, subtract or hold."""
    amounts, _ = _volume_values(volume, 2)
    return _balance(close, volume, amounts)["obv"].rename("OBV")


def rvol(volume: pd.Series, period: int = 20) -> pd.Series:
    """Current shares divided by the preceding period's mean daily shares."""
    amounts, n = _volume_values(volume, period)
    return _relative(volume, amounts, n)["rvol"].rename(f"RVOL_{n}")


def volume_details(close: pd.Series, volume: pd.Series, period: int = 20) -> pd.DataFrame:
    """Keep intermediate columns for charts, teaching and validation."""
    amounts, n = _volume_values(volume, period)
    balance = _balance(close, volume, amounts)
    relative = _relative(volume, amounts, n)
    return pd.concat([balance, relative], axis=1)
