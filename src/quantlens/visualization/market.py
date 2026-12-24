"""An equal-area daily heatmap with clickable industry groups."""

from html import escape

import plotly.graph_objects as go

from quantlens.analytics.market import Overview


def market_map(overview: Overview) -> go.Figure:
    moves = overview.moves
    if moves.empty:
        raise ValueError("Need at least one daily move for the heatmap.")
    ids, labels, parents, sizes, colors, notes = [], [], [], [], [], []
    for i, (industry, group) in enumerate(moves.groupby("Industry", sort=True)):
        parent = f"group-{i}"
        avg = group["Change %"].mean()
        ids.append(parent)
        parents.append("")
        labels.append(f"{escape(industry)}  {avg:+.2f}%")
        sizes.append(len(group))
        colors.append(avg)
        notes.append(f"{len(group)} eligible · Equal-weight mean {avg:+.2f}%")
        for symbol, close, change in group[["Symbol", "Close", "Change %"]].itertuples(
            index=False, name=None
        ):
            ids.append(f"stock-{symbol}")
            parents.append(parent)
            labels.append(escape(symbol))
            sizes.append(1)
            colors.append(change)
            notes.append(f"{escape(industry)}<br>Close ₹{close:,.2f} · {change:+.2f}%")
    limit = max(1.0, float(moves["Change %"].abs().max()))
    chart = go.Treemap(
        ids=ids,
        labels=labels,
        parents=parents,
        values=sizes,
        branchvalues="total",
        customdata=notes,
        text=[f"{c:+.2f}%" if parent else "" for c, parent in zip(colors, parents, strict=True)],
        texttemplate="<b>%{label}</b><br>%{text}",
        textfont=dict(color="#FFFFFF", size=14 if len(moves) > 20 else 17),
        textposition="middle center",
        hovertemplate="<b>%{label}</b><br>%{customdata}<extra></extra>",
        marker=dict(
            colors=colors,
            cmin=-limit,
            cmax=limit,
            colorscale=[
                [0, "#BD3E5B"],
                [0.36, "#8F3B50"],
                [0.47, "#563747"],
                [0.5, "#2F4056"],
                [0.53, "#1A504B"],
                [0.64, "#0C6A57"],
                [1, "#078465"],
            ],
            line=dict(width=1, color="rgba(12,20,32,0.55)"),
        ),
        tiling=dict(pad=4),
        pathbar=dict(visible=True, thickness=26),
        root_color="#121B28",
    )
    return go.Figure(chart).update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        height=530 if len(moves) > 20 else 315,
        margin=dict(l=2, r=2, t=5, b=2),
    )
