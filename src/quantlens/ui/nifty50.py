"""Nifty 50 membership controls, independent of requests for historical prices."""

import pandas as pd
import streamlit as st

from quantlens.data import nifty50
from quantlens.data.nifty50 import Membership, Resolution
from quantlens.data.nse import Stock
from quantlens.ui import stock_picker


@st.cache_data(ttl=6 * 60 * 60, show_spinner="Loading Nifty 50 members…")
def load_members() -> Membership:
    return nifty50.fetch_members()


def _refresh():
    load_members.clear()
    stock_picker.load_stocks.clear()
    st.session_state.pop("screen_loaded_batch", None)


def choose_members(directory: dict[str, Stock]) -> tuple[Membership, Resolution] | None:
    manual = st.checkbox("Use a downloaded CSV", key="index_manual")
    if manual:
        st.caption(
            "Upload the unedited Nifty 50 constituent file. The app checks its format "
            "but cannot verify the origin or date of an upload."
        )
        st.markdown(f"[Official CSV]({nifty50.SOURCES['NSE archive']})")
        file = st.file_uploader("Constituent CSV", type=["csv"], key="index_file")
        if file is None:
            return None
        try:
            membership = Membership(nifty50.parse_members(file.getvalue()), "Uploaded CSV")
        except ValueError as exc:
            st.error(str(exc))
            return None
    else:
        try:
            membership = load_members()
        except RuntimeError as exc:
            st.error(str(exc))
            st.caption("Retry or use a downloaded CSV above.")
            st.button("Retry list", on_click=_refresh)
            return None
        url = nifty50.SOURCES[membership.source]
        st.caption(
            f"[{membership.source}]({url}) · Retrieved {membership.received:%d %b %Y, %H:%M} IST"
        )
        st.button("Refresh member list", on_click=_refresh, help="Reload both public lists.")
    resolved = nifty50.resolve_members(membership, directory)
    st.caption(f"{len(resolved.stocks)} of {len(membership.members)} members linked by ISIN.")
    if resolved.errors:
        st.warning("Unlinked tickers will be excluded. See member details.")
    if resolved.renamed:
        st.caption("Some directory tickers differ. See member details for the exact matches.")
    with st.expander("Member details"):
        for symbol, reason in resolved.errors.items():
            st.text(f"{symbol} · {reason}")
        for symbol, alias in resolved.renamed.items():
            st.text(f"{symbol} · Upstox symbol {alias} · same ISIN")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Symbol": m.symbol,
                        "Company": m.company,
                        "Industry": m.industry,
                        "ISIN": m.isin,
                    }
                    for m in membership.members
                ]
            ),
            hide_index=True,
        )
    st.caption(
        "Changing the price date keeps this membership list. Historical scans "
        "can therefore have survivorship bias."
    )
    return membership, resolved
