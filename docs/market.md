# QuantLens · Phase 6.1 · Market breadth

The **Market** workspace uses the entire loaded list. If the screener found five matches in the eight-stock demo, the Market page still considers all eight stocks. Otherwise the selected rules would bias the breadth figures.

## Try it

1. With the virtual environment active, run the checks below from the repository root. Choose **Screener → Offline demo** and enable **Matches only**.
2. Open **Market**. On 31 Dec 2025 the demo has six advances, two declines and zero unchanged. The mean daily change rounds to +0.43%. The labels and industries in this demo are fictional.
3. Hover over the heatmap. Click a group to inspect it and return via the path at the top. Look at Demo banks. Two of three stocks gained, yet the mean is negative because the third fell 10%.
4. Look under **Trend and momentum**. Five stocks closed above their SMA 50 out of seven eligible. NEW has a daily return but lacks 50 closing prices. It cannot be classified as above or below the average.
5. Use **Export breadth** to inspect the individual rows, including missing observations. Switch back to **Screener** to continue editing your rules.

```powershell
python -m pytest -q
python -m ruff check .
python -m streamlit run app.py
```

## Using the same Nifty 50 selection

Choose **NSE stocks → Nifty 50** in either workspace. Load it once. Switching between the two views reuses the same session snapshot while it is valid. If restarting Streamlit clears that snapshot, use the same dates and load again to reuse eligible SQLite entries. The sidebar shows the source counts and oldest fetch time. Selecting a new universe or date requires a new load.

**Compare Nifty 50** is an optional sidebar button. It asks for the index itself using the [Upstox daily history endpoint](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/). An uncached comparison requests the index separately. A transient failure can trigger [one retry](quality.md). The index must have the same two session dates as the breadth calculation. If the request fails or dates differ, the rest of the dashboard remains available. The difference is reported in percentage points. For example, a watchlist mean of +0.60% and an index move of +0.20% give +0.40 percentage points.

## How to read the figures

| Display | Method |
|---|---|
| Advances, declines and unchanged | Compare closing prices on the two most recent distinct session dates present in the loaded snapshots. Every eligible stock counts once. |
| Equal-weight mean | Average the eligible stock returns. Each stock has equal influence. The separate benchmark comes from the index's own prices. |
| Heatmap | Each stock has one unit of area within its group. Color indicates the sign and relative size of its change. Hover for the actual move. |
| Gainers and losers | Up to five strictly positive and five strictly negative moves. Ties use symbol order. |
| Above SMA 50 or 200 | Count the stocks closing strictly above each average. Only current sessions with the required values enter that average's denominator. |
| RSI extremes | Count RSI 14 strictly above 70 or below 30. Equality at either boundary is excluded. |
| Industry table | Average the available daily returns within each industry from the constituent file. Members and eligible counts show coverage. A custom watchlist lacks these labels and is treated as one group. |

The most recent observed date can be older than the date requested. No independent exchange calendar is used. An older last session is excluded from all latest readings. A missing previous session excludes the daily return but may leave a valid current indicator. If all sources omit the same day the app cannot detect the missing session. The Nifty 50 constituent list remains fixed when viewing earlier prices, so historical comparisons may have survivorship bias.
