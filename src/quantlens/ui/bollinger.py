"""Interactive Bollinger Bands and a short session-by-session replay."""

import pandas as pd
import streamlit as st

from quantlens.indicators.volatility import bollinger_details
from quantlens.visualization.bollinger import bollinger_chart

BOLLINGER_DEMO = "Bollinger Bands walkthrough"


def _explain_day(day: int) -> str:
    if day == 5:
        return "Five equal closes give zero width. With a zero denominator, %B is undefined."
    if day == 6:
        return (
            "The ₹90 close pulls the average down to ₹98. It lands on the lower band, so %B is 0."
        )
    if day < 11:
        return (
            "The close has returned to ₹100. The ₹90 close is still in the five-day window, "
            "so the bands are still ₹16 apart."
        )
    if day == 11:
        return (
            "The ₹90 close has just left the window. The five remaining closes are all ₹100, "
            "so the bands coincide and %B is undefined."
        )
    return (
        "The last five closes are ₹100, ₹100, ₹100, ₹100 and ₹110. "
        "The ₹110 close touches the upper band, so %B is 1. Rewind to day 11 to see the change."
    )


def show_bollinger(title: str, prices: pd.DataFrame, source: str, *, lesson: bool) -> None:
    """Use the current history for every control change, without a fresh request."""
    example = lesson and title == BOLLINGER_DEMO
    namespace = title if lesson else "standard"
    heading, a, b = st.columns([3, 1, 1])
    heading.subheader(title)
    period = a.number_input("SMA period", 2, 500, 5 if lesson else 20, key=f"bb_period_{namespace}")
    multiplier = b.number_input(
        "Multiplier (σ)", 0.1, 10.0, 2.0, step=0.1, format="%.1f", key=f"bb_k_{namespace}"
    )
    if example:
        day = st.slider("Show through day", 5, len(prices), len(prices), key="bb_replay")
        prices = prices.iloc[:day]
    heading.caption(
        f"{source}  ·  {len(prices)} sessions  ·  {prices.index[0]:%d %b %Y} – "
        f"{prices.index[-1]:%d %b %Y}"
    )
    details = bollinger_details(prices["close"], period, multiplier)
    table = prices[["close"]].join(details)
    last = table.iloc[-1]
    metrics = (
        ("Last close", "close", "₹{:,.2f}"),
        ("Lower", "lower", "₹{:,.2f}"),
        ("Middle", "middle", "₹{:,.2f}"),
        ("Upper", "upper", "₹{:,.2f}"),
        ("%B", "percent_b", "{:.3f}"),
        ("BandWidth", "bandwidth_pct", "{:.2f}%"),
    )
    for column, (label, name, fmt) in zip(st.columns(len(metrics)), metrics, strict=True):
        value = last[name]
        column.metric(label, fmt.format(value) if pd.notna(value) else "—")

    if len(prices) < period:
        st.info(
            f"These bands need {period} closes. Show {period - len(prices)} more sessions "
            "or shorten the period."
        )
    elif example and period == 5 and multiplier == 2.0:
        st.info(f"Day {len(prices)} · " + _explain_day(len(prices)))
    elif last["std"] == 0:
        st.info("Identical closes give zero width. %B is undefined for this window.")
    else:
        st.caption(
            f"Standard deviation ₹{last['std']:,.2f}  ·  "
            "%B locates the close between the lower (0) and upper (1) bands. "
            "BandWidth measures their separation relative to the SMA."
        )
    chart = bollinger_chart(table, period, lesson=lesson)
    st.plotly_chart(chart, config={"displayModeBar": False})
    with st.expander("How Bollinger Bands are calculated", expanded=example):
        st.write(
            f"For each full window of {period} closes, calculate the SMA and the population "
            f"standard deviation. Divide the sum of squared deviations by {period}."
        )
        st.latex(
            r"\sigma = \sqrt{\frac{\sum (P_i-M)^2}{n}} \qquad "
            r"L=M-k\sigma \qquad U=M+k\sigma"
        )
        if len(prices) >= period:
            st.write(
                f"Latest window · SMA ₹{last['middle']:,.2f} · σ ₹{last['std']:,.2f} · "
                f"Each outer band is {multiplier:g} × σ = ₹{multiplier * last['std']:,.2f} "
                "from the SMA."
            )
        st.latex(r"\%B=\frac{P-L}{U-L} \qquad \mathrm{BandWidth}(\%)=100\frac{U-L}{M}")
        labels = {
            "close": "Close",
            "middle": "SMA",
            "std": "Std dev",
            "lower": "Lower",
            "upper": "Upper",
            "percent_b": "%B",
            "bandwidth_pct": "BandWidth (%)",
        }
        config = {
            key: st.column_config.NumberColumn(
                label, format="%.3f" if key == "percent_b" else "%.2f"
            )
            for key, label in labels.items()
        }
        config["date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
        st.dataframe(table, column_order=list(labels), column_config=config)
        st.caption(
            "The window includes the current close. %B may fall below 0 or exceed 1. "
            "When the two bands coincide, %B is undefined."
        )
