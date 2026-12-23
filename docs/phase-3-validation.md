# QuantLens · Phase 3.10 · Combined indicator validation

## Run the checks

Activate the project virtual environment and run these commands from the repository root.

```powershell
python -m pytest -q
python -m ruff check .
python scripts/validate_all.py
python -m streamlit run app.py
```

The third command runs the seven individual validation scripts and a joint comparison. TA-Lib is an optional reference dependency for that command. If needed, install it in the active environment with `python -m pip install TA-Lib`. The app and normal test suite remain independent of TA-Lib. No reference check needs an Upstox token or a network request for market data.

## Review the result in the app

1. Select **Offline demo → Volume walkthrough** and move the slider between days 4 and 7. Both have RVOL of 3.00×. OBV is 1,400 on day 4 and −3,600 on day 7.
2. Select **Uptrend → All indicators**. The example has 260 sessions and all 10 indicators are available. The table compares the final two sessions using standard settings. The individual lesson controls do not change these settings.
3. Choose **Download indicator history**. The CSV contains 28 columns including date, OHLCV and 22 calculated series. Blank cells represent unavailable values. It includes the selected history, without API credentials, app configuration or cache metadata.
4. For NSE data, load one stock and switch views without clicking Refresh. With 23 normal trading sessions, the overview should show 8 of 10 ready. ADX needs another 5 and MACD another 11. Extend the selected history and load again to obtain the missing readings.

## All ten indicators

The session number is counted from the oldest candle, starting at 1. These are the earliest sessions that can provide complete readings under the chosen initialization rules. A zero volume baseline can still leave RVOL undefined. The overview evaluates the readings in the third column. Supporting columns remain available separately.

| Indicator | First complete session | Main columns | Supporting columns |
|---|---:|---|---|
| SMA (20) | 20 | `sma_20` | |
| EMA (20) | 20 | `ema_20` | |
| RSI (14) | 15 | `rsi_14` | |
| MACD (12, 26, 9) | 34 | `macd`, `signal`, `histogram` | |
| Bollinger Bands (20, 2) | 20 | `bb_upper`, `bb_middle`, `bb_lower` | `percent_b`, `bandwidth_pct` |
| ATR (14) | 15 | `atr_14` | `tr` |
| ADX (14) | 28 | `adx_14`, `plus_di`, `minus_di` | `dx` |
| Stochastic (14, 3, 3) | 18 | `slow_k`, `slow_d` | |
| OBV | 1 | `obv` | |
| RVOL (20) | 21 | `rvol_20` | `avg_volume_20` |

## Use the combined calculation

```python
from quantlens.data.demo import demo_history
from quantlens.indicators.engine import build_indicator_table

prices = demo_history("Uptrend")
history = build_indicator_table(prices)
print(history.tail(2).T)
print(history[["rsi_14", "adx_14", "obv", "rvol_20"]].iloc[-1])
```

Pass one instrument at a time with high, low, close and volume on a common chronological index. App data also includes the open for charts and export. The engine returns a new DataFrame with the input index. It keeps all warm-up rows. For a later screen, check the columns used by each condition before evaluating it. An unavailable reading must not count as a zero.

## What the validation covers

- Each earlier indicator's reference script checks its own scenarios, periods and warm-up behavior. The new volume script compares OBV with TA-Lib and both the shifted average and RVOL with independent pandas calculations. It also checks native TA-Lib RVOL on positive baselines when the installed version exposes that function.
- The integrated check uses three repeatable 260-session histories. It compares 22 series for each against TA-Lib, quantities derived from the reference bands and an independently shifted pandas volume average. All 66 comparisons check missing positions as well as values, with absolute tolerance 1e-8 and zero relative tolerance.
- Each history is truncated at 13 different session counts. The engine recalculates each shortened input from scratch and compares every available value with the same rows of the complete result. This gives 39 exact checks for inadvertent use of future sessions.
- Automated tests also cover empty and short inputs, equal closes, zero denominators, change of scale, invalid data, repeatable CSV export, incomplete history and simulated NSE cache reuse.

## Verification during development

The update was applied over Step 3.7. On Python 3.13.5 the full suite passed 324 tests and Ruff passed. All seven reference scripts and the combined checks passed with TA-Lib 0.8.4. An offline browser check downloaded and inspected the 260-row CSV. The NSE integration test used a simulated response. These checks establish calculation behavior on the tested inputs. They do not measure strategy returns or verify a live market data feed.
