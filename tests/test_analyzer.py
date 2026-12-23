"""Windowing, indicator initialization, chart alignment and exact exports."""

from datetime import date
from io import BytesIO

import numpy as np
import pandas as pd
import pytest

from quantlens.analytics.analyzer import (
    OHLCV,
    OVERLAYS,
    PANELS,
    RANGES,
    analyzer_history,
    chart_window,
    ohlcv_csv,
    price_history,
    range_start,
    study_readings,
)
from quantlens.data.demo import SCENARIOS, demo_history
from quantlens.indicators.engine import IndicatorSettings, build_indicator_table
from quantlens.visualization.analyzer import DOWN, UP, analyzer_chart

SETTINGS = IndicatorSettings(sma_period=50)


@pytest.fixture(scope="module")
def history():
    return price_history(analyzer_history("Uptrend"), SETTINGS)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_extended_history_preserves_lab_prices(scenario):
    prices = analyzer_history(scenario)
    pd.testing.assert_frame_equal(prices, analyzer_history(scenario), check_exact=True)
    pd.testing.assert_frame_equal(prices.tail(260), demo_history(scenario), check_freq=False)
    assert prices.index.is_unique and prices.index.is_monotonic_increasing
    assert prices.index[0].date() == date(2020, 1, 1)
    assert prices.open.between(prices.low, prices.high).all()
    assert prices.close.between(prices.low, prices.high).all()
    assert (prices.volume > 0).all()


@pytest.mark.parametrize(
    "period,first",
    [
        ("1M", "2025-12-01"),
        ("3M", "2025-10-01"),
        ("6M", "2025-07-01"),
        ("1Y", "2025-01-01"),
        ("3Y", "2023-01-02"),
        ("5Y", "2021-01-01"),
    ],
)
def test_ranges_share_warm_history(history, period, first):
    window = chart_window(history, period)
    assert window.index[0] == pd.Timestamp(first)
    assert window.index[-1] == pd.Timestamp("2025-12-31")
    assert window.iloc[0][["sma", "macd", "rsi", "adx", "rvol"]].notna().all()
    pd.testing.assert_frame_equal(window.tail(23), chart_window(history, "1M"), check_exact=True)


def test_calendar_boundaries_and_weekends(history):
    assert range_start(date(2024, 3, 31), 1) == date(2024, 3, 1)
    assert range_start(date(2024, 2, 29), 12) == date(2023, 3, 1)
    friday = date(2025, 12, 5)
    monday = date(2025, 12, 8)
    two = chart_window(history, "Custom", (friday, monday))
    assert list(two.index.date) == [friday, monday]
    assert len(chart_window(history, "Custom", (friday, friday))) == 1
    with pytest.raises(ValueError, match="No trading"):
        chart_window(history, "Custom", (date(2025, 12, 6), date(2025, 12, 7)))
    with pytest.raises(ValueError, match="start date"):
        chart_window(history, "Custom", (monday, friday))
    with pytest.raises(ValueError, match="both"):
        chart_window(history, "Custom")
    with pytest.raises(ValueError, match="listed"):
        chart_window(history, "Intraday")
    with pytest.raises(ValueError, match="completed"):
        chart_window(history.iloc[:0], "1M")


def test_early_listing_and_short_histories_are_not_backfilled(history):
    prices = history[OHLCV].tail(12)
    new = price_history(prices, SETTINGS)
    for name in RANGES:
        pd.testing.assert_frame_equal(chart_window(new, name), new)
    rows = study_readings(new, OVERLAYS, PANELS, SETTINGS)
    assert rows["Last value"].eq("—").sum() == 9
    assert rows.loc[rows["Indicator"] == "OBV", "Last value"].item() != "—"
    fig = analyzer_chart(new, SETTINGS, OVERLAYS, PANELS)
    assert [trace.name for trace in fig.data] == ["Price", "Volume", "OBV"]
    assert len(fig.layout.annotations) == 6


