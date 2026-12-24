"""Cross-sectional market breadth from unfiltered Phase 5 price snapshots."""

from dataclasses import dataclass
from math import isfinite

import pandas as pd

from quantlens.screening.comparison import change_pct, compare
from quantlens.screening.rules import session_pair
from quantlens.screening.universe import Batch

# These labels exist only to let the offline examples exercise industry grouping.
DEMO_GROUPS = {
    "CROSS": "Demo software",
    "HOLD": "Demo software",
    "DIP": "Demo software",
    "SLIDE": "Demo banks",
    "NEW": "Demo banks",
    "TREND": "Demo energy",
    "RANGE": "Demo energy",
    "REBOUND": "Demo banks",
}
SMA50, SMA200, HIGH_RSI, LOW_RSI = "Above SMA 50", "Above SMA 200", "RSI > 70", "RSI < 30"


@dataclass
class Overview:
    session: pd.Timestamp
    previous: pd.Timestamp | None
    stocks: pd.DataFrame

    @property
    def moves(self) -> pd.DataFrame:
        return self.stocks.dropna(subset=["Change %"])

    def breadth(self) -> dict:
        changes = self.moves["Change %"]
        return {
            "Advances": int((changes > 0).sum()),
            "Declines": int((changes < 0).sum()),
            "Unchanged": int((changes == 0).sum()),
            "Mean change": float(changes.mean()) if len(changes) else None,
        }

    def movers(self, rising: bool) -> pd.DataFrame:
        table = self.moves
        mask = table["Change %"] > 0 if rising else table["Change %"] < 0
        return (
            table.loc[mask, ["Symbol", "Close", "Change %"]]
            .sort_values(["Change %", "Symbol"], ascending=[not rising, True])
            .head(5)
        )

    def counts(self) -> dict[str, tuple[int, int]]:
        """Return numerator and denominator independently for each indicator."""
        data = self.stocks
        result = {}
        for label, key in ((SMA50, "SMA 50"), (SMA200, "SMA 200")):
            valid = data[["Close", key]].dropna()
            above = sum(compare(a, b) > 0 for a, b in valid.itertuples(index=False, name=None))
            result[label] = above, len(valid)
        rsi = data["RSI 14"].dropna()
        result[HIGH_RSI] = sum(compare(v, 70) > 0 for v in rsi), len(rsi)
        result[LOW_RSI] = sum(compare(v, 30) < 0 for v in rsi), len(rsi)
        return result

    def industries(self) -> pd.DataFrame:
        """Each eligible security has equal weight within its industry."""
        rows = []
        for industry, group in self.stocks.groupby("Industry", sort=True):
            values = group["Change %"].dropna()
            rows.append(
                {
                    "Industry": industry,
                    "Members": len(group),
                    "Eligible": len(values),
                    "Up": int((values > 0).sum()),
                    "Down": int((values < 0).sum()),
                    "Flat": int((values == 0).sum()),
                    "Mean change %": values.mean(),
                }
            )
        return pd.DataFrame(rows).sort_values(
            ["Mean change %", "Industry"], ascending=[False, True], ignore_index=True
        )


def _number(value):
    return float(value) if pd.notna(value) and isfinite(value) else float("nan")


def market_overview(batch: Batch, *, demo: bool = False) -> Overview:
    """Latest two distinct observed sessions. Never mix returns spanning different dates."""
    tables = {s: frame for s, frame in batch.tables.items() if not frame.empty}
    if not tables:
        raise ValueError("No price history available for this selection.")
    session, previous = session_pair(tables)
    groups = DEMO_GROUPS if demo else {}
    if batch.membership:
        groups = {member.symbol: member.industry for member in batch.membership.members}
    universe = set(batch.tables) | set(batch.failures)
    if batch.membership:
        universe.update(groups)
    rows = []
    for symbol in sorted(universe):
        frame = tables.get(symbol)
        row = {
            "Symbol": symbol,
            "Industry": groups.get(symbol, "Watchlist"),
            "Session": None,
            "Close": float("nan"),
            "Change %": float("nan"),
            "SMA 50": float("nan"),
            "SMA 200": float("nan"),
            "RSI 14": float("nan"),
            "Status": "Unavailable",
        }
        rows.append(row)
        if frame is None:
            continue
        day = frame.index[-1]
        row["Session"] = day.date().isoformat()
        if day != session:
            row["Status"] = "Older session"
            continue
        last = frame.iloc[-1]
        close = _number(last["close"])
        if not close > 0:
            row["Status"] = "Missing close"
            continue
        row.update(
            {
                "Close": close,
                "SMA 50": _number(last["sma50"]),
                "SMA 200": _number(last["sma200"]),
                "RSI 14": _number(last["rsi"]),
            }
        )
        if len(frame) < 2 or frame.index[-2] != previous:
            row["Status"] = "Missing prior session"
            continue
        prior = _number(frame["close"].iat[-2])
        if not prior > 0:
            row["Status"] = "Missing prior close"
            continue
        row["Change %"] = change_pct(close, prior)
        row["Status"] = "Included"
    return Overview(session, previous, pd.DataFrame(rows))


def index_change(prices: pd.DataFrame, overview: Overview) -> tuple[float, float]:
    """Require the index and stock moves to use the same pair of consecutive sessions."""
    if overview.previous is None or list(prices.index) != [overview.previous, overview.session]:
        raise ValueError("The index session dates differ from this scan. No comparison shown.")
    first, last = prices["close"].tolist()
    if not all(isfinite(x) and x > 0 for x in (first, last)):
        raise ValueError("Index closes must be positive and finite.")
    return float(last), change_pct(last, first)


def market_csv(overview: Overview, source: str) -> bytes:
    """Include missing rows, both session dates and the source for reproducible counts."""
    rows = overview.stocks.copy()
    rows.insert(0, "Universe", source)
    rows["As of"] = overview.session.date().isoformat()
    rows["Comparison date"] = overview.previous.date().isoformat() if overview.previous else ""
    for key in ("Symbol", "Industry"):
        rows[key] = rows[key].map(
            lambda s: "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
        )
    return rows.to_csv(index=False).encode("utf-8-sig")
