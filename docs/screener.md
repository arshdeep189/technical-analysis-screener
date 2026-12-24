# QuantLens · Phase 5.1 · Multi-condition screener

Use **Screener** to check the latest completed session across a watchlist. Use **Stock Analyzer** to inspect individual charts. This step supports a manually selected NSE watchlist and eight synthetic examples. A preset list of Nifty 50 constituents is a later step.

## Run it

With the project virtual environment active, extract the ZIP into the repository root and allow the two existing files to be replaced. The package leaves your local environment and price database untouched. Run these commands from the project root.

```powershell
python -m pytest -q
python -m ruff check .
python -m streamlit run app.py
```

In **Screener → Offline demo** the data ends on 31 Dec 2025. No credentials, network or SQLite database are needed. If the sidebar is collapsed, expand it to see the controls.

## First exercise · a trend and a crossover

1. Leave **Starting rules** on **Trend and momentum**. With AND, four stocks match, three fail and one is undetermined. Select **DIP** under **Rule breakdown**.
2. Read its EMA 20 of 145.3040, SMA 50 of 138.0980 and MACD of −0.4690. EMA 20 is above SMA 50, but MACD is below zero. The MACD calculation uses the 12- and 26-session EMAs with the existing Phase 3 initialization.
3. Change **Combine rules** to OR. DIP becomes the fifth match. Switch to AND, then choose **Fresh EMA crossover**. Leave **Matches only** off so you can inspect both CROSS and HOLD.
4. Compare the two rows below. Change the operator from **crosses above** to **>**. Both fictional stocks now match.

| Symbol | Previous EMA 20 | Previous SMA 50 | Latest EMA 20 | Latest SMA 50 | Above | Crossed above |
|---|---:|---:|---:|---:|---|---|
| CROSS | 100.0000 | 100.0000 | 100.9524 | 100.2000 | Yes | Yes |
| HOLD | 100.9524 | 100.2000 | 102.0045 | 100.4400 | Yes | No |

A crossover compares both series on each of two consecutive available sessions. For a move above, the previous left side must be less than or equal to the previous right side. Now it must be strictly greater. For a move below, reverse both inequalities. Equality today alone never counts as a cross. Missing readings stay unknown. The engine never searches past a missing reading to find a more convenient pair.

## Build your own screen

Choose a starting preset and set **Number of rules** to any value from one to six. Each row has an indicator, operator and either a related indicator or a number. For numeric comparisons, edit **Threshold**. Results update when you edit the rules. One AND or OR setting applies to every row. The chart's custom parameters remain independent.

Try **RSI 14 < 30 AND RVOL 20 >= 2**. In the demo this selects DIP and SLIDE. RVOL 20 is the current volume divided by the mean of the preceding 20 sessions. A zero baseline leaves it undefined.

| Starting rules | Default conditions | Demo matches |
|---|---|---|
| Trend and momentum | EMA 20 > SMA 50 AND MACD > 0 | CROSS, HOLD, REBOUND, TREND |
| Fresh EMA crossover | EMA 20 crosses above SMA 50 | CROSS |
| MACD crossover | MACD crosses above its signal | CROSS |
| High relative volume | RVOL 20 ≥ 2 | CROSS, DIP, SLIDE |
| RSI below 30 | RSI 14 < 30 | DIP, SLIDE |
| 252-session breakout | Close > prior 252-session high AND RVOL 20 ≥ 2 | CROSS |
| SMA 50 crosses SMA 200 | SMA 50 crosses above SMA 200 | CROSS |

The breakout rule compares the latest close with the maximum high over the preceding 252 sessions. Excluding today's high makes the comparison meaningful. This requires 253 sessions, and the 252-session period is an approximation to one trading year. Change % is in percentage points. %B is a ratio where 1 is the upper band. The engine uses unrounded readings and treats [floating-point noise as a tie](engineering.md#numerical-ties). A tie can start a crossover but cannot complete it.

## Scan real stocks

1. Select **NSE stocks**, search by symbol or company, and choose the end date under **History through**. The default selection includes LT, TCS and INFY when available. Only past dates in India are selectable.
2. Click **Load watchlist**. Every exact range still valid in the 24-hour SQLite cache is reused. The app loads the remaining histories sequentially using the same six-year window as Stock Analyzer where available. A temporary failure may trigger [one retry](quality.md). Searching the directory uses its separate public download.
3. Change a rule or choose another preset. This uses the loaded snapshots. Changing the tickers or end date clears the displayed results until you load the new selection. A batch expires with its oldest cached price history.
4. Click a column header to sort. **Matches only** narrows the table. **Export matches** includes only passing symbols, their session dates, values and active rule expression. Use **Rule breakdown** to check previous and current comparisons for any eligible row.
5. Confirm the date shown above the results. It is the newest session actually returned in this watchlist. If every symbol ends early, this date can precede the requested date. No separate exchange calendar is consulted.

## What happens with unavailable data?

- With AND, any failed rule settles the result. Otherwise all must pass.
- With OR, any passing rule settles the result. Otherwise all must fail for a definite rejection.
- **Incomplete** means missing information still prevents a decision. NEW has ten sessions, so its long averages are missing. A price-only rule can still work.
- **Missing prior session** leaves Change % and crossovers unavailable. The current close can still satisfy a level rule. The Screener and Market use the same pair of observed dates.
- **Stale** means a symbol's last candle predates the latest available session in this batch. Its values are shown with their actual date and excluded from matches.
- **Loading details** identifies failed requests. Other stocks remain usable. An access denial or rate-limit response stops further price requests in that run, while available cache entries remain accessible. Correct the issue and load again.
- **Undetermined** counts incomplete, stale and failed symbols. No missing value is silently replaced with zero.

## Where to read the code

- `screening/rules.py` contains the indicator snapshot, comparisons, logic, breakdown and CSV export. Start with `evaluate()` and `combine()`.
- `screening/universe.py` builds the examples and loads selected stocks through the existing price cache.
- `ui/screener.py` connects sidebar settings and results to the engine.
- `tests/test_screening.py` and `tests/test_screener_app.py` cover formulas, dates, unavailable data, browser-facing controls, simulated API failures and cache reuse.
