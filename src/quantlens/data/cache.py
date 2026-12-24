"""Persistent SQLite cache for completed daily Upstox price ranges."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from time import time

import pandas as pd

from quantlens.data.candles import IST, parse_daily_candles
from quantlens.data.upstox import fetch_daily_candles

TTL_SECONDS = 24 * 60 * 60


@dataclass(frozen=True)
class History:
    prices: pd.DataFrame
    cached: bool
    fetched_at: float


def _create_tables(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS daily_candles (
            instrument_key TEXT NOT NULL,
            session_date TEXT NOT NULL,
            open REAL NOT NULL,
            high REAL NOT NULL,
            low REAL NOT NULL,
            close REAL NOT NULL,
            volume INTEGER NOT NULL CHECK (volume >= 0),
            PRIMARY KEY (instrument_key, session_date)
        );

        CREATE TABLE IF NOT EXISTS cached_ranges (
            instrument_key TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            fetched_at REAL NOT NULL,
            row_count INTEGER NOT NULL CHECK (row_count > 0),
            PRIMARY KEY (instrument_key, start_date, end_date)
        );
    """)


def _read(db: sqlite3.Connection, key: str, start: str, end: str) -> History | None:
    # One query reads the metadata and its candles from the same SQLite snapshot.
    rows = db.execute(
        """
        SELECT r.fetched_at, r.row_count, c.session_date,
               c.open, c.high, c.low, c.close, c.volume
        FROM cached_ranges AS r
        JOIN daily_candles AS c ON c.instrument_key = r.instrument_key
          AND c.session_date BETWEEN r.start_date AND r.end_date
        WHERE r.instrument_key = ? AND r.start_date = ? AND r.end_date = ?
        ORDER BY c.session_date
        """,
        (key, start, end),
    ).fetchall()
    if not rows:
        return None
    fetched_at, expected_count = rows[0][:2]
    if (
        type(fetched_at) not in (int, float)
        or not 0 <= time() - fetched_at < TTL_SECONDS
        or len(rows) != expected_count
    ):
        return None

    # Reuse the same OHLCV validation on disk and on the network.
    candles = [[f"{day}T00:00:00+05:30", *values, 0] for _, _, day, *values in rows]
    try:
        prices = parse_daily_candles(candles)
        if any(
            day.date().isoformat() != row[2] for day, row in zip(prices.index, rows, strict=True)
        ):
            return None
        return History(prices, True, fetched_at)
    except (ValueError, OverflowError):
        return None


def _store(db: sqlite3.Connection, key: str, start: str, end: str, result: History) -> None:
    # Replace a range atomically. Remove obsolete sessions after provider corrections.
    # Any overlapping range must be rechecked before we trust it again.
    with db:
        db.execute(
            """DELETE FROM cached_ranges
               WHERE instrument_key = ? AND start_date <= ? AND end_date >= ?""",
            (key, end, start),
        )
        db.execute(
            "DELETE FROM daily_candles WHERE instrument_key = ? AND session_date BETWEEN ? AND ?",
            (key, start, end),
        )
        db.executemany(
            """INSERT INTO daily_candles
               (instrument_key, session_date, open, high, low, close, volume)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                (key, day.date().isoformat(), *values)
                for day, *values in result.prices.itertuples(name=None)
            ],
        )
        db.execute(
            """INSERT INTO cached_ranges
               (instrument_key, start_date, end_date, fetched_at, row_count)
               VALUES (?, ?, ?, ?, ?)""",
            (key, start, end, result.fetched_at, len(result.prices)),
        )


def load_history(
    instrument_key: str,
    from_date: date,
    to_date: date,
    *,
    db_path: Path,
    access_token: str = "",
    refresh: bool = False,
) -> History:
    """Return an exact cached range or fetch fresh prices. Only cache past sessions."""
    if type(from_date) is not date or type(to_date) is not date or from_date > to_date:
        raise ValueError("Use a valid start and end date in chronological order.")
    if to_date >= datetime.now(IST).date():
        raise ValueError("Choose an end date before today in India.")

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    start, end = from_date.isoformat(), to_date.isoformat()
    with closing(sqlite3.connect(db_path, timeout=5)) as db:
        _create_tables(db)
        if not refresh:
            saved = _read(db, instrument_key, start, end)
            if saved is not None:
                return saved

        # No transaction is open during the network call. Failed requests preserve prior data.
        prices = fetch_daily_candles(instrument_key, from_date, to_date, access_token=access_token)
        result = History(
            prices.astype(dict.fromkeys(["open", "high", "low", "close"], float)), False, time()
        )
        _store(db, instrument_key, start, end, result)
        return result
