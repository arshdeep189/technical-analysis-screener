"""Causal comparisons, cache invalidation, and failure isolation using synthetic histories."""

import sqlite3
from contextlib import closing
from datetime import date
from unittest.mock import Mock, patch

import pandas as pd
import pytest
import requests

from quantlens.analytics.analyzer import study_readings
from quantlens.analytics.market import market_overview
from quantlens.data import upstox
from quantlens.data.cache import TTL_SECONDS
from quantlens.data.candles import parse_daily_candles
from quantlens.data.demo import demo_history
from quantlens.data.nse import Stock
from quantlens.indicators.engine import IndicatorSettings
from quantlens.screening.rules import (
    ABOVE,
    MATCH,
    UNKNOWN,
    Rule,
    breakdown,
    comparable_rows,
    large_moves,
    matches_csv,
    screen,
    snapshot,
)
from quantlens.screening.universe import Batch, load_watchlist

END = date(2025, 12, 31)
STOCKS = [Stock(f"S{i}", f"Example {i}", f"NSE_EQ|INE{i:09}") for i in range(5)]
KEY = STOCKS[0].instrument_key
TOKEN = "fake-only"


def scan(db, stocks=STOCKS[:1], previous=None):
    return load_watchlist(stocks, END, db_path=db, access_token=TOKEN, previous=previous)


@pytest.fixture
def provider():
    with patch(
        "quantlens.data.cache.fetch_daily_candles", return_value=demo_history("Uptrend")
    ) as mock:
        yield mock


def test_only_previous_scan_can_reuse_indicators(tmp_path, provider):
    db = tmp_path / "prices.db"
    first = scan(db)
    expected = first.tables["S0"].copy()
    first.tables["S0"].iloc[-1, 0] = -100
    with patch("quantlens.screening.universe.snapshot", wraps=snapshot) as compute:
        second = scan(db, previous=first)
        assert second.reused == second.cached == 1
        compute.assert_not_called()
        pd.testing.assert_frame_equal(second.tables["S0"], expected, check_exact=True)
        # A new Streamlit session has no calculation cache of its own yet.
        separate = scan(db)
        assert separate.cached == 1 and separate.reused == 0
        compute.assert_called_once()
    provider.assert_called_once()


def edit_cache(db, sql):
    with closing(sqlite3.connect(db)) as connection, connection:
        connection.execute(sql, (KEY,))


def test_old_volume_correction_without_a_new_fetch_time(tmp_path, provider):
    db = tmp_path / "prices.db"
    first = scan(db, STOCKS[:2])
    edit_cache(
        db,
        """UPDATE daily_candles SET volume=volume+500
                      WHERE instrument_key=? AND session_date='2025-12-24'""",
    )
    second = scan(db, STOCKS[:2], first)
    assert second.cached == 2 and second.reused == 1 and provider.call_count == 2
    changed = provider.return_value.copy()
    changed.loc["2025-12-24", "volume"] += 500
    pd.testing.assert_frame_equal(second.tables["S0"], snapshot(changed), check_exact=True)
    assert second.tables["S0"].rvol.iloc[-1] != first.tables["S0"].rvol.iloc[-1]


def test_symbol_reassignment_cannot_inherit_a_snapshot(tmp_path, provider):
    db = tmp_path / "prices.db"
    first = scan(db, STOCKS[:2])
    renamed = Stock("S0", "Another listing", STOCKS[1].instrument_key)
    second = scan(db, [renamed], first)
    assert second.cached == 1 and second.reused == 0
    assert provider.call_count == 2


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE daily_candles SET high=-1 WHERE instrument_key=?",
        "DELETE FROM daily_candles WHERE instrument_key=? AND session_date='2025-12-31'",
        "UPDATE cached_ranges SET fetched_at='invalid' WHERE instrument_key=?",
        # Valid ISO in compact form, but invalid as an ordered SQLite session key.
        "UPDATE daily_candles SET session_date='20241224' "
        "WHERE instrument_key=? AND session_date='2025-12-24'",
        "UPDATE daily_candles SET session_date='2025-12-24X' "
        "WHERE instrument_key=? AND session_date='2025-12-24'",
    ],
)
def test_corrupt_ranges_are_reloaded_even_when_a_snapshot_exists(tmp_path, provider, sql):
    db = tmp_path / "prices.db"
    first = scan(db)
    edit_cache(db, sql)
    second = scan(db, previous=first)
    assert provider.call_count == 2
    assert second.cached == second.reused == 0
    assert "S0" in second.tables


