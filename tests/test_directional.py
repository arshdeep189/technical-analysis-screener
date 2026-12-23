"""Independent hand calculations, edge cases and causal behavior of ATR and ADX."""

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history, directional_history
from quantlens.indicators.directional import adx, atr, directional_details, true_range


def _hlc(frame):
    return frame["high"], frame["low"], frame["close"]


def test_gap_and_first_atr():
    inputs = _hlc(directional_history())
    tr = true_range(*inputs)
    np.testing.assert_allclose(tr, [np.nan, 4, 3, 8, 3, 5, 5, 5, 5, 5])
    assert inputs[0].iloc[3] - inputs[1].iloc[3] == 3
    assert tr.iloc[3] == 8
    result = atr(*inputs, 3)
    assert result.name == "ATR_3"
    assert result.iloc[:3].isna().all()
    np.testing.assert_allclose(result.iloc[3:6], [5, 13 / 3, 41 / 9])


def test_range_includes_both_gap_directions_and_an_inside_close():
    high = pd.Series([102, 110, 100, 101])
    low = pd.Series([98, 108, 95, 96])
    close = pd.Series([100, 109, 97, 99])
    np.testing.assert_allclose(true_range(high, low, close), [np.nan, 10, 14, 5])


def test_directional_movement_and_first_adx():
    inputs = _hlc(directional_history())
    out = directional_details(*inputs, 3)
    np.testing.assert_allclose(out["plus_dm"].iloc[:6], [np.nan, 2, 1, 7, 0, 0])
    np.testing.assert_allclose(out["minus_dm"].iloc[:6], [np.nan, 0, 0, 0, 2, 4])
    # The directional sums start at 7, 3 and 0, then apply 2/3 and add day 4.
    np.testing.assert_allclose(out["tr_sum"].iloc[3:6], [38 / 3, 103 / 9, 341 / 27])
    np.testing.assert_allclose(out["plus_sum"].iloc[3:6], [9, 6, 4])
    np.testing.assert_allclose(out["minus_sum"].iloc[3:6], [0, 2, 16 / 3])
    assert out["plus_di"].iloc[3] == pytest.approx(2700 / 38)
    assert out["plus_di"].iloc[4] > out["minus_di"].iloc[4]
    assert out["plus_di"].iloc[5] < out["minus_di"].iloc[5]
    np.testing.assert_allclose(out["dx"].iloc[3:6], [100, 50, 100 / 7])
    assert out["adx"].iloc[:5].isna().all()
    assert out["adx"].iloc[5] == pytest.approx((100 + 50 + 100 / 7) / 3)
    assert out["adx"].iloc[6] == pytest.approx((2 * out["adx"].iloc[5] + out["dx"].iloc[6]) / 3)
    assert out["adx"].iloc[-1] == pytest.approx(71.7504, abs=1e-6)


def test_public_series_match_combined_calculation():
    frame = demo_history("Drop and recovery")
    inputs = _hlc(frame)
    out = directional_details(*inputs)
    pd.testing.assert_series_equal(true_range(*inputs), out["tr"].rename("TR"))
    pd.testing.assert_series_equal(atr(*inputs), out["atr"].rename("ATR_14"))
    pd.testing.assert_series_equal(adx(*inputs), out["adx"].rename("ADX_14"))


def test_equal_extensions_inside_day_and_outside_day_winner():
    high = pd.Series([102, 104, 103, 107, 109])
    low = pd.Series([98, 96, 97, 96, 90])
    close = pd.Series([100] * 5)
    out = directional_details(high, low, close, 2)
    np.testing.assert_allclose(out["plus_dm"], [np.nan, 0, 0, 4, 0])
    np.testing.assert_allclose(out["minus_dm"], [np.nan, 0, 0, 0, 6])
    assert out["tr"].iloc[1] == 8
    assert out["dx"].iloc[2] == 0


@pytest.mark.parametrize("length", [0, 1, 2, 14, 15, 23, 27, 28, 29])
def test_default_warmup_and_indexes(length):
    frame = demo_history("Sideways").iloc[:length]
    result = directional_details(*_hlc(frame))
    pd.testing.assert_index_equal(result.index, frame.index)
    for column, missing in (
        ("tr", 1),
        ("plus_dm", 1),
        ("minus_dm", 1),
        ("atr", 14),
        ("plus_di", 14),
        ("minus_di", 14),
        ("dx", 14),
        ("adx", 27),
    ):
        assert result[column].iloc[:missing].isna().all()
        assert result[column].iloc[missing:].notna().all()


