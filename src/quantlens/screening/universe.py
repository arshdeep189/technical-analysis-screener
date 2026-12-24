"""Prepare tiny two-session snapshots from demo data or the existing SQLite price cache."""

import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from quantlens.analytics.analyzer import analyzer_history, range_start
from quantlens.data.cache import History, load_history
from quantlens.data.nifty50 import Membership
from quantlens.data.nse import Stock
from quantlens.data.upstox import UpstoxBlocked, UpstoxError, UpstoxUnavailable
from quantlens.screening.rules import snapshot


def _fingerprint(prices: pd.DataFrame) -> bytes:
    """Cover every validated bar, preserving integer volumes and trading dates."""
    digest = sha256(prices.index.to_numpy(dtype="datetime64[ns]").tobytes())
    for name in ("open", "high", "low", "close", "volume"):
        values = prices[name].to_numpy()
        digest.update(values.dtype.str.encode("ascii"))
        digest.update(values.tobytes())
    return digest.digest()


@dataclass(frozen=True)
class _Snapshot:
    instrument: str
    end: date
    fingerprint: bytes
    table: pd.DataFrame


@dataclass
class Batch:
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    failures: dict[str, str] = field(default_factory=dict)
    cached: int = 0
    oldest_fetch: float | None = None
    membership: Membership | None = None
    reused: int = 0
    # A single prior scan per Streamlit session. Keep private copies of just two rows.
    _snapshots: dict[str, _Snapshot] = field(default_factory=dict, repr=False)

    def add(self, stock: Stock, end: date, loaded: History, previous: "Batch | None"):
        fingerprint = _fingerprint(loaded.prices)
        prior = previous._snapshots.get(stock.symbol) if loaded.cached and previous else None
        if (
            prior is not None
            and prior.instrument == stock.instrument_key
            and prior.end == end
            and prior.fingerprint == fingerprint
        ):
            item = prior
            self.reused += 1
        else:
            item = _Snapshot(stock.instrument_key, end, fingerprint, snapshot(loaded.prices))
        self._snapshots[stock.symbol] = item
        self.tables[stock.symbol] = item.table.copy()
        self.cached += int(loaded.cached)
        if self.oldest_fetch is None or loaded.fetched_at < self.oldest_fetch:
            self.oldest_fetch = loaded.fetched_at


def _example(close, last_volume):
    close = np.round(np.asarray(close, dtype=float), 2)
    opening = np.r_[close[0], close[:-1]]
    volume = np.full(len(close), 10_000)
    volume[-1] = last_volume
    return pd.DataFrame(
        {
            "open": opening,
            "high": np.maximum(close, opening) + 1,
            "low": np.minimum(close, opening) - 1,
            "close": close,
            "volume": volume,
        },
        index=pd.bdate_range(end="2025-12-31", periods=len(close), name="date"),
    )


def demo_batch() -> Batch:
    """Synthetic symbols illustrate a fresh cross, an existing trend and a short history."""
    flat = np.full(300, 100.0)
    examples = {
        "CROSS": _example(np.r_[flat[:-1], 110], 30_000),
        "HOLD": _example(np.r_[flat[:-2], 110, 112], 12_000),
        "DIP": _example(
            np.r_[flat[:240], np.linspace(100, 160, 50), np.linspace(160, 132, 10)], 24_000
        ),
        "SLIDE": _example(np.r_[flat[:-1], 90], 25_000),
        "NEW": _example(np.arange(100, 110), 14_000),
        "TREND": analyzer_history("Uptrend"),
        "RANGE": analyzer_history("Sideways"),
        "REBOUND": analyzer_history("Drop and recovery"),
    }
    return Batch(tables={symbol: snapshot(prices) for symbol, prices in examples.items()})


def load_watchlist(
    stocks: Sequence[Stock],
    end: date,
    *,
    db_path: Path,
    access_token: str,
    previous: Batch | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> Batch:
    """Load sequentially, reusing the exact Stock Analyzer date range for each selection."""
    batch = Batch()
    start = max(date(2000, 1, 1), range_start(end, 72))
    blocked = None
    outages = 0
    for i, stock in enumerate(stocks, 1):
        try:
            loaded = load_history(
                stock.instrument_key,
                start,
                end,
                db_path=db_path,
                # load_history checks SQLite first. An empty token prevents an HTTP request.
                access_token=access_token if blocked is None else "",
            )
            if not loaded.cached:
                outages = 0
            batch.add(stock, end, loaded, previous)
        except UpstoxUnavailable as exc:
            outages += 1
            batch.failures[stock.symbol] = str(exc)
            if outages >= 2:
                blocked = "Price requests paused after two service failures. Try again later."
        except UpstoxBlocked as exc:
            blocked = str(exc)
            batch.failures[stock.symbol] = blocked
        except (ValueError, UpstoxError) as exc:
            if isinstance(exc, UpstoxError):
                outages = 0
            batch.failures[stock.symbol] = blocked or str(exc)
        except (OSError, sqlite3.Error):
            batch.failures[stock.symbol] = "Could not access the local price cache."
        if progress:
            progress(i, len(stocks))
    return batch
