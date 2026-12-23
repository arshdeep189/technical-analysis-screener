# QuantLens · Moving Average Convergence Divergence

Open **Offline demo → MACD walkthrough**. Keep the periods at **3, 5, 3**. On the final day the blue line in the price panel is still above the orange one. In the lower panel the blue line has crossed below the orange one. What changed?

## Two different gaps

- The **MACD line** measures the gap between the fast and slow exponential moving averages of closing prices. A positive value means the fast EMA is higher.
- The **signal line** smooths the MACD line using another EMA. Its input is the gap between the two price averages.
- The **histogram** measures the gap between MACD and its signal. A negative bar means MACD is below its signal.

For a close $P_t$ and periods $f,s,k$, the three quantities are

$$
M_t = EMA_f(P)_t - EMA_s(P)_t, \qquad S_t = EMA_k(M)_t, \qquad H_t = M_t-S_t.
$$

All three use the same units as the stock price. For instance, if the two price EMAs are ₹113.50 and ₹112.00, their gap is ₹1.50. MACD has no fixed upper or lower bound. The same rupee gap can be large for a low-priced stock and small for a high-priced one.

## Work through nine closes

Days 1 to 5 all close at ₹100. The first two averages each equal ₹100 on day 5. After initialization, reuse the EMA update from Step 3.1.

$$
EMA_t = EMA_{t-1} + \alpha(x_t - EMA_{t-1}), \qquad \alpha = \frac{2}{n+1}.
$$

The fast EMA gives the latest close half the weight. The slow EMA gives it one third. On day 6 the close jumps to ₹112. The fast average moves to $100+(112-100)/2=106$, the slow average moves to $100+(112-100)/3=104$, and the gap becomes ₹2.

| Day | Close | EMA 3 | EMA 5 | EMA gap | Signal 3 | Histogram |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 100 | 100 | 100 | 0 | — | — |
| 6 | 112 | 106 | 104 | 2 | — | — |
| 7 | 122 | 114 | 110 | 4 | 2 | +2 |
| 8 | 116 | 115 | 112 | 3 | 2.50 | +0.50 |
| 9 | 112 | 113.50 | 112 | 1.50 | 2 | −0.50 |

The first signal is the mean of the first three gaps, $(0+2+4)/3=2$. On day 8 the signal becomes $2+(3-2)/2=2.50$. On day 9 it becomes $2.50+(1.50-2.50)/2=2$. The final bar is $1.50-2=-0.50$.

A **signal-line crossover** occurred between days 8 and 9. The histogram changed sign. There was no **zero-line crossover** in MACD, since the fast price EMA stayed above the slow one. Neither event guarantees the direction of the next close.

## Apply the standard periods

Choose **Offline demo → Uptrend → MACD** or load a longer NSE history and select **MACD**. The standard periods are **12, 26, 9**. Changing the periods recalculates the indicator using the loaded prices. Try changing just the signal period and watch how the histogram changes while the price EMAs stay fixed.

| Session | What becomes available |
|---|---|
| 1–25 | Closing prices accumulate. |
| 26 | The first slow EMA averages closes 1–26. The fast EMA averages closes 15–26. Their difference is the first gap. |
| 27–33 | The price EMAs update once per session. There are still fewer than nine gaps. |
| 34 | The mean of the nine gaps from sessions 26–34 seeds the signal. All three outputs are available. |
| 35 onward | Each EMA updates recursively from its previous value. |

This aligned start matches the default TA-Lib MACD calculation. Starting a standalone 12-day EMA on session 12 can give different early readings. Load the same prior history when comparing two charts. Sessions count actual rows in the price history, so weekends and exchange holidays contribute no extra closes.

## Use the code

```python
from quantlens.data.demo import macd_history
from quantlens.indicators.macd import macd, macd_details

close = macd_history()["close"]
print(macd_details(close, fast=3, slow=5, signal=3).round(2))
print(macd(close, 3, 5, 3).iloc[-1])
```

- `macd_details` includes both price averages and early gaps for the walkthrough. The signal uses only real gaps, including genuine zeros.
- `macd` returns columns `macd`, `signal` and `histogram` on the input index. All three stay missing until session $s+k-1$. A flat series produces zeros after this warm-up.
- Use a finite numeric Series with unique sessions ordered from oldest to newest. Periods are integers of at least two and the fast period must be smaller than the slow period.
- Each update uses only current and prior observations. The full calculation takes linear time and space. Appending new sessions preserves past values.

Run `python -m pytest` and `python -m ruff check .` from the project root. The tests use a hand calculation, an independently seeded pandas reference, and a simulated Upstox response. If TA-Lib is installed, `python scripts/validate_macd.py` checks 36 cases and 108 output series, including missing values and an absolute tolerance of 1e-9. The app and tests work without TA-Lib.

## Further reading

- [StockCharts on MACD and crossovers](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator)
- [StockCharts on the MACD histogram](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-histogram)
