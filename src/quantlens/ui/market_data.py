"""Choose a data source first. Both paths share one OHLCV display."""

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from time import time

import pandas as pd
import streamlit as st

from quantlens.data.cache import TTL_SECONDS, load_history
from quantlens.data.candles import IST
from quantlens.data.demo import (
    SCENARIOS,
    bollinger_history,
    demo_history,
    directional_history,
    macd_history,
    rsi_history,
    spike_history,
    stochastic_history,
    volume_history,
)
from quantlens.data.nse import Stock
from quantlens.data.upstox import UpstoxError
from quantlens.indicators.momentum import rsi_details
from quantlens.indicators.trend import ema, sma
from quantlens.ui.bollinger import BOLLINGER_DEMO, show_bollinger
from quantlens.ui.directional import DIRECTIONAL_DEMO, show_directional
from quantlens.ui.macd import MACD_DEMO, show_macd
from quantlens.ui.overview import show_overview
from quantlens.ui.stochastic import STOCHASTIC_DEMO, show_stochastic
from quantlens.ui.stock_picker import load_stocks, stock_picker
from quantlens.ui.volume import VOLUME_DEMO, show_volume
from quantlens.ui.workspace import empty_view, note, plot, trend_card
from quantlens.visualization.momentum import price_and_rsi

SPIKE = "One-day spike"
RSI_DEMO = "RSI walkthrough"
LAST_LOAD = "quantlens_loaded_nse"


def show_prices(title: str, prices: pd.DataFrame, source: str, *, lesson: bool = False) -> None:
    lessons = {
        MACD_DEMO: "MACD",
        BOLLINGER_DEMO: "Bollinger Bands",
        DIRECTIONAL_DEMO: "ATR & ADX",
        STOCHASTIC_DEMO: "Stochastic",
        VOLUME_DEMO: "OBV & RVOL",
    }
    views = {
        "MACD": show_macd,
        "Bollinger Bands": show_bollinger,
        "ATR & ADX": show_directional,
        "Stochastic": show_stochastic,
        "OBV & RVOL": show_volume,
    }
    options = ["Trend & RSI", *views, "All indicators"]
    with st.container(key="ql_tabs"):
        view = st.radio(
            "Indicator view",
            label_visibility="collapsed",
            options=options,
            index=options.index(lessons.get(title, "Trend & RSI")) if lesson else 0,
            horizontal=True,
            key=f"indicator_{title}" if lesson else "indicator_view",
        )
    if view == "All indicators":
        show_overview(title, prices, source)
        return
    if view in views:
        views[view](title, prices, source, lesson=lesson)
        return
    label, moving_controls, rsi_controls = st.columns([3, 1, 1])
    label.subheader(title)
    label.caption(
        f"{source}  ·  {len(prices)} sessions  ·  {prices.index[0]:%d %b %Y} – "
        f"{prices.index[-1]:%d %b %Y}"
    )
    period = moving_controls.number_input(
        "SMA / EMA period",
        min_value=2,
        max_value=500,
        value=3 if lesson else 20,
        step=1,
        key=f"trend_{title}" if lesson else "trend_period",
    )
    rsi_period = rsi_controls.number_input(
        "RSI period",
        min_value=2,
        max_value=500,
        value=3 if lesson else 14,
        step=1,
        key=f"rsi_{title}" if lesson else "rsi_period",
    )

    close = prices["close"]
    simple = sma(close, period)
    exponential = ema(close, period)
    steps = rsi_details(close, rsi_period)
    strength = steps[f"RSI_{rsi_period}"]
    table = prices.join([simple, exponential, strength])
    last, momentum, simple_metric, exp_metric = st.columns(4)
    trend_card(last, "Last close", f"₹{close.iloc[-1]:,.2f}", close, "mint")
    rsi_ready = len(prices) > rsi_period
    trend_card(
        momentum,
        f"RSI {rsi_period}",
        f"{strength.iloc[-1]:.2f}" if rsi_ready else "—",
        strength,
        "purple",
    )
    ready = len(prices) >= period
    trend_card(
        simple_metric, f"SMA {period}", f"₹{simple.iloc[-1]:,.2f}" if ready else "—", simple, "blue"
    )
    trend_card(
        exp_metric,
        f"EMA {period}",
        f"₹{exponential.iloc[-1]:,.2f}" if ready else "—",
        exponential,
        "gold",
    )

    if not rsi_ready:
        st.info(
            f"RSI {rsi_period} needs {rsi_period + 1} closes for {rsi_period} changes. "
            f"Load {rsi_period + 1 - len(prices)} more sessions or reduce the RSI period."
        )
    elif lesson and title == RSI_DEMO and rsi_period == 3:
        st.info(
            "Day 4 starts at 75. The ₹3 drop brings RSI to 48 on day 5. "
            "Day 6 is flat, so the two smoothed averages shrink in the same proportion."
        )
    if not ready:
        st.info(f"Moving averages · Need {period - len(prices)} more sessions.")
    elif lesson and title == SPIKE and period == 3:
        st.info(
            "On day 4 the close jumps to ₹112. The SMA moves by ₹4 and the EMA by ₹6. "
            "On day 7 the jump leaves the SMA window, while the EMA still carries ₹0.75 of it."
        )
    chart = price_and_rsi(table, period, rsi_period, lesson=lesson)
    plot(chart)

    with st.expander("Daily prices and indicators", expanded=lesson and title == SPIKE):
        st.write(
            f"Moving averages start at session {period}. RSI starts at session {rsi_period + 1}. "
            "Both use the history selected above."
        )
        st.dataframe(
            table,
            column_order=[
                "close",
                strength.name,
                simple.name,
                exponential.name,
                "open",
                "high",
                "low",
                "volume",
            ],
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                "close": st.column_config.NumberColumn("Close", format="%.2f"),
                strength.name: st.column_config.NumberColumn(f"RSI {rsi_period}", format="%.2f"),
                simple.name: st.column_config.NumberColumn(f"SMA {period}", format="%.2f"),
                exponential.name: st.column_config.NumberColumn(f"EMA {period}", format="%.2f"),
            },
        )
    with st.expander("How RSI is calculated", expanded=lesson and title == RSI_DEMO):
        st.write(
            f"The first {rsi_period} changes seed both averages. Each new gain and loss then "
            f"gets a weight of 1/{rsi_period} ({100 / rsi_period:.2f}%). "
            "Losses are positive amounts. QuantLens uses 50 for a completely flat history."
        )
        st.latex(r"RSI = 100 \times \frac{\text{Avg gain}}{\text{Avg gain} + \text{Avg loss}}")
        st.dataframe(
            close.to_frame().join(steps),
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                "close": st.column_config.NumberColumn("Close", format="%.2f"),
                "change": st.column_config.NumberColumn("Change", format="%.2f"),
                "gain": st.column_config.NumberColumn("Gain", format="%.2f"),
                "loss": st.column_config.NumberColumn("Loss", format="%.2f"),
                "avg_gain": st.column_config.NumberColumn("Avg gain", format="%.4f"),
                "avg_loss": st.column_config.NumberColumn("Avg loss", format="%.4f"),
                strength.name: st.column_config.NumberColumn(f"RSI {rsi_period}", format="%.2f"),
            },
        )
        st.write("The 30 and 70 lines are reference levels. Strong trends can stay beyond them.")


