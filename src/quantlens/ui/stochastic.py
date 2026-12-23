"""Replay closing prices inside a rolling high–low range."""

import pandas as pd
import streamlit as st

from quantlens.indicators.stochastic import stochastic_details
from quantlens.visualization.stochastic import stochastic_chart

STOCHASTIC_DEMO = "Stochastic walkthrough"


def _explain(day: int) -> str:
    return {
        3: "The close of ₹110 is halfway between ₹100 and ₹120. Raw %K is 50.",
        4: (
            "The close is still ₹110. Day 1’s ₹120 high has left the window, so ₹110 is now "
            "the highest high. Raw %K jumps from 50 to 100."
        ),
        5: (
            "The last two raw readings are 100 and 40. Slow %K is 70. "
            "Averaging the two slow readings, 75 and 70, gives the first %D of 72.50."
        ),
        6: "The close is ₹1 above the ₹100 low of a ₹10 range. Raw %K is 10.",
        7: "The stock closes at the range low. Raw %K is 0, slow %K is 5 and %D is 15.",
        8: (
            "Slow %K was below %D on day 7. Today it moves above %D, from 5 versus 15 "
            "to 40 versus 22.50. This is a crossover."
        ),
        9: (
            "Slow %K is still above %D. The crossover happened on day 8. "
            "Rewind to days 3 and 4 to see the same close produce two different raw readings."
        ),
    }[day]


def show_stochastic(title: str, prices: pd.DataFrame, source: str, *, lesson: bool) -> None:
    """Recalculate the oscillator from the already loaded OHLC history."""
    example = lesson and title == STOCHASTIC_DEMO
    namespace = title if lesson else "standard"
    heading, a, b, c = st.columns([3, 1, 1, 1])
    heading.subheader(title)
    n = a.number_input("Lookback", 2, 500, 3 if lesson else 14, key=f"stoch_n_{namespace}")
    k = b.number_input("%K smoothing", 1, 500, 2 if lesson else 3, key=f"stoch_k_{namespace}")
    d = c.number_input("%D period", 1, 500, 2 if lesson else 3, key=f"stoch_d_{namespace}")
    if example:
        day = st.slider("Show through day", 3, len(prices), len(prices), key="stoch_replay")
        prices = prices.iloc[:day]
    size = len(prices)
    heading.caption(
        f"{source}  ·  {size} sessions  ·  {prices.index[0]:%d %b %Y} – {prices.index[-1]:%d %b %Y}"
    )
    details = stochastic_details(prices["high"], prices["low"], prices["close"], n, k, d)
    table = prices[["open", "high", "low", "close"]].join(details)
    last = table.iloc[-1]
    metrics = (
        ("Last close", "close"),
        ("Lowest low", "lowest_low"),
        ("Highest high", "highest_high"),
        ("Raw %K", "raw_k"),
        ("Slow %K", "slow_k"),
        ("%D", "slow_d"),
    )
    for column, (label, key) in zip(st.columns(len(metrics)), metrics, strict=True):
        value = last[key]
        prefix = "₹" if key in ("close", "lowest_low", "highest_high") else ""
        column.metric(label, f"{prefix}{value:,.2f}" if pd.notna(value) else "—")

    required = n + k + d - 2
    if example and (n, k, d) == (3, 2, 2):
        st.info(f"Day {size} · " + _explain(size))
    elif size >= n and last["highest_high"] == last["lowest_low"]:
        st.info(
            "The entire window has one price. Raw %K is set to 0 for TA-Lib compatibility. "
            "This zero has no directional meaning."
        )
    if size < required:
        st.caption(
            f"Raw %K needs {n} sessions, slow %K needs {n + k - 1} and %D needs {required}. "
            f"Show {required - size} more sessions for the complete pair or reduce the periods."
        )
    if size >= n:
        st.caption(
            f"The blue box spans the last {n} sessions from the lowest low to the highest high. "
            "The dotted levels at 20 and 80 are reference points."
        )
    chart = stochastic_chart(table, n, show_raw=lesson and k > 1, lesson=lesson)
    st.plotly_chart(chart, config={"displayModeBar": False})

    with st.expander("How the Stochastic Oscillator is calculated", expanded=example):
        st.latex(r"\mathrm{Raw}\ \%K=100\,\frac{C-L_n}{H_n-L_n}")
        if size >= n:
            lo, hi = last["lowest_low"], last["highest_high"]
            if hi > lo:
                st.write(
                    f"Latest raw %K = 100 × ({last['close']:,.2f} − {lo:,.2f}) / "
                    f"({hi:,.2f} − {lo:,.2f}) = {last['raw_k']:.2f}"
                )
        st.write(
            f"Use the last {n} highs and lows, including the current candle. "
            f"Slow %K is the {k}-session SMA of raw %K. "
            f"%D is the {d}-session SMA of slow %K. A smoothing period of 1 passes values through."
        )
        labels = {
            "high": "High",
            "low": "Low",
            "close": "Close",
            "lowest_low": "Lowest low",
            "highest_high": "Highest high",
            "raw_k": "Raw %K",
            "slow_k": "Slow %K",
            "slow_d": "%D",
        }
        config = {
            key: st.column_config.NumberColumn(label, format="%.2f")
            for key, label in labels.items()
        }
        config["date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
        st.dataframe(table[list(labels)], column_config=config)
        st.caption(
            "The table shows each value as soon as it is available. The screener function "
            "returns the two lines together once %D is ready."
        )
