# How QuantLens evaluates a screen

[Demo](https://quantlens189.streamlit.app/) · [Project overview](../README.md) · [Sample CSV](../examples/two-stocks.csv)

## Two entry points, one calculation engine

| Entry point | Input | Scope |
| --- | --- | --- |
| [Public app](../src/public_demo.py) | Synthetic histories or a CSV | The selected symbol drives the chart. The full uploaded file drives screening and breadth. |
| [Personal app](../app.py) | Offline scenarios or historical NSE candles through Upstox | A local SQLite database stores previously loaded price ranges. |

The [CSV reader](../src/quantlens/data/uploads.py) groups rows by symbol. Both data paths use the [candle validator](../src/quantlens/data/candles.py) to check the price range, volume and dates. Each instrument reaches the [indicator engine](../src/quantlens/indicators/engine.py) in ascending session order.

The [analyzer](../src/quantlens/analytics/analyzer.py) calculates indicators before it slices the visible chart window. A 20-session average can therefore have a value on the first day of a one-month view if the input includes enough earlier prices. Exporting that window and reimporting it alone removes the earlier history, which can change the first readings.

## Above and crossed above answer different questions

Choose **Fresh EMA crossover** under **Starting rules**. The [screening engine](../src/quantlens/screening/rules.py) keeps two sessions of readings for each symbol. A cross above requires the left value to be at or below the right value on the previous session and strictly greater on the latest session.

| Synthetic stock | Previous EMA 20 | Previous SMA 50 | Latest EMA 20 | Latest SMA 50 | Above | Crossed above |
| --- | ---: | ---: | ---: | ---: | :---: | :---: |
| CROSS | 100.0000 | 100.0000 | 100.9524 | 100.2000 | Yes | Yes |
| HOLD | 100.9524 | 100.2000 | 102.0045 | 100.4400 | Yes | No |

HOLD already satisfied the condition yesterday. Switching the operator to `>` admits both stocks. The table rounds values for readability.

## Numerical ties

The [comparison function](../src/quantlens/screening/comparison.py) uses unrounded readings. Two finite values count as equal when their absolute difference is at most `max(1e-12, 1e-13 * max(abs(a), abs(b)))`. The absolute term handles noise near zero. The relative term scales with the readings. Volume and OBV comparisons use no tolerance.

A tie passes `>=` and `<=` and fails `>` and `<`. A crossover can start on a tie but must end strictly on the other side. The rule breakdown, SMA and RSI breadth counts, and daily direction use the same convention. A tied daily close contributes a zero return. A constant starting window seeds each EMA with the repeated price so subtracting the two EMAs produces zero MACD on a flat history.

The [regression suite](../tests/test_precision.py) covers 100 constant-price histories from ₹100.00 to ₹100.99, each with 260 sessions. The original code reported 48 above SMA 200. Version 1.1.0 reports zero above either SMA 50 or SMA 200 and 100 unchanged.

A missing reading can leave a result incomplete. For example, an AND rule with one failure is already false, while an AND rule with one pass and one missing reading remains unresolved. For OR, a single pass is enough to decide the result.

## Why some percentages use seven stocks and others use eight

The synthetic stock NEW has enough history for a daily return but too little for a 50-session average. In the [market calculation](../src/quantlens/analytics/market.py), six of eight stocks advanced, while five of seven eligible stocks finished above SMA 50. Each metric counts only the observations it can compare. A stock with an older last close cannot silently contribute a return from a different pair of dates.

The heatmap uses equal area per stock. The mean is an equal-weight average of eligible daily changes. It can differ from a capitalization-weighted index. The personal Nifty 50 mode uses the loaded membership list, which may differ from the historical constituents on a chosen date.

## Validation

The v1.1.0 local runs passed 500 tests each with minimum and current direct runtime dependencies on Python 3.13.5. Statement coverage was 100% for indicators, screening and analytics, and 99.54% for data. These percentages describe executed lines in the four measured packages. The Streamlit UI and chart rendering are outside that coverage calculation.

For independent checks, install TA-Lib in your development environment and run the reference suite.

```sh
python -m pip install --only-binary=TA-Lib "TA-Lib>=0.6.5,<1"
python scripts/validate_all.py
```

The [validation script](../scripts/validate_all.py) checks 22 series on each of three 260-session histories against TA-Lib or separately computed references. The 66 comparisons require matching missing values and use an absolute tolerance of 1e-8 with zero relative tolerance. Another 39 checks recalculate shortened histories and compare earlier results exactly. A mismatch would flag a calculation whose past output changes when later bars are added.

## Reload benchmark

The [benchmark](../scripts/benchmark_scan.py) builds 50 synthetic histories of 1,566 sessions each using three underlying scenarios. It populates a temporary SQLite database through a simulated provider, then times two ways of processing the same cached prices. Each measurement includes loading prices, screening and market breadth.

| Warm reload path | Median of three runs |
| --- | ---: |
| Read SQLite and recompute indicators | 2.849 s |
| Read SQLite and reuse matching snapshots | 0.830 s |

The [watchlist loader](../src/quantlens/screening/universe.py) checks the instrument, requested end date and a fingerprint of the price history before reusing a snapshot from the prior scan. A corrected historical candle changes the fingerprint even when the last close is unchanged.

This Python 3.13 run reused all 50 snapshots and produced identical snapshots, screen results and breadth with zero additional provider calls. The 3.43× ratio applies to this offline comparison. Network time, Streamlit rendering and hosted latency are outside the measurement. Run the following command to reproduce the experiment on your machine.

```sh
python scripts/benchmark_scan.py --stocks 50 --repeats 3
```
