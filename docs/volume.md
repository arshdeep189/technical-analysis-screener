# QuantLens · Volume indicators

Choose **Offline demo → Volume walkthrough**. Leave the RVOL period at **3**. Compare days **4** and **7**. The relative volume is 3.00× on both days. Only the second one moves On-Balance Volume.

## 3.8 · On-Balance Volume (OBV)

Compare the close with the **previous session's close**. A green candle tells you that a stock closed above its opening price. That alone cannot tell you how OBV changed.

QuantLens starts OBV at the first session's volume, matching TA-Lib. Every later session contributes the signed volume.

$$
OBV_t=OBV_{t-1}+\operatorname{sign}(C_t-C_{t-1})\,V_t
$$

| Close compared with the previous close | Contribution |
|---|---:|
| Higher | Add the full volume |
| Unchanged | Zero |
| Lower | Subtract the full volume |

A one-rupee rise and a ten-rupee rise get the same sign. The size of the OBV change depends on volume. This convention assigns the whole session one sign. It cannot tell us which side initiated each trade.

The starting date affects the absolute level of the series. Examine changes over comparable periods. A negative OBV can occur even though traded volume is always nonnegative.

## 3.9 · Daily Relative Volume (RVOL)

How unusual was today's volume compared with recent completed sessions? QuantLens uses the **previous 20 sessions** by default. The lesson uses three so that the calculation fits on paper.

$$
\overline V_{prior,t}=\frac{V_{t-1}+V_{t-2}+\cdots+V_{t-n}}{n},
\qquad RVOL_t=\frac{V_t}{\overline V_{prior,t}}
$$

The denominator excludes today's volume. An unusually busy day first affects the average on the following session. The result is a multiple. A reading of 3× is 300% of the baseline, or 200% above it.

| Day | Close (₹) | Volume | Signed volume | OBV | Prior 3 mean | RVOL |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 1,000 | — | 1,000 | — | — |
| 2 | 102 | 1,200 | +1,200 | 2,200 | — | — |
| 3 | 101 | 800 | −800 | 1,400 | — | — |
| 4 | 101 | 3,000 | 0 | 1,400 | 1,000 | 3.00× |
| 5 | 103 | 2,000 | +2,000 | 3,400 | 1,666.67 | 1.20× |
| 6 | 102 | 1,000 | −1,000 | 2,400 | 1,933.33 | 0.52× |
| 7 | 99 | 6,000 | −6,000 | −3,600 | 2,000 | 3.00× |

**Day 4.** The mean of 1,000, 1,200 and 800 is 1,000. So 3,000 shares give a ratio of 3. The close remains ₹101, leaving OBV at 1,400.

**Day 7.** The prior mean is $(3000+2000+1000)/3=2000$. So 6,000 shares also give a ratio of 3. The close falls from ₹102 to ₹99, giving $2400-6000=-3600$.

## Edge cases

- The first valid RVOL requires $n+1$ observations. Daily RVOL(20) starts on the 21st trading session.
- If today's volume is zero and the baseline is positive, RVOL is 0×. If the baseline is zero, the ratio is undefined. QuantLens leaves it missing, even on a day with new trades.
- A completed session with zero volume contributes zero to the average. Missing or invalid rows must be resolved before calling the functions. The app does not invent rows for weekends or holidays.
- The indicators take ordered, unique, matching indexes. Share counts are finite nonnegative whole numbers. Both indicators take linear time over the history.
- The comparison uses completed daily candles. Comparing a partially completed trading day with several full days would change the interpretation.

## Try the functions

```python
from quantlens.data.demo import volume_history
from quantlens.indicators.volume import obv, rvol, volume_details

p = volume_history()
print(volume_details(p["close"], p["volume"], period=3).round(2))
print(obv(p["close"], p["volume"]).iloc[-1])   # -3600
print(rvol(p["volume"], period=3).iloc[-1])   # 3.0
```

In **Offline demo → Uptrend → OBV & RVOL**, change the period from 20 to 10. The prior mean and RVOL can change. The OBV line stays fixed.

## Further reading

- [StockCharts on On-Balance Volume](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/on-balance-volume-obv)
- [StockCharts on Relative Volume](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/relative-volume-rvol)
- [TradingView on calculating relative volume from earlier bars](https://www.tradingview.com/support/solutions/43000635874-how-do-we-calculate-relative-volume-and-relative-volume-at-time/)