@pytest.mark.parametrize("period", [2, 3, 14])
def test_flat_series_has_zero_scores_once_ready(period):
    x = pd.Series([100] * 45)
    result = directional_details(x, x, x, period)
    assert result["adx"].iloc[: 2 * period - 1].isna().all()
    assert result.iloc[2 * period - 1 :].eq(0).all().all()


def test_wide_candles_can_have_zero_directional_movement():
    close = pd.Series([100] * 10)
    result = directional_details(close + 8, close - 8, close, 3)
    assert result["atr"].iloc[3:].eq(16).all()
    assert result["adx"].iloc[5:].eq(0).all()


@pytest.mark.parametrize("step", [1, -1])
def test_one_direction_produces_strength_100(step):
    x = pd.Series(100 + step * np.arange(50))
    result = directional_details(x, x, x)
    leading = "plus_di" if step > 0 else "minus_di"
    lagging = "minus_di" if step > 0 else "plus_di"
    np.testing.assert_allclose(result["adx"].iloc[27:], 100)
    np.testing.assert_allclose(result["atr"].iloc[14:], 1)
    np.testing.assert_allclose(result[leading].iloc[14:], 100)
    np.testing.assert_allclose(result[lagging].iloc[14:], 0)


def test_mirroring_prices_reverses_direction_and_preserves_strength():
    high, low, close = _hlc(directional_history())
    direct = directional_details(high, low, close, 3)
    mirror = directional_details(220 - low, 220 - high, 220 - close, 3)
    for column in ("atr", "dx", "adx"):
        np.testing.assert_allclose(mirror[column], direct[column])
    np.testing.assert_allclose(mirror["plus_di"], direct["minus_di"])
    np.testing.assert_allclose(mirror["minus_di"], direct["plus_di"])


def test_price_units_and_bounds():
    inputs = _hlc(demo_history("Uptrend"))
    result = directional_details(*inputs)
    scaled = directional_details(*(3 * x for x in inputs))
    np.testing.assert_allclose(scaled["atr"], 3 * result["atr"])
    for column in ("plus_di", "minus_di", "dx", "adx"):
        assert result[column].dropna().between(0, 100).all()
        np.testing.assert_allclose(scaled[column], result[column], atol=1e-10)


def test_prefix_does_not_use_future_prices_or_mutate_input():
    data = demo_history("Sideways")
    saved = data.copy()
    prefix = directional_details(*_hlc(data.iloc[:72]))
    whole = directional_details(*_hlc(data))
    pd.testing.assert_frame_equal(prefix, whole.iloc[:72])
    pd.testing.assert_frame_equal(data, saved)


@pytest.mark.parametrize("period", [True, 1, 0, -4, 3.0, "3"])
def test_invalid_period(period):
    with pytest.raises(ValueError, match="period"):
        directional_details(*_hlc(directional_history()), period)


@pytest.mark.parametrize("at", [0, 1, 2])
def test_missing_values_in_any_column(at):
    inputs = [x.astype(float) for x in _hlc(directional_history())]
    inputs[at].iloc[-1] = np.nan
    with pytest.raises(ValueError, match="finite"):
        directional_details(*inputs)


@pytest.mark.parametrize("at", [0, 1, 2])
def test_misaligned_sessions_are_rejected(at):
    inputs = list(_hlc(directional_history()))
    inputs[at] = inputs[at].shift(1, freq="D")
    with pytest.raises(ValueError, match="identical"):
        directional_details(*inputs)


@pytest.mark.parametrize("h, low, c", [(9, 10, 10), (11, 10, 12), (11, 10, 9)])
def test_validate_each_candle_before_warmup(h, low, c):
    with pytest.raises(ValueError, match="candle"):
        true_range(pd.Series([h]), pd.Series([low]), pd.Series([c]))


def test_invalid_sessions_and_non_numeric_arrays():
    x = pd.Series([1.0, 2.0])
    with pytest.raises(ValueError, match="ordered"):
        atr(x[::-1], x, x)
    with pytest.raises(ValueError, match="unique"):
        adx(pd.Series([2, 3], index=[0, 0]), x, x)
    with pytest.raises(TypeError):
        true_range(x, x, x.to_numpy())
    with pytest.raises(TypeError):
        true_range(x, x.astype(str), x)
