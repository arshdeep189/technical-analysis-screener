# QuantLens · Stochastic Oscillator

Select **Offline demo → Stochastic walkthrough**. Keep the settings at **3, 2, 2** and use **Show through day** to move from day 3 to day 4. The close stays at ₹110 while raw %K increases from 50 to 100. Watch the top of the blue rectangle move down as the earlier ₹120 high leaves the window.

## 1. Locate the close

Let $H_n$ be the highest high and $L_n$ the lowest low over the last $n$ sessions, including today. The candles' wicks matter. Using the maximum and minimum closing prices would give a different result.

$$
K_{raw}=100\frac{C-L_n}{H_n-L_n}
$$

The score is a position on a scale of 0 to 100. A reading of 80 places the close four fifths of the way from the window low to its high. There is no probability estimate in the formula. RSI, by comparison, measures the balance between smoothed gains and losses.

| Day | Close | Lowest low | Highest high | Raw %K | Slow %K | %D |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 110 | 100 | 120 | 50 | — | — |
| 4 | 110 | 100 | 110 | 100 | 75 | — |
| 5 | 104 | 100 | 110 | 40 | 70 | 72.50 |
| 6 | 101 | 100 | 110 | 10 | 25 | 47.50 |
| 7 | 100 | 100 | 110 | 0 | 5 | 15 |
| 8 | 108 | 100 | 110 | 80 | 40 | 22.50 |
| 9 | 110 | 100 | 110 | 100 | 90 | 65 |

On day 3, $100(110-100)/(120-100)=50$. On day 4, $100(110-100)/(110-100)=100$. A rolling extreme can change the reading even when the stock closes at exactly the same price.

## 2. Smooth twice

The app uses the full stochastic oscillator with simple moving averages. The controls specify the lookback $n$, the first averaging period $k$ and the second averaging period $d$.

$$
K_{slow}=SMA_k(K_{raw}),\qquad D=SMA_d(K_{slow})
$$

On day 4, the first slow %K is $(50+100)/2=75$. On day 5, raw %K is 40. The new slow %K is $(100+40)/2=70$. The first %D is $(75+70)/2=72.5$.

Set **%K smoothing** to 1 to use raw %K directly. A **%D period** of 1 makes %D identical to the displayed slow %K. Select **Offline demo → Uptrend → Stochastic** for the longer example with standard settings of **14, 3, 3**.

| First available reading | Session number | Default | Walkthrough |
|---|---:|---:|---:|
| Raw %K | $n$ | 14 | 3 |
| Slow %K | $n+k-1$ | 16 | 4 |
| %D and complete pair | $n+k+d-2$ | 18 | 5 |

A dash means the window is incomplete. For a complete window with no spread, division by zero would be undefined. QuantLens uses raw %K of zero to match TA-Lib and includes that zero in later averages. Treat a flat price range separately when screening.

## 3. Distinguish a crossover from an existing condition

On day 7, slow %K is 5 and %D is 15. On day 8 the values are 40 and 22.5, so the blue line has crossed above the orange line. On day 9 the blue line remains above the orange line. Only day 8 qualifies as a new upward crossover.

The 20 and 80 levels are conventional reference points. A stock may keep closing near one extreme during a sustained trend. A threshold reading alone does not establish a reversal.

## 4. Reproduce the calculation

```python
from quantlens.data.demo import stochastic_history
from quantlens.indicators.stochastic import stochastic, stochastic_details

prices = stochastic_history()
hlc = prices["high"], prices["low"], prices["close"]
steps = stochastic_details(*hlc, lookback=3, smooth_k=2, smooth_d=2)
print(prices[["close"]].join(steps).round(2))

pair = stochastic(*hlc, 3, 2, 2)
k, d = pair["slow_k"], pair["slow_d"]
crossed_above = (k.shift(1) <= d.shift(1)) & (k > d)
print(pair[crossed_above])  # Day 8 only
```

The detailed table shows each reading as soon as its inputs exist. The paired output masks both lines until %D is available, matching TA-Lib STOCH timing. The two functions preserve the original index. Full precision is retained during calculations.

### Implementation and interview notes

- The lookback must be an integer of at least 2. Both smoothing lengths must be positive integers. All three input Series must have matching, unique sessions in ascending order. Values must be finite and each close must lie in its candle's range.
- The rolling high and low use two monotonic deques, the same technique as the sliding window maximum problem. Each deque stores session indexes. Expire old indexes at the front. Remove weaker candidates at the back before adding today's index. The first index always identifies the current extreme.
- Each index enters and leaves each deque at most once. For $T$ sessions this takes $O(T)$ time, $O(n)$ auxiliary space for the two queues and $O(T)$ space for the returned series and intermediate arrays. Both smoothing passes reuse the Step 3.1 SMA.
- Only current and prior candles participate in a reading. Tests include repeated highs, expired lows, missing warm-up rows, flat prices, checked hand calculations and independent pandas references.

Run `python -m pytest -q` and `python -m ruff check .` from the project root. With TA-Lib installed, `python scripts/validate_stochastic.py` compares four output series across 46 cases, including their first valid sessions. The app and the ordinary tests run without TA-Lib.

## Further reading

- [StockCharts on fast, slow and full stochastic oscillators](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/stochastic-oscillator-fast-slow-and-full)
- [Fidelity on the fast stochastic oscillator](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/fast-stochastic)
