"""Independent calculations, warm-up behavior and boundaries for Wilder RSI."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history, rsi_history, spike_history
from quantlens.indicators.momentum import rsi, rsi_details


def test_hand_example_and_smoothing():
    close = rsi_history()["close"]
    table = rsi_details(close, 3)
    assert close.tolist() == [100, 104, 102, 104, 101, 101]
    np.testing.assert_allclose(table["gain"], [np.nan, 4, 0, 2, 0, 0])
    np.testing.assert_allclose(table["loss"], [np.nan, 0, 2, 0, 3, 0])
    np.testing.assert_allclose(table["avg_gain"].iloc[3:], [2, 4 / 3, 8 / 9])
    np.testing.assert_allclose(table["avg_loss"].iloc[3:], [2 / 3, 13 / 9, 26 / 27])
    np.testing.assert_allclose(rsi(close, 3), [np.nan, np.nan, np.nan, 75, 48, 48])


def test_spike_in_prior_lesson():
    result = rsi(spike_history()["close"], 3)
    np.testing.assert_allclose(result, [np.nan, np.nan, np.nan, 100, 40, 40, 40])


@pytest.mark.parametrize("period", [2, 3, 7, 14, 50, 200, 259])
def test_independent_reference_with_seeded_pandas_ewm(period):
    close = demo_history("Sideways")["close"]
    changes = close.diff().iloc[1:]

    def smooth(values):
        series = values.iloc[period - 1 :].copy()
        series.iloc[0] = values.iloc[:period].mean()
        return series.ewm(alpha=1 / period, adjust=False).mean()

    up = smooth(changes.clip(lower=0))
    down = smooth((-changes).clip(lower=0))
    reference = (100 - 100 / (1 + up / down)).reindex(close.index)
    np.testing.assert_allclose(rsi(close, period), reference, rtol=0, atol=1e-9)


@pytest.mark.parametrize("step,expected", [(1, 100), (-1, 0), (0, 50)])
def test_one_direction_and_flat_convention(step, expected):
    close = pd.Series(100 + np.arange(40) * step)
    result = rsi(close)
    assert result.iloc[:14].isna().all()
    assert (result.iloc[14:] == expected).all()


def test_warmup_counts_changes_instead_of_closes():
    assert rsi(pd.Series(dtype=float)).empty
    close = pd.Series(range(1, 16))
    assert rsi(close.iloc[:14]).isna().all()
    assert rsi(close).first_valid_index() == 14
    assert rsi(close).name == "RSI_14"


def test_flat_start_then_gain_then_loss():
    np.testing.assert_allclose(
        rsi(pd.Series([90, 90, 90, 92, 91]), 2), [np.nan, np.nan, 50, 100, 50]
    )


def test_no_lookahead_and_preserve_input():
    close = demo_history("Drop and recovery")["close"]
    saved = close.copy()
    result = rsi(close)
    pd.testing.assert_series_equal(rsi(close.iloc[:80]), result.iloc[:80])
    assert result.index.equals(close.index)
    assert result.dropna().between(0, 100).all()
    pd.testing.assert_series_equal(close, saved)


def test_scale_and_offset_leave_rsi_unchanged():
    close = demo_history("Uptrend")["close"]
    np.testing.assert_allclose(rsi(close), rsi(close * 10 + 40), rtol=0, atol=1e-9)


def test_invalid_data_and_periods():
    for n in [0, 1, True, -2, "14", 2.5]:
        with pytest.raises(ValueError, match="period"):
            rsi(pd.Series([100, 102]), n)
    for bad in [pd.Series([1, np.nan]), pd.Series([np.inf, 1]), pd.Series([1, 2], index=[2, 1])]:
        with pytest.raises(ValueError):
            rsi(bad)
    with pytest.raises(TypeError):
        rsi(pd.Series(["100", "102"]))
