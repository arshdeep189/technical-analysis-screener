"""Interactive MACD controls and a per-session calculation table."""

import pandas as pd
import streamlit as st

from quantlens.indicators.macd import macd_details
from quantlens.visualization.macd import macd_chart

MACD_DEMO = "MACD walkthrough"


def show_macd(title: str, prices: pd.DataFrame, source: str, *, lesson: bool) -> None:
    """Recalculate from the prices already in memory when any period changes."""
    example = lesson and title == MACD_DEMO
    defaults = (3, 5, 3) if lesson else (12, 26, 9)
    namespace = title if lesson else "standard"

    heading, a, b, c = st.columns([3, 1, 1, 1])
    heading.subheader(title)
    heading.caption(
        f"{source}  ·  {len(prices)} sessions  ·  {prices.index[0]:%d %b %Y} – "
        f"{prices.index[-1]:%d %b %Y}"
    )
    fast = a.number_input("Fast EMA", 2, 500, defaults[0], key=f"macd_fast_{namespace}")
    slow = b.number_input("Slow EMA", 2, 500, defaults[1], key=f"macd_slow_{namespace}")
    signal = c.number_input("Signal EMA", 2, 500, defaults[2], key=f"macd_signal_{namespace}")
    if fast >= slow:
        st.warning("Choose a fast EMA period smaller than the slow EMA period.")
        return

    details = macd_details(prices["close"], fast, slow, signal)
    table = prices[["close"]].join(details)
    last = table.iloc[-1]
    required = slow + signal - 1
    columns = st.columns(4)
    columns[0].metric("Last close", f"₹{last['close']:,.2f}")
    for column, name, label in zip(
        columns[1:], ("macd", "signal", "histogram"), ("MACD", "Signal", "Histogram"), strict=True
    ):
        value = last[name]
        column.metric(label, f"{value:,.2f}" if pd.notna(value) else "—")

    if len(prices) < required:
        st.info(
            f"MACD ({fast}, {slow}, {signal}) needs {required} closes. "
            f"Load {required - len(prices)} more sessions or shorten the periods."
        )
    elif example and (fast, slow, signal) == defaults:
        st.info(
            "Day 9 · MACD is 1.50 and the signal is 2.00. Both are positive. "
            "The histogram changed from +0.50 to −0.50."
        )
    else:
        st.write(
            "The zero line compares the two price EMAs. Each bar compares MACD with its signal."
        )

    chart = macd_chart(table, fast, slow, signal, lesson=lesson)
    st.plotly_chart(chart, config={"displayModeBar": False})
    with st.expander("How MACD is calculated", expanded=example):
        st.write(
            f"Session {slow} gives the first fast minus slow EMA gap. "
            f"The mean of the first {signal} gaps seeds the signal on session {required}. "
            "The complete output starts there. All three values use the same price units."
        )
        st.latex(
            r"M_t = EMA_{f}(P)_t - EMA_{s}(P)_t \qquad "
            r"S_t = EMA_{k}(M)_t \qquad H_t = M_t-S_t"
        )
        labels = {
            "close": "Close",
            "fast_ema": f"Fast EMA {fast}",
            "slow_ema": f"Slow EMA {slow}",
            "spread": "EMA gap",
            "macd": "MACD",
            "signal": "Signal",
            "histogram": "Histogram",
        }
        config = {
            key: st.column_config.NumberColumn(value, format="%.2f")
            for key, value in labels.items()
        }
        config["date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
        st.dataframe(table, column_config=config)
        st.write(
            "The two EMA seeds end on the same session. The fast seed uses only the "
            f"last {fast} closes of that first {slow}-session window. "
            "Earlier values are unavailable. Calculations use full precision."
        )
