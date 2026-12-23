"""Screening semantics, aligned dates, warm-up and full precision export."""

from io import BytesIO

import numpy as np
import pandas as pd
import pytest

from quantlens.data.demo import demo_history
from quantlens.indicators.engine import build_indicator_table
from quantlens.screening.rules import (
    ABOVE,
    BELOW,
    GROUPS,
    LABELS,
    MATCH,
    MISS,
    PRESETS,
    UNKNOWN,
    Rule,
    breakdown,
    combine,
    evaluate,
    matches_csv,
    screen,
    snapshot,
)
from quantlens.screening.universe import demo_batch


@pytest.fixture(scope="module")
def tables():
    return demo_batch().tables


@pytest.mark.parametrize(
    "op,expected",
    [
        (">", False),
        ("<", False),
        (">=", True),
        ("<=", True),
        (ABOVE, False),
        (BELOW, False),
    ],
)
def test_threshold_equality_alone_is_not_a_cross(op, expected):
    frame = pd.DataFrame({"rsi": [29, 30]})
    assert evaluate(frame, Rule("rsi", op, 30)) is expected


@pytest.mark.parametrize(
    "left,right,op,expected",
    [
        ([10, 11], [10, 10], ABOVE, True),
        ([10, 9], [10, 10], BELOW, True),
        ([8, 8], [9, 7], ABOVE, True),
        ([8, 8], [7, 9], BELOW, True),
        ([10, 12], [8, 10], ABOVE, False),
        ([6, 5], [7, 7], BELOW, False),
        ([10, 11], [9, 11], ABOVE, False),
        ([10], [8], ABOVE, None),
        ([9, np.nan, 11], [10, 10, 10], ABOVE, None),
        ([10, 11], [np.nan, 10], ABOVE, None),
        ([10, np.inf], [10, 10], ABOVE, None),
    ],
)
def test_crossovers_compare_both_sides_at_both_dates(left, right, op, expected):
    frame = pd.DataFrame({"ema": left, "sma50": right})
    assert evaluate(frame, Rule("ema", op, "sma50")) is expected


def test_level_and_cross_have_different_history_requirements():
    frame = pd.DataFrame({"rsi": [31.0]})
    assert evaluate(frame, Rule("rsi", ">", 30)) is True
    assert evaluate(frame, Rule("rsi", ABOVE, 30)) is None
    assert evaluate(pd.DataFrame({"rsi": [30, 31]}), Rule("rsi", ABOVE, 30)) is True
    assert evaluate(pd.DataFrame({"rsi": [31, 29]}), Rule("rsi", BELOW, 30)) is True


@pytest.mark.parametrize(
    "pair,and_result,or_result",
    [
        ([True, True], MATCH, MATCH),
        ([True, False], MISS, MATCH),
        ([False, False], MISS, MISS),
        ([None, None], UNKNOWN, UNKNOWN),
        ([True, None], UNKNOWN, MATCH),
        ([False, None], MISS, UNKNOWN),
    ],
)
def test_three_valued_logic_is_order_independent(pair, and_result, or_result):
    for values in (pair, pair[::-1]):
        assert combine(values, "AND") == and_result
        assert combine(values, "OR") == or_result


@pytest.mark.parametrize(
    "args",
    [
        ("invalid", ">", 1),
        ("rsi", "==", 2),
        ("rsi", ">", "volume"),
        ("ema", ">", "ema"),
        ("rvol", "<", True),
        ("atr", ">", np.nan),
        ("close", ">", np.inf),
    ],
)
def test_reject_invalid_comparisons(args):
    with pytest.raises(ValueError):
        Rule(*args)


def test_invalid_scans(tables):
    rules = PRESETS["Trend and momentum"]
    with pytest.raises(ValueError):
        screen(tables, [])
    with pytest.raises(ValueError):
        screen(tables, rules, "XOR")
    with pytest.raises(ValueError):
        screen({}, rules)
    with pytest.raises(ValueError):
        combine([], "OR")


