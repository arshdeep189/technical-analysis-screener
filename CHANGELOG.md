# QuantLens v1.1.0

This maintenance release fixes false screening signals caused by floating-point rounding. On 100 synthetic stocks with constant closing prices, the count above SMA 200 fell from 48 to zero.

## Fixes

- Screening, rule explanations, crossovers and breadth use the same numerical tie policy. A crossover must end strictly beyond the threshold. Volume and OBV comparisons retain their exact ordering.
- A flat initial window seeds each EMA with the repeated price, preventing spurious MACD signals.
- The minimum Streamlit version is now 1.64.0. The public uploader keeps its 2 MB limit. Tests exercise the actual widget with the sample CSV.
- The wheel includes the workspace stylesheet. GitHub Actions checks minimum and current dependencies, validates indicators against independent references and checks the packaged stylesheet.

## Upgrade

Use Python 3.13 and restart Streamlit after updating the environment. For the public demo, run `python -m pip install -r requirements.txt`. For the private app, run `python -m pip install -e .` from the updated repository. Existing Upstox credentials and the SQLite price cache can stay in place.

The public demo still uses synthetic prices or an uploaded CSV. The local app retains the private Upstox integration. Corporate-action adjustments and historical constituent reconstruction remain deferred to P5.

## Local verification

- All 500 tests passed on each of the two dependency sets. The four coverage checks passed.
- Ten indicators passed independent validation, including 66 combined series comparisons and 39 history checks.
- The 50-stock offline benchmark reused 50 snapshots with identical results and zero additional provider calls. Median reload time fell from 2.849 s with recalculation to 0.830 s with reuse on this machine.

See the [verification guide](docs/quality.md) and [numerical tie policy](docs/engineering.md#numerical-ties).