def show_demo() -> None:
    st.session_state.pop(LAST_LOAD, None)
    lessons = {
        SPIKE: spike_history,
        RSI_DEMO: rsi_history,
        MACD_DEMO: macd_history,
        BOLLINGER_DEMO: bollinger_history,
        DIRECTIONAL_DEMO: directional_history,
        STOCHASTIC_DEMO: stochastic_history,
        VOLUME_DEMO: volume_history,
    }
    with st.sidebar:
        scenario = st.selectbox("Price pattern", [*SCENARIOS, *lessons])
        note(
            "Practice data",
            "Synthetic prices on weekdays. Try a walkthrough to see each calculation step by step.",
        )
    lesson = scenario in lessons
    prices = lessons[scenario]() if lesson else demo_history(scenario)
    show_prices(scenario, prices, "Offline demo · Synthetic OHLCV", lesson=lesson)


def show_nse(root: Path, config: dict[str, str | None]) -> None:
    with st.sidebar:
        picked = _lab_stock(root, config)
    if picked is not None:
        stock, loaded = picked
        if loaded is not None:
            show_prices(stock.symbol, *loaded)
        else:
            empty_view(
                f"Explore {stock.symbol}",
                "Choose a date range in the sidebar, then select Load daily prices. "
                "Change indicator periods without downloading prices again.",
            )
    else:
        empty_view(
            "Stock directory unavailable",
            "Retry the download in the sidebar or switch to Offline demo.",
        )


def _lab_stock(root, config):
    try:
        stock = stock_picker()
    except (ValueError, RuntimeError) as exc:
        st.session_state.pop(LAST_LOAD, None)
        st.error(str(exc))
        if st.button("Retry download"):
            load_stocks.clear()
            st.rerun()
        return

    # Keep the original January dates so an existing LT cache can be reused.
    yesterday = datetime.now(IST).date() - timedelta(days=1)
    start = st.date_input("From", date(2025, 1, 1), max_value=yesterday, format="DD/MM/YYYY")
    end = st.date_input("Through", date(2025, 1, 31), max_value=yesterday, format="DD/MM/YYYY")
    return stock, request_history(root, config, stock, start, end, sidebar=True)


def request_history(
    root: Path,
    config: dict[str, str | None],
    stock: Stock,
    start: date,
    end: date,
    *,
    state_key: str = LAST_LOAD,
    sidebar: bool = False,
) -> tuple[pd.DataFrame, str] | None:
    """Share cache and refresh behavior while keeping each workspace's selection separate."""
    # A period change reruns Streamlit. Reuse only the exact selection we just loaded.
    selection = (stock.instrument_key, start, end)
    saved = st.session_state.get(state_key)
    if saved and (saved[0] != selection or time() - saved[1].fetched_at >= TTL_SECONDS):
        st.session_state.pop(state_key)
        saved = None
    if not start or not end or start > end:
        st.warning("Choose a start date on or before the end date.")
        return

    st.markdown(":small[Load uses the 24-hour cache. Refresh requests new prices.]")
    load, force = (st, st) if sidebar else st.columns(2)
    clicked = load.button("Load daily prices", type="primary")
    refresh = force.button("Refresh from Upstox")
    if clicked or refresh:
        st.session_state.pop(state_key, None)
        try:
            with st.spinner("Loading daily candles…"):
                result = load_history(
                    stock.instrument_key,
                    start,
                    end,
                    db_path=root / (config.get("DATABASE_PATH") or "data/quantlens.db"),
                    access_token=config.get("UPSTOX_ACCESS_TOKEN") or "",
                    refresh=refresh,
                )
        except (UpstoxError, ValueError) as exc:
            st.error(str(exc))
            return
        except (OSError, sqlite3.Error):
            st.error(
                "Cannot access the local price cache. Check DATABASE_PATH and folder permissions."
            )
            return
        st.session_state[state_key] = (selection, result)
    elif saved:
        result = saved[1]
    else:
        return

    source = "SQLite cache" if result.cached else "Upstox API"
    fetched = datetime.fromtimestamp(result.fetched_at, IST)
    return result.prices, f"Source · {source}  |  Fetched {fetched:%d %b %Y, %H:%M:%S} IST"
