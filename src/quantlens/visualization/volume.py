"""Show price, shares traded and accumulated signed volume on a shared timeline."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def volume_chart(table: pd.DataFrame, period: int, *, lesson: bool = False) -> go.Figure:
    """Bar color follows the close-to-close move that enters OBV."""
    dates = table.index.strftime("%d %b %Y").tolist()
    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True, row_heights=[0.38, 0.33, 0.29], vertical_spacing=0.068
    )
    up, down, flat = "#12A38C", "#DC556B", "#92A1B8"
    colors = [up if value > 0 else down if value < 0 else flat for value in table["change"]]
    fig.add_trace(
        go.Candlestick(
            x=dates,
            name="Price",
            showlegend=False,
            open=table["open"].tolist(),
            high=table["high"].tolist(),
            low=table["low"].tolist(),
            close=table["close"].tolist(),
            increasing={"line": {"color": up}, "fillcolor": up},
            decreasing={"line": {"color": down}, "fillcolor": down},
        ),
        row=1,
        col=1,
    )
    relative = [f"{x:.2f}×" if pd.notna(x) else "—" for x in table["rvol"]]
    fig.add_trace(
        go.Bar(
            x=dates,
            y=table["volume"].tolist(),
            name="Volume",
            marker_color=colors,
            opacity=0.82,
            customdata=relative,
            hovertemplate="Volume   %{y:,.0f} shares<br>RVOL   %{customdata}<extra></extra>",
        ),
        row=2,
        col=1,
    )
    if table["avg_volume"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=table["avg_volume"].tolist(),
                name=f"Prior {period} mean",
                mode="lines+markers" if lesson or table["avg_volume"].count() == 1 else "lines",
                line={"color": "#EEA634", "dash": "dash", "width": 2.4},
                connectgaps=False,
                hovertemplate="Prior mean   %{y:,.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=table["obv"].tolist(),
            name="OBV",
            mode="lines+markers" if lesson or len(table) == 1 else "lines",
            line={"color": "#A386F1", "width": 2.8},
            marker={"size": 7},
            hovertemplate="OBV   %{y:,.0f}<extra></extra>",
        ),
        row=3,
        col=1,
    )
    fig.update_yaxes(title_text="Price", tickprefix="₹", row=1, col=1)
    fig.update_yaxes(title_text="Volume", rangemode="tozero", row=2, col=1)
    fig.update_yaxes(
        title_text="OBV", zeroline=True, zerolinecolor=flat, zerolinewidth=1.3, row=3, col=1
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
        height=610,
        margin={"l": 8, "r": 20, "t": 15, "b": 8},
        legend={"orientation": "h", "x": 0, "y": 1.03, "yanchor": "bottom"},
        hovermode="x unified",
        bargap=0.33,
    )
    return fig
