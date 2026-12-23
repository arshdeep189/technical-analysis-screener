"""The latest two sessions for all ten indicators, plus a full-precision download."""

import pandas as pd
import streamlit as st

from quantlens.indicators.engine import GROUPS, build_indicator_table

# First session on which the entire group can appear with the displayed settings.
FIRST_SESSION = {
    "sma_20": 20,
    "ema_20": 20,
    "rsi_14": 15,
    "macd": 34,
    "bb_upper": 20,
    "atr_14": 15,
    "adx_14": 28,
    "slow_k": 18,
    "obv": 1,
    "rvol_20": 21,
}
FORMATS = {
    "sma_20": "₹{:,.2f}",
    "ema_20": "₹{:,.2f}",
    "atr_14": "₹{:,.2f}",
    "obv": "{:,.0f}",
    "rvol_20": "{:,.2f}×",
}
PARTS = {
    "macd": "Line / Signal / Histogram",
    "bb_upper": "Upper / Middle / Lower",
    "adx_14": "ADX / +DI / −DI",
    "slow_k": "Slow %K / %D",
}


def _display(row, columns):
    if row is None or any(pd.isna(row[key]) for key in columns):
        return "—"
    return " / ".join(FORMATS.get(key, "{:,.2f}").format(row[key]) for key in columns)


def overview_rows(table: pd.DataFrame) -> pd.DataFrame:
    """Identify unavailable groups without filling missing historical rows."""
    latest = table.iloc[-1]
    previous = table.iloc[-2] if len(table) > 1 else None
    rows = []
    for name, columns in GROUPS.items():
        key = columns[0]
        current = _display(latest, columns)
        remaining = FIRST_SESSION[key] - len(table)
        if current != "—":
            status = "Ready"
        elif remaining > 0:
            status = f"Needs {remaining} more"
        elif key == "rvol_20" and latest["avg_volume_20"] == 0:
            status = "Zero prior mean"
        else:
            status = "Unavailable"
        rows.append(
            {
                "Indicator": name,
                "Reading": PARTS.get(key, "Value"),
                "Latest": current,
                "Previous": _display(previous, columns),
                "Status": status,
            }
        )
    return pd.DataFrame(rows)


def history_csv(prices: pd.DataFrame, table: pd.DataFrame) -> bytes:
    """Export only displayed OHLCV fields and calculated values, with dates in ISO order."""
    history = prices[["open", "high", "low", "close", "volume"]].join(table)
    return history.to_csv(index_label="date", date_format="%Y-%m-%d").encode("utf-8")


def show_overview(title: str, prices: pd.DataFrame, source: str) -> None:
    st.subheader(f"{title} · All indicators")
    st.caption(
        f"{source}  ·  Standard settings for every indicator, independent of lesson controls."
    )
    table = build_indicator_table(prices)
    rows = overview_rows(table)
    ready = int(rows["Status"].eq("Ready").sum())
    a, b, c, d = st.columns(4)
    a.metric("Latest session", prices.index[-1].strftime("%d %b %Y"))
    b.metric("Last close", f"₹{prices['close'].iloc[-1]:,.2f}")
    c.metric("Sessions", f"{len(prices):,}")
    d.metric("Indicators ready", f"{ready} / {len(rows)}")
    if len(prices) < 34:
        st.info(
            f"Show {34 - len(prices)} more sessions to reach the first complete MACD reading. "
            "Other indicators appear as soon as their histories are long enough."
        )
    elif ready < len(rows):
        st.info("Some values are undefined. Check the status column before using this snapshot.")
    st.dataframe(rows, hide_index=True, height=395)
    st.caption(
        "Latest and previous refer to consecutive trading sessions. Displayed values are rounded. "
        "A dash marks a missing reading. The CSV includes every session and unrounded values."
    )
    st.download_button(
        "Download indicator history",
        data=history_csv(prices, table),
        file_name=f"QuantLens-{title.replace(' ', '-')}-{prices.index[-1]:%Y-%m-%d}.csv",
        mime="text/csv",
    )
