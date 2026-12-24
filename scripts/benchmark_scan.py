"""Offline end-to-end timing for the Screener and Market using an isolated SQLite file."""

import argparse
from datetime import date
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import pandas as pd

from quantlens.analytics.analyzer import analyzer_history
from quantlens.analytics.market import market_overview
from quantlens.data.nse import Stock
from quantlens.screening.rules import PRESETS, screen
from quantlens.screening.universe import load_watchlist


def benchmark(size=50, repeats=3):
    """Time loading, screening and breadth. Keep assertions outside each timed section."""
    if not 1 <= size <= 50 or repeats < 1:
        raise ValueError("Choose 1 to 50 stocks and at least one repeat.")
    stocks = [Stock(f"S{i:02}", f"Example {i}", f"NSE_EQ|INE{i:09}") for i in range(size)]
    examples = [analyzer_history(s) for s in ("Uptrend", "Sideways", "Drop and recovery")]
    histories = {s.instrument_key: examples[i % 3] for i, s in enumerate(stocks)}
    end = date(2025, 12, 31)
    rules = PRESETS["Trend and momentum"]

    def fake_fetch(key, *args, **kwargs):
        return histories[key].copy()

    with (
        TemporaryDirectory() as tmp,
        patch("requests.sessions.Session.request", side_effect=AssertionError("Unexpected HTTP")),
        patch("quantlens.data.cache.fetch_daily_candles", side_effect=fake_fetch) as provider,
    ):
        db = Path(tmp) / "scan.db"

        def run(previous=None):
            start = perf_counter()
            batch = load_watchlist(stocks, end, db_path=db, access_token="fake", previous=previous)
            results = screen(batch.tables, rules)
            market = market_overview(batch)
            breadth = market.breadth()
            elapsed = perf_counter() - start
            assert len(batch.tables) == size and not batch.failures
            assert provider.call_count == size, "Unexpected provider call count"
            return batch, results, market.stocks, breadth, elapsed

        first, expected, overview, counts, cold = run()
        assert first.cached == 0

        def repeat(previous=None):
            batch, results, stocks_view, breadth, elapsed = run(previous)
            assert batch.cached == size
            assert batch.reused == (size if previous is not None else 0)
            for symbol in first.tables:
                pd.testing.assert_frame_equal(
                    first.tables[symbol], batch.tables[symbol], check_exact=True
                )
            pd.testing.assert_frame_equal(expected, results, check_exact=True)
            pd.testing.assert_frame_equal(overview, stocks_view, check_exact=True)
            assert counts == breadth
            return batch, elapsed

        # Alternate the two paths on the same database, with no network latency.
        recomputed, reused = [], []
        previous = first
        for _ in range(repeats):
            _, baseline = repeat()
            previous, optimized = repeat(previous)
            recomputed.append(baseline)
            reused.append(optimized)

    print(f"{size} synthetic stocks x {len(examples[0])} sessions | no HTTP")
    print(f"Empty SQLite with simulated prices: {cold:.3f} s")
    print(f"SQLite + recompute, median of {repeats}: {median(recomputed):.3f} s")
    print(f"SQLite + reuse, median of {repeats}: {median(reused):.3f} s")
    print(f"Speed ratio: {median(recomputed) / median(reused):.2f}x")
    print(f"Reused snapshots: {previous.reused}/{size}")
    print("Identical snapshots, screen and breadth. Zero additional provider calls.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stocks", type=int, default=50)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    benchmark(args.stocks, args.repeats)
