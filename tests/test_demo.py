"""Synthetic data should be stable across reruns and work with future indicators."""

import pandas as pd
import pytest

from quantlens.data.demo import SCENARIOS, demo_history


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_repeatable_ohlcv(scenario):
    prices = demo_history(scenario)
    pd.testing.assert_frame_equal(prices, demo_history(scenario))
    assert prices.columns.tolist() == ["open", "high", "low", "close", "volume"]
    assert len(prices) == 260
    assert prices.index.name == "date"
    assert prices.index.is_unique and prices.index.is_monotonic_increasing
    assert (prices.index.day_of_week < 5).all()
    assert prices["open"].between(prices["low"], prices["high"]).all()
    assert prices["close"].between(prices["low"], prices["high"]).all()
    assert (prices > 0).all(axis=None)
    assert pd.api.types.is_integer_dtype(prices["volume"])


def test_patterns_are_distinct():
    rising = demo_history("Uptrend")["close"]
    sideways = demo_history("Sideways")["close"]
    recovery = demo_history("Drop and recovery")["close"]
    assert rising.iloc[-1] > 1.4 * rising.iloc[0]
    assert abs(sideways.iloc[-1] / sideways.iloc[0] - 1) < 0.1
    assert recovery.min() < 0.8 * recovery.iloc[0] < recovery.iloc[-1]


def test_unknown_scenario_does_not_silently_simulate_real_ticker():
    with pytest.raises(ValueError, match="scenario"):
        demo_history("LT")
