"""Interactive stock chart using the same data sources and indicators as the lab."""

import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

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
from quantlens.data.candles import IST
from quantlens.data.demo import SCENARIOS
from quantlens.indicators.engine import IndicatorSettings
from quantlens.ui.market_data import request_history
from quantlens.ui.stock_picker import load_stocks, stock_picker
from quantlens.visualization.analyzer import analyzer_chart

SAVED = "analyzer_nse"


def _source(root, config, offline):
    if offline:
        st.session_state.pop(SAVED, None)
        scenario = st.selectbox("Price pattern", list(SCENARIOS), key="analyzer_scenario")
        return scenario, analyzer_history(scenario), "Synthetic OHLCV · Weekdays include holidays"

    try:
        stock = stock_picker()
    except (ValueError, RuntimeError) as exc:
        st.session_state.pop(SAVED, None)
        st.error(str(exc))
        if st.button("Retry download"):
            load_stocks.clear()
            st.rerun()
        return None

    yesterday = datetime.now(IST).date() - timedelta(days=1)
    earliest = date(2000, 1, 1)
    end = st.date_input(
        "History through",
        yesterday,
        min_value=earliest,
        max_value=yesterday,
        key="analyzer_end",
        help="Use an earlier date to study a past market period.",
    )
    if end is None:
        st.session_state.pop(SAVED, None)
        return None
    start = max(range_start(end, 72), earliest)
    st.caption("Loads up to five years for display plus one earlier year for indicators.")
    result = request_history(root, config, stock, start, end, state_key=SAVED, sidebar=True)
    if result is None:
        return None
    return stock.symbol, *result


def _settings(selected):
    """Request only parameters for the studies in use."""
    defaults = IndicatorSettings(sma_period=50)
    if not selected - {"OBV"}:
        return defaults

    with st.expander("Indicator settings"):
        values = {}

        def control(key, label, minimum=2):
            values[key] = st.number_input(
                label, minimum, 500, getattr(defaults, key), 1, key=f"analyzer_{key}"
            )

        if "SMA" in selected:
            control("sma_period", "SMA period")
        if "EMA" in selected:
            control("ema_period", "EMA period")
        if "Bollinger Bands" in selected:
            control("band_period", "Band period")
            values["multiplier"] = st.number_input(
                "Band multiplier", 0.1, 10.0, 2.0, 0.1, key="analyzer_multiplier"
            )
        if "RSI" in selected:
            control("rsi_period", "RSI period")
        if "MACD" in selected:
            control("fast", "MACD fast")
            control("slow", "MACD slow")
            control("signal", "MACD signal")
        if "Stochastic" in selected:
            control("lookback", "Stochastic lookback")
            control("smooth_k", "%K smoothing", 1)
            control("smooth_d", "%D smoothing", 1)
        if selected & {"ATR", "ADX"}:
            control("wilder", "ATR / ADX period")
        if "RVOL" in selected:
            control("volume_period", "RVOL baseline")
    return IndicatorSettings(**values)


def _dates(prices, title, control):
    period = (
        control.segmented_control(
            "Chart window",
            [*RANGES, "Custom"],
            default="6M",
            key="chart_window",
            label_visibility="collapsed",
        )
        or "6M"
    )
    if period != "Custom":
        return period, None
    last = prices.index[-1].date()
    first = max(prices.index[0].date(), range_start(last, 60))
    start = max(first, range_start(last, 3))
    bounds = f"{title}_{first}_{last}"
    left, right = st.columns(2)
    begin = left.date_input("From", start, min_value=first, max_value=last, key=f"from_{bounds}")
    end = right.date_input("Through", last, min_value=first, max_value=last, key=f"to_{bounds}")
    return period, (begin, end) if begin and end else None


def _metrics(history, window):
    close = window["close"].iloc[-1]
    previous = history["close"].shift().at[window.index[-1]]
    delta = f"{(close / previous - 1):+.2%} daily" if pd.notna(previous) else None
    first = window["close"].iloc[0]
    change = f"{(close / first - 1):+.2%}" if len(window) > 1 else "—"
    last, move, high, low, volume = st.columns(5)
    last.metric("Last close", f"₹{close:,.2f}", delta)
    move.metric("Period change", change, help="First visible close to last visible close.")
    high.metric("Period high", f"₹{window['high'].max():,.2f}")
    low.metric("Period low", f"₹{window['low'].min():,.2f}")
    volume.metric("Last volume", f"{window['volume'].iloc[-1]:,}")


def show_analyzer(root: Path, config: dict[str, str | None], *, offline: bool) -> None:
    st.html(
        "<style>.stMainBlockContainer {padding-top: 3.5rem;}"
        "@media (min-width: 900px) { .stMainBlockContainer {"
        "padding-left: 2.5rem; padding-right: 2.5rem;}}"
        "div[data-testid='stMetricValue'] {font-size: clamp(1rem, 2vw, 1.75rem);}"
        "@media (max-width: 700px) {"
        ".st-key-daily_metrics [data-testid='stHorizontalBlock'] {display:grid;"
        "grid-template-columns: repeat(2,minmax(0,1fr)); gap:.6rem;}"
        ".st-key-daily_metrics [data-testid='stColumn'] {width:100%;min-width:0;}}"
        "</style>"
    )
    with st.sidebar:
        st.subheader("Stock Analyzer")
        loaded = _source(root, config, offline)
        overlays = st.multiselect(
            "Price overlays", OVERLAYS, default=["SMA", "EMA"], key="price_overlays"
        )
        panels = st.multiselect("Indicator panels", PANELS, default=["RSI"], key="panels")
        volume = st.checkbox("Show volume", value=True, key="show_volume")
        settings = _settings(set(overlays + panels))
        st.caption("Green candles close at or above the open. Volume uses the same colors.")

    if loaded is None:
        st.info("Choose an NSE stock in the sidebar and load its daily prices.")
        return
    title, prices, source = loaded
    heading, control, download = st.columns([3, 5, 2], vertical_alignment="center")
    heading.subheader(f"{title} · Daily")
    period, custom = _dates(prices, title, control)
    try:
        history = price_history(prices, settings)
        window = chart_window(history, period, custom)
    except ValueError as exc:
        st.warning(str(exc))
        return

    first, last = window.index[0], window.index[-1]
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", title)
    download.download_button(
        "Download OHLCV",
        ohlcv_csv(window),
        f"{name}_{first:%Y-%m-%d}_{last:%Y-%m-%d}.csv",
        "text/csv",
    )
    st.caption(f"{first:%d %b %Y} – {last:%d %b %Y}  ·  {len(window):,} sessions  ·  {source}")
    with st.container(key="daily_metrics"):
        _metrics(history, window)
    st.plotly_chart(
        analyzer_chart(window, settings, overlays, panels, volume=volume),
        config={
            "displayModeBar": True,
            "displaylogo": False,
            "scrollZoom": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
        },
    )
    st.caption("Drag to zoom and double-click to reset. Metrics and CSV follow the date selection.")
    readings = study_readings(window, overlays, panels, settings)
    if not readings.empty:
        st.subheader(f"Indicator readings · {last:%d %b %Y}")
        st.dataframe(readings, hide_index=True, height=38 + 35 * len(readings))
    with st.expander("Daily candles"):
        st.dataframe(
            window[OHLCV],
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                **{
                    col: st.column_config.NumberColumn(col.title(), format="₹%.2f")
                    for col in ("open", "high", "low", "close")
                },
                "volume": st.column_config.NumberColumn("Volume", format="localized"),
            },
        )
