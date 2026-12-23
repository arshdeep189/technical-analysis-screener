"""Add a separate momentum axis to the existing moving average chart."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from quantlens.visualization.moving_averages import moving_average_chart


def price_and_rsi(
    table: pd.DataFrame, period: int, rsi_period: int, *, lesson: bool = False
) -> go.Figure:
    """Align price and RSI by session. Keep the two y-axis units independent."""
    prices = moving_average_chart(table, period)
    dates = table.index.strftime("%d %b %Y").tolist()
    rsi = table[f"RSI_{rsi_period}"]
    valid = rsi.count()
    if not valid:
        figure = prices
    else:
        figure = make_subplots(
            rows=2, cols=1, shared_xaxes=True, row_heights=[0.63, 0.37], vertical_spacing=0.055
        )
        for trace in prices.data:
            figure.add_trace(trace, row=1, col=1)

        figure.add_trace(
            go.Scatter(
                x=dates,
                y=rsi.tolist(),
                name=f"RSI {rsi_period}",
                mode="lines+markers" if len(rsi) <= 12 or valid == 1 else "lines",
                line={"color": "#9560DF", "width": 2.4},
                marker={"size": 7},
                connectgaps=False,
                hovertemplate=f"RSI {rsi_period}   %{{y:.2f}}<extra></extra>",
            ),
            row=2,
            col=1,
        )
        for lower, upper in [(0, 30), (70, 100)]:
            figure.add_hrect(
                y0=lower,
                y1=upper,
                fillcolor="#9560DF",
                opacity=0.08,
                line_width=0,
                layer="below",
                row=2,
                col=1,
            )
        for level in (30, 50, 70):
            figure.add_hline(
                y=level,
                line_dash="dot" if level == 50 else "dash",
                line_width=1,
                line_color="#8995A7",
                layer="below",
                row=2,
                col=1,
            )
        figure.update_layout(
            height=510,
            margin=prices.layout.margin,
            legend=prices.layout.legend,
            hovermode="x unified",
        )
        figure.update_yaxes(tickprefix="₹", tickformat=",.2f", automargin=True, row=1, col=1)
        figure.update_yaxes(
            range=[-3, 103],
            tickvals=[0, 30, 50, 70, 100],
            title_text="RSI",
            fixedrange=True,
            showgrid=False,
            row=2,
            col=1,
        )
    figure.update_xaxes(
        type="category", categoryorder="array", categoryarray=dates, nticks=6, automargin=True
    )
    if lesson:
        figure.update_xaxes(
            tickmode="array",
            tickvals=dates,
            ticktext=[f"Day {i}" for i in range(1, len(dates) + 1)],
        )
    return figure
