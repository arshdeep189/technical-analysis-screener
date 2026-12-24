"""Upstox V3 historical data for an NSE equity or the Nifty 50 benchmark."""

import re
from datetime import date
from threading import Lock
from time import monotonic, sleep
from urllib.parse import quote

import pandas as pd
import requests

from quantlens.data.candles import parse_daily_candles

NIFTY_INDEX = "NSE_INDEX|Nifty 50"
BASE_URL = "https://api.upstox.com/v3/historical-candle"


class UpstoxError(RuntimeError):
    """A network, API or market data error safe to display to the user."""


class UpstoxBlocked(UpstoxError):
    """Authentication or rate limits prevent further requests in the current batch."""


class UpstoxUnavailable(UpstoxError):
    """Both attempts failed because the service or the connection was unavailable."""


# Share the pacing clock across Streamlit sessions in this Python process.
_GATE = Lock()
_next_slot = 0.0
MIN_INTERVAL = 0.2
RETRY_DELAY = 0.5


def _pace() -> None:
    global _next_slot
    with _GATE:
        delay = _next_slot - monotonic()
        if delay > 0:
            sleep(delay)
        _next_slot = monotonic() + MIN_INTERVAL


def _request(url: str, headers: dict[str, str]) -> requests.Response:
    """Retry an idempotent GET at most once. Never repeat an access denial or 429."""
    for attempt in range(2):
        if attempt:
            sleep(RETRY_DELAY)
        _pace()
        try:
            response = requests.get(url, headers=headers, timeout=(5, 20), allow_redirects=False)
        except requests.exceptions.SSLError:
            raise UpstoxBlocked("Secure connection to Upstox failed. Check TLS settings.") from None
        except requests.Timeout:
            message = "Upstox timed out. Try again later."
        except requests.ConnectionError:
            message = "Could not reach Upstox. Check the connection and try again."
        except requests.RequestException:
            raise UpstoxError("Could not complete the Upstox request.") from None
        else:
            if response.status_code not in (502, 503, 504):
                return response
            if isinstance(response.headers.get("Retry-After"), str):
                raise UpstoxBlocked("Upstox requested a pause. Try again later.")
            message = f"Upstox unavailable (HTTP {response.status_code}). Try again later."
    raise UpstoxUnavailable(message)


def fetch_daily_candles(
    instrument_key: str, from_date: date, to_date: date, *, access_token: str
) -> pd.DataFrame:
    """Fetch an inclusive date range, returning validated OHLCV rows oldest first."""
    if not access_token or not access_token.strip():
        raise ValueError("Set UPSTOX_ACCESS_TOKEN in your local .env file.")
    if instrument_key != NIFTY_INDEX and not re.fullmatch(
        r"NSE_EQ\|IN[A-Z0-9]{9}[0-9]", instrument_key
    ):
        raise ValueError("Expected an NSE_EQ equity key or the Nifty 50 index.")
    if type(from_date) is not date or type(to_date) is not date:
        raise ValueError("Use datetime.date objects for both dates.")
    if from_date > to_date:
        raise ValueError("The start date must be on or before the end date.")

    # The V3 route puts the end date first. Encode the pipe in NSE_EQ|<ISIN>.
    key = quote(instrument_key, safe="")
    url = f"{BASE_URL}/{key}/days/1/{to_date}/{from_date}"
    headers = {"Accept": "application/json", "Authorization": f"Bearer {access_token.strip()}"}
    response = _request(url, headers)

    if response.status_code in (401, 403):
        raise UpstoxBlocked("Access denied. Check the Upstox token and API permissions.")
    if response.status_code == 429:
        raise UpstoxBlocked("Upstox rate limit reached. Wait before retrying.")
    if response.status_code != 200:
        raise UpstoxError(f"Upstox request failed (HTTP {response.status_code}).")

    try:
        payload = response.json()
    except ValueError:
        raise UpstoxError("Upstox returned invalid JSON.") from None
    if not isinstance(payload, dict) or payload.get("status") != "success":
        raise UpstoxError("Upstox did not report a successful request.")
    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("candles"), list):
        raise UpstoxError("Upstox response is missing the candle list.")
    if not data["candles"]:
        raise UpstoxError("No candles in this range. Check trading days and listing date.")

    # Reuse the Phase 2.1 parser so all data follows the same rules.
    try:
        frame = parse_daily_candles(data["candles"])
    except ValueError as exc:
        raise UpstoxError(f"Invalid daily candle data. {exc}") from exc
    if frame.index[0].date() < from_date or frame.index[-1].date() > to_date:
        raise UpstoxError("Received a candle outside the requested dates.")
    return frame
