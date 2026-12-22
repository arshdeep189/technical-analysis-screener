"""Keep the original NSE-only preview available for focused integration tests."""

from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from quantlens.ui.market_data import show_nse

if __name__ == "__main__":
    st.set_page_config(page_title="QuantLens | NSE search")
    st.title("NSE stock search")
    root = Path(__file__).resolve().parents[1]
    show_nse(root, dotenv_values(root / ".env"))
