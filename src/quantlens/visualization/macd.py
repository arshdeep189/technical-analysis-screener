"""Price in rupees above MACD, its signal line and their signed difference."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def macd_chart(
    table: pd.DataFrame, fast: int, slow: int, signal: int, *, lesson: bool = False
) -> go.Figure:
    """Use identical session positions on both panels, including warm-up rows."""
    dates = table.index.strftime("%d %b %Y").tolist()
    ready = table["macd"].notna().any()
    fig = make_subplots(
        rows=2 if ready else 1,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.56, 0.44] if ready else [1],
        vertical_spacing=0.075,
    )

    def add_line(column, label, row, color, dash="solid"):
        values = table[column]
        if not values.notna().any():
            return
        fig.add_trace(
            go.Scatter(
                name=label,
                x=dates,
                y=values.tolist(),
                mode="lines+markers" if len(table) <= 12 or values.count() == 1 else "lines",
                line={"color": color, "width": 2.4, "dash": dash},
                marker={"size": 7},
                connectgaps=False,
                hovertemplate=label + "   ₹%{y:,.2f}<extra></extra>",
            ),
            row=row,
            col=1,
        )

    add_line("close", "Close", 1, "#8998AF")
    add_line("fast_ema", f"Fast EMA {fast}", 1, "#2586DE")
    add_line("slow_ema", f"Slow EMA {slow}", 1, "#E28B33", "dash")
    if ready:
        bars = table["histogram"]
        fig.add_trace(
            go.Bar(
                name="Histogram",
                x=dates,
                y=bars.tolist(),
                marker_color=["#169C87" if value >= 0 else "#DF5269" for value in bars],
                opacity=0.75,
                hovertemplate="Histogram   ₹%{y:,.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )
        add_line("macd", "MACD", 2, "#2586DE")
        add_line("signal", f"Signal {signal}", 2, "#E28B33", "dash")
        fig.update_yaxes(
            title_text="MACD",
            rangemode="tozero",
            zeroline=True,
            zerolinewidth=1.5,
            zerolinecolor="#8998AF",
            row=2,
            col=1,
        )
    fig.update_yaxes(title_text="Price", tickprefix="₹", row=1, col=1)
    fig.update_yaxes(tickformat=",.2f", automargin=True)
    fig.update_xaxes(
        type="category",
        categoryorder="array",
        categoryarray=dates,
        nticks=6,
        automargin=True,
    )
    if lesson:
        fig.update_xaxes(
            tickmode="array",
            tickvals=dates,
            ticktext=[f"Day {i}" for i in range(1, len(dates) + 1)],
        )
    fig.update_layout(
        height=520 if ready else 330,
        margin={"l": 8, "r": 20, "t": 15, "b": 8},
        legend={"orientation": "h", "x": 0, "y": 1.03, "yanchor": "bottom"},
        hovermode="x unified",
        bargap=0.25,
    )
    return fig
