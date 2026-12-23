"""Candles with the latest lookback range and a shared 0–100 oscillator panel."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def stochastic_chart(
    table: pd.DataFrame, lookback: int, *, show_raw: bool = True, lesson: bool = False
) -> go.Figure:
    """Mark only the current window. Leave indicator warm-up sessions blank."""
    dates = table.index.strftime("%d %b %Y").tolist()
    ready = table["raw_k"].notna().any()
    fig = make_subplots(
        rows=2 if ready else 1,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.52, 0.48] if ready else [1],
        vertical_spacing=0.075,
    )
    fig.add_trace(
        go.Candlestick(
            name="Price",
            x=dates,
            open=table["open"].tolist(),
            high=table["high"].tolist(),
            low=table["low"].tolist(),
            close=table["close"].tolist(),
            increasing={"line": {"color": "#12A38C"}, "fillcolor": "#12A38C"},
            decreasing={"line": {"color": "#DC556B"}, "fillcolor": "#DC556B"},
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.update_yaxes(title_text="Price", tickprefix="₹", row=1, col=1)
    if len(table):
        bottom, top = table["low"].min(), table["high"].max()
        padding = max(0.075 * (top - bottom), 0.01)
        fig.update_yaxes(range=[bottom - padding, top + padding], row=1, col=1)

    def line(column, name, color, dash, width):
        values = table[column]
        if not values.notna().any():
            return
        fig.add_trace(
            go.Scatter(
                name=name,
                x=dates,
                y=values.tolist(),
                mode="lines+markers" if lesson or values.count() == 1 else "lines",
                line={"color": color, "dash": dash, "width": width},
                marker={"size": 6},
                connectgaps=False,
                hovertemplate=name + "   %{y:.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )

    if ready:
        last = table.iloc[-1]
        fig.add_shape(
            type="rect",
            xref="x",
            yref="y",
            x0=len(table) - lookback - 0.46,
            x1=len(table) - 0.54,
            y0=last["lowest_low"],
            y1=last["highest_high"],
            fillcolor="rgba(71,151,221,0.10)",
            layer="below",
            line={"color": "#488BCC", "width": 1.2, "dash": "dot"},
        )
        if show_raw or not table["slow_k"].notna().any():
            line("raw_k", "Raw %K", "#919DAF", "dot", 1.7)
        line("slow_k", "Slow %K", "#399BEB", "solid", 2.8)
        line("slow_d", "%D", "#EEA634", "dash", 2.4)
        for level in (20, 80):
            fig.add_hline(
                y=level, row=2, col=1, line_color="#8792A8", line_dash="dot", line_width=1.2
            )
        fig.update_yaxes(
            title_text="Stochastic",
            range=[-5, 105],
            tickvals=[0, 20, 50, 80, 100],
            row=2,
            col=1,
        )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(
        type="category",
        categoryorder="array",
        categoryarray=dates,
        rangeslider_visible=False,
        automargin=True,
        nticks=6,
    )
    if lesson:
        fig.update_xaxes(
            tickmode="array",
            tickvals=dates,
            ticktext=[f"Day {i}" for i in range(1, len(dates) + 1)],
        )
    fig.update_layout(
        height=535 if ready else 320,
        margin={"l": 8, "r": 20, "t": 15, "b": 8},
        legend={"orientation": "h", "x": 0, "y": 1.03, "yanchor": "bottom"},
        hovermode="x unified",
    )
    return fig
