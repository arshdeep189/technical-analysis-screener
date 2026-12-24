"""Market overview from the current, unfiltered watchlist or index selection."""

import sqlite3
from pathlib import Path
from time import time

import streamlit as st

from quantlens.analytics.market import Overview, index_change, market_csv, market_overview
from quantlens.data.cache import TTL_SECONDS, load_history
from quantlens.data.upstox import NIFTY_INDEX, UpstoxError
from quantlens.screening.universe import Batch
from quantlens.ui.workspace import detail, empty_view, fraction, note, plot, stock_rows
from quantlens.visualization.market import market_map


def _benchmark(root, config, overview: Overview):
    """The optional index request is separate from the constituent snapshot."""
    if overview.previous is None:
        return
    start, end = overview.previous.date(), overview.session.date()
    db_path = root / (config.get("DATABASE_PATH") or "data/quantlens.db")
    key = (start, end, str(db_path))
    saved = st.session_state.get("market_index")
    if saved and (saved[0] != key or not 0 <= time() - saved[1].fetched_at < TTL_SECONDS):
        st.session_state.pop("market_index", None)
        saved = None
    if saved is None:
        st.caption("Optional benchmark · Loads index prices when uncached.")
        if not st.button("Compare Nifty 50", key="compare_nifty"):
            return
        try:
            history = load_history(
                NIFTY_INDEX,
                start,
                end,
                db_path=db_path,
                access_token=config.get("UPSTOX_ACCESS_TOKEN") or "",
            )
            saved = (key, history)
        except (UpstoxError, ValueError) as exc:
            st.warning(str(exc))
            return
        except (OSError, sqlite3.Error):
            st.warning("Cannot access the benchmark cache.")
            return
    try:
        close, delta = index_change(saved[1].prices, overview)
    except ValueError as exc:
        st.warning(str(exc))
        return
    st.session_state["market_index"] = saved
    left, right = st.columns(2)
    left.metric("Nifty 50 close", f"{close:,.2f}", f"{delta:+.2f}%")
    mean = overview.breadth()["Mean change"]
    if mean is not None:
        right.metric(
            "Mean minus index",
            f"{mean - delta:+.2f} pp",
            help="Percentage points between the equal-weight mean and index return.",
        )
    st.caption("Index history · " + ("SQLite cache" if saved[1].cached else "Upstox API"))


def _indicators(overview):
    st.subheader("Trend and momentum")
    for column, (name, (hits, total)) in zip(st.columns(4), overview.counts().items(), strict=True):
        column.metric(name, f"{hits} / {total}" if total else "—")
        if total:
            column.progress(hits / total, text=f"{hits / total:.1%}")
        else:
            column.caption("No valid readings")
    st.caption(
        "Each count uses stocks with a valid reading on the latest date. "
        "RSI thresholds are strict. The table below lists individual readings."
    )


def _leaders(overview):
    a, b = st.columns(2)
    for column, rising in [(a, True), (b, False)]:
        column.subheader("Top gainers" if rising else "Top losers")
        rows = overview.movers(rising)
        if rows.empty:
            column.caption("No gains." if rising else "No losses.")
        else:
            column.dataframe(
                stock_rows(rows),
                hide_index=True,
                column_config={
                    "Close": st.column_config.NumberColumn(format="₹%.2f"),
                    "Change %": st.column_config.NumberColumn(format="%+.2f%%"),
                },
            )


def show_market(
    root: Path, config: dict[str, str | None], batch: Batch | None, *, offline: bool, uploaded=False
):
    if batch is None:
        empty_view(
            "See how many stocks moved together",
            "Choose a watchlist or Nifty 50 in the sidebar and load prices. "
            "An existing Screener selection carries over automatically.",
        )
        return
    if batch.failures:
        with st.expander(f"Unavailable stocks · {len(batch.failures)}", expanded=not batch.tables):
            for name, reason in batch.failures.items():
                st.text(f"{name} · {reason}")
    if not batch.tables:
        st.warning("No prices loaded. Review the unavailable stocks and retry.")
        return
    overview = market_overview(batch, demo=offline and not uploaded)
    session = overview.session
    moves = overview.moves
    stats = overview.breadth()
    if uploaded:
        name, source = "CSV", "Uploaded daily prices"
    elif offline:
        name = "Demo"
        source = "Synthetic stocks and industry groups"
    elif batch.membership:
        name = "Nifty 50"
        source = f"Member list · {batch.membership.source}"
    else:
        name = "Watchlist"
        source = "Selected NSE stocks"
    heading, export = st.columns([3, 1], vertical_alignment="center")
    heading.subheader(f"{name} breadth · {session:%d %b %Y}")
    export.download_button(
        "Export breadth",
        market_csv(overview, f"{name} · {source}"),
        f"QuantLens_breadth_{session:%Y-%m-%d}.csv",
        "text/csv",
    )
    prior = overview.previous
    since = f"From {prior:%d %b %Y}" if prior is not None else "Prior session unavailable"
    st.caption(
        f"{source}  ·  {since}  ·  {len(moves)} of {len(overview.stocks)} daily moves  ·  "
        "All selected stocks before screener filters"
    )
    if len(moves) < len(overview.stocks):
        st.info(
            "Only closes on both comparison dates enter daily returns. "
            "See Stock details for missing or older observations."
        )
    mean = stats["Mean change"]
    a, b, c, d = st.columns(4)
    a.metric("Advances", stats["Advances"])
    b.metric("Declines", stats["Declines"])
    c.metric("Unchanged", stats["Unchanged"])
    d.metric(
        "Equal-weight mean",
        f"{mean:+.2f}%" if mean is not None else "—",
        help="Each stock with both closes has one vote, regardless of company size.",
    )
    fraction(a, stats["Advances"], len(moves), "up")
    fraction(b, stats["Declines"], len(moves), "down")
    fraction(c, stats["Unchanged"], len(moves), "neutral")
    detail(d, f"{len(moves)} comparable moves")
    if not moves.empty:
        plot(market_map(overview))
        st.caption(
            "Equal area per stock · Green for gains, red for losses. "
            "Hover for prices or click a group to zoom."
        )
        _leaders(overview)
    _indicators(overview)
    if batch.membership or (offline and not uploaded):
        st.subheader("Industry breadth")
        st.caption("Each mean uses the eligible stocks in that industry, weighted equally.")
        industries = overview.industries()
        st.dataframe(
            industries,
            hide_index=True,
            column_config={"Mean change %": st.column_config.NumberColumn(format="%+.2f%%")},
        )
    with st.expander("Stock details", expanded=len(moves) < len(overview.stocks)):
        st.dataframe(
            overview.stocks,
            hide_index=True,
            column_config={
                key: st.column_config.NumberColumn(format="%.2f")
                for key in ("Change %", "Close", "RSI 14", "SMA 50", "SMA 200")
            },
        )
        st.caption(
            "A dash or empty reading means unavailable. SMA and RSI need different "
            "amounts of history. The export includes every selected stock."
        )
    if offline and not uploaded:
        with st.sidebar:
            note(
                "Equal weighting",
                "Each tile represents one stock. Select an industry to inspect its members.",
            )
    if not offline and not uploaded and not moves.empty:
        with st.sidebar:
            _benchmark(root, config, overview)
