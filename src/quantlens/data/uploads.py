"""Bounded, in-memory reading of daily OHLCV files."""

import csv
import re
from datetime import date
from io import StringIO

from quantlens.data.candles import parse_daily_candles

FIELDS = {"date", "open", "high", "low", "close", "volume"}


def read_prices(raw: bytes):
    if len(raw) > 2_000_000:
        raise ValueError("Choose a CSV of at most 2 MB.")
    try:
        rows = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        names = [v.strip().lower() for v in next(rows, [])]
        if len(set(names)) != len(names) or set(names) not in (FIELDS, FIELDS | {"symbol"}):
            raise ValueError("Expected date, open, high, low, close, volume and optional symbol.")
        grouped = {}
        count = 0
        for row in rows:
            if not row:
                continue
            count += 1
            if count > 20000 or len(row) != len(names):
                raise ValueError("Check column counts and the 20,000 row limit.")
            item = dict(zip(names, map(str.strip, row), strict=True))
            symbol = item.get("symbol", "UPLOAD").upper()
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9.&_-]{0,24}", symbol):
                raise ValueError(f"Invalid symbol on line {rows.line_num}.")
            try:
                day = date.fromisoformat(item["date"])
                if day.isoformat() != item["date"] or not 1900 <= day.year <= 2100:
                    raise ValueError
                prices = [float(item[k]) for k in ("open", "high", "low", "close")]
                volume = int(item["volume"])
                if not all(0.000001 <= p <= 1e10 for p in prices) or not 0 <= volume <= 10**14:
                    raise ValueError
            except ValueError:
                raise ValueError(
                    f"Line {rows.line_num}: check YYYY-MM-DD, prices and integer volume."
                ) from None
            grouped.setdefault(symbol, []).append([f"{day}T00:00:00+05:30", *prices, volume, 0])
            if len(grouped) > 50:
                raise ValueError("Use at most 50 symbols.")
    except (UnicodeError, csv.Error):
        raise ValueError("Use a valid comma-separated UTF-8 CSV.") from None
    if not grouped or any(len(group) < 2 for group in grouped.values()):
        raise ValueError("Include at least two daily rows per symbol.")
    return {name: parse_daily_candles(group) for name, group in grouped.items()}
