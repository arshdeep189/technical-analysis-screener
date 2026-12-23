"""One time axis for price, volatility in rupees, and directional scores."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def directional_chart(table: pd.DataFrame, period: int, *, lesson: bool = False) -> go.Figure:
    """Display only panels with observations and preserve the input session order."""
    dates = table.index.strftime("%d %b %Y").tolist()
    has_range = table["tr"].notna().any()
    has_di = table["plus_di"].notna().any()
    rows = 3 if has_di else 2 if has_range else 1
    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.40, 0.25, 0.35][:rows],
        vertical_spacing=0.065,
    )
    fig.add_trace(
        go.Candlestick(
            x=dates,
            open=table["open"].tolist(),
            high=table["high"].tolist(),
            low=table["low"].tolist(),
            close=table["close"].tolist(),
            increasing={"line": {"color": "#12A38C"}, "fillcolor": "#12A38C"},
            decreasing={"line": {"color": "#DC556B"}, "fillcolor": "#DC556B"},
            name="Price",
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.update_yaxes(title_text="Price", tickprefix="₹", row=1, col=1)

    def line(column, label, row, color, *, dash="solid", width=2.2):
        values = table[column]
        if not values.notna().any():
            return
        unit = "₹" if row == 2 else ""
        fig.add_trace(
            go.Scatter(
                name=label,
                x=dates,
                y=values.tolist(),
                mode="lines+markers" if lesson or values.count() == 1 else "lines",
                line={"color": color, "width": width, "dash": dash},
                marker={"size": 6},
                connectgaps=False,
                hovertemplate=label + "   " + unit + "%{y:,.2f}<extra></extra>",
            ),
            row=row,
            col=1,
        )

    if has_range:
        fig.add_trace(
            go.Bar(
                name="True Range",
                x=dates,
                y=table["tr"].tolist(),
                marker_color="#7095C8",
                opacity=0.58,
                hovertemplate="True Range   ₹%{y:,.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )
        line("atr", f"ATR {period}", 2, "#E89A34", width=2.7)
        fig.update_yaxes(title_text="Range", tickprefix="₹", rangemode="tozero", row=2, col=1)
    if has_di:
        line("plus_di", "+DI", 3, "#12A38C")
        line("minus_di", "−DI", 3, "#DC556B", dash="dash")
        line("adx", f"ADX {period}", 3, "#A888F4", width=3.0)
        fig.update_yaxes(title_text="DI / ADX", range=[-4, 104], dtick=25, row=3, col=1)
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(
        type="category",
        categoryorder="array",
        categoryarray=dates,
        rangeslider_visible=False,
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
        height={1: 310, 2: 465, 3: 640}[rows],
        margin={"l": 8, "r": 20, "t": 15, "b": 8},
        legend={"orientation": "h", "x": 0, "y": 1.03, "yanchor": "bottom"},
        hovermode="x unified",
        bargap=0.33,
    )
    return fig
