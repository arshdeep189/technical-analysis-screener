"""Choose a data source first. Both paths share one OHLCV display."""

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from time import time

import pandas as pd
import streamlit as st

from quantlens.data.cache import TTL_SECONDS, load_history
from quantlens.data.candles import IST
from quantlens.data.demo import SCENARIOS, demo_history, spike_history
from quantlens.data.upstox import UpstoxError
from quantlens.indicators.trend import ema, sma
from quantlens.ui.stock_picker import load_stocks, stock_picker
from quantlens.visualization.moving_averages import moving_average_chart

SPIKE = "One-day spike"
LAST_LOAD = "quantlens_loaded_nse"


def show_prices(title: str, prices: pd.DataFrame, source: str, *, lesson: bool = False) -> None:
    label, controls = st.columns([3, 1])
    label.subheader(title)
    label.caption(f"{source}  ·  {prices.index[0]:%d %b %Y} – {prices.index[-1]:%d %b %Y}")
    period = controls.number_input(
        "Period (sessions)",
        min_value=2,
        max_value=500,
        value=3 if lesson else 20,
        step=1,
        key="spike_period" if lesson else "trend_period",
    )

    close = prices["close"]
    simple = sma(close, period)
    exponential = ema(close, period)
    table = prices.join([simple, exponential])
    count, last, simple_metric, exp_metric = st.columns(4)
    count.metric("Sessions", len(prices))
    last.metric("Last close", f"₹{close.iloc[-1]:,.2f}")
    ready = len(prices) >= period
    simple_metric.metric(f"SMA {period}", f"₹{simple.iloc[-1]:,.2f}" if ready else "—")
    exp_metric.metric(f"EMA {period}", f"₹{exponential.iloc[-1]:,.2f}" if ready else "—")

    if not ready:
        st.info(f"Need {period - len(prices)} more sessions. Shorten the period or load more data.")
    elif lesson and period == 3:
        st.info(
            "On day 4 the close jumps to ₹112. The SMA moves by ₹4 and the EMA by ₹6. "
            "On day 7 the jump leaves the SMA window, while the EMA still carries ₹0.75 of it."
        )
    chart = moving_average_chart(table, period)
    if lesson:
        chart.update_xaxes(
            tickmode="array",
            tickvals=table.index.strftime("%d %b %Y").tolist(),
            ticktext=[f"Day {number}" for number in range(1, len(table) + 1)],
        )
    st.plotly_chart(chart, config={"displayModeBar": False})

    with st.expander("Daily prices and averages", expanded=lesson):
        st.write(
            f"Both averages first appear at session {period}, counting from the first date shown."
        )
        st.dataframe(
            table,
            column_order=["close", simple.name, exponential.name, "open", "high", "low", "volume"],
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                "close": st.column_config.NumberColumn("Close", format="%.2f"),
                simple.name: st.column_config.NumberColumn(f"SMA {period}", format="%.2f"),
                exponential.name: st.column_config.NumberColumn(f"EMA {period}", format="%.2f"),
            },
        )


def show_demo() -> None:
    st.session_state.pop(LAST_LOAD, None)
    st.info("Synthetic prices for practice. Dates are weekdays and may include market holidays.")
    scenario = st.selectbox("Price pattern", [*SCENARIOS, SPIKE])
    lesson = scenario == SPIKE
    prices = spike_history() if lesson else demo_history(scenario)
    show_prices(scenario, prices, "Offline demo · Synthetic OHLCV", lesson=lesson)


def show_nse(root: Path, config: dict[str, str | None]) -> None:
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
    left, right = st.columns(2)
    start = left.date_input("From", date(2025, 1, 1), max_value=yesterday)
    end = right.date_input("Through", date(2025, 1, 31), max_value=yesterday)
    # A period change reruns Streamlit. Reuse only the exact selection we just loaded.
    selection = (stock.instrument_key, start, end)
    saved = st.session_state.get(LAST_LOAD)
    if saved and (saved[0] != selection or time() - saved[1].fetched_at >= TTL_SECONDS):
        st.session_state.pop(LAST_LOAD)
        saved = None
    if not start or not end or start > end:
        st.warning("Choose a start date on or before the end date.")
        return

    st.caption("Load reuses saved prices for 24 hours. Refresh always requests new prices.")
    load, force = st.columns(2)
    clicked = load.button("Load daily prices", type="primary")
    refresh = force.button("Refresh from Upstox")
    if clicked or refresh:
        st.session_state.pop(LAST_LOAD, None)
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
        st.session_state[LAST_LOAD] = (selection, result)
    elif saved:
        result = saved[1]
    else:
        return

    source = "SQLite cache" if result.cached else "Upstox API"
    fetched = datetime.fromtimestamp(result.fetched_at, IST)
    show_prices(
        stock.symbol,
        result.prices,
        f"Source · {source}  |  Fetched {fetched:%d %b %Y, %H:%M:%S} IST",
    )
