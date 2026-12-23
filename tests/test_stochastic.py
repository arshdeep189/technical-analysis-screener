"""The stochastic oscillator by hand, against pandas, and on difficult windows."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history, stochastic_history
from quantlens.indicators.stochastic import stochastic, stochastic_details


def _hlc(prices):
    return prices["high"], prices["low"], prices["close"]


def test_same_close_new_extreme_and_double_smoothing():
    prices = stochastic_history()
    result = stochastic_details(*_hlc(prices), 3, 2, 2)
    assert prices["close"].iloc[2] == prices["close"].iloc[3] == 110
    assert result.iloc[:2].isna().all().all()
    np.testing.assert_allclose(result["highest_high"].iloc[2:], [120] + [110] * 6)
    np.testing.assert_allclose(result["lowest_low"].iloc[2:], [100] * 7)
    np.testing.assert_allclose(result["raw_k"].iloc[2:], [50, 100, 40, 10, 0, 80, 100])
    np.testing.assert_allclose(result["slow_k"].iloc[3:], [75, 70, 25, 5, 40, 90])
    np.testing.assert_allclose(result["slow_d"].iloc[4:], [72.5, 47.5, 15, 22.5, 65])
    pair = stochastic(*_hlc(prices), 3, 2, 2)
    assert list(pair) == ["slow_k", "slow_d"]
    assert pair.iloc[:4].isna().all().all()
    pd.testing.assert_frame_equal(pair.iloc[4:], result[pair.columns].iloc[4:])


def test_cross_above_on_day_eight_only():
    result = stochastic(*_hlc(stochastic_history()), 3, 2, 2)
    k, d = result["slow_k"], result["slow_d"]
    crossover = (k.shift() <= d.shift()) & (k > d)
    assert list(np.flatnonzero(crossover) + 1) == [8]
    assert k.iloc[-1] > d.iloc[-1]


@pytest.mark.parametrize("size", [0, 1, 13, 14, 15, 16, 17, 18, 19, 23])
def test_default_first_valid_session(size):
    prices = demo_history("Uptrend").iloc[:size]
    out = stochastic_details(*_hlc(prices))
    pd.testing.assert_index_equal(out.index, prices.index)
    for col, missing in (("raw_k", 13), ("slow_k", 15), ("slow_d", 17)):
        assert out[col].iloc[:missing].isna().all()
        assert out[col].iloc[missing:].notna().all()
    pair = stochastic(*_hlc(prices))
    assert pair.iloc[:17].isna().all().all()
    assert pair.iloc[17:].notna().all().all()


@pytest.mark.parametrize(
    "n,k,d", [(2, 1, 1), (3, 1, 3), (5, 2, 1), (7, 3, 5), (14, 3, 3), (90, 5, 3), (258, 2, 2)]
)
def test_against_pandas_rolling_windows(n, k, d):
    prices = demo_history("Drop and recovery")
    h, lows, close = _hlc(prices)
    upper, lower = h.rolling(n).max(), lows.rolling(n).min()
    raw = 100 * (close - lower) / (upper - lower)
    slow = raw.rolling(k).mean()
    signal = slow.rolling(d).mean()
    expected = pd.DataFrame(
        {
            "highest_high": upper,
            "lowest_low": lower,
            "raw_k": raw,
            "slow_k": slow,
            "slow_d": signal,
        }
    )
    actual = stochastic_details(h, lows, close, n, k, d)
    pd.testing.assert_frame_equal(actual, expected, atol=1e-10, rtol=0)


def test_repeated_peaks_and_troughs_survive_until_last_copy_expires():
    high = pd.Series([15, 15, 14, 13, 12, 12])
    low = pd.Series([5, 6, 5, 7, 8, 9])
    result = stochastic_details(high, low, pd.Series([10] * 6), 3, 1, 1)
    np.testing.assert_allclose(result["highest_high"].iloc[2:], [15, 15, 14, 13])
    np.testing.assert_allclose(result["lowest_low"].iloc[2:], [5, 5, 5, 7])


def test_zero_width_is_zero_after_warmup_and_recovers():
    price = pd.Series([100.0] * 8 + [101.0, 102.0, 103.0])
    out = stochastic_details(price, price, price, 3, 2, 2)
    assert out["raw_k"].iloc[:2].isna().all()
    assert out[["raw_k", "slow_k", "slow_d"]].iloc[4:8].eq(0).all().all()
    np.testing.assert_allclose(out["slow_d"].iloc[8:], [25, 75, 100])


def test_percent_scores_ignore_scale_and_translation():
    inputs = _hlc(demo_history("Sideways"))
    original = stochastic(*inputs)
    adjusted = stochastic(*(2 * x + 30 for x in inputs))
    pd.testing.assert_frame_equal(original, adjusted, atol=1e-10, rtol=0)
    assert original.dropna().ge(0).all().all() and original.dropna().le(100).all().all()


def test_no_future_data_or_input_mutation():
    prices = demo_history("Uptrend")
    before = prices.copy()
    prefix = stochastic_details(*_hlc(prices.iloc[:51]))
    full = stochastic_details(*_hlc(prices))
    pd.testing.assert_frame_equal(prefix, full.iloc[:51])
    pd.testing.assert_frame_equal(prices, before)


@pytest.mark.parametrize(
    "args",
    [
        (1, 3, 3),
        (False, 2, 2),
        (3.0, 2, 2),
        (3, 0, 2),
        (3, 1.0, 2),
        (3, 2, True),
        (3, 2, -1),
        (3, "2", 2),
    ],
)
def test_invalid_periods(args):
    with pytest.raises(ValueError):
        stochastic(*_hlc(stochastic_history()), *args)


@pytest.mark.parametrize("at", [0, 1, 2])
def test_validate_even_incomplete_inputs(at):
    inputs = [col.astype(float) for col in _hlc(stochastic_history())]
    shifted = inputs.copy()
    shifted[at] = shifted[at].shift(1, freq="D")
    with pytest.raises(ValueError, match="identical"):
        stochastic(*shifted)
    inputs[at].iloc[0] = np.inf
    with pytest.raises(ValueError, match="finite"):
        stochastic(*inputs)


def test_invalid_close_outside_range():
    x = pd.Series([100, 100, 100])
    with pytest.raises(ValueError, match="candle"):
        stochastic(x, x - 2, x + 1)
