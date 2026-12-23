# QuantLens · ATR and ADX

Choose **Offline demo → ATR & ADX walkthrough** and leave the Wilder period at **3**. Move **Show through day** to **4**, then to **6**, **7** and **10**. The app truncates the source history at the selected day before it computes the indicators.

| Readout | Question it answers | Unit |
|---|---|---|
| True Range (TR) | How large was this session’s range including a possible gap? | Rupees |
| Average True Range (ATR) | How large have recent ranges been after smoothing? | Rupees |
| Positive and negative directional indicators (+DI and −DI) | Which side has had larger directional extensions? | 0–100 |
| Directional Index (DX) | How far apart are the two DI readings relative to their sum? | 0–100 |
| Average Directional Index (ADX) | How strong has that directional imbalance been after smoothing? | 0–100 |

## 3.5 · Average True Range

### Include the overnight gap

Day 3 closes at ₹104. On day 4 the stock opens at ₹109 and trades between ₹109 and ₹112. Looking at the day's high minus low would give ₹3. The previous close is below the whole trading range, so the movement from ₹104 to ₹112 matters.

$$
TR_t = \max\left(H_t-L_t,\ |H_t-C_{t-1}|,\ |L_t-C_{t-1}|\right)
$$

For day 4, $TR=\max(3,8,5)=8$. Equivalently, take the highest and lowest of today's high, today's low and yesterday's close, then subtract. This works for gaps in either direction.

### Average the first three ranges

| Day | High | Low | Close | Previous close | TR | ATR(3) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 102 | 98 | 100 | — | — | — |
| 2 | 104 | 100 | 102 | 100 | 4 | — |
| 3 | 105 | 102 | 104 | 102 | 3 | — |
| 4 | 112 | 109 | 110 | 104 | 8 | 5.00 |
| 5 | 110 | 107 | 108 | 110 | 3 | 4.33 |
| 6 | 107 | 103 | 104 | 108 | 5 | 4.56 |

QuantLens uses the TA-Lib convention. The first row has no previous close, so the first TR is missing. The first ATR is the mean of the first $n$ valid ranges. Day 4 gives $(4+3+8)/3=5$.

### Update with Wilder’s smoothing

$$
ATR_t=\frac{(n-1)ATR_{t-1}+TR_t}{n}
$$

Day 5 gives $(2\times5+3)/3=4.3333\ldots$. The new observation receives weight $1/n$, just as in Wilder's RSI. Retain full precision through the calculation and round for display.

ATR uses the same units as the stock price. A ₹5 ATR on a ₹100 stock represents a different fraction of the price than a ₹5 ATR on a ₹1,000 stock. For a relative comparison, calculate $100\times ATR/Close$ when the close is positive.

## 3.6 · Average Directional Index

### Measure directional movement

First compute $Up=H_t-H_{t-1}$ and $Down=L_{t-1}-L_t$.

- If $Up>Down$ and $Up>0$, set +DM to $Up$ and −DM to zero.
- If $Down>Up$ and $Down>0$, set −DM to $Down$ and +DM to zero.
- Otherwise both are zero. This covers inside days and ties, even when both extremes expand equally.

On day 4, the high increases by ₹7 and the low rises by ₹7. Thus $Up=7$ and $Down=-7$. Only +DM receives a value. On day 5, the low drops by ₹2, and only −DM receives a value. The minus sign in −DM and −DI labels the direction. Both series contain nonnegative magnitudes.

### Smooth the totals and calculate DI

The two indicators share raw True Range. To reproduce TA-Lib’s directional indicators, start three running totals using the first $n-1$ valid observations of TR, +DM and −DM. Then incorporate observation $n$ and every subsequent observation with the same update.

$$
S_t=S_{t-1}-S_{t-1}/n+x_t
$$

The initial totals from days 2 and 3 are 7, 3 and 0. On day 4 the smoothed TR total becomes $7-7/3+8=38/3$, the positive total becomes $3-3/3+7=9$, and the negative total remains zero. The initialization differs from standalone ATR, so substituting $n\times ATR$ for the smoothed TR total would change the early DI readings.

$$
DI^{+}=100\frac{S_{+DM}}{S_{TR}},\qquad DI^{-}=100\frac{S_{-DM}}{S_{TR}}
$$

Day 4 gives $DI^{+}=100\times9/(38/3)=71.05$ and $DI^{-}=0$.

### Convert the imbalance to DX and ADX

$$
DX=100\frac{|DI^{+}-DI^{-}|}{DI^{+}+DI^{-}}
$$

The absolute value is why a falling price can have high ADX. Swapping +DI and −DI leaves DX unchanged. When the smoothed TR is zero, QuantLens assigns both DI readings zero. A zero DI sum gives DX zero. Missing warm-up rows stay missing.

| Day | Close | ATR | +DI | −DI | DX | ADX |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 110 | 5.00 | 71.05 | 0.00 | 100.00 | — |
| 5 | 108 | 4.33 | 52.43 | 17.48 | 50.00 | — |
| 6 | 104 | 4.56 | 31.67 | 42.23 | 14.29 | 54.76 |
| 7 | 100 | 4.70 | 19.87 | 56.30 | 47.83 | 52.45 |
| 8 | 96 | 4.80 | 12.75 | 64.80 | 67.12 | 57.34 |
| 9 | 92 | 4.87 | 8.29 | 70.11 | 78.85 | 64.51 |
| 10 | 88 | 4.91 | 5.44 | 73.52 | 86.23 | 71.75 |

The first ADX on day 6 is $(100+50+100/7)/3\approx54.76$. Each subsequent reading is $((n-1)ADX_{t-1}+DX_t)/n$. The price falls from ₹100 to ₹88 between days 7 and 10. Over the same span −DI stays above +DI and ADX rises from 52.45 to 71.75. The downward movement is strengthening in this example.

## Timing and reproducibility

| First valid session | General period | Default period of 14 |
|---|---:|---:|
| TR and directional movement | 2 | 2 |
| ATR, both DI lines and DX | $n+1$ | 15 |
| ADX | $2n$ | 28 |

A January sample containing 23 sessions can display ATR and both DI lines with period 14. It needs five more sessions for the first ADX. For a comparison with another chart, use the same input history, price adjustments, period and initialization. The first valid value may still be sensitive to the starting date.

Each function expects three finite numeric pandas Series in high, low, close order. Sessions must match, be unique and run from oldest to newest. The close must be within the high–low range. The period is an integer of at least 2. The calculation uses linear time and space and no future bars.

```python
from quantlens.data.demo import directional_history
from quantlens.indicators.directional import adx, atr, directional_details, true_range

prices = directional_history()
hlc = (prices["high"], prices["low"], prices["close"])
print(true_range(*hlc).iloc[3])        # 8
print(atr(*hlc, period=3).iloc[3])     # 5
print(round(adx(*hlc, period=3).iloc[-1], 2))  # 71.75
steps = directional_details(*hlc, period=3)
print(steps[["tr", "atr", "plus_di", "minus_di", "dx", "adx"]].round(2))
```

Use the combined function when all the values are needed together. It computes True Range once.

Run `python -m pytest -q` and `python -m ruff check .` from the project root. The optional `python scripts/validate_atr_adx.py` uses TA-Lib for 252 series comparisons across 42 cases with absolute tolerance 1e-9, including warm-up positions. The app and normal tests work without TA-Lib.

## Further reading

- [StockCharts on True Range and ATR](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-true-range)
- [StockCharts on directional movement and ADX](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-directional-index-adx)
