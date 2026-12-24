"""Streamlit condition builder for the offline examples and NSE watchlists."""

from datetime import date, datetime, timedelta
from pathlib import Path
from time import time

import streamlit as st

from quantlens.data.cache import TTL_SECONDS
from quantlens.data.candles import IST
from quantlens.screening.rules import (
    LABELS,
    MATCH,
    MISS,
    OPERATORS,
    PRESETS,
    UNKNOWN,
    Rule,
    alternatives,
    breakdown,
    comparable_rows,
    large_moves,
    matches_csv,
    screen,
    session_pair,
)
from quantlens.screening.universe import Batch, demo_batch, load_watchlist
from quantlens.ui import nifty50, stock_picker
from quantlens.ui.market import show_market
from quantlens.ui.workspace import detail, empty_view, fraction, stock_rows

SAVED = "screen_loaded_batch"
NUMBER = "Number"


@st.cache_data(show_spinner=False)
def _demo():
    return demo_batch()


def _universe(root: Path, config: dict[str, str | None], offline: bool) -> Batch | None:
    if offline:
        st.session_state.pop(SAVED, None)
        st.caption("Eight fictional stocks · Synthetic daily prices")
        return _demo()

    try:
        directory = stock_picker.load_stocks()
    except (ValueError, RuntimeError) as exc:
        st.session_state.pop(SAVED, None)
        st.error(str(exc))
        if st.button("Retry download"):
            stock_picker.load_stocks.clear()
            st.rerun()
        return None

    scope = st.selectbox("Stock universe", ["My watchlist", "Nifty 50"], key="screen_universe")
    membership = None
    unavailable = {}
    if scope == "Nifty 50":
        selection = nifty50.choose_members(directory)
        if selection is None:
            st.session_state.pop(SAVED, None)
            return None
        membership, linked = selection
        stocks = linked.stocks
        unavailable = linked.errors
    else:
        defaults = [s for s in ("LT", "TCS", "INFY") if s in directory]
        selected = st.multiselect(
            "NSE watchlist",
            list(directory),
            default=[
                s
                for s in st.session_state.get("custom_watchlist", defaults or list(directory)[:1])
                if s in directory
            ],
            format_func=lambda s: f"{s} — {directory[s].name}",
            key="screen_symbols",
            help="Search by ticker or company name.",
        )
        st.session_state["custom_watchlist"] = selected.copy()
        stocks = [directory[s] for s in selected]
    yesterday = datetime.now(IST).date() - timedelta(days=1)
    end = st.date_input(
        "History through",
        yesterday,
        min_value=date(2000, 1, 1),
        max_value=yesterday,
        key="screen_end",
        format="DD/MM/YYYY",
    )
    identity = scope, tuple(stocks), end, membership, unavailable
    saved = st.session_state.get(SAVED)
    if saved:
        fetched = saved[1].oldest_fetch
        if saved[0] != identity or (
            fetched is not None and not 0 <= time() - fetched < TTL_SECONDS
        ):
            st.session_state.pop(SAVED, None)
            saved = None

    action = "Load Nifty 50" if membership else "Load watchlist"
    if st.button(
        action,
        type="primary",
        disabled=not stocks or not end,
        help="Reuses the Analyzer’s 24-hour cache. Temporary failures may retry once.",
    ):
        st.session_state.pop(SAVED, None)
        bar = st.progress(0.0)
        try:
            result = load_watchlist(
                stocks,
                end,
                db_path=root / (config.get("DATABASE_PATH") or "data/quantlens.db"),
                access_token=config.get("UPSTOX_ACCESS_TOKEN") or "",
                previous=saved[1] if saved else None,
                progress=lambda i, total: bar.progress(i / total, text=f"Processed {i} of {total}"),
            )
        finally:
            bar.empty()
        result.membership = membership
        result.failures.update(unavailable)
        saved = identity, result
        st.session_state[SAVED] = saved
    if not saved and membership:
        st.caption(f"Up to {len(stocks)} histories · Same members for all dates.")
    if saved:
        batch = saved[1]
        st.caption(f"{batch.cached} from SQLite · {len(batch.tables) - batch.cached} from Upstox")
        if batch.reused:
            st.caption(f"Indicator calculations reused · {batch.reused}")
        flagged = large_moves(batch.tables)
        if flagged:
            st.warning(
                "Daily move of 25% or more in absolute terms. Check the source and any "
                "corporate actions. Prices are shown as supplied."
            )
            st.text(", ".join(flagged))
        if batch.oldest_fetch is not None:
            oldest = datetime.fromtimestamp(batch.oldest_fetch, IST)
            st.caption(f"Oldest fetch · {oldest:%d %b %Y, %H:%M} IST")
        return batch
    return None


