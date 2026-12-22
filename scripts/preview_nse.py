"""Local integration check. Run with python -m streamlit run scripts/preview_nse.py."""

from datetime import date
from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from quantlens.data.upstox import UpstoxError, fetch_daily_candles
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
    st.caption("Search uses the public directory. Loading prices makes one Upstox API request.")
    if not st.button("Load daily prices", type="primary"):
        return

    # Read credentials only for the explicit live check, never for the public picker.
    env_file = Path(__file__).resolve().parents[1] / ".env"
    token = dotenv_values(env_file).get("UPSTOX_ACCESS_TOKEN") or ""
    try:
        with st.spinner("Fetching daily candles…"):
            prices = fetch_daily_candles(
                stock.instrument_key, date(2025, 1, 1), date(2025, 1, 31), access_token=token
            )
    except (UpstoxError, ValueError) as exc:
        st.error(str(exc))
        return

    count, first, last = st.columns(3)
    count.metric("Trading sessions", len(prices))
    first.metric("First close", f"₹{prices['close'].iloc[0]:,.2f}")
    last.metric("Last close", f"₹{prices['close'].iloc[-1]:,.2f}")
    st.line_chart(prices["close"], y_label="Close (INR)", x_label="Trading date")
    st.dataframe(prices)


if __name__ == "__main__":
    main()
