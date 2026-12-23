"""Retrieve the Nifty 50 list and match its securities to the Upstox NSE directory."""

import csv
import io
import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

import requests

from quantlens.data.candles import IST
from quantlens.data.nse import Stock

SOURCES = {
    "NSE archive": "https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv",
    "NSE Indices": "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv",
}
HEADERS = {"company name", "industry", "symbol", "series", "isin code"}
SIZE = 50
MAX_BYTES = 256 * 1024


@dataclass(frozen=True)
class Member:
    symbol: str
    isin: str
    company: str
    industry: str


@dataclass(frozen=True)
class Membership:
    members: tuple[Member, ...]
    source: str
    received: datetime | None = None


@dataclass(frozen=True)
class Resolution:
    stocks: tuple[Stock, ...]
    errors: dict[str, str]
    renamed: dict[str, str]


def parse_members(raw: bytes) -> tuple[Member, ...]:
    """Reject partial lists, website error pages, duplicate IDs and invalid equity rows."""
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Use a non-empty Nifty 50 constituent CSV up to 256 KB.")
    try:
        content = raw.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(content, newline=""), strict=True)
        names = [" ".join(h.split()).casefold() for h in next(reader, [])]
        if len(set(names)) != len(names) or not HEADERS.issubset(names):
            raise ValueError("Expected Company Name, Industry, Symbol, Series and ISIN Code.")
        members = []
        symbols, isins = set(), set()
        for fields in reader:
            if not fields or not any(v.strip() for v in fields):
                continue
            if len(fields) != len(names):
                raise ValueError(f"Unexpected CSV column count on line {reader.line_num}.")
            item = dict(zip(names, (v.strip() for v in fields), strict=True))
            symbol = item["symbol"].upper()
            isin = item["isin code"].upper()
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9&.\-]*", symbol):
                raise ValueError(f"Invalid symbol on line {reader.line_num}.")
            if not re.fullmatch(r"IN[E9][A-Z0-9]{8}[0-9]", isin):
                raise ValueError(f"Invalid ISIN for {symbol}.")
            if item["series"].upper() != "EQ":
                raise ValueError(f"Expected the EQ series for {symbol}.")
            if symbol in symbols or isin in isins:
                raise ValueError(f"Duplicate symbol or ISIN for {symbol}.")
            for key in ("company name", "industry"):
                value = item[key]
                if not value or not value.isprintable() or value[0] in "=+-@":
                    raise ValueError(f"Invalid {key} for {symbol}.")
            symbols.add(symbol)
            isins.add(isin)
            members.append(Member(symbol, isin, item["company name"], item["industry"]))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValueError("Use the original UTF-8 constituent CSV.") from exc
    if len(members) != SIZE:
        raise ValueError(f"Expected {SIZE} unique Nifty 50 securities. Found {len(members)}.")
    return tuple(sorted(members, key=lambda m: m.symbol))


def fetch_members() -> Membership:
    """These public CSV downloads never receive the broker access token."""
    errors = []
    for source, url in SOURCES.items():
        try:
            response = requests.get(
                url,
                headers={
                    "Accept": "text/csv,*/*",
                    "User-Agent": "QuantLens/1.0 (index constituent lookup)",
                },
                timeout=(13, 20),
            )
            response.raise_for_status()
            return Membership(parse_members(response.content), source, datetime.now(IST))
        except requests.RequestException:
            errors.append(f"{source} unavailable.")
        except ValueError as exc:
            errors.append(f"{source} · {exc}")
    raise RuntimeError(" ".join(errors))


def resolve_members(membership: Membership, directory: Mapping[str, Stock]) -> Resolution:
    """Keep the index labels. Only a unique matching security may receive a price request."""
    by_key = defaultdict(list)
    for stock in directory.values():
        by_key[stock.instrument_key].append(stock)
    resolved, errors, renamed = [], {}, {}
    for member in membership.members:
        key = f"NSE_EQ|{member.isin}"
        candidates = by_key[key]
        existing = directory.get(member.symbol)
        if existing is not None and existing.instrument_key != key:
            errors[member.symbol] = "Symbol exists with a different ISIN in the NSE directory."
        elif not candidates:
            errors[member.symbol] = "ISIN missing from the NSE directory."
        elif len(candidates) != 1:
            errors[member.symbol] = "ISIN maps to multiple directory symbols."
        else:
            found = candidates[0]
            if found.symbol != member.symbol:
                renamed[member.symbol] = found.symbol
            resolved.append(Stock(member.symbol, member.company, found.instrument_key))
    return Resolution(tuple(resolved), errors, renamed)
