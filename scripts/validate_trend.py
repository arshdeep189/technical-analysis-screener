"""Optional cross-check. Only this script needs the third-party TA-Lib package."""

import numpy as np

from quantlens.data.demo import SCENARIOS, demo_history
from quantlens.indicators.trend import ema, sma

PERIODS = (2, 3, 5, 10, 12, 14, 20, 26, 50, 100, 200, 260)


def main() -> None:
    try:
        import talib
    except ImportError:
        raise SystemExit(
            "Optional check requires TA-Lib. Run python -m pip install TA-Lib"
        ) from None

    checks = 0
    max_error = 0.0
    for scenario in SCENARIOS:
        close = demo_history(scenario)["close"]
        for period in PERIODS:
            for indicator, reference in ((sma, talib.SMA), (ema, talib.EMA)):
                expected = reference(close.to_numpy(dtype=float), timeperiod=period)
                actual = indicator(close, period).to_numpy()
                np.testing.assert_allclose(
                    actual,
                    expected,
                    rtol=0,
                    atol=1e-9,
                    equal_nan=True,
                    err_msg=f"{scenario}, {indicator.__name__}, period={period}",
                )
                max_error = max(max_error, float(np.nanmax(np.abs(actual - expected))))
                checks += 1
    print(f"{checks} comparisons passed against TA-Lib {talib.__version__}.")
    print(f"Maximum absolute error: {max_error:.3g}")


if __name__ == "__main__":
    main()
