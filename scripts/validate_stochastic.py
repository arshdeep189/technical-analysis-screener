"""Optional TA-Lib comparisons for raw %K, early slow %K and the aligned pair."""

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history, stochastic_history
from quantlens.indicators.stochastic import stochastic, stochastic_details

SETTINGS = (
    (14, 3, 3),
    (3, 2, 2),
    (2, 1, 1),
    (5, 1, 3),
    (7, 3, 1),
    (10, 5, 4),
    (20, 2, 7),
    (50, 3, 3),
    (100, 7, 5),
    (256, 3, 3),
    (257, 3, 3),
    (261, 3, 3),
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
        prices = demo_history(name)
        cases.extend((name, prices, params) for params in SETTINGS)
    cases.append(("Walkthrough", stochastic_history(), (3, 2, 2)))
    for name, values in [
        ("Flat", np.full(40, 100.0)),
        ("Climb", np.arange(1.0, 41.0)),
        ("Decline", np.arange(40.0, 0.0, -1)),
        ("Repeated levels", np.repeat([99.0, 100.0, 98.0, 102.0], 18)),
    ]:
        prices = pd.DataFrame({"high": values, "low": values, "close": values})
        cases.append((name, prices, (14, 3, 3)))
    for size in (13, 14, 16, 17, 18):
        cases.append((f"First {size}", demo_history("Uptrend").iloc[:size], (14, 3, 3)))

    checks = 0
    worst = 0.0
    for name, prices, (n, k, d) in cases:
        series = (prices["high"], prices["low"], prices["close"])
        hlc = tuple(s.to_numpy(dtype=float) for s in series)
        steps = stochastic_details(*series, n, k, d)
        pair = stochastic(*series, n, k, d)
        raw, _ = talib.STOCHF(*hlc, fastk_period=n, fastd_period=1, fastd_matype=0)
        _, early_k = talib.STOCHF(*hlc, fastk_period=n, fastd_period=k, fastd_matype=0)
        ref_k, ref_d = talib.STOCH(
            *hlc, fastk_period=n, slowk_period=k, slowk_matype=0, slowd_period=d, slowd_matype=0
        )
        for label, actual, reference in (
            ("raw K", steps["raw_k"], raw),
            ("early K", steps["slow_k"], early_k),
            ("aligned K", pair["slow_k"], ref_k),
            ("D", pair["slow_d"], ref_d),
        ):
            values = actual.to_numpy()
            np.testing.assert_allclose(
                values,
                reference,
                rtol=0,
                atol=1e-9,
                equal_nan=True,
                err_msg=f"{name}, {(n, k, d)}, {label}",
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
