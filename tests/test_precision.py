"""Regression tests for finite comparisons, from raw candles through displayed results."""

from math import inf, nextafter

import pandas as pd
import pytest

from quantlens.analytics.market import market_overview
from quantlens.screening.rules import (
    ABOVE,
    BELOW,
    MATCH,
    Rule,
    breakdown,
    evaluate,
    screen,
    snapshot,
)
from quantlens.screening.universe import Batch


def test_flat_price_universe():
    dates = pd.bdate_range("2025-01-01", periods=260, name="date")
    tables = {}
    for cents in range(10000, 10100):
        p = cents / 100
        candles = pd.DataFrame(dict(open=p, high=p, low=p, close=p, volume=1000), index=dates)
        tables[str(cents)] = snapshot(candles)
    overview = market_overview(Batch(tables=tables))
    for period in (200, 50):
        for op in (">", "<"):
            result = screen(tables, [Rule("close", op, f"sma{period}")])
            assert (result.Result == MATCH).sum() == 0
        assert overview.counts()[f"Above SMA {period}"] == (0, 100)
    assert overview.breadth()["Unchanged"] == 100


@pytest.mark.parametrize("op", [">", "<", ">=", "<="])
@pytest.mark.parametrize("direction", [-inf, inf])
def test_one_ulp_ties(op, direction):
    frame = pd.DataFrame({"rsi": [nextafter(70, direction)]})
    rule = Rule("rsi", op, 70)
    assert evaluate(frame, rule) is (op in (">=", "<="))
    assert breakdown(frame, [rule]).Current.iloc[0] == "70.0000 = 70.0000"


@pytest.mark.parametrize("op,sign", [(ABOVE, 1), (BELOW, -1)])
def test_cross_needs_strict_departure_from_a_tie(op, sign):
    rule = Rule("ema", op, "sma50")
    frame = pd.DataFrame({"ema": [99 - sign, 100 + sign * 1e-13], "sma50": [99, 100]})
    assert evaluate(frame, rule) is False
    frame["ema"] = [99 + sign * 1e-13, 100 + sign * 1e-7]
    assert evaluate(frame, rule) is True
    frame.loc[0, "ema"] = float("nan")
    assert evaluate(frame, rule) is None


def test_real_small_signals_and_large_volumes():
    frame = pd.DataFrame({"macd": [1e-14, 1e-8], "volume": [10**13, 10**13 + 1]})
    assert not evaluate(frame.head(1), Rule("macd", ">", 0))
    assert evaluate(frame, Rule("macd", ABOVE, 0))
    assert evaluate(frame, Rule("volume", ">", 10**13))


def test_breadth_uses_same_ties_for_thresholds_groups_and_leaders():
    frames = {}
    for i, (price, rsi) in enumerate(
        [(100 + 1e-13, 70 + 1e-13), (100 - 1e-13, 30 - 1e-13), (100.01, 70.01), (99.99, 29.99)]
    ):
        frames[str(i)] = pd.DataFrame(
            {"close": [100, price], "sma50": 100, "sma200": 100, "rsi": rsi},
            index=pd.date_range("2025-01-01", periods=2),
        )
    overview = market_overview(Batch(tables=frames))
    assert overview.breadth()["Unchanged"] == 2
    assert overview.industries().Flat.tolist() == [2]
    assert overview.movers(True).Symbol.tolist() == ["2"]
    assert overview.movers(False).Symbol.tolist() == ["3"]
    assert list(overview.counts().values()) == [(1, 4)] * 4


def test_large_flat_ema_seeds_do_not_create_macd_signal():
    prices = pd.DataFrame(
        dict(open=100000.66, high=100000.66, low=100000.66, close=100000.66, volume=100),
        index=pd.bdate_range("2025-01-01", periods=260),
    )
    table = snapshot(prices)
    assert table.macd.tolist() == [0.0, 0.0]
    assert not evaluate(table, Rule("macd", ">", 0))


def test_boundary_move_and_market_share_return_convention():
    from quantlens.screening.rules import large_moves

    days = pd.bdate_range("2025-01-01", periods=3)
    prices = pd.DataFrame(
        dict(open=100, high=130, low=90, close=[100, nextafter(100, inf), 125], volume=100),
        index=days,
    )
    table = snapshot(prices)
    assert table.change_pct.iloc[0] == 0
    assert evaluate(table, Rule("change_pct", ">=", 25))
    assert large_moves({"EDGE": table}) == ["EDGE"]
    assert market_overview(Batch(tables={"EDGE": table})).moves["Change %"].iat[0] == (
        table.change_pct.iat[-1]
    )
