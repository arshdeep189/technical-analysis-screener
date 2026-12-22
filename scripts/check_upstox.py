"""Make one explicit live request for the P2 TCS example, independent of app demo mode."""

from datetime import date
from pathlib import Path

import pandas as pd
from dotenv import dotenv_values

from quantlens.data.upstox import UpstoxError, fetch_daily_candles


def main() -> None:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    token = dotenv_values(env_file).get("UPSTOX_ACCESS_TOKEN") or ""
    start, end = date(2025, 1, 1), date(2025, 1, 31)
    try:
        frame = fetch_daily_candles("NSE_EQ|INE467B01029", start, end, access_token=token)
    except (UpstoxError, ValueError) as exc:
        raise SystemExit(str(exc)) from None

    print(f"TCS | {len(frame)} sessions | {frame.index[0].date()} to {frame.index[-1].date()}")
    print(frame.tail().to_string())
    # January 2025's P2 example had all 23 weekdays. Other months can have holidays.
    if frame.index.tolist() != pd.bdate_range(start, end).tolist():
        raise SystemExit("Session dates differ from the January 2025 P2 example. Review the data.")
    print("PASS - TCS session dates match the January 2025 P2 example.")


if __name__ == "__main__":
    main()
