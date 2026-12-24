"""Shared navigation, compact session summaries and chart presentation."""

from base64 import b64encode
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

WORKSPACES = {
    "Indicator Lab": "Explore how technical indicators respond to daily prices.",
    "Stock Analyzer": "Inspect candlesticks, volume and indicators over a selected period.",
    "Screener": "Filter a watchlist using the latest available trading session.",
    "Market": "Measure participation across the full selection, before screening.",
}
# Keep the brand artwork local. No font service, external image or script is required.
COLORS = {"mint": "#47DEB6", "purple": "#B495FF", "blue": "#68A8FF", "gold": "#FFBA62"}


def _light_theme():
    # On initial load the browser can briefly report its OS theme instead of the app base.
    return st.session_state.get("ql_theme", st.context.theme.type) == "light"


def _art(svg, color, css_class, description=""):
    # Use an image so native Streamlit HTML sanitization can stay enabled.
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    light_colors = {"mint": "#097E68", "purple": "#6943B4", "blue": "#2365B7", "gold": "#A75911"}
    palette = light_colors if _light_theme() else COLORS
    encoded = b64encode(svg.replace("currentColor", palette[color]).encode()).decode()
    return (
        f'<img class="{css_class}" alt="{escape(description, quote=True)}" '
        f'src="data:image/svg+xml;base64,{encoded}">'
    )


MARK = """
<svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true" fill="none">
<circle cx="17.5" cy="17.5" r="14" stroke="currentColor" stroke-width="4.6"/>
<path d="M27.5 27.5L36 36" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>
<path d="M8 22L15 15L20 20L27 12" stroke="currentColor" stroke-width="3.2"
stroke-linecap="round" stroke-linejoin="round"/></svg>
"""


def sidebar_label(text):
    st.html(f'<div class="ql-label">{escape(text)}</div>')


def _remember_workspace():
    # Streamlit allows a second click to deselect a segmented control.
    selected = st.session_state.workspace
    if selected is None:
        st.session_state.workspace = st.session_state.get("last_workspace", "Indicator Lab")
    else:
        st.session_state.last_workspace = selected


def navigation(demo: bool, *, demo_only: bool = False) -> tuple[str, bool]:
    base = st.get_option("theme.base")
    if "ql_theme" not in st.session_state:
        st.session_state.ql_theme = base or st.context.theme.type
    else:
        st.session_state.ql_theme = st.context.theme.type or base
    st.html(Path(__file__).with_suffix(".css"))
    if _light_theme():
        st.html(
            "<style>.stApp { --accent: #06745F; --muted: #566476; --negative: #B12848; }"
            ".stSidebar .stButton button[kind=primary] {color:white}</style>"
        )
    with st.sidebar:
        mark = _art(MARK, "mint", "ql-mark")
        st.html(f'<div class="ql-brand">{mark}<span>Quant<b>Lens</b></span></div>')
        sidebar_label("Workspace")
        page = (
            st.segmented_control(
                "Workspace",
                list(WORKSPACES),
                default="Indicator Lab",
                key="workspace",
                width="stretch",
                on_change=_remember_workspace,
                label_visibility="collapsed",
            )
            or "Indicator Lab"
        )
        sidebar_label(
            {
                "Indicator Lab": "Lab settings",
                "Stock Analyzer": "Chart settings",
                "Screener": "Scan settings",
                "Market": "Market data",
            }[page]
        )
    with st.container(key="ql_top"):
        left, right = st.columns([3, 1.5], vertical_alignment="center")
        left.html(f'<div class="ql-heading"><h1>{page}</h1><p>{WORKSPACES[page]}</p></div>')
        if demo_only:
            choice = right.radio(
                "Price source", ["Synthetic prices", "Upload CSV"], horizontal=True,
                label_visibility="collapsed", key="public_source",
            )
            return page, choice == "Synthetic prices"
        source = right.radio(
            "Data source",
            ["Offline demo", "NSE stocks"],
            index=0 if demo else 1,
            key="data_mode",
            horizontal=True,
            label_visibility="collapsed",
        )
    return page, source == "Offline demo"


def note(title: str, text: str):
    """Render a noninteractive sidebar note. No text is interpreted as markup."""
    st.html(f'<aside class="ql-note"><b>{escape(title)}</b><p>{escape(text)}</p></aside>')


def empty_view(title, message):
    """Guide the user without showing placeholder prices or fabricated results."""
    logo = _art(MARK, "mint", "ql-mark")
    st.html(
        f'<section class="ql-empty">{logo}<h2>{escape(title)}</h2>'
        f"<p>{escape(message)}</p></section>"
    )


