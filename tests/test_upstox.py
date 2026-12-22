"""Offline tests exercise the actual parser with simulated HTTP responses."""

from datetime import date
from unittest.mock import patch

import pytest
import requests

from quantlens.data.upstox import UpstoxError, fetch_daily_candles

KEY = "NSE_EQ|INE467B01029"
START = date(2025, 1, 1)
END = date(2025, 1, 31)
TOKEN = "fake-test-token"
FIRST = ["2025-01-01T00:00:00+05:30", 100, 104, 98, 101, 1500, 0]
LAST = ["2025-01-31T00:00:00+05:30", 110, 115, 107, 114, 2000, 0]


@pytest.fixture
def get():
    with patch("quantlens.data.upstox.requests.get") as mock_get:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "status": "success",
            "data": {"candles": [LAST, FIRST]},
        }
        yield mock_get


def test_v3_request_and_sorted_ohlcv(get):
    frame = fetch_daily_candles(KEY, START, END, access_token=TOKEN)
    get.assert_called_once_with(
        "https://api.upstox.com/v3/historical-candle/NSE_EQ%7CINE467B01029/days/1/2025-01-31/2025-01-01",
        headers={"Accept": "application/json", "Authorization": f"Bearer {TOKEN}"},
        timeout=(5, 20),
        allow_redirects=False,
    )
    assert frame.index.date.tolist() == [START, END]
    assert frame["close"].tolist() == [101, 114]
    assert frame["volume"].tolist() == [1500, 2000]


@pytest.mark.parametrize(
    ("key", "start", "end", "token"),
    [
        (KEY, START, END, "  "),
        ("TCS", START, END, TOKEN),
        (KEY, END, START, TOKEN),
        (KEY, "2025-01-01", END, TOKEN),
    ],
)
def test_invalid_input_never_contacts_upstox(get, key, start, end, token):
    with pytest.raises(ValueError):
        fetch_daily_candles(key, start, end, access_token=token)
    get.assert_not_called()


@pytest.mark.parametrize(
    ("status", "message"),
    [(401, "Access denied"), (403, "Access denied"), (429, "rate limit"), (500, "HTTP 500")],
)
def test_http_errors(get, status, message):
    get.return_value.status_code = status
    with pytest.raises(UpstoxError, match=message):
        fetch_daily_candles(KEY, START, END, access_token=TOKEN)


@pytest.mark.parametrize("error", [requests.Timeout(TOKEN), requests.ConnectionError(TOKEN)])
def test_network_errors_hide_credentials(get, error):
    get.side_effect = error
    with pytest.raises(UpstoxError) as caught:
        fetch_daily_candles(KEY, START, END, access_token=TOKEN)
    assert TOKEN not in str(caught.value)


def test_invalid_json(get):
    get.return_value.json.side_effect = ValueError("bad JSON")
    with pytest.raises(UpstoxError, match="invalid JSON"):
        fetch_daily_candles(KEY, START, END, access_token=TOKEN)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"status": "error"}, "successful"),
        ({"status": "success", "data": {}}, "missing"),
        ({"status": "success", "data": {"candles": []}}, "No candles"),
        ({"status": "success", "data": {"candles": [FIRST, FIRST]}}, "Duplicate"),
    ],
)
def test_bad_payloads(get, payload, message):
    get.return_value.json.return_value = payload
    with pytest.raises(UpstoxError, match=message):
        fetch_daily_candles(KEY, START, END, access_token=TOKEN)


def test_out_of_range_session(get):
    with pytest.raises(UpstoxError, match="outside"):
        fetch_daily_candles(KEY, END, END, access_token=TOKEN)
