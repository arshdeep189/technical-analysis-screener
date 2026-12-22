"""A reusable Streamlit selector backed by the Upstox instrument directory."""

import streamlit as st

from quantlens.data.nse import Stock, fetch_stocks


@st.cache_data(ttl=6 * 60 * 60, show_spinner="Loading NSE stocks…")
def load_stocks() -> dict[str, Stock]:
    return fetch_stocks()


def stock_picker() -> Stock:
    """Search the displayed symbol and name, then return the corresponding stock."""
    stocks = load_stocks()
    symbols = list(stocks)
    symbol = st.selectbox(
        "NSE stock",
        options=symbols,
        index=symbols.index("TCS") if "TCS" in stocks else 0,
        format_func=lambda ticker: f"{ticker} — {stocks[ticker].name}",
        help="Click the field and type a ticker or part of the company name.",
    )
    st.caption(f"{len(stocks):,} stocks available  ·  {stocks[symbol].instrument_key}")
    return stocks[symbol]
