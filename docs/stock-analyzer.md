# QuantLens · Phase 4.1 · Stock Analyzer

Use **Indicator Lab** for the Phase 3 lessons and fixed reference settings. Use **Stock Analyzer** to compare price, volume and indicators on the same trading dates. The chart uses daily candles. Each range changes how much history appears.

## First run

From the project root, with the virtual environment active, run the tests and start the app.

```powershell
python -m pytest -q
python -m ruff check .
python -m streamlit run app.py
```

The optional Phase 3 reference check still works with TA-Lib installed. Run `python scripts/validate_all.py` before starting Streamlit.

1. Select **Stock Analyzer → Offline demo → Uptrend**. Open the sidebar if it is collapsed. The initial view shows the last six months, SMA 50, EMA 20, volume and RSI 14.
2. Hover over a candle to read price, volume and indicators for one session. Drag horizontally to zoom, use the pan icon to move and double-click to reset.
3. Add **MACD** in **Indicator panels** and switch from **6M** to **1M**. The example ends on 31 Dec 2025 at ₹166.14 in both views. The last SMA 50, EMA 20 and MACD should stay the same. The period change uses a different starting close.
4. Select **Download OHLCV**. The one-month Uptrend example has 23 rows from 1 to 31 December 2025. It uses synthetic weekdays, including possible exchange holidays. The exported columns are date, open, high, low, close and volume. Dragging to zoom only changes the view. Use **Custom** to change the exported dates.
5. Select **Custom** and use 5 Dec 2025 for both dates. The daily percentage still compares two consecutive closes. Period change is blank because the selected range has just one close. Try 6–7 Dec for a weekend without sessions.

## Reading a candle

The body connects the open and close. The upper and lower wicks extend to the session high and low. A green candle means the close was at least the open. The volume bar uses that same color.

The daily percentage compares the latest selected close to the previous session's close. OBV uses that close-to-close direction too. For example, if the previous close was ₹105, an open at ₹100 and a close at ₹103 produce a green candle, a daily change of about −1.90% and a decrease in OBV by that day's volume.

## Why a 50-session line can appear in a one-month view

The data layer loads the history first. The indicator engine processes the data from oldest to newest. Only then does the analyzer restrict the displayed rows. On the first displayed day, a 50-session SMA can use that close plus the 49 earlier closes. Later prices never contribute to an earlier reading. A newly listed stock can lack the required earlier observations. In that case the chart omits unavailable values and the table shows a dash.

| Sidebar control | What it changes |
|---|---|
| Price overlays | SMA, EMA and Bollinger Bands use the rupee price axis. |
| Indicator panels | RSI, MACD, Stochastic, ATR, ADX with directional lines, OBV and RVOL each have their own scale. |
| Indicator settings | Periods count trading sessions. ATR and ADX share a Wilder period. MACD requires fast below slow. RVOL excludes the current session from its baseline. |
| Show volume | Toggles the volume bars. The calculations and export still use volume. |

The demo extends each Phase 3 pattern with earlier fictional weekdays. The 260 most recent OHLCV rows match the lab. Different starting dates can change cumulative values such as OBV and the initial values of smoothed indicators.

## Using NSE stocks

Keep the existing local environment configuration. Choose **NSE stocks** and search the sidebar by company name or symbol. Choose **History through** and click **Load daily prices**. The latest selectable date is yesterday in India. To study an older period, move this date back and load again.

The request covers up to six years ending on the chosen date, with a lower bound of 1 Jan 2000. Up to five years are available for display. The additional year helps initialize the indicators. Very long settings can need more history. The [Upstox V3 daily history documentation](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/) specifies the provider limits.

- Presets count calendar months back from the last available session. The start boundary is exclusive. Custom dates include both endpoints. Only available sessions appear.
- The displayed dates and session count identify the actual coverage. For example, the five-year preset can show a shorter period after a recent listing.
- Changing a preset, panel or setting reuses loaded candles. A load for the same instrument and exact dates can use the 24-hour SQLite cache. **Refresh from Upstox** explicitly requests new prices.
- The analyzer shows prices as supplied by the data source. Period change is a close-to-close price comparison. The app makes no additional adjustments for dividends or splits.
