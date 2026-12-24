"""Streamlit entry point for the public portfolio demo. Synthetic or visitor-supplied prices."""

from pathlib import Path

import streamlit as st

from quantlens.data.demo import demo_history
from quantlens.data.uploads import read_prices
from quantlens.screening.rules import snapshot
from quantlens.screening.universe import Batch
from quantlens.ui.analyzer import show_analyzer
from quantlens.ui.market_data import show_demo, show_prices
from quantlens.ui.screener import show_screener
from quantlens.ui.workspace import navigation


def main() -> None:
    st.set_page_config(
        page_title="QuantLens · Technical Analysis Demo",
        page_icon=":material/query_stats:",
        layout="wide",
    )
    root = Path(__file__).resolve().parents[1]
    workspace, synthetic = navigation(demo=True, demo_only=True)
    if not synthetic:
        with st.sidebar:
            file = st.file_uploader("Daily prices · INR", type=["csv"], max_upload_size=2)
            st.caption("Upload only data you can share with this server. No personal details.")
            st.caption("UTF-8 · 2 MB · 20,000 rows · up to 50 symbols")
            example = "".join(
                demo_history(pattern)
                .assign(symbol=symbol)
                .to_csv(index_label="date", header=i == 0, date_format="%Y-%m-%d")
                for i, (pattern, symbol) in enumerate([("Uptrend", "RISE"), ("Sideways", "FLAT")])
            )
            st.download_button("Sample CSV", example, "synthetic.csv", "text/csv")
        if file is None:
            st.subheader("Analyze daily prices")
            st.write("Choose a CSV in the sidebar or download the two-stock sample to try it.")
            st.code("date,open,high,low,close,volume,symbol\n2025-01-02,99,102,98,101,15000,RISE")
            st.caption(
                "Symbol is optional for one stock. Include at least two dates per symbol. "
                "Use 253 or more sessions for longer indicators and prior-year highs."
            )
            return
        try:
            data = read_prices(file.getvalue())
        except ValueError as exc:
            st.error(str(exc))
            return
        st.sidebar.caption(f"Uploaded · {len(data)} symbols · {sum(map(len, data.values()))} rows")
        if workspace in ("Indicator Lab", "Stock Analyzer"):
            symbol = st.sidebar.selectbox("Uploaded symbol", list(data), key="csv_symbol")
            args = (symbol, data[symbol], "Uploaded CSV · INR")
            if workspace == "Indicator Lab":
                show_prices(*args)
            else:
                show_analyzer(root, {}, offline=True, uploaded=args)
        else:
            batch = Batch(tables={key: snapshot(df) for key, df in data.items()})
            show_screener(root, {}, offline=True, market=workspace == "Market", uploaded=batch)
        return
    # Enforce offline mode at the call site, independent of saved widget state.
    if workspace == "Indicator Lab":
        show_demo()
    elif workspace == "Stock Analyzer":
        show_analyzer(root, {}, offline=True)
    elif workspace in ("Screener", "Market"):
        show_screener(root, {}, offline=True, market=workspace == "Market")


if __name__ == "__main__":
    main()
