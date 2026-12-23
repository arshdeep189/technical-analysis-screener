"""Daily analyzer windows, summary readings and export helpers."""

from datetime import date

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history
from quantlens.indicators.engine import IndicatorSettings, calculate_indicators

RANGES = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60}
OHLCV = ["open", "high", "low", "close", "volume"]
OVERLAYS = ("SMA", "EMA", "Bollinger Bands")
PANELS = ("RSI", "MACD", "Stochastic", "ATR", "ADX", "OBV", "RVOL")


def range_start(end: date, months: int) -> date:
    """Use a calendar interval (end minus months, end], including its final date."""
    return (pd.Timestamp(end) - pd.DateOffset(months=months) + pd.Timedelta(days=1)).date()


def analyzer_history(scenario: str) -> pd.DataFrame:
    """Extend the existing 260-session example backwards with synthetic weekdays."""
    recent = demo_history(scenario)
    dates = pd.bdate_range(
        range_start(recent.index[-1].date(), 72),
        recent.index[0] - pd.Timedelta(days=1),
        name="date",
    )
    seed, _ = SCENARIOS[scenario]
    rng = np.random.default_rng(seed + 100)
    start = float(recent["open"].iloc[0])
    returns = rng.normal(0.0003, 0.012, len(dates))
    returns[-1] = 0.0
    close = np.round(start * np.exp(-np.cumsum(returns[::-1])[::-1]), 2)
    opening = np.round(np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.003, len(dates))), 2)
    spread = rng.uniform(0.002, 0.017, len(dates))
    older = pd.DataFrame(
        {
            "open": opening,
            "high": np.round(np.maximum(opening, close) * (1 + spread), 2),
            "low": np.round(np.minimum(opening, close) * (1 - spread), 2),
            "close": close,
            "volume": rng.integers(100_000, 640_000, len(dates)),
        },
        index=dates,
    )
    return pd.concat([older, recent])


def price_history(prices: pd.DataFrame, settings: IndicatorSettings) -> pd.DataFrame:
    """Calculate before filtering so display changes cannot reset indicator history."""
    if prices.empty:
        raise ValueError("No completed sessions are available.")
    if not isinstance(prices.index, pd.DatetimeIndex):
        raise ValueError("Expected dates as the price index.")
    if "open" not in prices:
        raise ValueError("Missing price columns: open")
    readings = calculate_indicators(prices, settings)
    if (
        not prices["open"].between(prices["low"], prices["high"]).all()
        or (prices["low"] <= 0).any()
    ):
        raise ValueError("Expected positive daily prices and an open inside the daily range.")
    return prices[OHLCV].join(readings)


def chart_window(
    history: pd.DataFrame, period: str, custom: tuple[date, date] | None = None
) -> pd.DataFrame:
    """Keep actual sessions only. A custom interval includes both endpoints."""
    if history.empty:
        raise ValueError("No completed sessions are available.")
    end = history.index[-1].date()
    if period == "Custom":
        if not custom or len(custom) != 2:
            raise ValueError("Choose both custom dates.")
        start, end = custom
        if start > end:
            raise ValueError("Choose a start date on or before the end date.")
    elif period in RANGES:
        start = range_start(end, RANGES[period])
    else:
        raise ValueError("Choose a listed chart period.")
    result = history.loc[pd.Timestamp(start) : pd.Timestamp(end)]
    if result.empty:
        raise ValueError("No trading sessions in that window. Choose a wider date range.")
    return result


def ohlcv_csv(window: pd.DataFrame) -> bytes:
    """Export exactly the active date selection, excluding prior warm-up data."""
    return window[OHLCV].to_csv(index_label="date", date_format="%Y-%m-%d").encode("utf-8")


def study_readings(window, overlays, panels, p):
    """Describe the selected lines using only the last candle in the visible range."""
    row = window.iloc[-1]
    records = []

    def add(name, value, reading, fmt="{:.2f}"):
        available = pd.notna(value)
        records.append(
            {
                "Indicator": name,
                "Last value": fmt.format(value) if available else "—",
                "At the selected close": reading if available else "More history needed",
            }
        )

    for name in overlays:
        if name in ("SMA", "EMA"):
            key = name.lower()
            n = p.sma_period if name == "SMA" else p.ema_period
            gap = row["close"] - row[key]
            direction = "above" if gap > 0 else "below"
            text = f"Close is ₹{abs(gap):,.2f} {direction} the average"
            add(f"{name} {n}", row[key], text if round(gap, 2) else "At the average", "₹{:,.2f}")
        else:
            position = "Inside the bands"
            if row["close"] > row["bb_upper"]:
                position = "Above the upper band"
            elif row["close"] < row["bb_lower"]:
                position = "Below the lower band"
            add(
                f"BB middle {p.band_period} · {p.multiplier:g}σ",
                row["bb_middle"],
                f"{position}   ·   ₹{row['bb_lower']:,.2f} to ₹{row['bb_upper']:,.2f}",
                "₹{:,.2f}",
            )

    for name in panels:
        if name == "RSI":
            rsi = row["rsi"]
            zone = "Above 70" if rsi > 70 else "Below 30" if rsi < 30 else "Between 30 and 70"
            add(f"RSI {p.rsi_period}", rsi, zone)
        elif name == "MACD":
            add(
                f"MACD {p.fast}/{p.slow}/{p.signal}",
                row["macd"],
                f"Signal {row['signal']:.2f}   ·   Histogram {row['histogram']:+.2f}",
            )
        elif name == "Stochastic":
            add(
                f"Slow %K {p.lookback}/{p.smooth_k}/{p.smooth_d}",
                row["slow_k"],
                f"%D {row['slow_d']:.2f}   ·   %K minus %D {row['slow_k'] - row['slow_d']:+.2f}",
            )
        elif name == "ATR":
            add(
                f"ATR {p.wilder}",
                row["atr"],
                f"{100 * row['atr'] / row['close']:.2f}% of the closing price",
                "₹{:,.2f}",
            )
        elif name == "ADX":
            add(
                f"ADX {p.wilder}",
                row["adx"],
                f"+DI {row['plus_di']:.2f}   ·   −DI {row['minus_di']:.2f}",
            )
        elif name == "OBV":
            add(
                "OBV",
                row["obv"],
                "Cumulative signed volume from the start of loaded history",
                "{:,.0f}",
            )
        elif name == "RVOL":
            add(
                f"RVOL {p.volume_period}",
                row["rvol"],
                f"Previous {p.volume_period} sessions averaged {row['avg_volume']:,.0f} shares",
                "{:.2f}×",
            )
            if row["avg_volume"] == 0:
                records[-1]["At the selected close"] = "Prior average is zero"
    return pd.DataFrame(records, columns=["Indicator", "Last value", "At the selected close"])
