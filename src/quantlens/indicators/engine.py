"""Combine all ten Phase 3 indicators on a single instrument's trading sessions."""

from dataclasses import dataclass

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


@dataclass(frozen=True)
class IndicatorSettings:
    """Common parameters for the chart and the standard indicator snapshot."""

    sma_period: int = 20
    ema_period: int = 20
    rsi_period: int = 14
    fast: int = 12
    slow: int = 26
    signal: int = 9
    band_period: int = 20
    multiplier: float = 2.0
    wilder: int = 14
    lookback: int = 14
    smooth_k: int = 3
    smooth_d: int = 3
    volume_period: int = 20


def calculate_indicators(
    prices: pd.DataFrame, settings: IndicatorSettings = IndicatorSettings()
) -> pd.DataFrame:
    """Compute on the complete history. Keep column names independent of the settings."""
    if not isinstance(prices, pd.DataFrame):
        raise TypeError("Expected one pandas DataFrame of daily prices.")
    if not prices.columns.is_unique:
        raise ValueError("Price columns must be unique.")
    missing = {"high", "low", "close", "volume"} - set(prices.columns)
    if missing:
        raise ValueError("Missing price columns: " + ", ".join(sorted(missing)))

    close = prices["close"]
    hlc = prices["high"], prices["low"], close
    p = settings
    direction = directional_details(*hlc, period=p.wilder)
    volume = volume_details(close, prices["volume"], period=p.volume_period)
    bands = bollinger_details(close, period=p.band_period, multiplier=p.multiplier).rename(
        columns={"upper": "bb_upper", "middle": "bb_middle", "lower": "bb_lower"}
    )
    return pd.concat(
        [
            sma(close, p.sma_period).rename("sma"),
            ema(close, p.ema_period).rename("ema"),
            rsi(close, p.rsi_period).rename("rsi"),
            macd(close, p.fast, p.slow, p.signal),
            bands[["bb_upper", "bb_middle", "bb_lower", "percent_b", "bandwidth_pct"]],
            direction[["tr", "atr", "adx", "plus_di", "minus_di", "dx"]],
            stochastic(*hlc, p.lookback, p.smooth_k, p.smooth_d),
            volume[["obv", "avg_volume", "rvol"]],
        ],
        axis=1,
    )


def build_indicator_table(prices: pd.DataFrame) -> pd.DataFrame:
    """Keep the Phase 3 snapshot, tests and CSV on their original fixed defaults."""
    return calculate_indicators(prices).rename(
        columns={
            "sma": "sma_20",
            "ema": "ema_20",
            "rsi": "rsi_14",
            "atr": "atr_14",
            "adx": "adx_14",
            "avg_volume": "avg_volume_20",
            "rvol": "rvol_20",
        }
    )
