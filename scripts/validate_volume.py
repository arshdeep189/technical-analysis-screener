"""Check cumulative and relative volume against independent references."""

import numpy as np
import pandas as pd

from quantlens.data.demo import SCENARIOS, demo_history, volume_history
from quantlens.indicators.volume import volume_details


def main() -> None:
    try:
        import talib
    except ImportError:
        raise SystemExit(
            "The optional reference checks need TA-Lib. Run python -m pip install TA-Lib"
        ) from None

    cases = []
    for name in SCENARIOS:
        prices = demo_history(name)
        for n in (2, 3, 5, 10, 20, 50, 259, 260):
            cases.append((name, prices, n))
    cases.append(("Walkthrough", volume_history(), 3))
    for name, volumes in [
        ("Flat close", [10, 30, 40, 10, 10]),
        ("Zero baseline", [0, 0, 0, 200, 0]),
        ("No trades", [0] * 5),
        ("Zero today", [500, 400, 200, 0, 300]),
    ]:
        prices = pd.DataFrame({"close": [100] * len(volumes), "volume": volumes})
        cases.append((name, prices, 3))

    native = getattr(talib, "RVOL", None)
    extra = 0
    for name, prices, n in cases:
        close, volume = prices["close"], prices["volume"]
        details = volume_details(close, volume, n)
        v = volume.to_numpy(dtype=float)
        baseline = volume.shift(1).rolling(n).mean()
        expected = {
            "obv": talib.OBV(close.to_numpy(dtype=float), v),
            "avg_volume": baseline.to_numpy(),
            "rvol": (volume / baseline.where(baseline > 0)).to_numpy(),
        }
        for label, reference in expected.items():
            np.testing.assert_allclose(
                details[label],
                reference,
                equal_nan=True,
                atol=1e-9,
                rtol=0,
                err_msg=f"{name}, {n}, {label}",
            )
        # A zero denominator has no defined ratio. Some versions give infinity.
        # Check TA-Lib only on nonzero baselines and use pandas for all rows above.
        if native is not None and baseline.gt(0).any():
            mask = baseline.gt(0).to_numpy()
            np.testing.assert_allclose(
                details["rvol"].to_numpy()[mask],
                native(v, timeperiod=n)[mask],
                atol=1e-9,
                rtol=0,
                err_msg=f"{name}, RVOL({n})",
            )
            extra += 1
    print(f"{3 * len(cases)} OBV, mean and RVOL comparisons passed across {len(cases)} cases.")
    if native is not None:
        print(f"Also passed {extra} TA-Lib RVOL checks on positive baselines.")
    else:
        print("This TA-Lib build has no RVOL. RVOL was checked independently with pandas.")


if __name__ == "__main__":
    main()
