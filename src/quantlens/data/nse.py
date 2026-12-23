"""Download the public Upstox NSE directory and keep the equity series used in P2."""

import gzip
import json
import re
import zlib
from dataclasses import dataclass

import requests

NSE_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
EQUITY_SERIES = ("EQ", "BE", "BZ", "SM", "ST")


@dataclass(frozen=True)
class Stock:
    symbol: str
    name: str
    instrument_key: str


def parse_stocks(records: list) -> dict[str, Stock]:
    """Build a ticker lookup. Never silently assign a ticker to two instruments."""
    if not isinstance(records, list):
        raise ValueError("Expected a list of NSE instruments.")

    stocks = {}
    for row in records:
        if not isinstance(row, dict) or row.get("segment") != "NSE_EQ":
            continue
        if row.get("instrument_type") not in EQUITY_SERIES:
            continue

        # EQ also contains funds. Keep the same share ISIN prefixes as P2.
        isin = row.get("isin")
        if not isinstance(isin, str) or not re.fullmatch(r"IN[E9][A-Z0-9]{8}[0-9]", isin):
            continue
        key = row.get("instrument_key")
        if key != f"NSE_EQ|{isin}":
            continue

        symbol = row.get("trading_symbol")
        name = row.get("name")
        if not isinstance(name, str) or not name.strip():
            name = row.get("short_name")
        if not all(isinstance(value, str) and value.strip() for value in (symbol, name)):
            continue

        symbol = symbol.strip().upper()
        if symbol in stocks and stocks[symbol].instrument_key != key:
            raise ValueError(f"Conflicting instrument keys for {symbol}.")
        stocks[symbol] = Stock(symbol, name.strip(), key)

    if not stocks:
        raise ValueError("No usable NSE stocks in the instrument file.")
    return dict(sorted(stocks.items()))


def fetch_stocks() -> dict[str, Stock]:
    """Download only public metadata. The Upstox account token is unnecessary here."""
    try:
        try:
            response = requests.get(NSE_URL, timeout=(5, 30))
        except requests.Timeout:
            # Retry this public directory once when connection setup is slow.
            response = requests.get(NSE_URL, timeout=(18, 30))
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError("Could not download the NSE list. Check your connection.") from exc

    try:
        payload = response.content
        # Some HTTP clients decode the gzip data automatically.
        if payload.startswith(b"\x1f\x8b"):
            payload = gzip.decompress(payload)
        records = json.loads(payload)
    except (OSError, EOFError, zlib.error, ValueError) as exc:
        raise RuntimeError("Could not read the NSE instrument file. Try again later.") from exc
    return parse_stocks(records)
