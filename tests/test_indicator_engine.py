"""Test all indicators on a shared, causal timeline without requiring TA-Lib."""

from io import BytesIO

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import SCENARIOS, demo_history
from quantlens.indicators.engine import GROUPS, build_indicator_table
from quantlens.indicators.volume import obv, rvol
from quantlens.ui.overview import history_csv, overview_rows


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_combined_table_and_singular_results(scenario):
    prices = demo_history(scenario)
    before = prices.copy()
    table = build_indicator_table(prices)
    pd.testing.assert_frame_equal(prices, before)
    pd.testing.assert_index_equal(table.index, prices.index)
    assert len(GROUPS) == 10 and table.shape == (260, 22)
    assert table.columns.is_unique and not np.isinf(table.to_numpy()).any()
    assert table.iloc[33:].notna().all().all()
    np.testing.assert_allclose(table["sma_20"], table["bb_middle"])
    np.testing.assert_allclose(table["histogram"], table["macd"] - table["signal"])
    np.testing.assert_allclose(table["obv"], obv(prices.close, prices.volume))
    np.testing.assert_allclose(table["rvol_20"], rvol(prices.volume))
    assert table["avg_volume_20"].iloc[20] == pytest.approx(prices.volume.iloc[:20].mean())
    assert [table[col].first_valid_index() for col in ("atr_14", "adx_14", "macd")] == [
        prices.index[i] for i in (14, 27, 33)
    ]


@pytest.mark.parametrize(
    "size,ready",
    [
        (1, 1),
        (14, 1),
        (15, 3),
        (18, 4),
        (20, 7),
        (21, 8),
        (23, 8),
        (28, 9),
        (33, 9),
        (34, 10),
        (121, 10),
    ],
)
def test_history_prefix_is_exact_and_ready_status_is_correct(size, ready):
    prices = demo_history("Uptrend")
    whole = build_indicator_table(prices)
    prefix = build_indicator_table(prices.iloc[:size])
    pd.testing.assert_frame_equal(prefix, whole.iloc[:size], check_exact=True)
    rows = overview_rows(prefix)
    assert rows["Status"].eq("Ready").sum() == ready
    if size == 1:
        assert rows["Previous"].eq("—").all()
    if size == 23:
        status = rows.set_index("Indicator")["Status"]
        assert status["ADX (14)"] == "Needs 5 more"
        assert status["MACD (12, 26, 9)"] == "Needs 11 more"


def test_empty_history_preserves_schema():
    prices = demo_history("Sideways")
    empty = build_indicator_table(prices.iloc[:0])
    pd.testing.assert_frame_equal(empty, build_indicator_table(prices).iloc[:0])


def test_flat_markets_do_not_create_false_infinities_or_remove_other_outputs():
    prices = pd.DataFrame(
        {"high": 100, "low": 100, "close": 100, "volume": 0}, index=pd.RangeIndex(50)
    )
    table = build_indicator_table(prices)
    assert not np.isinf(table.to_numpy()).any()
    last = table.iloc[-1]
    assert last[["obv", "atr_14", "adx_14", "macd", "bandwidth_pct"]].eq(0).all()
    assert last["rsi_14"] == 50
    assert np.isnan(last["percent_b"]) and np.isnan(last["rvol_20"])
    assert overview_rows(table)["Status"].iloc[-1] == "Zero prior mean"


def test_export_has_dates_prices_and_unrounded_readings_only():
    prices = demo_history("Drop and recovery")
    prices["extra"] = "excluded"
    table = build_indicator_table(prices)
    raw = history_csv(prices, table)
    assert b"excluded" not in raw
    data = pd.read_csv(BytesIO(raw), index_col="date")
    assert data.shape == (260, 27)
    assert data.index.tolist() == prices.index.strftime("%Y-%m-%d").tolist()
    assert data.columns.tolist() == ["open", "high", "low", "close", "volume", *table.columns]
    np.testing.assert_allclose(data[table.columns], table, equal_nan=True, atol=1e-10, rtol=0)


@pytest.mark.parametrize("column", ["high", "low", "close", "volume"])
def test_missing_column_is_an_error(column):
    with pytest.raises(ValueError, match=column):
        build_indicator_table(demo_history("Uptrend").drop(columns=[column]))


def test_duplicate_columns_and_invalid_candles():
    prices = demo_history("Sideways")
    with pytest.raises(ValueError, match="unique"):
        build_indicator_table(pd.concat([prices, prices[["volume"]]], axis=1))
    with pytest.raises(ValueError, match="candle"):
        build_indicator_table(prices.assign(low=prices.close + 1))
    with pytest.raises(TypeError):
        build_indicator_table(prices.close)
