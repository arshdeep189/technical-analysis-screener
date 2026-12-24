# QuantLens · Phase 8.2 · Workspace review

## Install and run

Stop the Streamlit server with **Ctrl+C**. Apply Phase 8.1 first, then merge the four files in Phase 8.2 into the project root beside `app.py`. Keep the folders intact. This patch leaves the theme and environment settings unchanged. No new packages are required.

With the virtual environment active, run the following in PowerShell.

```powershell
python -m ruff check .
python scripts/check_quality.py
python -m streamlit run app.py
```

Use the data source switch at the top of the page to try **Offline demo**. On a narrow screen, expand the sidebar at the top left to move between workspaces or edit controls. Close the drawer to view the full chart.

## Four checks before committing

| Workspace | Try this | Expected behavior |
|---|---|---|
| Indicator Lab | Choose Uptrend, then Trend & RSI with the default periods. | The last close is ₹166.14. Each mini chart uses up to 28 recent readings from its own series. Missing readings interrupt the line. |
| Stock Analyzer | Choose the Uptrend example and 1M. Download OHLCV. | The CSV contains 23 sessions in December 2025. Period high and low show the first dates on which each occurred. A chart zoom changes the view only. |
| Screener | Open Trend and momentum with AND. Enable Matches only. | Four of eight stocks match. Three fail and one is undetermined. The percentages use the full selection including unavailable stocks. |
| Market | Switch directly from the filtered Screener. Click Demo banks in the heatmap, then use the path at the top to return. | All eight stocks contribute to breadth. Six advanced and two declined. Breadth percentages use only comparable closes. |

In **NSE stocks**, use a completed date. Loading the same watchlist twice should reuse eligible SQLite data. **Member details** includes the Nifty list source, retrieval time and refresh control. A date change clears the old result. The history source and fetch time distinguish cached data from an API response. The public directory and constituent list can need separate downloads.

## Design notes

- In Trend & RSI and Stock Analyzer, a dashed blue line marks the SMA and a solid gold line marks the EMA. Read the period from the legend. The default SMA uses 20 sessions in the lab and 50 in the analyzer.
- `app.py` routes the four views. Shared navigation, inline SVG artwork and metric helpers live in `src/quantlens/ui/workspace.py`. The local stylesheet is its sibling `workspace.css`. Keep both in the repository.
- The theme uses dark backgrounds with mint accents. Warm and cool chart colors are paired with text labels, explicit signs or counts. Mini charts have independent vertical scales and show the shape of each recent series. Use the main axes for exact comparisons.
- Sorting and export still use the underlying values. A dash in a missing cell means unavailable. The original indicators, rules, history cache and price provider are unchanged.
- Streamlit controls remain native. Some CSS uses Streamlit's rendered attributes, which can change across releases. After upgrading Streamlit, repeat the browser checks at both laptop and phone widths. The main theme lives in `.streamlit/config.toml` and needs a server restart after editing.

## Commit after review

```powershell
git status --short
git add .streamlit/config.toml app.py docs/workspace.md
git add src/quantlens/ui/workspace.py src/quantlens/ui/workspace.css
git add src/quantlens/ui/analyzer.py src/quantlens/ui/market_data.py src/quantlens/ui/stock_picker.py
git add src/quantlens/ui/bollinger.py src/quantlens/ui/directional.py src/quantlens/ui/macd.py
git add src/quantlens/ui/stochastic.py src/quantlens/ui/volume.py
git add src/quantlens/ui/screener.py src/quantlens/ui/nifty50.py src/quantlens/ui/market.py
git add src/quantlens/visualization/market.py tests/test_workspace.py
git add src/quantlens/visualization/analyzer.py src/quantlens/visualization/moving_averages.py
git diff --cached --stat
git diff --cached --check
git commit -m "feat: redesign QuantLens navigation, charts and screening results"
git push
```

Check the automatic **QuantLens quality** run for this commit on GitHub.
