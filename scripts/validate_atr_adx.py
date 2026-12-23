"""Optional independent TA-Lib reference for TR, ATR, +DI, -DI, DX and ADX."""

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history, directional_history
from quantlens.indicators.directional import directional_details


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
        for n in (2, 3, 5, 7, 10, 14, 20, 50, 100, 130, 131):
            cases.append((name, prices, n))
    cases.append(("Gap and reversal", directional_history(), 3))
    for name, prices in [
        ("Flat", np.full(65, 100.0)),
        ("Climb", np.arange(1.0, 66.0)),
        ("Decline", np.arange(65.0, 0.0, -1)),
    ]:
        frame = pd.DataFrame({"high": prices, "low": prices, "close": prices})
        cases.append((name, frame, 14))
    for length in (1, 14, 15, 27, 28):
        cases.append((f"First {length} sessions", demo_history("Sideways").iloc[:length], 14))

    worst = 0.0
    errors = {}
    checks = 0
    for name, prices, n in cases:
        inputs = (prices["high"], prices["low"], prices["close"])
        actual = directional_details(*inputs, period=n)
        hlc = tuple(s.to_numpy(dtype=float) for s in inputs)
        expected = {
            "tr": talib.TRANGE(*hlc),
            "atr": talib.ATR(*hlc, timeperiod=n),
            "plus_di": talib.PLUS_DI(*hlc, timeperiod=n),
            "minus_di": talib.MINUS_DI(*hlc, timeperiod=n),
            "dx": talib.DX(*hlc, timeperiod=n),
            "adx": talib.ADX(*hlc, timeperiod=n),
        }
        for column, reference in expected.items():
            values = actual[column].to_numpy()
            np.testing.assert_allclose(
                values,
                reference,
                rtol=0,
                atol=1e-9,
                equal_nan=True,
                err_msg=f"{name}, {n}, {column}",
            )
            if np.isfinite(reference).any():
                error = float(np.nanmax(np.abs(values - reference)))
                errors[column] = max(error, errors.get(column, 0.0))
                worst = max(worst, error)
            checks += 1
    print(
        f"{checks} output comparisons passed across {len(cases)} cases, TA-Lib {talib.__version__}."
    )
    for name, error in errors.items():
        print(f"{name:>8}  {error:.3g}")
    print(f"Maximum absolute error: {worst:.3g}")


if __name__ == "__main__":
    main()
