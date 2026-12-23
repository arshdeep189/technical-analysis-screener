# QuantLens · Moving averages

Open **Offline demo → One-day spike**. Set the period to **3**. The synthetic stock closes at ₹100 for three sessions, jumps to ₹112 and returns to ₹100.

## What happens to a single jump?

| Session | Close (₹) | SMA 3 (₹) | EMA 3 (₹) |
|---:|---:|---:|---:|
| 1 | 100 | — | — |
| 2 | 100 | — | — |
| 3 | 100 | 100 | 100 |
| 4 | 112 | 104 | 106 |
| 5 | 100 | 104 | 103 |
| 6 | 100 | 104 | 101.50 |
| 7 | 100 | 100 | 100.75 |

A session is one row of price data. The first two averages are undefined because each requires an initial window of three closes. QuantLens leaves those positions as NaN.

### Simple moving average

For a window of $n$ sessions, each close has weight $1/n$.

$$
SMA_t = \frac{P_t + P_{t-1} + \ldots + P_{t-n+1}}{n}
$$

On day 4, the simple average is $(100+100+112)/3 = 104$. The ₹112 close stays in the three-session window through day 6. On day 7 it drops out completely.

The code maintains a sliding sum. In Python, `i` is the current index and `i - n` is the index leaving the window.

```python
total += values[i] - values[i - n]
result[i] = total / n
```

### Exponential moving average

We initialize the EMA with the first full SMA. Each later update moves a fraction of the distance from the previous EMA to the current close.

$$
\alpha = \frac{2}{n+1}, \qquad EMA_t = EMA_{t-1} + \alpha(P_t - EMA_{t-1})
$$

Here $\alpha=0.5$. On day 4, the EMA moves halfway from ₹100 to ₹112, reaching ₹106. On day 5, it moves halfway back to ₹100, reaching ₹103. Each subsequent ₹100 close halves the remaining effect of the jump.

**Try it.** Change the period to 5. Both averages first appear on day 5 at ₹102.40. By day 7, the SMA still includes the jump and remains ₹102.40. The EMA has fallen to approximately ₹101.07.

## Implementation and interview notes

- Each function takes a numeric pandas Series, ordered oldest first with a unique index. The period must be an integer of at least 2. The app accepts periods from 2 to 500.
- Both algorithms take linear time in the number of sessions. Each update uses constant work. Returning all results requires linear output space.
- A longer window reduces the effect of a single new close. Both averages describe historical prices. Neither establishes that tomorrow's price will move in a particular direction.
- EMA depends on how it was initialized. Our first observation is the start of the selected history. Loading a longer range can change the EMA on the same date. Match the input history and seed before comparing providers.
- Appending future closes must leave existing values unchanged. The tests verify this property for both indicators.
- Display values are rounded to paise. Calculations keep full precision.

## Reproduce the checks

Run the following from the project root in the activated virtual environment.

```powershell
python -m pytest
python -m ruff check .
python -m streamlit run app.py
```

The application and regular tests use the existing project dependencies. For the separate reference check, install TA-Lib in the development environment and run the script.

```powershell
python -m pip install TA-Lib
python scripts/validate_trend.py
```

The script compares both indicators across three 260-session demo series and 12 periods. It checks the positions of missing values and applies an absolute tolerance of 1e-9.

Further reading includes [moving average formulas](https://link.springer.com/article/10.1186/2251-712X-8-5) and the [TA-Lib Python package](https://github.com/TA-Lib/ta-lib-python).
