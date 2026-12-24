"""Run from the project root using python -m streamlit run app.py."""

from pathlib import Path

import streamlit as st
from dotenv import dotenv_values

from quantlens.ui.analyzer import show_analyzer
from quantlens.ui.market_data import show_demo, show_nse
from quantlens.ui.screener import show_screener
from quantlens.ui.workspace import navigation


def main() -> None:
    st.set_page_config(
        page_title="QuantLens · Technical Analysis",
        page_icon=":material/query_stats:",
        layout="wide",
    )
    root = Path(__file__).resolve().parent
    config = dotenv_values(root / ".env")
    # Missing configuration defaults to the self-contained sample data.
    demo = (config.get("DEMO_MODE") or "true").strip().lower() != "false"

    workspace, offline = navigation(demo)
    if workspace in ("Screener", "Market"):
        show_screener(root, config, offline=offline, market=workspace == "Market")
    elif workspace == "Stock Analyzer":
        show_analyzer(root, config, offline=offline)
    elif offline:
        show_demo()
    else:
        show_nse(root, config)


if __name__ == "__main__":
    main()