def test_default_outputs_and_custom_periods_are_independent(history):
    prices = history[OHLCV].tail(260)
    old = build_indicator_table(prices)
    default = price_history(prices, IndicatorSettings())
    np.testing.assert_allclose(default.drop(columns=OHLCV), old, equal_nan=True)
    p = IndicatorSettings(
        sma_period=7,
        ema_period=8,
        rsi_period=9,
        fast=4,
        slow=10,
        signal=3,
        band_period=6,
        multiplier=1.5,
        wilder=6,
        lookback=9,
        smooth_k=1,
        smooth_d=2,
        volume_period=3,
    )
    custom = price_history(prices, p)
    for key, index in {
        "sma": 6,
        "ema": 7,
        "rsi": 9,
        "macd": 11,
        "bb_middle": 5,
        "atr": 6,
        "adx": 11,
        "slow_d": 9,
        "rvol": 3,
    }.items():
        assert custom[key].first_valid_index() == prices.index[index]
    assert custom.sma.iloc[-1] == pytest.approx(prices.close.tail(7).mean())
    sample = prices.close.tail(6)
    assert custom.bb_upper.iloc[-1] == pytest.approx(sample.mean() + 1.5 * sample.std(ddof=0))
    assert custom.rvol.iloc[-1] == pytest.approx(
        prices.volume.iloc[-1] / prices.volume.iloc[-4:-1].mean()
    )
    pd.testing.assert_frame_equal(build_indicator_table(prices), old, check_exact=True)
    pd.testing.assert_frame_equal(
        price_history(prices.iloc[:85], p), custom.iloc[:85], check_exact=True
    )


def test_bad_data_is_rejected(history):
    prices = history[OHLCV].tail(50)
    with pytest.raises(ValueError, match="open"):
        price_history(prices.drop(columns="open"), SETTINGS)
    with pytest.raises(ValueError, match="open"):
        price_history(prices.assign(open=prices.high + 1), SETTINGS)
    with pytest.raises(ValueError, match="dates"):
        price_history(prices.reset_index(), SETTINGS)
    with pytest.raises(ValueError, match="completed"):
        price_history(prices.iloc[:0], SETTINGS)
    with pytest.raises(ValueError, match="oldest"):
        price_history(prices.iloc[::-1], SETTINGS)
    with pytest.raises(ValueError, match="fast"):
        price_history(prices, IndicatorSettings(fast=26))


def test_only_selected_sessions_and_raw_prices_in_download(history):
    window = chart_window(history, "Custom", (date(2025, 11, 28), date(2025, 12, 2)))
    data = pd.read_csv(BytesIO(ohlcv_csv(window)))
    assert list(data.columns) == ["date", *OHLCV]
    assert list(data.date) == ["2025-11-28", "2025-12-01", "2025-12-02"]
    np.testing.assert_allclose(data[OHLCV], window[OHLCV])
    assert data.volume.dtype.kind in "iu"


def test_single_date_valid_readings_and_zero_volume(history):
    window = history.iloc[[-5]]
    fig = analyzer_chart(window, SETTINGS, ["EMA"], [], volume=False)
    assert len(fig.data) == 2 and fig.data[1].mode == "markers"
    assert fig.layout.xaxis.anchor == "y"
    assert fig.layout.yaxis.range[0] < window.low.item()
    assert fig.layout.yaxis.range[1] > window.high.item()
    zeros = price_history(history[OHLCV].tail(40).assign(volume=0), SETTINGS)
    row = study_readings(zeros, [], ["RVOL"], SETTINGS).iloc[0]
    assert row["Last value"] == "—" and "zero" in row["At the selected close"]
    with pytest.raises(ValueError, match="session"):
        analyzer_chart(window.iloc[:0], SETTINGS, [], [])


def test_all_traces_share_dates_but_use_distinct_vertical_scales(history):
    window = chart_window(history, "1M")
    fig = analyzer_chart(window, SETTINGS, OVERLAYS, PANELS)
    traces = {trace.name: trace for trace in fig.data}
    assert fig.layout.hovermode == "x unified" and fig.layout.dragmode == "zoom"
    assert fig.layout.xaxis.type == "category" and not fig.layout.xaxis.rangeslider.visible
    assert list(fig.layout.xaxis.categoryarray) == list(window.index.strftime("%d %b %Y"))
    assert all(t.x == traces["Price"].x for t in fig.data)
    assert len({t.yaxis for t in fig.data}) == 9
    assert traces["Price"].type == "candlestick"
    assert traces["EMA 20"].yaxis == traces["SMA 50"].yaxis == "y"
    assert traces["Volume"].yaxis == "y2" and traces["RSI 14"].yaxis == "y3"
    assert traces["MACD"].yaxis == traces["Signal"].yaxis == traces["Histogram"].yaxis
    assert traces["OBV"].yaxis != traces["RVOL 20"].yaxis
    np.testing.assert_allclose(traces["Volume"].y, window.volume)
    np.testing.assert_allclose(traces["Histogram"].y, window.histogram)
    expected = tuple(UP if higher else DOWN for higher in window.close >= window.open)
    assert traces["Volume"].marker.color == expected
    assert [s.y0 for s in fig.layout.shapes] == [30, 70, 20, 80, 1]
    rows = study_readings(window, OVERLAYS, PANELS, SETTINGS)
    assert len(rows) == 10 and rows["Last value"].ne("—").all()
