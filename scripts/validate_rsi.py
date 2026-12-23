"""Optional check. TA-Lib is only needed to run this script."""

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history, rsi_history, spike_history
from quantlens.indicators.momentum import rsi


def main() -> None:
    try:
        import talib
    except ImportError:
        raise SystemExit(
            "Optional check requires TA-Lib. Run python -m pip install TA-Lib"
        ) from None

    cases = []
    for scenario in SCENARIOS:
        close = demo_history(scenario)["close"]
        for n in (2, 3, 5, 7, 10, 12, 14, 20, 26, 50, 100, 200, 259):
            cases.append((scenario, close, n))
    cases.extend(
        [
            ("Lesson", rsi_history()["close"], 3),
            ("Spike", spike_history()["close"], 3),
            ("All gains", pd.Series(range(1, 31)), 14),
            ("All losses", pd.Series(range(30, 0, -1)), 14),
        ]
    )

    worst = 0.0
    for name, close, n in cases:
        expected = talib.RSI(close.to_numpy(dtype=float), timeperiod=n)
        actual = rsi(close, n).to_numpy()
        np.testing.assert_allclose(
            actual, expected, rtol=0, atol=1e-9, equal_nan=True, err_msg=f"{name}, n={n}"
        )
        worst = max(worst, float(np.nanmax(np.abs(actual - expected))))
    print(f"{len(cases)} comparisons passed against TA-Lib {talib.__version__}.")
    print(f"Maximum absolute error: {worst:.3g}")
    # Some reference versions use a different convention for the 0/0 case.
    flat = talib.RSI(np.ones(30), timeperiod=14)[-1]
    print(f"Flat input convention (reported separately): QuantLens 50, TA-Lib {flat:g}.")


if __name__ == "__main__":
    main()