def _controls(saved):
    presets = list(PRESETS)
    preset = st.selectbox(
        "Starting rules",
        presets,
        index=presets.index(saved.get("screen_preset", presets[0])),
        key="screen_preset",
    )
    rules = PRESETS[preset]
    modes = ["AND", "OR"]
    mode = st.radio(
        "Combine rules",
        modes,
        index=modes.index(saved.get("screen_logic", "AND")),
        horizontal=True,
        key="screen_logic",
    )
    st.caption("All conditions must pass." if mode == "AND" else "One passing condition is enough.")
    key = f"screen_count_{preset}"
    n = st.number_input("Number of rules", 1, 6, saved.get(key, len(rules)), step=1, key=key)
    return preset, mode, n


def _builder(preset, count, saved):
    defaults = PRESETS[preset]
    rules = []
    for i in range(count):
        initial = defaults[i] if i < len(defaults) else Rule("rsi", ">", 50)
        key = f"screen_{preset}_{i}"
        visibility = "visible" if i == 0 else "collapsed"
        a, b, c, d = st.columns([1.3, 1, 1.3, 0.85], vertical_alignment="center")
        lhs = a.selectbox(
            "Indicator",
            list(LABELS),
            index=list(LABELS).index(saved.get(key + "_left", initial.left)),
            format_func=LABELS.get,
            key=key + "_left",
            label_visibility=visibility,
        )
        op = b.selectbox(
            "Condition",
            OPERATORS,
            index=OPERATORS.index(saved.get(key + "_op", initial.op)),
            key=key + "_op",
            label_visibility=visibility,
        )
        options = [NUMBER, *alternatives(lhs)]
        default = initial.right if initial.right in options else NUMBER
        rhs = c.selectbox(
            "Compare with",
            options,
            index=options.index(saved.get(key + "_right_" + lhs, default)),
            format_func=lambda value: LABELS.get(value, value),
            key=key + "_right_" + lhs,
            label_visibility=visibility,
        )
        if rhs == NUMBER:
            threshold = 0.0 if isinstance(initial.right, str) else float(initial.right)
            rhs = d.number_input(
                "Threshold",
                value=saved.get(key + "_value_" + lhs, threshold),
                step=0.5,
                format="%.4f",
                key=key + "_value_" + lhs,
                label_visibility=visibility,
            )
        else:
            d.text_input(
                "Threshold",
                value="—",
                disabled=True,
                key=key + "_blank",
                label_visibility=visibility,
            )
        rules.append(Rule(lhs, op, rhs))
    return rules


