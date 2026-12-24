# QuantLens

**Screen stocks, inspect the rules behind each match, and see how broadly the market moved.**

[v1.1.0 release notes](CHANGELOG.md) · [Open the interactive demo](https://quantlens189.streamlit.app/) · [Try a sample CSV](examples/two-stocks.csv) · [Engineering notes](docs/engineering.md) · [CI runs](https://github.com/arshdeep189/technical-analysis-screener/actions/workflows/quantlens-quality.yml)

QuantLens is a Python and Streamlit app for daily technical analysis. The public app runs on synthetic prices or your own CSV. A separate local app supports personal NSE research with Upstox.

[![QuantLens Stock Analyzer showing six months of synthetic candles, SMA, EMA, volume and RSI](docs/screenshots/stock-analyzer.png)](https://quantlens189.streamlit.app/)

## Try a screen in one minute

1. Open [QuantLens](https://quantlens189.streamlit.app/), keep **Synthetic prices** selected and open **Screener**. The default screen requires both `EMA 20 > SMA 50` and `MACD > 0`. Four of eight stocks match.
2. Under **Rule breakdown**, select **DIP**. Its EMA clears the SMA, but its MACD is negative. Switch **AND** to **OR** and DIP becomes the fifth match.
3. Switch back to **AND**, enable **Matches only** and open **Market**. Six stocks advanced and two declined. Market counts the full selection, so filtering for an uptrend cannot inflate the breadth figure.

<details>
<summary>See the screening rules and results</summary>

![Two screening rules, four matches, three non-matches and one undetermined result](docs/screenshots/screener.png)

</details>

<details>
<summary>See the market heatmap and daily movers</summary>

![Eight fictional stocks grouped by industry with six advances and two declines](docs/screenshots/market.png)

</details>

## Explore the calculations

| Workspace | What to try |
| --- | --- |
| Indicator Lab | Change the moving average period, inspect RSI step by step or export all 22 calculated series. |
| Stock Analyzer | Compare candlesticks, volume and indicator panels across preset or custom date ranges. |
| Screener | Combine up to six conditions, compare consecutive sessions and export matching symbols. |
| Market | Inspect equal-weight returns, the heatmap, gainers, losers and the share of eligible stocks above a moving average. |

The engine implements SMA, EMA, RSI, MACD, Bollinger Bands, ATR, ADX, Stochastic, OBV and relative volume using NumPy and pandas. Plotly renders the charts. TA-Lib is optional for reference checks.

<details>
<summary>See the Indicator Lab</summary>

![Synthetic uptrend with moving averages, RSI and their latest readings](docs/screenshots/indicator-lab.png)

</details>

## Use a CSV

Select **Upload CSV** and choose **Sample CSV** in the sidebar. Upload the downloaded file to compare RISE and FLAT across 260 sessions each. Both advanced on the last day, but only RISE passes the default trend and momentum screen.

For your own files, use UTF-8, comma-separated daily prices in INR and integer share volumes. Omit `symbol` for a single stock.

```csv
date,open,high,low,close,volume,symbol
2025-01-02,100,104,99,102,12000,EXAMPLE
2025-01-03,102,105,100,103,15000,EXAMPLE
```

- Limits per file are 2 MB, 20,000 rows and 50 symbols. Include at least two distinct dates per symbol.
- The app validates daily price ranges, rejects duplicate dates within a symbol and sorts each series. Long lookbacks need more history. A prior 252-session breakout needs at least 253 rows.
- Uploads go to the Streamlit server for processing in memory. Only use data you can share with that server. Exclude credentials, personal information and brokerage statements.

## Run locally

Use Python 3.13 and Streamlit 1.64.0 or newer. From PowerShell on Windows, start with a fresh checkout.

```powershell
git clone https://github.com/arshdeep189/technical-analysis-screener.git
cd technical-analysis-screener
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run src/public_demo.py
```

On macOS or Linux, use `python3.13 -m venv .venv` and `source .venv/bin/activate` for environment setup.

### Optional personal NSE mode

Stop the demo with Ctrl+C. In the active environment, run `python -m pip install -e .`. If you do not already have a local `.env`, copy `.env.example` to `.env`. Set `UPSTOX_ACCESS_TOKEN` locally, run `python -m streamlit run app.py` and choose **NSE stocks**. Keep tokens, configuration and cached prices out of Git.

The personal app supports stock search, watchlists, Nifty 50 screening and SQLite caching. The public entry point uses neither broker credentials nor the private price cache. See the [Upstox API usage policy](https://upstox.com/developer/api-documentation/api-usage-policy/).

## Verify the project

From the active environment with the runtime dependencies installed, run the following commands.

```powershell
python -m pip install -r requirements-dev.txt "coverage>=7.6,<8"
python -m pip install --only-binary=TA-Lib "TA-Lib>=0.6.5,<1"
python -m pip check
python -m ruff check .
python scripts/check_quality.py
python scripts/validate_all.py
python scripts/benchmark_scan.py
```

The [GitHub Actions workflow](.github/workflows/quantlens-quality.yml) tests the minimum and current runtime dependencies. Both jobs exercise CSV upload before installing the project, run the offline tests and require at least 90% statement coverage per core package. The current job also checks indicator values against independent references, verifies reload consistency and inspects the wheel for the stylesheet. See the [verification guide](docs/quality.md).

In a local benchmark on 50 synthetic stocks, reusing indicator snapshots reduced median reload time from **2.849 s to 0.830 s**. [Read the benchmark design and limitations](docs/engineering.md#reload-benchmark).

QuantLens evaluates historical daily data. A matching rule describes an observed condition. It does not estimate future returns or place orders.
