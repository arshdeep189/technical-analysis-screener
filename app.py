"""Run from the project root using python -m streamlit run app.py."""

from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from quantlens.ui.analyzer import show_analyzer
from quantlens.ui.market_data import show_demo, show_nse
from quantlens.ui.screener import show_screener


def main() -> None:
    st.set_page_config(page_title="QuantLens | Daily prices", layout="wide")
    root = Path(__file__).resolve().parent
    config = dotenv_values(root / ".env")
    # Missing configuration defaults to the self-contained sample data.
    demo = (config.get("DEMO_MODE") or "true").strip().lower() != "false"

    title, switch, data = st.columns([1, 2.2, 1.2], vertical_alignment="center")
    title.title("QuantLens", anchor=False)
    workspace = switch.segmented_control(
        "Workspace",
        ["Indicator Lab", "Stock Analyzer", "Screener", "Market"],
        default="Indicator Lab",
        key="workspace",
        label_visibility="collapsed",
    )
    source = data.radio(
        "Data source",
        ["Offline demo", "NSE stocks"],
        index=0 if demo else 1,
        horizontal=True,
        label_visibility="collapsed",
    )
    if workspace in ("Screener", "Market"):
        show_screener(root, config, offline=source == "Offline demo", market=workspace == "Market")
    elif workspace == "Stock Analyzer":
        show_analyzer(root, config, offline=source == "Offline demo")
    elif source == "Offline demo":
        show_demo()
    else:
        show_nse(root, config)


if __name__ == "__main__":
    main()
