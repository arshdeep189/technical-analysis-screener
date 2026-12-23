"""Run the seven module checks and validate the combined Phase 3 table."""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history
from quantlens.indicators.engine import GROUPS, build_indicator_table

MODULES = ("trend", "rsi", "macd", "bollinger", "atr_adx", "stochastic", "volume")
CUTOFFS = (1, 14, 15, 18, 20, 21, 23, 27, 28, 33, 34, 100, 259)


def reference_table(prices, ta):
    """Independent indicator calls. Every column is aligned to the original dates."""
    close = prices["close"].to_numpy(dtype=float)
    high = prices["high"].to_numpy(dtype=float)
    low = prices["low"].to_numpy(dtype=float)
    volumes = prices["volume"].to_numpy(dtype=float)
    hlc = (high, low, close)
    line, signal, hist = ta.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)
    upper, middle, lower = ta.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2, matype=0)
    k, d = ta.STOCH(
        *hlc, fastk_period=14, slowk_period=3, slowk_matype=0, slowd_period=3, slowd_matype=0
    )
    width = upper - lower
    base = prices["volume"].shift(1).rolling(20).mean()
    return pd.DataFrame(
        {
            "sma_20": ta.SMA(close, timeperiod=20),
            "ema_20": ta.EMA(close, timeperiod=20),
            "rsi_14": ta.RSI(close, timeperiod=14),
            "macd": line,
            "signal": signal,
            "histogram": hist,
            "bb_upper": upper,
            "bb_middle": middle,
            "bb_lower": lower,
            "percent_b": (close - lower) / np.where(width > 0, width, np.nan),
            "bandwidth_pct": 100 * width / middle,
            "tr": ta.TRANGE(*hlc),
            "atr_14": ta.ATR(*hlc, timeperiod=14),
            "adx_14": ta.ADX(*hlc, timeperiod=14),
            "plus_di": ta.PLUS_DI(*hlc, timeperiod=14),
            "minus_di": ta.MINUS_DI(*hlc, timeperiod=14),
            "dx": ta.DX(*hlc, timeperiod=14),
            "slow_k": k,
            "slow_d": d,
            "obv": ta.OBV(close, volumes),
            "avg_volume_20": base,
            "rvol_20": prices["volume"] / base.where(base > 0),
        },
        index=prices.index,
    )


def main() -> None:
    try:
        import talib
    except ImportError:
        raise SystemExit(
            "This optional check needs TA-Lib. Run python -m pip install TA-Lib "
            "or use python -m pytest -q for the standalone tests."
        ) from None

    for name in MODULES:
        script = Path(__file__).with_name(f"validate_{name}.py")
        print(f"\nChecking {name}", flush=True)
        subprocess.run([sys.executable, str(script)], check=True)

    checks = prefixes = 0
    print("\nChecking all indicators together")
    for scenario in SCENARIOS:
        prices = demo_history(scenario)
        original = prices.copy()
        table = build_indicator_table(prices)
        expected = reference_table(original, talib)
        pd.testing.assert_frame_equal(prices, original, check_exact=True)
        pd.testing.assert_index_equal(table.index, original.index)
        pd.testing.assert_index_equal(table.columns, expected.columns)
        for key in expected:
            np.testing.assert_allclose(
                table[key],
                expected[key],
                equal_nan=True,
                rtol=0,
                atol=1e-8,
                err_msg=f"{scenario}, {key}",
            )
            checks += 1
        for end in CUTOFFS:
            # A future row must not change any previous value, including missing values.
            short = build_indicator_table(original.iloc[:end])
            pd.testing.assert_frame_equal(short, table.iloc[:end], check_exact=True)
            prefixes += 1
        print(f"{scenario} passed across {len(table)} sessions and {table.shape[1]} columns.")
    print(
        f"Phase 3 passed: {len(GROUPS)} indicators, {checks} combined series comparisons, "
        f"{prefixes} history checks."
    )


if __name__ == "__main__":
    main()
