# QuantLens · Phase 5.2 · Nifty 50 screener

## First scan

1. Extract the update into the existing Phase 5.1 repository. Keep your local environment file, virtual environment and SQLite database. Run the checks below from the project root.
2. Open **Screener → NSE stocks**. Set **Stock universe** to **Nifty 50**. The app fetches public lists at this point. Review the member count and any missing securities in **Member details**.
3. Choose **History through** and click **Load Nifty 50** once. The latest supported end date is yesterday in India. A cold cache can require 50 separate price histories. A temporary failure may trigger [one retry](quality.md) per history. Each symbol uses the same date range as Stock Analyzer, and valid exact matches in the 24-hour SQLite cache are reused.
4. Compare **Trend and momentum** under AND and OR without reloading prices. OR should find at least as many matches as AND on the same data. Select a stock under **Rule breakdown** and check the two sessions used to evaluate each rule.
5. Click **Export matches** to download the passing rows, including industry, ISIN, source of the membership list, retrieval time when known and the active rules. To check cache reuse, load the same list and dates again. If all 50 were successfully retrieved and still cached, the sidebar should show 50 from SQLite.

```powershell
python -m pytest -q
python -m ruff check .
python -m streamlit run app.py
```

The automated tests use synthetic constituents and mock price requests. Your live results depend on the selected date and available prices.

## How the index selection works

The [NSE Nifty 50 page](https://www.nseindia.com/products-services/indices-nifty50-index) publishes a [constituent CSV](https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv). QuantLens tries that file first, followed by the [NSE Indices CSV](https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv). The app caches each public list for six hours. **Refresh member list** clears the public lists and resets the visible scan. Existing price history remains cached.

A usable file must contain 50 unique equity symbols and 50 unique ISINs. A partial file, an unexpected series or a malformed row stops that source from being used. The app matches each ISIN with a unique Upstox NSE equity instrument. A changed ticker with the same unique ISIN can still work. An ambiguous mapping or a ticker that points to a different ISIN is excluded and reported. The directory download retries once after a timeout.

If both automatic sources fail, select **Use a downloaded CSV** and upload the unedited official file. The app can validate the structure and match the securities, but cannot authenticate an upload or determine its effective date. The upload still needs the Upstox directory and cached or authorized broker prices.

## Reading the totals

**Matches + No match + Undetermined = Stocks**. A missing ISIN mapping, a failed price request, an older last candle or an undecidable rule contributes to Undetermined. A price history can be loaded and still have too few sessions for a long moving average. Review dates and failures before comparing scans. The newest session actually returned determines the comparison date.

**Example** — If 49 symbols link and one of those 49 fails to load, at most 48 can give a decision. If 15 match and all remaining loaded prices are usable, the totals are 15 matches, 33 nonmatches and 2 undetermined.

## Historical dates and survivorship bias

Changing the price date keeps the same constituent list. Imagine a company that joined the index in 2026. Looking at 2024 prices with the 2026 list may include it while omitting a company that belonged in 2024. This can bias historical comparisons. A point-in-time study needs the actual membership for each date. The CSV retrieval timestamp records when the app obtained the list, not when each security joined.
