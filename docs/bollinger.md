# QuantLens · Bollinger Bands

Open **Offline demo → Bollinger Bands walkthrough**. Keep the period at 5 and the multiplier at 2. Move **Show through day** from day 5 to day 12. The chart, table and metrics use only closes available through the selected session.

## Why the bands move

The middle line is a simple moving average of the latest closing prices. The two outer lines show how spread out those prices are around that average. A wider spread puts the outer lines farther from the middle when the multiplier stays fixed.

In a Monte Carlo model you may have estimated volatility from daily log returns. Here the observations are **closing prices in rupees**. Their standard deviation is also in rupees. A steady price trend can widen these bands even when daily returns vary very little.

## Work through day 12

The latest five closes are ₹100, ₹100, ₹100, ₹100 and ₹110. Their simple average is ₹102. For each close, subtract the average and square the result.

| Session | Close (₹) | Difference from ₹102 | Squared difference |
|---:|---:|---:|---:|
| 8 | 100 | −2 | 4 |
| 9 | 100 | −2 | 4 |
| 10 | 100 | −2 | 4 |
| 11 | 100 | −2 | 4 |
| 12 | 110 | +8 | 64 |
| **Sum** | **510** | **0** | **80** |

QuantLens uses the population standard deviation of this complete window. Divide by 5, then take the square root.

$$
M=510/5=102,\qquad \sigma=\sqrt{80/5}=4
$$

With multiplier $k=2$, each band sits ₹8 away from the mean.

$$
U=M+k\sigma=110,\qquad L=M-k\sigma=94
$$

The close equals the upper band. The multiplier changes the band placement while leaving the average and standard deviation unchanged.

## What a screener can measure

| Measure | Formula | Day 12 | Meaning |
|---|---|---:|---|
| %B | $(P-L)/(U-L)$ | 1.000 | Location of the close within the bands |
| BandWidth (%) | $100(U-L)/M$ | 15.69% | Total band width relative to the SMA |

At the lower band, %B equals 0. At the middle it equals 0.5, and at the upper band it equals 1. Outside the bands it can exceed 1 or fall below 0. It is a ratio. BandWidth is displayed as a percentage.

A touch alone does not establish a reversal. A price can keep moving along an outer band. A narrow range tells you how close the recent prices are to their average. It gives no direction for the next move. Two standard deviations also do not guarantee a 95% probability for the next close.

## Replay checkpoints

| Day | Close | Middle | Lower | Upper | %B | BandWidth |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 100 | 100 | 100 | 100 | — | 0.00% |
| 6 | 90 | 98 | 90 | 106 | 0.000 | 16.33% |
| 7–10 | 100 | 98 | 90 | 106 | 0.625 | 16.33% |
| 11 | 100 | 100 | 100 | 100 | — | 0.00% |
| 12 | 110 | 102 | 94 | 110 | 1.000 | 15.69% |

1. **Days 6 and 7.** The close rebounds to ₹100. The five-day window still contains the ₹90 observation, keeping both bands in place.
2. **Day 11.** The ₹90 observation leaves the window. All five closes are now ₹100. The width is zero, so the denominator of %B is zero. QuantLens leaves %B blank.
3. **Day 12.** Change the multiplier to 1. The bands move to ₹98 and ₹106. The close remains ₹110, so %B becomes $(110-98)/(106-98)=1.5$.
4. **Longer history.** Select **Offline demo → Uptrend → Bollinger Bands**. The standard settings are 20 and 2. Try 1 and 3 for the multiplier. Watch which lines move and which stay fixed.

## Implementation notes

- Each window contains the current close and the preceding $n-1$ closes. The first $n-1$ rows are missing. There is no forward fill or use of later data.
- The SMA comes from Step 3.1. Standard deviation uses the mean squared distance from that same SMA. For an independent pandas check, specify `rolling(n).std(ddof=0)`. The sample divisor $n-1$ would give a different result.
- If all closes in a window are identical, standard deviation is exactly zero. BandWidth is undefined for a zero middle line. %B is undefined when the upper and lower bands coincide.
- The module expects a numeric Series with finite values and unique sessions sorted oldest first. The period is an integer of at least 2. The multiplier is a positive finite number.
- For $T$ closes, the calculation uses $O(Tn)$ time and $O(T)$ extra space. It processes one position across all full windows at a time.
- In later screening work, distinguish a close above the upper band from the first crossing above the band. A crossing needs a prior valid reading. A missing %B must never be treated as zero.

## Reproduce the numbers

```python
from quantlens.data.demo import bollinger_history
from quantlens.indicators.volatility import bollinger_bands, bollinger_details

close = bollinger_history()["close"]
print(bollinger_bands(close, period=5, multiplier=2).tail())
print(bollinger_details(close, 5, 2).iloc[-1].round(4))
```

Run the following in the project root with the virtual environment active.

```powershell
python -m pytest -q
python -m ruff check .
python -m streamlit run app.py
```

If TA-Lib is installed, run `python scripts/validate_bollinger.py`. It compares 36 cases and 108 band series, including their missing rows, with an absolute tolerance of 1e-8. Tests for %B and BandWidth use independent hand calculations. The app and the main test suite do not require TA-Lib.

## Further reading

- [John Bollinger's rules for interpreting the bands](https://www.bollingerbands.com/bollinger-band-rules)
- [StockCharts on Bollinger Bands](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/bollinger-bands)
- [StockCharts on %B](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/b-indicator)
- [StockCharts on BandWidth](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/bollinger-bandwidth)
