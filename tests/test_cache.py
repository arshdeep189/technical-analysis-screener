"""Use a fresh temporary database for every test. Never touch the user's cache."""

import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from unittest.mock import patch

import pandas as pd
import pytest

from quantlens.data.cache import TTL_SECONDS, load_history
from quantlens.data.candles import IST, parse_daily_candles
from quantlens.data.upstox import UpstoxError

LT = "NSE_EQ|INE018A01030"
TCS = "NSE_EQ|INE467B01029"
START = date(2025, 1, 1)
END = date(2025, 1, 31)


def sample(close=108.5):
    return parse_daily_candles(
        [
            ["2025-01-02T00:00:00+05:30", 105, 112, 101, close, 1500, 0],
            ["2025-01-01T00:00:00+05:30", 100, 110, 98, 105, 1200, 0],
        ]
    )


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data" / "quantlens.db"


@pytest.fixture
def fetch():
    with patch("quantlens.data.cache.fetch_daily_candles", return_value=sample()) as request:
        yield request


def test_reopen_cache_without_token(path, fetch):
    first = load_history(LT, START, END, db_path=path, access_token="private-value")
    second = load_history(LT, START, END, db_path=path)
    assert not first.cached and second.cached
    assert first.fetched_at == second.fetched_at
    pd.testing.assert_frame_equal(first.prices, second.prices)
    fetch.assert_called_once_with(LT, START, END, access_token="private-value")
    assert b"private-value" not in path.read_bytes()


def test_different_stocks_can_share_dates(path, fetch):
    load_history(LT, START, END, db_path=path)
    fetch.return_value = sample(110.5)
    load_history(TCS, START, END, db_path=path)
    assert load_history(LT, START, END, db_path=path).prices.iloc[-1]["close"] == 108.5
    assert load_history(TCS, START, END, db_path=path).prices.iloc[-1]["close"] == 110.5
    assert fetch.call_count == 2


def test_refresh_replaces_instead_of_duplicating(path, fetch):
    load_history(LT, START, END, db_path=path)
    fetch.return_value = sample(107.5)
    fresh = load_history(LT, START, END, db_path=path, refresh=True)
    assert not fresh.cached
    saved = load_history(LT, START, END, db_path=path)
    assert saved.cached and saved.prices.iloc[-1]["close"] == 107.5
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT COUNT(*) FROM daily_candles").fetchone() == (2,)
        assert db.execute("SELECT COUNT(*) FROM cached_ranges").fetchone() == (1,)


def test_failed_refresh_preserves_prior_data(path, fetch):
    first = load_history(LT, START, END, db_path=path)
    fetch.side_effect = UpstoxError("Access denied")
    with pytest.raises(UpstoxError):
        load_history(LT, START, END, db_path=path, refresh=True)
    cached = load_history(LT, START, END, db_path=path)
    assert cached.cached
    pd.testing.assert_frame_equal(cached.prices, first.prices)


def test_write_failure_rolls_back_whole_refresh(path, fetch):
    first = load_history(LT, START, END, db_path=path)
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TRIGGER fail_write BEFORE INSERT ON cached_ranges
                      BEGIN SELECT RAISE(ABORT, 'write failed'); END""")
    fetch.return_value = sample(109)
    with pytest.raises(sqlite3.IntegrityError, match="write failed"):
        load_history(LT, START, END, db_path=path, refresh=True)
    saved = load_history(LT, START, END, db_path=path)
    assert saved.cached
    pd.testing.assert_frame_equal(saved.prices, first.prices)


def test_expires_after_one_day(path, fetch):
    first = load_history(LT, START, END, db_path=path)
    with patch("quantlens.data.cache.time", return_value=first.fetched_at + TTL_SECONDS):
        assert not load_history(LT, START, END, db_path=path).cached
    assert fetch.call_count == 2


def test_damaged_cache_is_refetched(path, fetch):
    load_history(LT, START, END, db_path=path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM daily_candles WHERE session_date = '2025-01-02'")
    repaired = load_history(LT, START, END, db_path=path)
    assert not repaired.cached and len(repaired.prices) == 2
    assert fetch.call_count == 2


def test_overlapping_request_is_not_a_full_hit(path, fetch):
    load_history(LT, START, END, db_path=path)
    short_end = date(2025, 1, 3)
    assert not load_history(LT, START, short_end, db_path=path).cached
    assert load_history(LT, START, short_end, db_path=path).cached
    assert not load_history(LT, START, END, db_path=path).cached
    assert fetch.call_count == 3


def test_nonoverlapping_ranges_coexist(path, fetch):
    load_history(LT, START, END, db_path=path)
    feb = sample()
    feb.index = feb.index + timedelta(days=33)
    fetch.return_value = feb
    load_history(LT, date(2025, 2, 1), date(2025, 2, 28), db_path=path)
    assert load_history(LT, START, END, db_path=path).cached
    assert fetch.call_count == 2


def test_reject_reversed_dates(path, fetch):
    with pytest.raises(ValueError, match="chronological"):
        load_history(LT, END, START, db_path=path)
    fetch.assert_not_called()


def test_skip_unfinished_session(path, fetch):
    today = datetime.now(IST).date()
    with pytest.raises(ValueError, match="before today"):
        load_history(LT, today, today, db_path=path)
    fetch.assert_not_called()
