"""Plot closing prices inside an envelope and BandWidth on a separate axis."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def bollinger_chart(table: pd.DataFrame, period: int, *, lesson: bool = False) -> go.Figure:
    """Keep warm-up sessions on the timeline without drawing invented bands."""
    dates = table.index.strftime("%d %b %Y").tolist()
    ready = table["middle"].notna().any()
    fig = make_subplots(
        rows=2 if ready else 1,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.71, 0.29] if ready else [1],
        vertical_spacing=0.070,
    )

    def line(column, name, color, *, row=1, dash="solid", shade=False, width=2):
        values = table[column]
        unit = "₹%{y:,.2f}" if row == 1 else "%{y:.2f}%"
        fig.add_trace(
            go.Scatter(
                name=name,
                x=dates,
                y=values.tolist(),
                mode="lines+markers" if lesson or values.count() == 1 else "lines",
                line={"color": color, "width": width, "dash": dash},
                marker={"size": 7 if column == "close" else 5},
                fill="tonexty" if shade else "none",
                fillcolor="rgba(54, 153, 229, 0.14)",
                connectgaps=False,
                hovertemplate=name + "   " + unit + "<extra></extra>",
            ),
            row=row,
            col=1,
        )

    if ready:
        # The second trace fills only the area between the two outer bands.
        line("upper", "Upper", "#4299E1", width=1.6)
        line("lower", "Lower", "#4299E1", shade=True, width=1.6)
        line("middle", f"SMA {period}", "#E49739", dash="dash")
    line("close", "Close", "#16A394", width=2.7)
    fig.update_yaxes(title_text="Price", tickprefix="₹", tickformat=",.2f", row=1, col=1)
    if ready:
        line("bandwidth_pct", "BandWidth", "#A180DE", row=2, width=2.3)
        fig.update_yaxes(title_text="BandWidth", ticksuffix="%", rangemode="tozero", row=2, col=1)
    fig.update_yaxes(automargin=True)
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
        height=510 if ready else 320,
        margin={"l": 8, "r": 20, "t": 15, "b": 8},
        legend={"orientation": "h", "x": 0, "y": 1.03, "yanchor": "bottom"},
        hovermode="x unified",
    )
    return fig
