"""Hand calculations, independent references and time ordering checks."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history, spike_history
from quantlens.indicators.trend import ema, sma


def test_three_session_spike():
    close = spike_history()["close"]
    assert close.tolist() == [100, 100, 100, 112, 100, 100, 100]
    np.testing.assert_allclose(sma(close, 3), [np.nan, np.nan, 100, 104, 104, 104, 100])
    np.testing.assert_allclose(ema(close, 3), [np.nan, np.nan, 100, 106, 103, 101.5, 100.75])


def test_seed_uses_the_entire_first_window():
    close = pd.Series([100, 104, 111, 103])
    assert ema(close, 3).iloc[2:].tolist() == [105.0, 104.0]
    assert sma(close, 3).iloc[2:].tolist() == [105.0, 106.0]


@pytest.mark.parametrize("period", [2, 20, 50, 200, 260])
def test_compare_to_independent_pandas_calculations(period):
    close = demo_history("Drop and recovery")["close"]
    expected_sma = close.rolling(period).mean()
    # Starting the reference at the first SMA makes the seed explicit.
    seed = close.iloc[:period].mean()
    seeded = pd.concat([pd.Series([seed]), close.iloc[period:]], ignore_index=True)
    expected_ema = seeded.ewm(span=period, adjust=False).mean()
    np.testing.assert_allclose(sma(close, period), expected_sma, rtol=0, atol=1e-9)
    np.testing.assert_allclose(
        ema(close, period).iloc[period - 1 :], expected_ema, rtol=0, atol=1e-9
    )


@pytest.mark.parametrize("indicator", [sma, ema])
def test_preserves_index_warmup_and_original_series(indicator):
    close = demo_history("Uptrend")["close"]
    original = close.copy()
    result = indicator(close, 20)
    assert result.index.equals(close.index)
    assert result.name == f"{indicator.__name__.upper()}_20"
    assert result.iloc[:19].isna().all()
    assert result.iloc[19:].notna().all()
    pd.testing.assert_series_equal(close, original)


@pytest.mark.parametrize("indicator", [sma, ema])
def test_future_prices_cannot_change_earlier_values(indicator):
    close = demo_history("Sideways")["close"]
    pd.testing.assert_series_equal(indicator(close, 20).iloc[:75], indicator(close.iloc[:75], 20))


@pytest.mark.parametrize("indicator", [sma, ema])
def test_short_empty_and_flat_input(indicator):
    assert indicator(pd.Series(dtype=float), 5).empty
    assert indicator(pd.Series([98, 100]), 5).isna().all()
    np.testing.assert_allclose(indicator(pd.Series([100] * 5), 2), [np.nan, 100, 100, 100, 100])


@pytest.mark.parametrize("indicator", [sma, ema])
def test_reject_bad_periods(indicator):
    for invalid in [0, 1, -2, 3.0, True, "3"]:
        with pytest.raises(ValueError, match="period"):
            indicator(pd.Series([100, 101]), invalid)


@pytest.mark.parametrize("indicator", [sma, ema])
def test_reject_bad_data(indicator):
    for values in [[1, np.nan], [np.inf, 1], [1, -np.inf]]:
        with pytest.raises(ValueError, match="finite"):
            indicator(pd.Series(values), 2)
    for index in [[1, 1], [2, 1]]:
        with pytest.raises(ValueError, match="unique"):
            indicator(pd.Series([100, 102], index=index), 2)
    for invalid in [pd.Series([False, True]), pd.Series(["100", "102"]), [100, 102]]:
        with pytest.raises(TypeError):
            indicator(invalid, 2)
