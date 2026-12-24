# QuantLens · Phase 7.1 · Reliable scans

## Verify locally

From the repository root with the project virtual environment active, install the coverage tool once. The app has no new runtime dependency.

```powershell
python -m pip install "coverage>=7.6,<8"
python -m ruff check .
python scripts/check_quality.py
python scripts/benchmark_scan.py
```

The quality script runs the entire pytest suite. It requires at least **90% statement coverage in each** of indicators, screening, analytics and data. It stores temporary coverage data outside the project. The UI and charts have tests but are outside this percentage. Statement coverage measures which lines ran. An incorrect formula could still execute every line.

The optional `python scripts/validate_all.py` checks formulas using TA-Lib, independent calculations and truncated histories. See [Phase 3 validation](phase-3-validation.md) for warm-up rules and numerical tolerances. The combined check uses zero relative tolerance and an absolute tolerance of 1e-8, including a check for identical missing positions.

The new GitHub Actions workflow runs lint, offline tests, coverage and the synthetic scan on pushes and pull requests. It can also be started manually from **Actions → QuantLens quality**. It uses Python 3.13, the project's existing requirements and the editable package. No broker credentials are needed. If a check fails, inspect the first failing step in Actions before moving on.

## Read the benchmark

The script builds 50 fictional listings from three deterministic scenarios, each with 1,566 weekday bars. It uses a temporary SQLite database and a simulated provider. A real HTTP request fails the check. The timed region includes loading, the Trend and momentum screen and Market breadth. It excludes plotting, browser rendering and correctness assertions.

1. The first load writes prices and calculates all indicators.
2. The baseline reads the validated SQLite histories and recalculates each stock.
3. The optimized path reads those same histories and reuses eligible calculations from the previous scan.
4. Each repeat must reproduce the original snapshots, results, market table and breadth exactly. Additional provider calls fail the check. The speed ratio divides the median baseline time by the median reuse time. Timings vary with machine load, so CI gates correctness only.

Use `python scripts/benchmark_scan.py --stocks 5 --repeats 1` for a quick check. The full run should show **Reused snapshots 50/50**. The first price load from a real broker also includes connection time and pacing.

## Why identical dates are insufficient

Suppose the provider corrects the volume from a week ago. The symbol, latest date and closing price can all stay the same. RVOL still changes because its denominator uses 20 prior sessions.

- Changing a rule or switching between Screener and Market uses the existing valid session batch.
- Clicking Load checks SQLite again. A range must be fresh, complete and valid. The app checks the instrument, end date and a fingerprint covering every session, price and integer volume. A changed history triggers recalculation for that listing. Each session retains only one batch and private two-row indicator snapshots.
- A restart drops the in-memory calculations. The existing 24-hour price cache can still be reused. A correction at the provider becomes detectable once the updated prices reach the local database. Use Stock Analyzer's **Refresh from Upstox** with the same end date, then reload the screener to check sooner.

## Sessions, gaps and large moves

Both workspaces use the two newest distinct dates observed across the loaded snapshots. A Friday-to-Monday comparison is valid when those are the two observed dates. If one stock jumps from Thursday to Monday while others have Friday data, its daily return and fresh crossovers are unavailable. A valid current close can still pass a level rule. A stale stock cannot match. Holidays or gaps shared by the whole selection require a separate exchange calendar to distinguish.

The sidebar flags latest comparable moves of at least 25% in either direction. This threshold is a review prompt. A split, an unadjusted series, a data error or a genuine price move can all produce an extreme reading. QuantLens keeps the supplied prices and includes valid returns in breadth. It does not infer a corporate action or adjust history. Smaller or earlier events can go undetected.

## Price requests

| Event | Behavior |
|---|---|
| Cache hit | Revalidate the range without contacting Upstox. |
| New historical GET | Allow one start every 0.2 seconds within this Python process. Connect and read timeouts are 5 and 20 seconds. |
| Timeout, connection failure or HTTP 502, 503 or 504 | Wait 0.5 seconds and retry once. A Retry-After header on these HTTP responses stops the scan's remaining network requests. |
| HTTP 401, 403, 429 or a TLS error | Stop network requests for that batch. Keep checking valid SQLite entries. |
| Two consecutive exhausted transient failures | Pause new network requests for the rest of the batch. A successful network fetch resets the count. |
| Other HTTP or data errors | Show the affected symbol in loading details. Preserve usable histories. |

These intervals are local choices. Separate server processes have separate clocks. The app leaves retrying a paused batch to the user.

## Check the app and commit

Run `python -m streamlit run app.py`. Open **Screener → NSE stocks → Nifty 50**. Load a completed date twice without changing the selection. When all 50 histories were available, the second load should show 50 SQLite hits and 50 reused calculations. Check that switching to **Market** preserves the date. Export the breadth CSV and compare the advances, declines and unchanged counts against eligible moves. The automated benchmark covers the reload path without a token.

Review the update before pushing. Stage only the files below.

```powershell
git status --short
git add .github/workflows/quantlens-quality.yml scripts/benchmark_scan.py scripts/check_quality.py
git add docs/quality.md docs/market.md docs/nifty50.md docs/screener.md
git add src/quantlens/analytics/market.py src/quantlens/data/cache.py src/quantlens/data/upstox.py
git add src/quantlens/screening/rules.py src/quantlens/screening/universe.py
git add src/quantlens/ui/market.py src/quantlens/ui/screener.py
git add tests/conftest.py tests/test_scan_quality.py
git diff --cached --stat
git diff --cached --check
git commit -m "perf: reuse validated scans and add offline quality checks"
git push
```
