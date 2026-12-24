"""Daily candlesticks, price overlays and optional panels sharing one Plotly x-axis."""

from collections.abc import Sequence

import pandas as pd
import plotly.graph_objects as go

from quantlens.indicators.engine import IndicatorSettings
from quantlens.visualization.moving_averages import EMA_LINE, SMA_LINE

UP, DOWN = "#0DA78E", "#E45870"
BLUE, GOLD, VIOLET = "#488EF7", "#DD9622", "#9772EB"
GRID = "rgba(137,155,177,0.18)"


def analyzer_chart(
    window: pd.DataFrame,
    settings: IndicatorSettings,
    overlays: Sequence[str],
    panels: Sequence[str],
    *,
    volume: bool = True,
) -> go.Figure:
    """Plot only the selected sessions. Zoom and hover use the same dates across rows."""
    if window.empty:
        raise ValueError("Select at least one session.")
    p = settings
    dates = window.index.strftime("%d %b %Y").tolist()
    fig = go.Figure()
    rows = ["Price", *(["Volume"] if volume else []), *panels]
    heights = [320 if row == "Price" else 96 if row == "Volume" else 146 for row in rows]
    gap = 30
    height = sum(heights) + gap * (len(rows) - 1)
    top = height
    axes = {}
    for i, (row, size) in enumerate(zip(rows, heights, strict=True), 1):
        suffix = str(i) if i > 1 else ""
        axes[row] = f"y{suffix}"
        axis = dict(
            domain=[(top - size) / height, top / height],
            anchor="x",
            title=dict(text=row, font_size=12),
            automargin=True,
            gridcolor=GRID,
            nticks=6 if i == 1 else 4,
            zeroline=False,
            fixedrange=True,
        )
        if row in ("RSI", "Stochastic"):
            levels = (30, 70) if row == "RSI" else (20, 80)
            axis.update(range=[-3, 103], tickvals=[0, *levels, 100])
        elif row in ("Volume", "RVOL"):
            axis.update(rangemode="tozero")
        elif row == "MACD":
            axis.update(zeroline=True, zerolinecolor="#8895AA")
        elif row in ("Price", "ATR"):
            axis.update(tickprefix="₹", separatethousands=True)
        fig.update_layout(**{f"yaxis{suffix}": axis})
        top -= size + gap

    def line(row, key, name, color, *, legend=True, dash="solid", **style):
        values = window[key]
        count = values.count()
        if not count:
            return
        fmt = ",.0f" if row == "OBV" else ",.2f"
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=values.tolist(),
                yaxis=axes[row],
                name=name,
                showlegend=legend,
                connectgaps=False,
                mode="markers" if count == 1 else "lines",
                line=dict(color=color, width=1.8, dash=dash),
                hovertemplate=name + "   %{y:" + fmt + "}<extra></extra>",
                **style,
            )
        )

    def bars(row, key, colors, fmt):
        fig.add_trace(
            go.Bar(
                x=dates,
                y=window[key].tolist(),
                yaxis=axes[row],
                name="Histogram" if row == "MACD" else "Volume",
                marker_color=colors,
                opacity=0.82,
                showlegend=False,
                hovertemplate="%{fullData.name}   %{y:" + fmt + "}<extra></extra>",
            )
        )

    fig.add_trace(
        go.Candlestick(
            x=dates,
            yaxis="y",
            name="Price",
            showlegend=False,
            open=window["open"].tolist(),
            high=window["high"].tolist(),
            low=window["low"].tolist(),
            close=window["close"].tolist(),
            increasing=dict(line=dict(color=UP, width=1.2), fillcolor=UP),
            decreasing=dict(line=dict(color=DOWN, width=1.2), fillcolor=DOWN),
            hovertext=[
                f"O ₹{o:,.2f}   H ₹{h:,.2f}<br>L ₹{low:,.2f}   C ₹{c:,.2f}"
                for o, h, low, c in window[["open", "high", "low", "close"]].itertuples(
                    index=False, name=None
                )
            ],
            hoverinfo="text",
        )
    )
    extent = ["low", "high"]
    if "Bollinger Bands" in overlays:
        extent += ["bb_upper", "bb_lower"]
        band = f"BB {p.band_period} · {p.multiplier:g}σ"
        line("Price", "bb_lower", "Lower band", VIOLET, legend=False, legendgroup="bb")
        line(
            "Price",
            "bb_upper",
            band,
            VIOLET,
            fill="tonexty",
            fillcolor="rgba(153,120,231,0.09)",
            legendgroup="bb",
        )
        line(
            "Price", "bb_middle", "Middle band", VIOLET, dash="dot", legend=False, legendgroup="bb"
        )
    if "SMA" in overlays:
        extent.append("sma")
        line("Price", "sma", f"SMA {p.sma_period}", **SMA_LINE)
    if "EMA" in overlays:
        extent.append("ema")
        line("Price", "ema", f"EMA {p.ema_period}", **EMA_LINE)
    low, high = window[extent].min().min(), window[extent].max().max()
    pad = max((high - low) * 0.075, abs(high) * 0.002, 0.01)
    fig.update_layout(yaxis_range=[low - pad, high + pad])
    if volume:
        colors = [UP if gain else DOWN for gain in window["close"] >= window["open"]]
        bars("Volume", "volume", colors, ",.0f")

    for row in panels:
        before = len(fig.data)
        if row == "RSI":
            line(row, "rsi", f"RSI {p.rsi_period}", VIOLET, legend=False)
        elif row == "MACD":
            if window["histogram"].notna().any():
                colors = [UP if h >= 0 else DOWN for h in window["histogram"]]
                bars(row, "histogram", colors, ",.2f")
            line(row, "macd", "MACD", BLUE)
            line(row, "signal", "Signal", GOLD)
        elif row == "Stochastic":
            line(row, "slow_k", "Slow %K", BLUE)
            line(row, "slow_d", "Slow %D", GOLD)
        elif row == "ATR":
            line(row, "atr", f"ATR {p.wilder}", BLUE, legend=False)
        elif row == "ADX":
            line(row, "adx", f"ADX {p.wilder}", VIOLET)
            line(row, "plus_di", "+DI", UP)
            line(row, "minus_di", "−DI", DOWN)
        elif row == "OBV":
            line(row, "obv", "OBV", BLUE, legend=False)
        elif row == "RVOL":
            line(row, "rvol", f"RVOL {p.volume_period}", VIOLET, legend=False)

        if before == len(fig.data):
            axis = fig.layout["yaxis" + axes[row][1:]]
            fig.add_annotation(
                xref="paper",
                yref="paper",
                x=0.5,
                y=sum(axis.domain) / 2,
                showarrow=False,
                text=f"{row} · No valid readings in this window",
                font_size=12,
            )
            continue
        guides = {"RSI": (30, 70), "Stochastic": (20, 80), "RVOL": (1,)}
        for level in guides.get(row, ()):
            fig.add_shape(
                type="line",
                xref="paper",
                x0=0,
                x1=1,
                yref=axes[row],
                y0=level,
                y1=level,
                layer="below",
                line=dict(color="#8B98B0", dash="dot", width=1),
            )
    # Leave room for the toolbar above wrapped legend items on small displays.
    items = sum(bool(trace.showlegend) for trace in fig.data)
    top_margin = 38 + 23 * ((items + 2) // 3)
    fig.update_layout(
        xaxis=dict(
            anchor=axes[rows[-1]],
            type="category",
            categoryorder="array",
            categoryarray=dates,
            nticks=6,
            automargin=True,
            rangeslider_visible=False,
            showgrid=False,
            showspikes=True,
            spikemode="across",
            spikesnap="cursor",
            spikecolor="#8895AA",
            spikethickness=1,
        ),
        hovermode="x unified",
        hoversubplots="axis",
        dragmode="zoom",
        height=height + top_margin + 40,
        margin=dict(l=8, r=18, t=top_margin, b=26),
        legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom", font_size=12),
        bargap=0.24,
    )
    return fig
