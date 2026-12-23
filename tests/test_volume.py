"""Volume indicator conventions, causal behavior and validation."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history, volume_history
from quantlens.indicators.volume import obv, rvol, volume_details


def test_walkthrough_by_hand():
    prices = volume_history()
    steps = volume_details(prices.close, prices.volume, 3)
    np.testing.assert_allclose(steps["change"], [np.nan, 2, -1, 0, 2, -1, -3])
    np.testing.assert_allclose(steps["signed_volume"], [np.nan, 1200, -800, 0, 2000, -1000, -6000])
    np.testing.assert_allclose(steps["obv"], [1000, 2200, 1400, 1400, 3400, 2400, -3600])
    np.testing.assert_allclose(steps["avg_volume"].iloc[3:], [1000, 5000 / 3, 5800 / 3, 2000])
    assert steps["rvol"].iloc[:3].isna().all()
    np.testing.assert_allclose(steps["rvol"].iloc[3:], [3, 1.2, 15 / 29, 3])
    pd.testing.assert_series_equal(steps["obv"].rename("OBV"), obv(prices.close, prices.volume))
    pd.testing.assert_series_equal(steps["rvol"].rename("RVOL_3"), rvol(prices.volume, 3))


def test_current_volume_does_not_move_its_own_baseline():
    close = pd.Series([100, 101, 102, 103, 104])
    normal = volume_details(close, pd.Series([100] * 5), 3)
    spike = volume_details(close, pd.Series([100, 100, 100, 1000, 100]), 3)
    assert spike["avg_volume"].iloc[3] == normal["avg_volume"].iloc[3] == 100
    assert spike["rvol"].iloc[3] == 10
    assert spike["avg_volume"].iloc[4] == 400
    assert spike["rvol"].iloc[4] == 0.25


def test_flat_close_holds_balance_regardless_of_volume():
    price = pd.Series([10, 10, 10, 10, 10])
    amounts = pd.Series([0, 12, 36, 72, 1000], dtype="UInt64")
    assert obv(price, amounts).eq(0).all()
    assert rvol(amounts, 2).iloc[-1] == pytest.approx(1000 / 54)


def test_zero_prior_mean_and_zero_current_are_distinct():
    amounts = pd.Series([0, 0, 0, 50, 0, 0, 0, 100])
    ratios = rvol(amounts, 3)
    assert ratios.iloc[:4].isna().all()
    assert ratios.iloc[4:7].eq(0).all()
    assert np.isnan(ratios.iloc[-1])
    assert not np.isinf(ratios.to_numpy()).any()


def test_nonzero_volume_on_first_day_and_negative_obv_are_valid():
    amounts = pd.Series([200, 300, 100, 100], dtype="uint32")
    price = pd.Series([104, 102, 102, 103], dtype="uint32")
    np.testing.assert_allclose(obv(price, amounts), [200, -100, -100, 0])


@pytest.mark.parametrize("size", [0, 1, 19, 20, 21, 22])
def test_volume_preserves_index_and_warmup(size):
    index = pd.RangeIndex(4, 4 + size, name="session")
    volume = pd.Series([100] * size, index=index, dtype=float)
    steps = volume_details(volume, volume)
    pd.testing.assert_index_equal(steps.index, index)
    assert steps["obv"].eq(100).all()
    assert steps["rvol"].iloc[:20].isna().all()
    assert steps["rvol"].iloc[20:].eq(1).all()


@pytest.mark.parametrize("n", [2, 3, 20, 50, 259, 260, 261])
def test_against_pandas_reference(n):
    frame = demo_history("Sideways")
    close, amounts = frame["close"], frame["volume"]
    signed = amounts.where(close.diff() > 0, -amounts.where(close.diff() < 0, 0)).astype(float)
    signed.iloc[0] = amounts.iloc[0]
    expected = amounts / amounts.shift(1).rolling(n).mean()
    result = volume_details(close, amounts, n)
    np.testing.assert_allclose(result["rvol"], expected)
    np.testing.assert_allclose(result["obv"], signed.cumsum())


def test_scale_changes_balance_but_keeps_relative_volume():
    prices = volume_history()
    original = volume_details(prices.close, prices.volume, 3)
    scaled = volume_details(2 * prices.close + 7, 5 * prices.volume, 3)
    np.testing.assert_allclose(scaled["obv"], 5 * original["obv"])
    np.testing.assert_allclose(scaled["rvol"], original["rvol"])


def test_reject_misaligned_or_nonfinite_closes():
    volume = pd.Series([1, 2, 3])
    with pytest.raises(ValueError, match="identical"):
        obv(pd.Series([100, 101, 102], index=[2, 3, 4]), volume)
    with pytest.raises(ValueError, match="finite"):
        volume_details(pd.Series([100, np.nan, 102]), volume)
    with pytest.raises(ValueError, match="ordered"):
        rvol(volume.iloc[::-1])


@pytest.mark.parametrize("period", [1, 0, -1, 2.0, True])
def test_invalid_period(period):
    with pytest.raises(ValueError, match="period"):
        rvol(pd.Series([100]), period)


@pytest.mark.parametrize(
    "values, error",
    [
        ([-1, 0], ValueError),
        ([1.25, 3], ValueError),
        ([np.inf, 0], ValueError),
        ([1, np.nan], ValueError),
        (["100", "0"], TypeError),
        ([True, True], TypeError),
    ],
)
def test_validate_input_before_warmup(values, error):
    amounts = pd.Series(values)
    with pytest.raises(error):
        rvol(amounts)
    with pytest.raises(error):
        obv(pd.Series([1, 2]), amounts)
