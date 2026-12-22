"""Convert Upstox daily candles for one NSE equity into a price history."""

from datetime import datetime, timedelta, timezone
from math import isfinite

import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))


def _session_date(timestamp: str) -> datetime:
    """Convert to exchange time before discarding the time of day."""
    if not isinstance(timestamp, str):
        raise ValueError("Expected an ISO timestamp.")
    try:
        instant = datetime.fromisoformat(timestamp)
    except ValueError as exc:
        raise ValueError("Invalid candle timestamp.") from exc
    if instant.tzinfo is None:
        raise ValueError("Candle timestamp needs a time zone.")
    local = instant.astimezone(IST)
    return datetime(local.year, local.month, local.day)


def parse_daily_candles(candles: list) -> pd.DataFrame:
    """Read data.candles for one stock. Return one row per session, oldest first."""
    if not isinstance(candles, list) or not candles:
        raise ValueError("No daily candles supplied.")

    rows = []
    for number, candle in enumerate(candles, start=1):
        if not isinstance(candle, list) or len(candle) != 7:
            raise ValueError(f"Candle {number} must contain seven fields.")

        timestamp, opening, high, low, close, volume, _open_interest = candle
        day = _session_date(timestamp)

        # A stock price must be a real, positive number. Reject JSON booleans too.
        for price in (opening, high, low, close):
            if type(price) not in (int, float) or not isfinite(price) or price <= 0:
                raise ValueError(f"Invalid price on {day.date()}.")

        if not (low <= opening <= high and low <= close <= high):
            raise ValueError(f"Open or close outside the daily range on {day.date()}.")

        if type(volume) is not int or volume < 0:
            raise ValueError(f"Expected non-negative integer volume on {day.date()}.")

        rows.append((day, opening, high, low, close, volume))

    columns = ["date", "open", "high", "low", "close", "volume"]
    frame = pd.DataFrame(rows, columns=columns).set_index("date")
    if frame.index.has_duplicates:
        raise ValueError("Duplicate trading date for this stock.")

    return frame.sort_index()
