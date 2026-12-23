"""Optional comparison of all three bands with TA-Lib on repeatable prices."""

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, bollinger_history, demo_history
from quantlens.indicators.volatility import bollinger_bands

SETTINGS = (
    (20, 2.0),
    (5, 2.0),
    (3, 1.0),
    (10, 1.9),
    (14, 1.5),
    (20, 2.5),
    (50, 2.1),
    (100, 3.0),
    (200, 2.0),
    (260, 2.0),
    (261, 2.0),
)


def main() -> None:
    try:
        import talib
    except ImportError:
        raise SystemExit(
            "This optional check needs TA-Lib. Run python -m pip install TA-Lib"
        ) from None

    cases = []
    for name in SCENARIOS:
        close = demo_history(name)["close"]
        for n, k in SETTINGS:
            cases.append((name, close, n, k))
    cases.extend(
        [
            ("Walkthrough", bollinger_history()["close"], 5, 2.0),
            ("Flat", pd.Series([100.0] * 45), 20, 2.0),
            ("Two sessions", pd.Series([98, 102, 102, 99]), 2, 1.5),
        ]
    )
    worst = 0.0
    checks = 0
    for name, close, n, k in cases:
        actual = bollinger_bands(close, n, k)
        expected = talib.BBANDS(
            close.to_numpy(dtype=float), timeperiod=n, nbdevup=k, nbdevdn=k, matype=0
        )
        for column, reference in zip(("upper", "middle", "lower"), expected, strict=True):
            values = actual[column].to_numpy()
            np.testing.assert_allclose(
                values,
                reference,
                rtol=0,
                atol=1e-8,
                equal_nan=True,
                err_msg=f"{name}, {n}, {k}, {column}",
            )
            if np.isfinite(reference).any():
                worst = max(worst, float(np.nanmax(np.abs(values - reference))))
            checks += 1
    print(
        f"{checks} output comparisons passed across {len(cases)} cases, TA-Lib {talib.__version__}."
    )
    print(f"Maximum absolute error: {worst:.3g}")


if __name__ == "__main__":
    main()
