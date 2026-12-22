"""Offline checks for directory parsing, download and stock selection."""

import gzip
import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from streamlit.testing.v1 import AppTest

from quantlens.data.nse import NSE_URL, fetch_stocks, parse_stocks

TCS = {
    "segment": "NSE_EQ",
    "instrument_type": "EQ",
    "isin": "INE467B01029",
    "instrument_key": "NSE_EQ|INE467B01029",
    "trading_symbol": "TCS",
    "name": "TATA CONSULTANCY SERV LT",
}
INFY = {
    **TCS,
    "isin": "INE009A01021",
    "instrument_key": "NSE_EQ|INE009A01021",
    "trading_symbol": "INFY",
    "name": "INFOSYS LIMITED",
}


def test_ticker_index_is_sorted_and_deduplicated():
    stocks = parse_stocks([TCS, INFY, TCS])
    assert list(stocks) == ["INFY", "TCS"]
    assert stocks["TCS"].instrument_key == TCS["instrument_key"]


def test_normalize_symbol_and_use_short_name():
    row = dict(TCS, name=" ", short_name="TCS Ltd", trading_symbol=" tcs ")
    assert parse_stocks([row])["TCS"].name == "TCS Ltd"


@pytest.mark.parametrize("series", ["EQ", "BE", "BZ", "SM", "ST"])
def test_supported_series(series):
    assert "TCS" in parse_stocks([dict(TCS, instrument_type=series)])


def test_skip_bad_rows_derivatives_other_exchanges_and_funds():
    rows = [
        None,
        dict(TCS, segment="BSE_EQ"),
        dict(TCS, instrument_type="FUT"),
        dict(TCS, trading_symbol=" "),
        dict(TCS, isin="INF467B01029", instrument_key="NSE_EQ|INF467B01029"),
        dict(TCS, instrument_key=INFY["instrument_key"]),
        INFY,
    ]
    assert list(parse_stocks(rows)) == ["INFY"]


def test_conflicting_ticker_keys_are_rejected():
    with pytest.raises(ValueError, match="Conflicting"):
        parse_stocks([TCS, dict(INFY, trading_symbol="TCS")])


@pytest.mark.parametrize("records", [[], {}, [None]])
def test_unusable_directory(records):
    with pytest.raises(ValueError):
        parse_stocks(records)


@pytest.mark.parametrize("compressed", [True, False])
def test_download_without_credentials(compressed):
    payload = json.dumps([TCS]).encode()
    with patch("quantlens.data.nse.requests.get") as get:
        get.return_value.content = gzip.compress(payload) if compressed else payload
        assert fetch_stocks()["TCS"].name == TCS["name"]
        get.assert_called_once_with(NSE_URL, timeout=(5, 30))


def test_network_failure():
    with patch("quantlens.data.nse.requests.get", side_effect=requests.Timeout):
        with pytest.raises(RuntimeError, match="download"):
            fetch_stocks()


def test_corrupt_directory():
    with patch("quantlens.data.nse.requests.get") as get:
        get.return_value.content = b"\x1f\x8b"
        with pytest.raises(RuntimeError, match="read"):
            fetch_stocks()


def test_picker_uses_selected_key_only_after_click(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "preview_nse.py"
    config = {"UPSTOX_ACCESS_TOKEN": "pretend", "DATABASE_PATH": str(tmp_path / "test.db")}
    with (
        patch("quantlens.ui.stock_picker.load_stocks", return_value=parse_stocks([INFY, TCS])),
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.data.upstox.requests.get") as get,
    ):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {
            "status": "success",
            "data": {"candles": [["2025-01-02T00:00:00+05:30", 100, 105, 95, 104, 45, 0]]},
        }
        app = AppTest.from_file(str(script), default_timeout=20).run()
        assert not app.exception
        assert app.selectbox[0].value == "TCS"
        assert "INFOSYS LIMITED" in app.selectbox[0].options[0]
        app.selectbox[0].select("INFY").run()
        get.assert_not_called()
        app.button[0].click().run()
        assert not app.exception and not app.error
        get.assert_called_once()
        assert "NSE_EQ%7CINE009A01021/days/1/" in get.call_args.args[0]
        assert app.dataframe[0].value.index[0].date() == date(2025, 1, 2)
        app.selectbox[0].select("TCS").run()
        assert len(app.dataframe) == 0
        get.assert_called_once()

        app.selectbox[0].select("INFY").run()
        app.button[0].click().run()
        assert "SQLite cache" in app.caption[-1].value
        get.assert_called_once()
        app.button[1].click().run()
        assert "Upstox API" in app.caption[-1].value
        assert get.call_count == 2
