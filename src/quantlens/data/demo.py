"""Repeatable synthetic OHLCV examples. No network, credentials or database."""

import numpy as np
import pandas as pd

from quantlens.data.candles import parse_daily_candles

# Target prices at five equally spaced points along each fictional path.
SCENARIOS = {
    "Uptrend": (11, [100, 120, 115, 140, 165]),
    "Sideways": (22, [100, 101, 99, 101, 100]),
    "Drop and recovery": (33, [100, 108, 72, 89, 115]),
}


def demo_history(scenario: str) -> pd.DataFrame:
    """Produce 260 illustrative weekdays with the same schema as a real stock."""
    if scenario not in SCENARIOS:
        raise ValueError("Choose an available demo scenario.")

    seed, anchors = SCENARIOS[scenario]
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2025-01-02", periods=260)
    x = np.linspace(0, 1, len(days))
    trend = np.interp(x, np.linspace(0, 1, len(anchors)), anchors)
    # Add swings and noise so even the rising example has some down days.
    closes = trend + 4 * np.sin(12 * np.pi * x) + rng.normal(0, 0.9, len(days))
    previous = float(anchors[0])
    candles = []
    for day, price in zip(days, closes, strict=True):
        opening = round(previous + rng.normal(0, 0.6), 2)
        close = round(float(price), 2)
        high = round(max(opening, close) + rng.uniform(0.1, 1.5), 2)
        low = round(min(opening, close) - rng.uniform(0.1, 1.5), 2)
        volume = int(rng.integers(100_000, 500_000) + 40_000 * abs(close - previous))
        timestamp = f"{day.date()}T00:00:00+05:30"
        candles.append([timestamp, opening, high, low, close, volume, 0])
        previous = close

    return parse_daily_candles(candles)


def spike_history() -> pd.DataFrame:
    """Seven fictional sessions for the hand calculation in the moving average lesson."""
    return _example_history([100, 100, 100, 112, 100, 100, 100])


def rsi_history() -> pd.DataFrame:
    """Three changes to seed RSI, a loss to smooth, then an unchanged close."""
    return _example_history([100, 104, 102, 104, 101, 101])


def _example_history(closes: list[int]) -> pd.DataFrame:
    days = pd.bdate_range("2025-01-06", periods=len(closes))
    candles = []
    opening = closes[0]
    for day, close in zip(days, closes, strict=True):
        timestamp = f"{day.date()}T00:00:00+05:30"
        high = max(opening, close) + 1
        low = min(opening, close) - 1
        candles.append([timestamp, opening, high, low, close, 100_000, 0])
        opening = close
    return parse_daily_candles(candles)


def macd_history() -> pd.DataFrame:
    """Nine fictional closes. The histogram turns negative with MACD still positive."""
    return _example_history([100, 100, 100, 100, 100, 112, 122, 116, 112])


def bollinger_history() -> pd.DataFrame:
    """Two ten-rupee moves separated by five identical closes."""
    return _example_history([100] * 5 + [90] + [100] * 5 + [110])


def directional_history() -> pd.DataFrame:
    """A gap up followed by a reversal and a strengthening downtrend."""
    # Open, high, low, close. Day 4 trades entirely above the prior close of 104.
    sessions = [
        (99, 102, 98, 100),
        (100, 104, 100, 102),
        (102, 105, 102, 104),
        (109, 112, 109, 110),
        (110, 110, 107, 108),
        (107, 107, 103, 104),
        (103, 103, 99, 100),
        (99, 99, 95, 96),
        (95, 95, 91, 92),
        (91, 91, 87, 88),
    ]
    return _ohlc_history(sessions)


def stochastic_history() -> pd.DataFrame:
    """An old high leaves the window while the close stays at 110."""
    return _ohlc_history(
        [
            (112, 120, 106, 109),
            (109, 110, 100, 104),
            (104, 110, 102, 110),
            (108, 110, 103, 110),
            (110, 110, 100, 104),
            (104, 105, 100, 101),
            (101, 103, 100, 100),
            (100, 110, 100, 108),
            (108, 110, 107, 110),
        ]
    )


def _ohlc_history(sessions: list[tuple[int, int, int, int]]) -> pd.DataFrame:
    """Build consistent dated candles from open, high, low and close tuples."""
    dates = pd.bdate_range("2025-01-06", periods=len(sessions))
    return parse_daily_candles(
        [
            [f"{day.date()}T00:00:00+05:30", *ohlc, 100_000, 0]
            for day, ohlc in zip(dates, sessions, strict=True)
        ]
    )


def volume_history() -> pd.DataFrame:
    """Two 3x volume days, one with an unchanged close and one with a lower close."""
    prices = _example_history([100, 102, 101, 101, 103, 102, 99])
    prices["volume"] = [1_000, 1_200, 800, 3_000, 2_000, 1_000, 6_000]
    return prices
