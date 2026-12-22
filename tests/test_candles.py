"""Synthetic daily candles. No network connection or Upstox token required."""

import pandas as pd
import pytest

from quantlens.data.candles import parse_daily_candles

FRIDAY = ["2025-01-03T00:00:00+05:30", 100, 110, 98, 105, 1200, 0]
MONDAY = ["2025-01-06T00:00:00+05:30", 105, 112, 101, 108.5, 1500, 0]


def test_sorts_sessions_without_inventing_weekend_prices():
    frame = parse_daily_candles([MONDAY, FRIDAY])
    assert frame.columns.tolist() == ["open", "high", "low", "close", "volume"]
    assert frame.index.name == "date"
    assert frame.index.tolist() == [pd.Timestamp("2025-01-03"), pd.Timestamp("2025-01-06")]
    assert frame.iloc[0].tolist() == [100, 110, 98, 105, 1200]
    assert frame["close"].tolist() == [105, 108.5]


def test_utc_timestamp_uses_the_indian_trading_date():
    candle = ["2025-01-05T18:30:00+00:00", *MONDAY[1:]]
    assert parse_daily_candles([candle]).index[0] == pd.Timestamp("2025-01-06")


def test_flat_candle_with_zero_volume_is_valid():
    candle = [MONDAY[0], 100, 100, 100, 100, 0, 0]
    assert parse_daily_candles([candle]).iloc[0]["volume"] == 0


def test_duplicate_session_is_rejected():
    same_session = ["2025-01-05T18:30:00+00:00", *MONDAY[1:]]
    with pytest.raises(ValueError, match="Duplicate"):
        parse_daily_candles([MONDAY, same_session])


def test_missing_data_is_rejected():
    with pytest.raises(ValueError, match="No daily candles"):
        parse_daily_candles([])


def test_incomplete_candle_is_rejected():
    with pytest.raises(ValueError, match="seven fields"):
        parse_daily_candles([FRIDAY[:-1]])


@pytest.mark.parametrize(
    ("field", "bad_value", "message"),
    [
        (0, "invalid", "timestamp"),
        (0, "2025-01-03T00:00:00", "time zone"),
        (1, 111, "daily range"),
        (4, 97, "daily range"),
        (3, 0, "price"),
        (1, None, "price"),
        (2, float("inf"), "price"),
        (4, float("nan"), "price"),
        (5, -1, "volume"),
        (5, 1.5, "volume"),
    ],
)
def test_invalid_field_is_rejected(field, bad_value, message):
    candle = FRIDAY.copy()
    candle[field] = bad_value
    with pytest.raises(ValueError, match=message):
        parse_daily_candles([candle])
