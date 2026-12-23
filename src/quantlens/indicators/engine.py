"""Combine all ten Phase 3 indicators on a single instrument's trading sessions."""

import pandas as pd

from quantlens.indicators.directional import directional_details
from quantlens.indicators.macd import macd
from quantlens.indicators.momentum import rsi
from quantlens.indicators.stochastic import stochastic
from quantlens.indicators.trend import ema, sma
from quantlens.indicators.volatility import bollinger_details
from quantlens.indicators.volume import volume_details

# Each group has one row in the overview and one or more outputs for screening.
GROUPS = {
    "SMA (20)": ("sma_20",),
    "EMA (20)": ("ema_20",),
    "RSI (14)": ("rsi_14",),
    "MACD (12, 26, 9)": ("macd", "signal", "histogram"),
    "Bollinger Bands (20, 2)": ("bb_upper", "bb_middle", "bb_lower"),
    "ATR (14)": ("atr_14",),
    "ADX (14)": ("adx_14", "plus_di", "minus_di"),
    "Stochastic (14, 3, 3)": ("slow_k", "slow_d"),
    "OBV": ("obv",),
    "RVOL (20)": ("rvol_20",),
}


def build_indicator_table(prices: pd.DataFrame) -> pd.DataFrame:
    """Return the standard indicator columns, retaining every session and warm-up NaN.

    Supply one stock at a time. All functions use the history up through the current
    row. The UI controls for individual lessons do not modify these defaults.
    """
    if not isinstance(prices, pd.DataFrame):
        raise TypeError("Expected one pandas DataFrame of daily prices.")
    if not prices.columns.is_unique:
        raise ValueError("Price columns must be unique.")
    missing = {"high", "low", "close", "volume"} - set(prices.columns)
    if missing:
        raise ValueError("Missing price columns: " + ", ".join(sorted(missing)))

    close = prices["close"]
    hlc = prices["high"], prices["low"], close
    direction = directional_details(*hlc, period=14)
    volume = volume_details(close, prices["volume"], period=20)
    bands = bollinger_details(close, period=20, multiplier=2.0).rename(
        columns={"upper": "bb_upper", "middle": "bb_middle", "lower": "bb_lower"}
    )
    return pd.concat(
        [
            sma(close, 20).rename("sma_20"),
            ema(close, 20).rename("ema_20"),
            rsi(close, 14).rename("rsi_14"),
            macd(close, 12, 26, 9),
            bands[["bb_upper", "bb_middle", "bb_lower", "percent_b", "bandwidth_pct"]],
            direction[["tr", "atr", "adx", "plus_di", "minus_di", "dx"]].rename(
                columns={"atr": "atr_14", "adx": "adx_14"}
            ),
            stochastic(*hlc, 14, 3, 3),
            volume[["obv", "avg_volume", "rvol"]].rename(
                columns={"avg_volume": "avg_volume_20", "rvol": "rvol_20"}
            ),
        ],
        axis=1,
    )
