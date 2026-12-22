"""Run from the project root using python -m streamlit run app.py."""

from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from quantlens.ui.market_data import show_demo, show_nse


def main() -> None:
    st.set_page_config(page_title="QuantLens | Daily prices", layout="wide")
    root = Path(__file__).resolve().parent
    config = dotenv_values(root / ".env")
    # Missing configuration defaults to the self-contained sample data.
    demo = (config.get("DEMO_MODE") or "true").strip().lower() != "false"

    st.title("QuantLens")
    source = st.radio(
        "Data source", ["Offline demo", "NSE stocks"], index=0 if demo else 1, horizontal=True
    )
    if source == "Offline demo":
        show_demo()
    else:
        show_nse(root, config)


if __name__ == "__main__":
    main()
