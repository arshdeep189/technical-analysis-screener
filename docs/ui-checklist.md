# QuantLens final UI review

Use LT in January 2025 as the reference case from the first working preview. Repeat the review with another ticker and a longer range before deployment.

- [ ] On a laptop, show the selected stock, date range, key figures and top of the chart without a large blank gap.
- [ ] Keep the first and last date labels fully visible. Choose tick spacing for the available width.
- [ ] Scale the price axis to the visible range with some padding. Label the currency, and keep volume on a separate axis.
- [ ] Show daily dates without midnight timestamps. Use consistent rupee precision and separators for volume.
- [ ] Clearly distinguish live responses, cached prices and sample data. Show the last fetch time in IST.
- [ ] Render the Plotly candlesticks, volume and indicator overlays with legible tooltips and keyboard-accessible controls.
- [ ] Check narrow and wide windows, dark and light themes, and long company names.
- [ ] Confirm a stock switch never leaves the prior chart visible. Test empty results, network failures and expired credentials.
