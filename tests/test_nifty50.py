"""Synthetic Nifty 50 constituents test the loader without network access."""

from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import demo_history
from quantlens.data.nifty50 import (
    SOURCES,
    Membership,
    fetch_members,
    parse_members,
    resolve_members,
)
from quantlens.data.nse import Stock

APP = Path(__file__).resolve().parents[1] / "app.py"


def sample(size=50):
    rows = ["Company Name,Industry,Symbol,Series,ISIN Code"]
    for n in range(size):
        symbol = "M&M" if n == 0 else f"STOCK{n}"
        rows.append(f'"Company, {n}",Industry {n % 5},{symbol},EQ,INE{n:09d}')
    return ("\ufeff" + "\r\n".join(rows) + "\r\n\r\n").encode()


def directory():
    return {
        m.symbol: Stock(m.symbol, m.company, f"NSE_EQ|{m.isin}") for m in parse_members(sample())
    }


def test_bom_quotes_blank_lines_mixed_case_and_punctuation():
    original = sample().replace(b"ISIN Code", b" ISIN   code ")
    members = parse_members(original)
    assert len(members) == 50
    assert members[0].symbol == "M&M"
    assert members[0].company == "Company, 0"
    assert len({m.industry for m in members}) == 5
    resolved = resolve_members(Membership(members, "test"), directory())
    assert len(resolved.stocks) == 50
    assert not resolved.renamed and not resolved.errors


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"<html>unavailable</html>",
        b"\xff",
        sample(49),
        sample(51),
        sample().replace(b"ISIN Code", b"OTHER"),
        sample().replace(b",EQ,", b",BE,", 1),
        sample().replace(b"INE000000001", b"INE000000000"),
        sample().replace(b"INE000000001", b"BAD"),
        sample().replace(b",STOCK1,", b",M&M,"),
        sample().replace(b"Industry 0", b"=1+1"),
        sample().replace(b"Industry 0", b""),
        sample().replace(b",STOCK1,", b",=1+1,"),
        sample() + b"bad,row",
    ],
)
def test_invalid_or_incomplete_list_is_rejected(bad):
    with pytest.raises(ValueError):
        parse_members(bad)


def test_mismatched_missing_ambiguous_and_renamed_securities():
    stocks = directory()
    stocks.pop("STOCK1")
    stocks["STOCK2"] = Stock("STOCK2", "Wrong security", "NSE_EQ|INE987654321")
    stocks["SECOND"] = Stock("SECOND", "Duplicate", stocks["STOCK3"].instrument_key)
    alias = stocks.pop("STOCK4")
    stocks["OLD"] = Stock("OLD", alias.name, alias.instrument_key)
    resolution = resolve_members(Membership(parse_members(sample()), "test"), stocks)
    assert len(resolution.stocks) == 47
    assert set(resolution.errors) == {"STOCK1", "STOCK2", "STOCK3"}
    assert resolution.renamed == {"STOCK4": "OLD"}
    assert alias in resolution.stocks


@pytest.mark.parametrize("first", [requests.Timeout("timeout"), Mock(content=b"blocked")])
def test_public_fallback_and_no_token(first):
    with patch("requests.get", side_effect=[first, Mock(content=sample())]) as get:
        data = fetch_members()
    assert data.source == "NSE Indices" and data.received.tzinfo is not None
    assert [call.args[0] for call in get.call_args_list] == list(SOURCES.values())
    assert all("Authorization" not in call.kwargs["headers"] for call in get.call_args_list)


def test_both_sources_fail_safely():
    with patch("requests.get", side_effect=requests.Timeout("private content")) as get:
        with pytest.raises(RuntimeError, match="NSE archive") as exc:
            fetch_members()
    assert "private content" not in str(exc.value) and get.call_count == 2


def _app():
    app = AppTest.from_file(str(APP), default_timeout=45).run()
    app.segmented_control(key="workspace").set_value("Screener").run()
    assert app.selectbox(key="screen_universe").value == "My watchlist"
    app.selectbox(key="screen_universe").select("Nifty 50").run()
    assert not app.exception
    return app


def _load(app):
    load = next(b for b in app.button if b.label == "Load Nifty 50")
    load.click().run()
    assert not app.exception and not app.error


def test_index_load_reuses_snapshots_and_sqlite_and_keeps_50_as_denominator(tmp_path):
    stocks = directory()
    stocks.pop("STOCK1")
    config = {
        "DEMO_MODE": "false",
        "DATABASE_PATH": str(tmp_path / "db"),
        "UPSTOX_ACCESS_TOKEN": "test",
    }
    with patch("requests.get", return_value=Mock(content=sample())):
        membership = fetch_members()
    prices = demo_history("Uptrend")
    requested = []

    def fetch(key, *args, **kwargs):
        requested.append(key)
        if key.endswith("002"):
            raise ValueError("Price missing")
        return prices

    with (
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=stocks),
        patch("quantlens.ui.nifty50.load_members", return_value=membership),
        patch("quantlens.data.cache.fetch_daily_candles", side_effect=fetch),
        patch("requests.get", side_effect=AssertionError("Unexpected network")),
    ):
        app = _app()
        app.date_input(key="screen_end").set_value(date(2025, 12, 31)).run()
        assert not requested and not app.metric
        assert any("49 of 50" in c.value for c in app.caption)
        _load(app)
        assert len(requested) == 49 and "NSE_EQ|INE000000001" not in requested
        assert [m.value for m in app.metric] == ["50", "48", "0", "2"]
        assert len(app.dataframe[0].value) == 48
        assert "Industry" in app.dataframe[0].value
        app.selectbox(key="screen_preset").select("RSI below 30").run()
        assert app.metric[1].value == "0" and len(requested) == 49
        _load(app)
        assert len(requested) == 50 and requested[-1].endswith("002")
        assert any("48 from SQLite" in c.value for c in app.caption)
        app.selectbox(key="screen_universe").select("My watchlist").run()
        assert not app.metric and not app.get("download_button")
        assert not app.exception


def test_list_failure_allows_manual_upload_or_watchlist():
    with (
        patch("dotenv.dotenv_values", return_value={"DEMO_MODE": "false"}),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=directory()),
        patch("quantlens.ui.nifty50.load_members", side_effect=RuntimeError("List unavailable")),
        patch("requests.get", side_effect=AssertionError("Unexpected network")),
    ):
        app = _app()
        assert app.error and not app.metric
        app.checkbox(key="index_manual").check().run()
        assert app.get("file_uploader") and not app.error and not app.metric
        app.selectbox(key="screen_universe").select("My watchlist").run()
        assert app.multiselect and not app.exception


def test_public_directory_timeout_retries_once():
    import json

    from quantlens.data.nse import NSE_URL, fetch_stocks

    equity = {
        "segment": "NSE_EQ",
        "instrument_type": "EQ",
        "isin": "INE018A01030",
        "instrument_key": "NSE_EQ|INE018A01030",
        "trading_symbol": "LT",
        "name": "LT",
    }
    reply = Mock(content=json.dumps([equity]).encode())
    with patch("requests.get", side_effect=[requests.Timeout(), reply]) as get:
        assert fetch_stocks()["LT"].instrument_key == equity["instrument_key"]
    assert get.call_count == 2
    get.assert_called_with(NSE_URL, timeout=(18, 30))
