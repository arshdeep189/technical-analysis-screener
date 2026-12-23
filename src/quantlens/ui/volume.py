"""Replay a flat close and a falling close with the same relative volume."""

import pandas as pd
import streamlit as st

from quantlens.indicators.volume import volume_details
from quantlens.visualization.volume import volume_chart

VOLUME_DEMO = "Volume walkthrough"


def _explain(day: int) -> str:
    return {
        1: "OBV starts at 1,000 shares. There is no prior close to compare yet.",
        2: "The close rises from ₹100 to ₹102. Add 1,200 shares to get OBV of 2,200.",
        3: "The close falls to ₹101. Subtract 800 shares. The first RVOL will appear tomorrow.",
        4: (
            "Volume is 3× the prior average, yet OBV stays at 1,400. "
            "The close is still ₹101, so today's 3,000 shares contribute zero to OBV."
        ),
        5: "Day 4's 3,000 shares now enter the average. Today's 2,000 shares give 1.20× RVOL.",
        6: "Volume is below its prior average. The lower close subtracts 1,000 shares from OBV.",
        7: (
            "Just like day 4, volume is 3× the prior average. This time the close fell, "
            "so OBV drops from 2,400 to −3,600. Rewind to day 4 to compare."
        ),
    }[day]


def show_volume(title: str, prices: pd.DataFrame, source: str, *, lesson: bool) -> None:
    """Calculate from already loaded sessions when the user changes the lookback."""
    example = lesson and title == VOLUME_DEMO
    namespace = title if lesson else "standard"
    heading, control = st.columns([4, 1])
    heading.subheader(title)
    n = control.number_input(
        "Prior sessions for RVOL", 2, 500, 3 if lesson else 20, key=f"rvol_{namespace}"
    )
    if example:
        day = st.slider("Show through day", 1, len(prices), len(prices), key="volume_replay")
        prices = prices.iloc[:day]
    size = len(prices)
    heading.caption(
        f"{source}  ·  {size} sessions  ·  {prices.index[0]:%d %b %Y} – {prices.index[-1]:%d %b %Y}"
    )
    table = prices.join(volume_details(prices["close"], prices["volume"], n))
    last = table.iloc[-1]
    metrics = (
        ("Last close", "close", "₹{:,.2f}"),
        ("Volume", "volume", "{:,.0f}"),
        ("OBV", "obv", "{:,.0f}"),
        (f"Prior {n} mean", "avg_volume", "{:,.2f}"),
        ("RVOL", "rvol", "{:.2f}×"),
    )
    for slot, (label, key, fmt) in zip(st.columns(len(metrics)), metrics, strict=True):
        slot.metric(label, fmt.format(last[key]) if pd.notna(last[key]) else "—")

    if example and n == 3:
        st.info(f"Day {size} · " + _explain(size))
    if size <= n:
        st.caption(
            f"RVOL ({n}) needs {n + 1} sessions. Show {n + 1 - size} more "
            "or reduce the period. OBV is already available."
        )
    elif last["avg_volume"] == 0:
        st.info("The prior average is zero. RVOL is undefined for this session.")
    st.caption(
        "Volume bars use the change from the previous close. Green adds to OBV, "
        "red subtracts and grey marks the first session or an unchanged close."
    )
    fig = volume_chart(table, n, lesson=lesson)
    st.plotly_chart(fig, config={"displayModeBar": False})
    with st.expander("How OBV and RVOL are calculated", expanded=example):
        st.write(
            "Start OBV at the first volume. Add the full volume on a higher close, "
            "subtract it on a lower close and keep OBV unchanged on a flat close. "
            "Changing the first date can shift the level of the entire line."
        )
        st.latex(r"RVOL_t = \frac{V_t}{(V_{t-1}+\cdots+V_{t-n})/n}")
        if pd.notna(last["rvol"]):
            st.write(
                f"Latest RVOL = {last['volume']:,.0f} ÷ {last['avg_volume']:,.2f} "
                f"= {last['rvol']:.2f}×. Today's volume enters the average next session."
            )
        labels = {
            "close": ("Close", "%.2f"),
            "change": ("Change", "%.2f"),
            "volume": ("Volume", "%.0f"),
            "signed_volume": ("Signed volume", "%.0f"),
            "obv": ("OBV", "%.0f"),
            "avg_volume": ("Prior mean", "%.2f"),
            "rvol": ("RVOL", "%.2f×"),
        }
        config = {
            key: st.column_config.NumberColumn(label, format=fmt)
            for key, (label, fmt) in labels.items()
        }
        config["date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
        st.dataframe(table[list(labels)], column_config=config)
        st.caption("A high RVOL can occur on rising, falling and unchanged closes.")