def test_expiry_does_not_fall_back_to_stale_signals(tmp_path, provider):
    db = tmp_path / "prices.db"
    first = scan(db)
    provider.side_effect = upstox.UpstoxBlocked("Authentication failed")
    with patch("quantlens.data.cache.time", return_value=first.oldest_fetch + TTL_SECONDS):
        second = scan(db, previous=first)
    assert not second.tables and not second.reused
    assert second.failures == {"S0": "Authentication failed"}


def test_gap_disables_cross_and_daily_return_but_preserves_levels():
    data = {"close": [98.0, 110.0], "change_pct": [0.0, 12.24], "rsi": 50, "rvol": 2}
    regular = pd.DataFrame(data, index=pd.to_datetime(["2025-01-03", "2025-01-06"]))
    gap = regular.set_axis(pd.to_datetime(["2025-01-02", "2025-01-06"]))
    originals = gap.copy()
    tables = {"A": regular, "B": gap}
    rules = [Rule("close", ABOVE, 100), Rule("change_pct", ">", 5)]
    results = screen(tables, rules)
    assert results.Result.tolist() == [MATCH, UNKNOWN]
    assert pd.isna(results["Change %"].iloc[1])
    assert b"B," not in matches_csv(results, rules, "AND")
    overview = market_overview(
        Batch(tables={s: f.assign(sma50=100, sma200=90) for s, f in tables.items()})
    )
    assert overview.moves.Symbol.tolist() == ["A"]
    report = breakdown(comparable_rows(gap, overview.previous), rules)
    assert report.Result.tolist() == [UNKNOWN, UNKNOWN]
    assert report.Previous.tolist() == ["—", "—"]
    assert screen(tables, [*rules, Rule("close", ">", 105)], "OR").Result.tolist() == [MATCH, MATCH]
    pd.testing.assert_frame_equal(gap, originals)


def reply(status=200):
    response = Mock(status_code=status, headers={})
    row = ["2025-12-31T00:00:00+05:30", 100, 110, 99, 101, 1000, 0]
    response.json.return_value = {"status": "success", "data": {"candles": [row]}}
    return response


@pytest.fixture
def http():
    with (
        patch.object(upstox, "_pace") as pace,
        patch.object(upstox, "sleep") as wait,
        patch.object(upstox.requests, "get") as get,
    ):
        yield get, pace, wait


def fetch():
    return upstox.fetch_daily_candles(KEY, END, END, access_token=TOKEN)


@pytest.mark.parametrize(
    "failure",
    [requests.Timeout(TOKEN), requests.ConnectionError(TOKEN), reply(502), reply(503), reply(504)],
)
def test_retry_once_recovers_a_transient_error(http, failure):
    get, pace, wait = http
    get.side_effect = [failure, reply()]
    assert fetch().close.iloc[0] == 101
    assert get.call_count == pace.call_count == 2
    wait.assert_called_once_with(upstox.RETRY_DELAY)


@pytest.mark.parametrize(
    "failure", [reply(401), reply(403), reply(429), requests.exceptions.SSLError(TOKEN)]
)
def test_permanent_failure_never_retried(http, failure):
    get, pace, wait = http
    get.side_effect = [failure]
    with pytest.raises(upstox.UpstoxBlocked) as error:
        fetch()
    assert TOKEN not in str(error.value)
    assert get.call_count == pace.call_count == 1
    wait.assert_not_called()


def test_honor_service_pause(http):
    get, _, wait = http
    response = reply(503)
    response.headers["Retry-After"] = "120"
    get.return_value = response
    with pytest.raises(upstox.UpstoxBlocked, match="pause"):
        fetch()
    get.assert_called_once()
    wait.assert_not_called()


