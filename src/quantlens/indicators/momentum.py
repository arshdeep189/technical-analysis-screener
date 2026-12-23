"""Momentum indicators, starting with Wilder's Relative Strength Index."""

import numpy as np
import pandas as pd

from quantlens.indicators._validation import validate_series


def _score(avg_gain: float, avg_loss: float) -> float:
    """An unchanged history has no direction. QuantLens assigns it a neutral 50."""
    total = avg_gain + avg_loss
    if total == 0:
        return 50.0
    return 100.0 * (avg_gain / total)


def rsi_details(close: pd.Series, period: int = 14) -> pd.DataFrame:
    """Show the steps of Wilder's RSI, aligned with each closing price.

    The first n changes require n + 1 closes. Earlier scores stay undefined.
    Losses are non-negative magnitudes, and each average includes zero days.
    """
    values, n = validate_series(close, period)
    size = len(values)
    change = np.full(size, np.nan)
    change[1:] = np.diff(values)
    gain = np.maximum(change, 0.0)
    loss = np.maximum(-change, 0.0)
    avg_gain = np.full(size, np.nan)
    avg_loss = np.full(size, np.nan)
    scores = np.full(size, np.nan)

    if size > n:
        # Index 0 has no previous close. Seed from changes 1 through n inclusive.
        avg_gain[n] = sum(gain[1 : n + 1]) / n
        avg_loss[n] = sum(loss[1 : n + 1]) / n
        scores[n] = _score(avg_gain[n], avg_loss[n])

        # Wilder uses alpha = 1 / n for both averages. Keep full precision.
        for i in range(n + 1, size):
            avg_gain[i] = ((n - 1) * avg_gain[i - 1] + gain[i]) / n
            avg_loss[i] = ((n - 1) * avg_loss[i - 1] + loss[i]) / n
            scores[i] = _score(avg_gain[i], avg_loss[i])

    return pd.DataFrame(
        {
            "change": change,
            "gain": gain,
            "loss": loss,
            "avg_gain": avg_gain,
            "avg_loss": avg_loss,
            f"RSI_{n}": scores,
        },
        index=close.index,
    )


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Return a single RSI series for charts, screeners and backtests."""
    return rsi_details(close, period)[f"RSI_{period}"]
