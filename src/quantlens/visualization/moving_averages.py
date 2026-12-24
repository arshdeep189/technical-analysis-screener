"""Price and moving averages on one scale, with gaps for warm-up sessions."""

import pandas as pd
import plotly.graph_objects as go

# Keep the same line identities across the lab and the candlestick chart.
SMA_LINE = {"color": "#2183E3", "dash": "dash"}
EMA_LINE = {"color": "#DF7628", "dash": "solid"}


def moving_average_chart(table: pd.DataFrame, period: int) -> go.Figure:
    """Use only observed sessions on the x-axis, including nonstandard trading days."""
    figure = go.Figure()
    dates = table.index.strftime("%d %b %Y").tolist()
    traces = [
        ("close", "Close", {"color": "#8493A8", "dash": "solid"}),
        (f"SMA_{period}", f"SMA {period}", SMA_LINE),
        (f"EMA_{period}", f"EMA {period}", EMA_LINE),
    ]
    for column, label, style in traces:
        values = table[column]
        count = values.count()
        if count == 0:
            continue
        figure.add_trace(
            go.Scatter(
                x=dates,
                y=values.tolist(),
                mode="lines+markers" if len(table) <= 12 or count == 1 else "lines",
                name=label,
                line={**style, "width": 2.4},
                marker={"size": 7},
                connectgaps=False,
                hovertemplate=label + "   ₹%{y:,.2f}<extra></extra>",
            )
        )

    figure.update_layout(
        height=375,
        margin={"l": 10, "r": 22, "t": 5, "b": 10},
        legend={"orientation": "h", "x": 0, "y": 1.03, "yanchor": "bottom"},
        hovermode="x unified",
        xaxis={"type": "category", "nticks": 6, "automargin": True},
        yaxis={"tickprefix": "₹", "tickformat": ",.2f", "automargin": True},
    )
    return figure