def test_snapshot_matches_lab_and_has_no_future_dependence():
    prices = demo_history("Sideways")
    old = prices.copy()
    latest = snapshot(prices)
    prior = snapshot(prices.iloc[:-1])
    pd.testing.assert_series_equal(latest.iloc[0], prior.iloc[1], check_exact=True)
    pd.testing.assert_frame_equal(prices, old)
    assert len(latest) == 2
    assert set(latest) == set(LABELS) == {key for group in GROUPS for key in group}
    assert len(set(LABELS.values())) == len(LABELS)
    reference = build_indicator_table(prices).iloc[-1]
    row = latest.iloc[-1]
    for key in ("macd", "signal", "histogram", "obv", "bb_upper", "slow_d"):
        assert row[key] == reference[key]
    assert row.rvol == reference.rvol_20
    assert row.sma50 == pytest.approx(prices.close.tail(50).mean())
    assert row.sma200 == pytest.approx(prices.close.tail(200).mean())
    assert row.change_pct == pytest.approx(
        100 * (prices.close.iloc[-1] / prices.close.iloc[-2] - 1)
    )


def test_high_and_low_exclude_current_session_and_expired_rows():
    prices = demo_history("Uptrend")
    prices.loc[prices.index[0], "high"] = 99999
    prices.loc[prices.index[-1], "high"] = 88888
    prices.loc[prices.index[-1], "low"] = 1
    latest = snapshot(prices).iloc[-1]
    assert latest.high252 == prices.high.iloc[-253:-1].max()
    assert latest.low252 == prices.low.iloc[-253:-1].min()
    assert pd.isna(snapshot(prices.head(252)).high252.iloc[-1])
    assert pd.notna(snapshot(prices.head(253)).high252.iloc[-1])


def test_zero_volume_baseline_never_produces_false_spike():
    frame = snapshot(demo_history("Sideways").assign(volume=0))
    assert evaluate(frame, Rule("rvol", ">=", 2)) is None


def test_demo_answers_separate_questions(tables):
    rules = PRESETS["Trend and momentum"]
    a = screen(tables, rules).set_index("Symbol")
    b = screen(tables, rules, "OR").set_index("Symbol")
    assert list(a.index[a.Result == MATCH]) == ["CROSS", "HOLD", "REBOUND", "TREND"]
    assert list(b.index[b.Result == MATCH]) == ["CROSS", "DIP", "HOLD", "REBOUND", "TREND"]
    assert a.loc["NEW", "Result"] == b.loc["NEW", "Result"] == UNKNOWN
    assert breakdown(tables["DIP"], rules).Result.tolist() == ["Pass", "Fail"]
    assert a.loc["DIP", "EMA 20"] > a.loc["DIP", "SMA 50"]
    assert a.loc["DIP", "MACD"] < 0
    assert tables["CROSS"].rvol.iloc[-1] == 3
    for key in ("Fresh EMA crossover", "252-session breakout", "MACD crossover"):
        results = screen(tables, PRESETS[key])
        assert list(results.loc[results.Result == MATCH, "Symbol"]) == ["CROSS"]


def test_stale_prices_and_unknown_inputs_are_excluded_from_export(tables):
    same = {"HOLD": tables["HOLD"], "CROSS": tables["CROSS"].iloc[:1], "NEW": tables["NEW"]}
    rules = PRESETS["Trend and momentum"]
    report = screen(same, rules)
    assert report.Result.tolist() == ["Stale", MATCH, UNKNOWN]
    saved = pd.read_csv(BytesIO(matches_csv(report, rules, "AND")))
    assert saved.Symbol.tolist() == ["HOLD"]
    assert saved.Conditions.item() == "EMA 20 > SMA 50 AND MACD > 0"
    assert saved.MACD.item() == pytest.approx(tables["HOLD"].macd.iloc[-1])
    assert saved.Session.item() == "2025-12-31"


def test_csv_escapes_spreadsheet_formulas_and_keeps_empty_header(tables):
    rules = [Rule("close", ">", 1)]
    report = screen({"=1+1": tables["CROSS"]}, rules)
    saved = pd.read_csv(BytesIO(matches_csv(report, rules, "OR")))
    assert saved.Symbol.item() == "'=1+1"
    assert report.Symbol.item() == "=1+1"
    missing = screen(tables, [Rule("close", "<", 0)])
    assert pd.read_csv(BytesIO(matches_csv(missing, [Rule("close", "<", 0)], "OR"))).empty
