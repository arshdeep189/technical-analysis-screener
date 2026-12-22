"""Choose a data source first. Both paths share one OHLCV display."""

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from quantlens.data.cache import load_history
from quantlens.data.candles import IST
from quantlens.data.demo import SCENARIOS, demo_history
from quantlens.data.upstox import UpstoxError
from quantlens.ui.stock_picker import load_stocks, stock_picker


def show_prices(title: str, prices: pd.DataFrame, source: str) -> None:
    st.subheader(title)
    st.caption(f"{source}  ·  {prices.index[0]:%d %b %Y} – {prices.index[-1]:%d %b %Y}")
    count, first, last = st.columns(3)
    count.metric("Sessions", len(prices))
    first.metric("First close", f"₹{prices['close'].iloc[0]:,.2f}")
    last.metric("Last close", f"₹{prices['close'].iloc[-1]:,.2f}")
    # Fit the axis to this series so the small moves in the sideways example are visible.
    st.vega_lite_chart(
        prices[["close"]].reset_index(),
        {
            "width": "container",
            "height": 300,
            "mark": {"type": "line", "point": len(prices) == 1},
            "encoding": {
                "x": {"field": "date", "type": "temporal", "title": None},
                "y": {
                    "field": "close",
                    "type": "quantitative",
                    "title": "Close (INR)",
                    "scale": {"zero": False},
                },
                "tooltip": [
                    {"field": "date", "type": "temporal", "format": "%d %b %Y", "title": "Date"},
                    {"field": "close", "type": "quantitative", "format": ",.2f", "title": "INR"},
                ],
            },
        },
    )
    with st.expander("Daily OHLCV data"):
        st.dataframe(
            prices,
            column_config={"date": st.column_config.DateColumn("Date", format="DD MMM YYYY")},
        )


def show_demo() -> None:
    st.info("Synthetic prices for practice. Dates are weekdays and may include market holidays.")
    scenario = st.selectbox("Price pattern", list(SCENARIOS))
    show_prices(scenario, demo_history(scenario), "Offline demo · Synthetic OHLCV")


def show_nse(root: Path, config: dict[str, str | None]) -> None:
    try:
        stock = stock_picker()
    except (ValueError, RuntimeError) as exc:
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
    if not start or not end or start > end:
        st.warning("Choose a start date on or before the end date.")
        return

    st.caption("Load reuses saved prices for 24 hours. Refresh always requests new prices.")
    load, force = st.columns(2)
    clicked = load.button("Load daily prices", type="primary")
    refresh = force.button("Refresh from Upstox")
    if not (clicked or refresh):
        return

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
        st.error("Cannot access the local price cache. Check DATABASE_PATH and folder permissions.")
        return

    source = "SQLite cache" if result.cached else "Upstox API"
    fetched = datetime.fromtimestamp(result.fetched_at, IST)
    show_prices(
        stock.symbol,
        result.prices,
        f"Source · {source}  |  Fetched {fetched:%d %b %Y, %H:%M:%S} IST",
    )
