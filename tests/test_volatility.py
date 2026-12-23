"""Hand examples, independent reference calculations and timing for price bands."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import bollinger_history, demo_history
from quantlens.indicators.volatility import bollinger_bands, bollinger_details


def test_replay_windows_by_hand():
    close = bollinger_history()["close"]
    steps = bollinger_details(close, 5, 2)
    assert steps.iloc[:4].isna().all().all()
    np.testing.assert_allclose(steps["middle"].iloc[4:], [100, 98, 98, 98, 98, 98, 100, 102])
    np.testing.assert_allclose(steps["std"].iloc[4:], [0, 4, 4, 4, 4, 4, 0, 4])
    np.testing.assert_allclose(
        steps["percent_b"].iloc[4:], [np.nan, 0, 0.625, 0.625, 0.625, 0.625, np.nan, 1]
    )
    np.testing.assert_allclose(
        steps["bandwidth_pct"].iloc[4:], [0] + [1600 / 98] * 5 + [0, 1600 / 102]
    )
    result = bollinger_bands(close, 5)
    assert list(result) == ["upper", "middle", "lower"]
    pd.testing.assert_frame_equal(result, steps[result.columns])
    np.testing.assert_allclose(result.iloc[5], [106, 98, 90])
    np.testing.assert_allclose(result.iloc[-1], [110, 102, 94])


def test_use_population_divisor_and_include_current_session():
    steps = bollinger_details(pd.Series([98, 102]), 2)
    assert steps["std"].iloc[-1] == 2
    assert steps["upper"].iloc[-1] == 104
    assert steps["lower"].iloc[-1] == 96


@pytest.mark.parametrize("n,k", [(2, 1), (5, 1.5), (20, 2), (50, 2.1), (259, 0.5)])
def test_bands_agree_with_independent_pandas_roll(n, k):
    close = demo_history("Drop and recovery")["close"]
    window = close.rolling(n)
    middle = window.mean()
    std = window.std(ddof=0)
    expected = pd.DataFrame(
        {"upper": middle + k * std, "middle": middle, "lower": middle - k * std}
    )
    pd.testing.assert_frame_equal(bollinger_bands(close, n, k), expected, atol=1e-8, rtol=0)


@pytest.mark.parametrize("size", [0, 1, 19, 20, 21])
def test_default_bands_keep_all_sessions(size):
    close = pd.Series(np.arange(size) + 50, index=pd.RangeIndex(5, size + 5, name="day"))
    result = bollinger_bands(close)
    pd.testing.assert_index_equal(result.index, close.index)
    assert result.shape == (size, 3)
    assert result.iloc[:19].isna().all().all()
    assert result.iloc[19:].notna().all().all()


def test_flat_windows_after_a_move_have_zero_width_and_missing_percent_b():
    close = pd.Series([145.2] + [103.1] * 22)
    out = bollinger_details(close)
    assert out["std"].iloc[19] > 0
    flat = out.iloc[20:]
    assert flat[["middle", "upper", "lower"]].eq(103.1).all().all()
    assert flat[["std", "bandwidth_pct"]].eq(0).all().all()
    assert flat["percent_b"].isna().all()


def test_zero_middle_leaves_bandwidth_undefined():
    out = bollinger_details(pd.Series([0.0, 0.0]), 2)
    assert np.isnan(out["bandwidth_pct"].iloc[-1])
    assert np.isnan(out["percent_b"].iloc[-1])


def test_percent_b_is_unbounded_and_bandwidth_scales_with_multiplier():
    close = bollinger_history()["close"]
    narrow = bollinger_details(close, 5, 1.0)
    wide = bollinger_details(close, 5, 2.0)
    assert narrow["percent_b"].iloc[5] == -0.5
    assert narrow["percent_b"].iloc[-1] == 1.5
    pd.testing.assert_series_equal(narrow["middle"], wide["middle"])
    np.testing.assert_allclose(2 * narrow["bandwidth_pct"], wide["bandwidth_pct"])


def test_relative_measures_use_the_same_scale_after_a_price_rescaling():
    close = demo_history("Uptrend")["close"]
    cols = ["percent_b", "bandwidth_pct"]
    pd.testing.assert_frame_equal(
        bollinger_details(close)[cols], bollinger_details(close * 2)[cols]
    )


def test_high_price_low_dispersion_uses_centered_differences():
    close = pd.Series([1e9 - 1, 1e9 + 1, 1e9 - 1, 1e9 + 1])
    assert bollinger_details(close, 4)["std"].iloc[-1] == 1


def test_new_closes_do_not_change_past_bands_or_mutate_input():
    close = demo_history("Sideways")["close"]
    original = close.copy()
    prefix = bollinger_details(close.iloc[:73])
    entire = bollinger_details(close)
    pd.testing.assert_frame_equal(prefix, entire.iloc[:73])
    pd.testing.assert_series_equal(close, original)


@pytest.mark.parametrize("k", [0, -1, True, np.inf, np.nan, "2", None])
def test_invalid_multiplier(k):
    with pytest.raises(ValueError, match="multiplier"):
        bollinger_bands(pd.Series([1, 2]), 2, k)


@pytest.mark.parametrize("n", [1, -1, 2.0, True])
def test_invalid_period(n):
    with pytest.raises(ValueError, match="period"):
        bollinger_bands(pd.Series([1, 2]), n)


@pytest.mark.parametrize(
    "close,error",
    [
        ([1, 2], TypeError),
        (pd.Series(["1", "2"]), TypeError),
        (pd.Series([True, False]), TypeError),
        (pd.Series([1, np.nan]), ValueError),
        (pd.Series([1, np.inf]), ValueError),
        (pd.Series([1, 2], index=[3, 2]), ValueError),
        (pd.Series([1, 2], index=[2, 2]), ValueError),
    ],
)
def test_invalid_input_before_warmup(close, error):
    with pytest.raises(error):
        bollinger_bands(close)
