"""Optional parity check of all three MACD outputs and their first valid dates."""

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history, macd_history
from quantlens.indicators.macd import macd

PERIODS = (
    (12, 26, 9),
    (3, 5, 3),
    (5, 13, 4),
    (8, 17, 9),
    (2, 3, 2),
    (10, 20, 5),
    (12, 26, 2),
    (4, 8, 21),
    (50, 200, 9),
    (10, 250, 11),
    (5, 250, 12),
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
        for params in PERIODS:
            cases.append((name, close, params))
    cases.extend(
        [
            ("Hand calculation", macd_history()["close"], (3, 5, 3)),
            ("Flat", pd.Series([100.0] * 80), (12, 26, 9)),
            ("Decline", pd.Series(range(90, 0, -1)), (7, 22, 5)),
        ]
    )

    worst = 0.0
    checks = 0
    for name, close, params in cases:
        actual = macd(close, *params)
        expected = talib.MACD(close.to_numpy(dtype=float), *params)
        for column, reference in zip(("macd", "signal", "histogram"), expected, strict=True):
            values = actual[column].to_numpy()
            np.testing.assert_allclose(
                values,
                reference,
                rtol=0,
                atol=1e-9,
                equal_nan=True,
                err_msg=f"{name}, {params}, {column}",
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
