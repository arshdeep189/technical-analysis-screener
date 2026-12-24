# Deploy the QuantLens portfolio demo

The public app uses fictional stocks and synthetic prices across Indicator Lab, Stock Analyzer, Screener and Market. Visitors can also choose **Upload CSV** to analyze their own daily bars. Visitors can change indicators, test screening rules and export results without a broker account.

## Choose the right entry point

| Use | Command from the repository root | Data source |
| --- | --- | --- |
| Public preview | `python -m streamlit run src/public_demo.py` | Synthetic or uploaded OHLCV |
| Personal workstation | `python -m streamlit run app.py` | Offline demo and NSE through your local configuration |

The public entry point sits beside the `quantlens` package under `src`. It uses the checkout directly. Keep the existing root `requirements.txt`, `.streamlit/config.toml` and `src/quantlens/ui/workspace.css`. The public demo does not consult the local configuration or need a database. In the personal app, `DEMO_MODE` only chooses the initial view and still permits switching to NSE.

## Verify and push

Extract this update into the project root. Use the existing development environment. If you have other local changes, review them before staging. In PowerShell run

```powershell
python -m ruff check .
python scripts/check_quality.py
python -m streamlit run src/public_demo.py
```

Check the source selector and the four workspaces. Stop the server with Ctrl+C. Check that the second Git command below prints nothing. If it lists any private files, stop before pushing and remove them from tracking. Rotate any credential that was previously exposed.

```powershell
git status --short
git ls-files -- .env .streamlit/secrets.toml "*.db" "*.sqlite" "*.sqlite3"
git add src/public_demo.py src/quantlens/ui/workspace.py tests/test_public_demo.py
git add src/quantlens/data/uploads.py tests/test_uploads.py
git add src/quantlens/ui/analyzer.py src/quantlens/ui/market.py src/quantlens/ui/screener.py
git add .github/workflows/quantlens-quality.yml docs/deployment.md
git diff --cached --stat
git diff --cached --check
```

After reviewing the staged files, commit the update.

```powershell
git commit -m "feat: add a public QuantLens demo and test startup before package installation"
git push
```

Open **Actions → QuantLens quality** for that commit. The new step runs `python tests/test_public_demo.py` with runtime dependencies before the editable install. It checks four workspaces and blocks database and HTTP access. The standard suite also runs this test.

## Launch on Streamlit Community Cloud

At [share.streamlit.io](https://share.streamlit.io), select **Create app** and then **Yup, I have an app**. Use these settings.

| Field | Value |
| --- | --- |
| Repository | `arshdeep189/technical-analysis-screener` |
| Branch | `main` |
| Main file path | `src/public_demo.py` |
| App URL | Try `quantlens-lab` or `quantlens-arshdeep` if available |
| Advanced settings → Python version | `3.13` |
| Advanced settings → Secrets | Leave empty |

Save the settings and select **Deploy**. Review the app visibility in the sharing settings before distributing the URL. Keep the personal configuration, access token and SQLite files off GitHub and out of the public app.

## Check the deployed URL

Open a private browser window, signed out of your developer account. Confirm **Synthetic prices** is selected and the NSE selector is absent.

1. **Indicator Lab** opens with Uptrend at ₹166.14. Change the RSI period and check the reading updates.
2. **Stock Analyzer** shows 23 sessions for 1M. Download OHLCV and check the CSV contains 23 data rows.
3. **Screener** starts with four matches, three non-matches and one undetermined. Enable **Matches only** and export four matches.
4. **Market** still counts all eight stocks. Look for six advances, two declines and +0.43%. Export eight breadth rows.

On a phone, use the top-left sidebar control to switch workspaces. If the app asks for an Upstox token or offers the NSE selector, check the entry point. If installation fails, review the first error in the build log, the selected Python version and the root requirements. Share only the error text after removing private values.

[Deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) · [Sharing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)

## Test your own data

Choose **Upload CSV** and download **Sample CSV** in the sidebar. Upload that same file. It contains 520 synthetic rows across RISE and FLAT. Select either stock in Indicator Lab or Stock Analyzer. Screener and Market use both stocks. Check that the Market export contains two rows. Remove the file to clear the view.

Use comma-separated UTF-8 data with one row per symbol and trading date. Keep dates in YYYY-MM-DD format, prices in INR, and volume as a nonnegative integer without thousands separators. Symbol is optional for a single stock. Short histories can leave indicators unavailable. The app sorts dates and rejects duplicates within a symbol.

```csv
date,open,high,low,close,volume,symbol
2025-01-02,100,104,99,102,12000,EXAMPLE
2025-01-03,102,105,100,103,15000,EXAMPLE
```

Limits are 2,000,000 bytes, 20,000 rows, 50 symbols and at least two dates per symbol. Use simple ticker names starting with a letter or digit. The upload goes to the Streamlit server. QuantLens processes it in memory without a shared data cache or SQLite writes. Only upload data you have permission to process there. Keep personal information, account exports and API tokens out of files. Uploaded market views use an ungrouped watchlist and omit the broker benchmark.

The local app remains available for personal analysis. Review the [Upstox API usage policy](https://upstox.com/developer/api-documentation/api-usage-policy/) before sharing data. For a hosted feed, obtain public display and any necessary download rights separately.