def test_outage_stops_requests_but_preserves_cache_and_progress(tmp_path, http):
    db = tmp_path / "prices.db"
    get, _, wait = http
    get.return_value = reply()
    scan(db, [STOCKS[-1]])
    get.reset_mock()
    get.side_effect = requests.Timeout(TOKEN)
    progress = Mock()
    batch = load_watchlist(STOCKS, END, db_path=db, access_token=TOKEN, progress=progress)
    assert get.call_count == 4 and wait.call_count == 2
    assert list(batch.tables) == ["S4"] and batch.cached == 1
    assert len(batch.failures) == 4 and "paused" in batch.failures["S2"]
    assert TOKEN not in str(batch.failures)
    assert progress.call_count == 5
    progress.assert_called_with(5, 5)


def test_recovery_resets_outage_count(tmp_path, http):
    get, _, _ = http
    get.side_effect = [reply(502), reply(502), reply(), reply(504), reply(504), reply()]
    batch = scan(tmp_path / "prices.db", STOCKS[:4])
    assert list(batch.tables) == ["S1", "S3"]
    assert list(batch.failures) == ["S0", "S2"] and get.call_count == 6


def test_gate_waits_only_for_remaining_interval(monkeypatch):
    monkeypatch.setattr(upstox, "_next_slot", 0.0)
    with (
        patch.object(upstox, "monotonic", side_effect=[1, 1, 1.05, 1.2, 3, 3]),
        patch.object(upstox, "sleep") as wait,
    ):
        upstox._pace()
        upstox._pace()
        upstox._pace()
    wait.assert_called_once_with(pytest.approx(upstox.MIN_INTERVAL - 0.05))


def test_large_moves_require_a_comparable_session_and_leave_prices_untouched():
    def observation(change, previous="2025-01-03", last="2025-01-06"):
        return pd.DataFrame({"change_pct": [0.0, change]}, index=pd.to_datetime([previous, last]))

    frames = {
        "SMALL": observation(-24.99),
        "SPLIT_LIKE": observation(-50),
        "BOUNDARY": observation(25),
        "GAP": observation(60, "2025-01-02"),
        "STALE": observation(70, "2025-01-02", "2025-01-03"),
    }
    assert large_moves({}) == []
    assert large_moves(frames) == ["BOUNDARY", "SPLIT_LIKE"]
    assert frames["SPLIT_LIKE"].change_pct.iloc[-1] == -50


def test_storage_error_never_leaks_a_private_path(tmp_path):
    with patch("quantlens.screening.universe.load_history", side_effect=sqlite3.Error(TOKEN)):
        batch = scan(tmp_path / "prices.db")
    assert not batch.tables and "local price cache" in batch.failures["S0"]
    assert TOKEN not in str(batch.failures)


def test_unexpected_request_error_is_sanitized_without_retry(http):
    get, _, _ = http
    get.side_effect = requests.RequestException(TOKEN)
    with pytest.raises(upstox.UpstoxError) as error:
        fetch()
    assert TOKEN not in str(error.value)
    get.assert_called_once()


def test_rounded_tie_keeps_comparison_visible():
    data = pd.DataFrame({"close": [100.00001]})
    report = breakdown(data, [Rule("close", ">", 100)])
    assert report.Current.iloc[0] == "100.00001 > 100.0"
    assert report.Result.iloc[0] == "Pass"


def test_enforce_valid_input_types():
    with pytest.raises(ValueError, match="ISO timestamp"):
        parse_daily_candles([[None, 5, 6, 4, 6, 1, 0]])
    with pytest.raises(ValueError, match="at least one session"):
        screen({}, [Rule("close", ">", 100)])


def test_unusable_close_cannot_count_as_a_decline():
    frame = pd.DataFrame({"close": [100, 0]}, index=pd.to_datetime(["2025-01-03", "2025-01-06"]))
    market = market_overview(Batch(tables={"A": frame}))
    assert market.stocks.Status.iloc[0] == "Missing close"
    assert market.moves.empty and market.breadth()["Mean change"] is None


def test_reading_below_lower_band():
    frame = pd.DataFrame({"close": [80.0], "bb_lower": 90, "bb_middle": 100, "bb_upper": 110})
    row = study_readings(frame, ["Bollinger Bands"], [], IndicatorSettings()).iloc[0]
    assert row["At the selected close"].startswith("Below the lower band")
