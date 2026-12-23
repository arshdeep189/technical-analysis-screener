"""Inspect one gap, replay a reversal and distinguish trend strength from direction."""

import pandas as pd
import streamlit as st

from quantlens.indicators.directional import directional_details
from quantlens.visualization.directional import directional_chart

DIRECTIONAL_DEMO = "ATR & ADX walkthrough"


def _lesson_note(day: int) -> str:
    if day < 4:
        return "Day 1 has no prior close. We get the first three True Ranges by day 4."
    if day == 4:
        return (
            "The previous close was ₹104. Today’s low is ₹109 and the high is ₹112. "
            "The intraday range is ₹3, but True Range is ₹8. The first ATR is (4 + 3 + 8) / 3 = ₹5."
        )
    if day == 5:
        return "True Range falls to ₹3. Wilder’s update gives ATR = (2 × 5 + 3) / 3 = ₹4.33."
    if day == 6:
        return (
            "−DI has crossed above +DI. The first ADX averages three DX values "
            "(100, 50 and 14.29) to give 54.76."
        )
    if day == 7:
        return (
            "−DI still leads, while ADX has eased to 52.45. "
            "Watch the close and the purple line over the next three sessions."
        )
    return (
        "Since day 7, the close has fallen while ADX has risen. "
        "−DI is above +DI, so the stronger directional movement is downward."
    )


def _table(data: pd.DataFrame, labels: dict[str, str]) -> None:
    config = {
        key: st.column_config.NumberColumn(label, format="%.2f") for key, label in labels.items()
    }
    config["date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
    st.dataframe(data[list(labels)], column_config=config)


def show_directional(title: str, prices: pd.DataFrame, source: str, *, lesson: bool) -> None:
    """Calculate all three panels from the OHLC data already loaded by the app."""
    example = lesson and title == DIRECTIONAL_DEMO
    namespace = title if lesson else "standard"
    heading, control = st.columns([4, 1])
    heading.subheader(title)
    n = control.number_input(
        "Wilder period", 2, 500, 3 if lesson else 14, key=f"directional_{namespace}"
    )
    if example:
        day = st.slider("Show through day", 2, len(prices), len(prices), key="directional_replay")
        prices = prices.iloc[:day]
    size = len(prices)
    heading.caption(
        f"{source}  ·  {size} sessions  ·  {prices.index[0]:%d %b %Y} – {prices.index[-1]:%d %b %Y}"
    )
    details = directional_details(prices["high"], prices["low"], prices["close"], n)
    table = prices[["open", "high", "low", "close"]].join(details)
    table["previous"] = prices["close"].shift(1)
    last = table.iloc[-1]
    metrics = (
        ("Last close", "close"),
        ("True Range", "tr"),
        (f"ATR {n}", "atr"),
        ("+DI", "plus_di"),
        ("−DI", "minus_di"),
        (f"ADX {n}", "adx"),
    )
    for column, (label, key) in zip(st.columns(len(metrics)), metrics, strict=True):
        value = last[key]
        prefix = "₹" if key in ("close", "tr", "atr") else ""
        column.metric(label, f"{prefix}{value:,.2f}" if pd.notna(value) else "—")

    if example and n == 3:
        st.info(f"Day {size} · " + _lesson_note(size))
    if size < 2 * n:
        st.caption(
            f"ATR and both DI lines need {n + 1} sessions. ADX needs {2 * n} sessions. "
            f"Show {2 * n - size} more for ADX or shorten the period."
        )
    elif not example or n != 3:
        st.caption(
            "ATR measures volatility in rupees. Compare +DI and −DI for direction. "
            "The purple ADX line measures strength on a 0–100 scale."
        )
    fig = directional_chart(table, n, lesson=lesson)
    st.plotly_chart(fig, config={"displayModeBar": False})
    with st.expander("True Range and ATR", expanded=example):
        st.latex(r"TR_t = \max(H_t-L_t,\ |H_t-C_{t-1}|,\ |L_t-C_{t-1}|)")
        if size >= 2:
            spread = last["high"] - last["low"]
            high_gap = abs(last["high"] - last["previous"])
            low_gap = abs(last["low"] - last["previous"])
            st.write(
                f"Latest True Range = max({spread:,.2f}, {high_gap:,.2f}, {low_gap:,.2f}) "
                f"= ₹{last['tr']:,.2f}."
            )
        st.write(
            f"Average the first {n} ranges to start ATR on session {n + 1}. "
            f"Each new range then receives a weight of 1/{n}."
        )
        _table(
            table,
            {
                "previous": "Prior close",
                "high": "High",
                "low": "Low",
                "close": "Close",
                "tr": "True Range",
                "atr": f"ATR {n}",
            },
        )
    with st.expander("Directional movement and ADX", expanded=example):
        st.write(
            "Compare the increase in the high with the decrease in the low. Only the larger "
            "positive move counts. Ties and inside days give zero movement on both sides."
        )
        st.write(
            f"Sum the first {n - 1} observations of each series, then subtract "
            f"1/{n} of the previous total and add the latest observation. "
            "Each DI is 100 times its smoothed DM total divided by the smoothed TR total."
        )
        st.latex(r"DX = 100\,\frac{|DI^{+}-DI^{-}|}{DI^{+}+DI^{-}}")
        st.write(
            f"The first ADX is the mean of {n} DX scores on session {2 * n}. "
            "Later readings use Wilder’s smoothing. A flat history scores zero after warm-up."
        )
        _table(
            table,
            {
                "plus_dm": "+DM",
                "minus_dm": "−DM",
                "tr_sum": "Smoothed TR",
                "plus_sum": "Smoothed +DM",
                "minus_sum": "Smoothed −DM",
                "plus_di": "+DI",
                "minus_di": "−DI",
                "dx": "DX",
                "adx": f"ADX {n}",
            },
        )
