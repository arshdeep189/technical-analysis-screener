"""Local integration check. Run with python -m streamlit run scripts/preview_nse.py."""

import sqlite3
from datetime import date, datetime
from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from quantlens.data.cache import load_history
from quantlens.data.candles import IST
from quantlens.data.upstox import UpstoxError
from quantlens.ui.stock_picker import load_stocks, stock_picker


def main() -> None:
    st.set_page_config(page_title="QuantLens | NSE search")
    st.caption("QUANTLENS  /  MARKET DATA")
    st.title("NSE stock search")
    try:
        stock = stock_picker()
    except (ValueError, RuntimeError) as exc:
        st.error(str(exc))
        if st.button("Retry download"):
            load_stocks.clear()
            st.rerun()
        return

    st.divider()
    st.subheader(f"{stock.symbol} · January 2025")
    st.caption("Saved prices are reused for 24 hours. Refresh requests new data from Upstox.")
    load, force = st.columns(2)
    clicked = load.button("Load daily prices", type="primary")
    refresh = force.button("Refresh from Upstox")
    if not (clicked or refresh):
        return

    root = Path(__file__).resolve().parents[1]
    config = dotenv_values(root / ".env")
    db_path = root / (config.get("DATABASE_PATH") or "data/quantlens.db")
    try:
        with st.spinner("Loading daily candles…"):
            result = load_history(
                stock.instrument_key,
                date(2025, 1, 1),
                date(2025, 1, 31),
                db_path=db_path,
                access_token=config.get("UPSTOX_ACCESS_TOKEN") or "",
                refresh=refresh,
            )
    except (UpstoxError, ValueError) as exc:
        st.error(str(exc))
        return
    except (OSError, sqlite3.Error):
        st.error("Cannot access the local price cache. Check DATABASE_PATH and folder permissions.")
        return

    prices = result.prices
    source = "SQLite cache" if result.cached else "Upstox API"
    fetched = datetime.fromtimestamp(result.fetched_at, IST)
    st.caption(f"Source · {source}  |  Fetched {fetched:%d %b %Y, %H:%M:%S} IST")

    count, first, last = st.columns(3)
    count.metric("Trading sessions", len(prices))
    first.metric("First close", f"₹{prices['close'].iloc[0]:,.2f}")
    last.metric("Last close", f"₹{prices['close'].iloc[-1]:,.2f}")
    st.line_chart(prices["close"], y_label="Close (INR)", x_label="Trading date")
    st.dataframe(prices)


if __name__ == "__main__":
    main()
