# QuantLens · Relative Strength Index

Open **Offline demo → RSI walkthrough** and keep the RSI period at 3. The lower chart shows how much of the smoothed movement came from gains. Open **How RSI is calculated** to see the numbers behind each point.

## Six closes, five changes

All prices are synthetic and in rupees. A dash means there is too little history to compute a value.

| Day | Close | Change | Gain | Loss | Average gain | Average loss | RSI 3 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 100 | — | — | — | — | — | — |
| 2 | 104 | +4 | 4 | 0 | — | — | — |
| 3 | 102 | −2 | 0 | 2 | — | — | — |
| 4 | 104 | +2 | 2 | 0 | 2 | 2/3 | 75 |
| 5 | 101 | −3 | 0 | 3 | 4/3 | 13/9 | 48 |
| 6 | 101 | 0 | 0 | 0 | 8/9 | 26/27 | 48 |

### Seed the averages

Each price change is today's close minus the previous close. Record a positive change in the gain column and the magnitude of a negative change in the loss column. On a flat day, both are zero. The initial averages include all changes, including zeros.

On day 4 there are three changes. The average gain is $(4+0+2)/3=2$. The average loss is $(0+2+0)/3=2/3$. Relative strength is $RS=2/(2/3)=3$.

$$
RSI=100-\frac{100}{1+RS}=100\frac{G}{G+L}
$$

Here $G$ and $L$ are the smoothed gain and loss. Day 4 gives $100(2)/(2+2/3)=75$. The implementation uses the second expression, which handles a zero loss with a positive gain.

### Smooth subsequent changes

For a period of $n$, give the latest change a weight of $1/n$ and the previous average a weight of $(n-1)/n$. Apply this separately to gains and losses.

$$
G_t=\frac{(n-1)G_{t-1}+g_t}{n}, \qquad L_t=\frac{(n-1)L_{t-1}+l_t}{n}
$$

On day 5, $G=(2 \times 2+0)/3=4/3$ and $L=(2 \times 2/3+3)/3=13/9$. Thus $RSI=100(12/25)=48$. On day 6 both averages shrink by a factor of $2/3$, so their ratio stays unchanged.

## What to check in an interview

- **Warm-up.** RSI(14) needs 15 closes to obtain 14 changes. A 14-session SMA needs 14 closes.
- **Smoothing.** Wilder's $1/14$ gives the current gain or loss about 7.14% weight. A conventional EMA with span 14 uses $2/15$, about 13.33%. The weights for Wilder 14 and EMA 27 are equal, but initialization can differ.
- **Boundaries.** Positive average gain with zero loss gives 100. Positive average loss with zero gain gives 0. QuantLens uses 50 when both are zero because the ratio is undefined. One flat session after nonzero movement preserves the previous score.
- **Interpretation.** A reading of 75 means the smoothed gain is triple the smoothed loss. It does not imply a 75% probability of a price move. The 30 and 70 guides can stay crossed in strong trends.
- **History.** All calculations begin with the selected date range. A chart with extra prior history may have different early values. Appending future closes must never revise earlier values.
- **Cost.** Wilder's update uses constant work per session. Returning the full calculation table takes linear time and space.

## Reproduce the results

```python
from quantlens.data.demo import rsi_history
from quantlens.indicators.momentum import rsi, rsi_details

close = rsi_history()["close"]
print(rsi_details(close, period=3).round(4))
print(rsi(close, period=3).iloc[-1])  # 48, up to floating-point precision
```

Run `python -m pytest` and `python -m ruff check .` from the project root. If TA-Lib is installed, `python scripts/validate_rsi.py` compares 43 series and period combinations using absolute tolerance 1e-9. It reports the completely flat case separately because conventions vary.

## Reading

- [StockCharts on Wilder's RSI calculation](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-strength-index-rsi)
- [Fidelity on interpreting RSI](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/RSI)