def _results(batch, rules, mode, offline, saved, uploaded=False):
    if batch.membership:
        st.caption(
            f"Nifty 50 · {batch.membership.source} · "
            f"Prices loaded for {len(batch.tables)} of {len(batch.membership.members)}."
        )
    if batch.failures:
        st.warning(f"Excluded {len(batch.failures)} from the scan. See loading details.")
        with st.expander("Loading details", expanded=not batch.tables):
            for name, message in batch.failures.items():
                st.text(f"{name} · {message}")
    if not batch.tables:
        return
    results = screen(batch.tables, rules, mode)
    last = results["Session"].max()
    counts = results["Result"].value_counts()
    total = len(results) + len(batch.failures)
    unavailable = total - counts.get(MATCH, 0) - counts.get(MISS, 0)
    heading, export = st.columns([3, 1], vertical_alignment="center")
    heading.subheader(f"Results · {date.fromisoformat(last):%d %b %Y}")
    source = "upload" if uploaded else "demo" if offline else "nse"
    export_data = results
    if batch.membership:
        members = batch.membership.members
        results.insert(
            2, "Industry", results["Symbol"].map({m.symbol: m.industry for m in members})
        )
        source = "nifty50_upload" if batch.membership.received is None else "nifty50"
        export_data = results.assign(
            ISIN=results["Symbol"].map({m.symbol: m.isin for m in members}),
            Membership=batch.membership.source,
            List_retrieved_IST=(
                batch.membership.received.isoformat() if batch.membership.received else "Unknown"
            ),
        )
    export.download_button(
        "Export matches",
        matches_csv(export_data, rules, mode),
        f"QuantLens_{source}_{last}.csv",
        "text/csv",
        disabled=not counts.get(MATCH, 0),
    )
    scope, yes, no, unknown = st.columns(4)
    scope.metric("Stocks", total)
    yes.metric("Matches", int(counts.get(MATCH, 0)))
    no.metric("No match", int(counts.get(MISS, 0)))
    unknown.metric(
        "Undetermined",
        int(unavailable),
        help="Incomplete rules, older last sessions or a loading error.",
    )
    detail(scope, f"{len(results)} loaded")
    fraction(yes, int(counts.get(MATCH, 0)), total, "up")
    fraction(no, int(counts.get(MISS, 0)), total, "neutral")
    fraction(unknown, int(unavailable), total, "missing")
    if counts.get("Stale", 0):
        st.info("Stale stocks ended before the latest session in this watchlist and are excluded.")
    if counts.get(UNKNOWN, 0):
        st.caption(
            "Incomplete means a required reading is unavailable, often due to short history."
        )
    only = st.checkbox("Matches only", value=saved.get("screen_only", False), key="screen_only")
    visible = results.loc[results.Result == MATCH] if only else results
    if visible.empty:
        st.info("No matches. Clear Matches only to inspect all stocks.")
    else:
        formats = {
            key: st.column_config.NumberColumn(
                format="%.4f" if key in ("MACD", "Signal", "Histogram", "%B") else "%.2f"
            )
            for key in visible.columns
            if key not in ("Symbol", "Result", "Session", "Industry")
        }
        formats["Change %"] = st.column_config.NumberColumn(format="%+.2f%%")
        formats["Close"] = st.column_config.NumberColumn(format="₹%.2f")
        formats["Symbol"] = st.column_config.TextColumn(pinned=True)
        st.dataframe(
            stock_rows(visible),
            hide_index=True,
            column_config=formats,
            placeholder="—",
            height=min(420, 38 + 35 * len(visible)),
        )

    candidates = visible.loc[visible.Result != "Stale", "Symbol"].tolist()
    if not candidates:
        return
    label, picker = st.columns([3, 1], vertical_alignment="center")
    label.subheader("Rule breakdown")
    chosen = picker.selectbox(
        "Inspect stock", candidates, key="screen_inspect", label_visibility="collapsed"
    )
    _, prior_date = session_pair(batch.tables)
    frame = comparable_rows(batch.tables[chosen], prior_date)
    previous = frame.index[-2].strftime("%d %b %Y") if len(frame) > 1 else "unavailable"
    st.caption(
        f"{chosen}  ·  Previous {previous}  ·  Current {frame.index[-1]:%d %b %Y}"
        "  ·  Comparisons use unrounded values."
    )
    st.dataframe(breakdown(frame, rules), hide_index=True)
    if offline and not uploaded:
        st.caption(
            "Try DIP with Trend and momentum. Compare CROSS and HOLD with Fresh EMA crossover."
        )


def show_screener(
    root: Path,
    config: dict[str, str | None],
    *,
    offline: bool,
    market: bool = False,
    uploaded: Batch | None = None,
) -> None:
    with st.sidebar:
        batch = uploaded if uploaded is not None else _universe(root, config, offline)
    if market:
        # Keep a separate copy while the builder widgets are absent across reruns.
        if "saved_builder" not in st.session_state:
            st.session_state["saved_builder"] = {
                key: st.session_state[key]
                for key in st.session_state
                if key.startswith("screen_")
                and key
                not in {SAVED, "screen_symbols", "screen_universe", "screen_end", "screen_inspect"}
            }
        show_market(root, config, batch, offline=offline, uploaded=uploaded is not None)
        return
    saved = st.session_state.pop("saved_builder", {})
    with st.sidebar:
        preset, mode, count = _controls(saved)
        with st.expander("How rules work"):
            st.write(
                "Above tests the latest values. Crosses above also requires the prior left "
                "value to be at or below its comparison. Both sides can move."
            )
            st.write(
                "RVOL compares volume to the prior 20 sessions. High and low levels "
                "use the prior 252 sessions. An incomplete rule stays unknown unless "
                "another rule decides the result."
            )
    with st.container(key="ql_rules"):
        st.subheader("Screening rules")
        rules = _builder(preset, count, saved)
        st.caption("`" + f" {mode} ".join(r.label for r in rules) + "`")
    if batch is None:
        if st.session_state.get("screen_universe") == "Nifty 50":
            empty_view(
                "Screen the Nifty 50",
                "Check the member list in the sidebar, then click Load Nifty 50. "
                "Editing rules reuses the loaded prices.",
            )
        else:
            empty_view(
                "Build your watchlist",
                "Select stocks in the sidebar and click Load watchlist. Rule edits reuse prices.",
            )
        return
    _results(batch, rules, mode, offline, saved, uploaded=uploaded is not None)
