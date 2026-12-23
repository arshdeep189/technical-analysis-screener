"""MACD arithmetic, initialization, input checks and timing."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history, macd_history
from quantlens.indicators.macd import macd, macd_details


def test_macd_by_hand():
    close = macd_history()["close"]
    table = macd_details(close, 3, 5, 3)
    assert table.iloc[:4].isna().all().all()
    np.testing.assert_allclose(table["fast_ema"].iloc[4:], [100, 106, 114, 115, 113.5])
    np.testing.assert_allclose(table["slow_ema"].iloc[4:], [100, 104, 110, 112, 112])
    np.testing.assert_allclose(table["spread"].iloc[4:], [0, 2, 4, 3, 1.5])
    out = macd(close, 3, 5, 3)
    assert list(out.columns) == ["macd", "signal", "histogram"]
    pd.testing.assert_frame_equal(out, table[out.columns])
    assert out.iloc[:6].isna().all().all()
    np.testing.assert_allclose(out.iloc[6:], [[4, 2, 2], [3, 2.5, 0.5], [1.5, 2, -0.5]])


def test_default_seeds_use_the_same_end_date():
    close = demo_history("Uptrend")["close"]
    details = macd_details(close)
    assert details["spread"].first_valid_index() == close.index[25]
    assert details["fast_ema"].iloc[25] == pytest.approx(close.iloc[14:26].mean())
    assert details["slow_ema"].iloc[25] == pytest.approx(close.iloc[:26].mean())
    assert details["signal"].iloc[33] == pytest.approx(details["spread"].iloc[25:34].mean())
    out = macd(close)
    assert out.iloc[:33].isna().all().all()
    assert out.iloc[33:].notna().all().all()


@pytest.mark.parametrize("length", [0, 1, 25, 26, 33, 34])
def test_short_history_retains_sessions(length):
    close = pd.Series(np.arange(length, dtype=float), index=pd.RangeIndex(7, 7 + length))
    out = macd(close)
    pd.testing.assert_index_equal(out.index, close.index)
    assert out.shape == (length, 3)
    assert out.iloc[:33].isna().all().all()
    assert len(out.dropna()) == max(0, length - 33)


def test_flat_history_produces_real_zeros_after_warmup():
    out = macd(pd.Series([100] * 50))
    assert out.iloc[:33].isna().all().all()
    assert out.iloc[33:].eq(0).all().all()


def test_future_prices_cannot_change_previous_values_or_input():
    close = demo_history("Drop and recovery")["close"]
    saved = close.copy()
    prefix = macd_details(close.iloc[:81])
    complete = macd_details(close)
    pd.testing.assert_frame_equal(prefix, complete.iloc[:81])
    pd.testing.assert_series_equal(close, saved)


def test_macd_in_price_units():
    close = demo_history("Sideways")["close"]
    original = macd(close)
    np.testing.assert_allclose(macd(close + 50), original, atol=1e-10)
    np.testing.assert_allclose(macd(2 * close), 2 * original, atol=1e-10)


def _seeded_mean(series, period):
    # Supply an SMA seed explicitly, then let pandas perform the recursive updates.
    seeded = series.iloc[period - 1 :].copy()
    seeded.iloc[0] = series.iloc[:period].mean()
    return seeded.ewm(span=period, adjust=False).mean()


@pytest.mark.parametrize("fast, slow, signal", [(12, 26, 9), (2, 3, 2), (4, 8, 21), (50, 200, 9)])
def test_against_independent_pandas_calculation(fast, slow, signal):
    close = demo_history("Drop and recovery")["close"]
    gap = _seeded_mean(close.iloc[slow - fast :], fast) - _seeded_mean(close, slow)
    reference = _seeded_mean(gap, signal)
    gap = gap.loc[reference.index]
    expected = pd.DataFrame({"macd": gap, "signal": reference, "histogram": gap - reference})
    actual = macd(close, fast, slow, signal)
    pd.testing.assert_frame_equal(actual, expected.reindex(close.index), rtol=0, atol=1e-10)


@pytest.mark.parametrize(
    "params",
    [(1, 5, 3), (3, 0, 3), (3, 5, 1), (3, 3, 2), (5, 3, 2), (3.0, 5, 3), (3, 5, True)],
)
def test_reject_bad_periods(params):
    with pytest.raises(ValueError):
        macd(pd.Series([1, 2, 3]), *params)


@pytest.mark.parametrize(
    "close, error",
    [
        ([1, 2], TypeError),
        (pd.Series(["1", "2"]), TypeError),
        (pd.Series([np.nan, 1.0]), ValueError),
        (pd.Series([1.0, np.inf]), ValueError),
        (pd.Series([1, 2], index=[2, 1]), ValueError),
        (pd.Series([1, 2], index=[1, 1]), ValueError),
    ],
)
def test_validate_the_entire_series_even_before_first_seed(close, error):
    with pytest.raises(error):
        macd(close)