def sparkline(values, color: str, *, count=28) -> str:
    """Draw only the latest contiguous, finite observations. Keep a flat series flat."""
    window = np.asarray(values, dtype=float)[-count:]
    gaps = np.flatnonzero(~np.isfinite(window))
    if len(gaps):
        window = window[gaps[-1] + 1 :]
    if len(window) < 2:
        return ""
    span = np.ptp(window)
    y = 30 - (window - window.min()) * 26 / span if span else np.full(len(window), 17)
    points = " ".join(
        f"{x:.2f},{v:.2f}" for x, v in zip(np.linspace(2, 98, len(y)), y, strict=True)
    )
    svg = (
        '<svg viewBox="0 0 100 36">'
        '<defs><linearGradient id="tint" x2="0" y2="1">'
        '<stop offset="0%" stop-color="currentColor" stop-opacity=".26"/>'
        '<stop offset="100%" stop-color="currentColor" stop-opacity="0"/>'
        "</linearGradient></defs>"
        f'<polygon points="2,36 {points} 98,36" fill="url(#tint)"/>'
        f'<polyline points="{points}" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle cx="98" cy="{y[-1]:.2f}" r="2.1" fill="currentColor"/></svg>'
    )
    return _art(svg, color, "ql-spark", f"Trend over {len(window)} sessions")


def trend_card(slot, label, value, series, color):
    """Use a native, accessible metric with a small chart for visual context."""
    slot.metric(label, value)
    graphic = sparkline(series, color)
    if graphic:
        slot.html(graphic)


def plot(figure, *, tools=False):
    """Apply a common presentation without changing samples or missing-value gaps."""
    if figure.data and figure.data[0].type != "treemap":
        light = _light_theme()
        close = "#07836F" if light else "#47E1B4"
        palette = {
            "#8998AF": close,
            "#8493A8": close,
            "#16A394": close,
            "#2183E3": "#2777DD" if light else "#68A8FF",
            "#DF7628": "#B76408" if light else "#FFBA62",
            "#9560DF": "#814ECE" if light else "#B495FF",
        }
        for trace in figure.select_traces(selector={"type": "scatter"}):
            if trace.line.color in palette:
                trace.line.color = palette[trace.line.color]
        if (
            figure.data[0].type == "scatter"
            and figure.data[0].name == "Close"
            and len(figure.data[0].y) > 12
        ):
            # A subtle underlay follows the real line. Keep the axis near visible prices.
            prices = [
                float(value)
                for trace in figure.data
                if trace.yaxis in (None, "y")
                for value in trace.y
                if value is not None and np.isfinite(value)
            ]
            if prices:
                low, high = min(prices), max(prices)
                pad = max((high - low) * 0.09, abs(high) * 0.002, 0.01)
                figure.update_layout(yaxis_range=[low - pad, high + pad])
                figure.data[0].update(
                    fill="tozeroy",
                    fillgradient=dict(
                        type="vertical",
                        start=low - pad,
                        stop=high,
                        colorscale=[[0, "rgba(57,216,174,0)"], [1, "rgba(57,216,174,0.14)"]],
                    ),
                )
        figure.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(bgcolor="rgba(0,0,0,0)", font_size=13),
            hoverlabel=dict(namelength=-1),
        )
        figure.update_xaxes(showgrid=False, tickfont_size=12)
        figure.update_yaxes(gridcolor="rgba(132,153,185,0.18)", tickfont_size=12)
    st.plotly_chart(
        figure,
        config={
            "displayModeBar": "hover" if tools else False,
            "displaylogo": False,
            "scrollZoom": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
        },
    )


def stock_rows(frame: pd.DataFrame):
    """Color only the presentation. Keep typed values for sorting and exports."""
    light = _light_theme()
    up, down = ("#057357", "#B12848") if light else ("#5FE3B7", "#FF8395")

    def change(value):
        if pd.isna(value) or value == 0:
            return ""
        return "color: " + (up if value > 0 else down)

    def result(value):
        if value == "Match":
            return f"color: {up}"
        if value in ("Stale", "Incomplete"):
            return "color: " + ("#936010" if light else "#F6C365")
        return ""

    styled = frame.style.map(change, subset=["Change %"])
    if "Result" in frame:
        styled = styled.map(result, subset=["Result"])
    return styled


def fraction(slot, numerator: int, denominator: int, tone: str):
    """Show the share of the eligible universe on the corresponding count card."""
    if denominator:
        ratio = numerator / denominator
        slot.html(
            f'<div class="ql-fraction ql-{tone}"><div class="ql-track">'
            f'<div style="width:{ratio:.5%}"></div></div><span>{ratio:.1%}</span></div>'
        )
    else:
        slot.html('<div class="ql-foot">No comparable moves</div>')


def detail(slot, text):
    slot.html(f'<div class="ql-foot">{escape(text)}</div>')
