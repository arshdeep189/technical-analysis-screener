"""Reproducible checks for breadth, filtering, historical comparisons and display."""

from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quantlens.analytics.market import index_change, market_csv, market_overview
from quantlens.data.nifty50 import Member, Membership
from quantlens.data.nse import Stock
from quantlens.data.upstox import NIFTY_INDEX
from quantlens.screening.rules import MATCH, MISS, PRESETS, combine, evaluate
from quantlens.screening.universe import Batch, demo_batch
from quantlens.visualization.market import market_map

APP = Path(__file__).resolve().parents[1] / "app.py"


def sample(now=101.0, old=100.0, *, days=("2025-01-03", "2025-01-06"), rsi=50):
    return pd.DataFrame(
        {"close": [old, now], "sma50": 100.0, "sma200": 110.0, "rsi": rsi},
        index=pd.to_datetime(list(days)),
    )


def test_known_ema_and_macd_example():
    # EMA 20 above SMA 50 by itself is insufficient for a two-rule AND match.
    frame = pd.DataFrame({"ema": [1861.71], "sma50": [1855.46], "macd": [-13.8299]})
    tests = [evaluate(frame, rule) for rule in PRESETS["Trend and momentum"]]
    assert tests == [True, False]
    assert combine(tests, "AND") == MISS and combine(tests, "OR") == MATCH


def test_demo_uses_all_stocks_and_valid_denominators():
    sample_batch = demo_batch()
    overview = market_overview(sample_batch, demo=True)
    assert overview.breadth() == {
        "Advances": 6,
        "Declines": 2,
        "Unchanged": 0,
        "Mean change": pytest.approx(0.4256040655),
    }
    assert overview.counts() == {
        "Above SMA 50": (5, 7),
        "Above SMA 200": (6, 7),
        "RSI > 70": (4, 7),
        "RSI < 30": (2, 7),
    }
    assert overview.movers(True).Symbol.to_list()[0] == "CROSS"
    assert overview.movers(False).Symbol.to_list() == ["SLIDE", "DIP"]
    assert len(overview.movers(True)) == 5
    assert overview.industries().Members.sum() == 8


def test_breadth_excludes_gaps_stale_and_failed_rows():
    tables = {
        "A": sample(102, rsi=70),
        "B": sample(98, rsi=30),
        "FLAT": sample(100, rsi=80),
        "GAP": sample(115, days=("2025-01-02", "2025-01-06"), rsi=28),
        "NEW": sample(100, rsi=np.nan).iloc[-1:],
        "STALE": sample(500, days=("2025-01-02", "2025-01-03"), rsi=100),
    }
    overview = market_overview(Batch(tables=tables, failures={"ERR": "failed"}))
    assert overview.moves.Symbol.to_list() == ["A", "B", "FLAT"]
    assert len(overview.stocks) == 7
    assert overview.breadth() == {
        "Advances": 1,
        "Declines": 1,
        "Unchanged": 1,
        "Mean change": pytest.approx(0),
    }
    assert overview.counts() == {
        "Above SMA 50": (2, 5),
        "Above SMA 200": (1, 5),
        "RSI > 70": (1, 4),
        "RSI < 30": (1, 4),
    }
    assert overview.stocks.set_index("Symbol").loc["STALE", "Status"] == "Older session"
    assert overview.stocks.set_index("Symbol").loc["ERR", "Status"] == "Unavailable"
    assert overview.movers(True).Symbol.tolist() == ["A"]
    assert overview.movers(False).Symbol.tolist() == ["B"]


def test_industry_returns_weight_stocks_equally_and_show_coverage():
    members = Membership(
        tuple(
            Member(sym, f"INE{n:09d}", sym, industry)
            for n, (sym, industry) in enumerate(
                [("A", "IT"), ("B", "IT"), ("C", "Banks"), ("D", "Other")]
            )
        ),
        "Test",
    )
    selection = Batch(
        tables={"A": sample(110), "B": sample(1010, 1000), "C": sample(95)}, membership=members
    )
    result = market_overview(selection)
    industries = result.industries().set_index("Industry")
    assert industries.at["IT", "Mean change %"] == pytest.approx(5.5)
    assert industries.at["Other", "Eligible"] == 0 and industries.at["Other", "Members"] == 1
    assert pd.isna(industries.at["Other", "Mean change %"])
    assert result.breadth()["Mean change"] == pytest.approx(2)
    tree = market_map(result).data[0]
    assert sum(1 for parent in tree.parents if parent) == 3
    assert all(area == 1 for area, parent in zip(tree.values, tree.parents, strict=True) if parent)
    assert tree.marker.cmax == -tree.marker.cmin


def test_single_session_and_empty_history():
    with pytest.raises(ValueError, match="No price"):
        market_overview(Batch())
    report = market_overview(Batch(tables={"NEW": sample().iloc[-1:]}))
    assert report.moves.empty and report.breadth()["Mean change"] is None
    assert report.previous is None and report.movers(True).empty
    with pytest.raises(ValueError, match="daily move"):
        market_map(report)


@pytest.mark.parametrize("value", [0, -10, np.inf, np.nan])
def test_unusable_prior_close_preserves_current_only(value):
    report = market_overview(Batch(tables={"BAD": sample(old=value)}))
    assert report.moves.empty and report.counts()["Above SMA 50"] == (1, 1)


def test_export_preserves_coverage_dates_and_escapes_symbols():
    report = market_overview(Batch(tables={"A": sample(102)}, failures={"=test": "failed"}))
    data = pd.read_csv(BytesIO(market_csv(report, "Watchlist")))
    assert data["As of"].eq("2025-01-06").all()
    assert data["Comparison date"].eq("2025-01-03").all()
    assert set(data.Symbol) == {"'=test", "A"}
    assert len(data) == 2 and data["Change %"].isna().sum() == 1


def test_index_must_use_same_dates():
    report = market_overview(Batch(tables={"A": sample()}))
    assert index_change(sample(110), report) == (110, pytest.approx(10))
    with pytest.raises(ValueError, match="session"):
        index_change(sample(days=("2025-01-02", "2025-01-06")), report)
    with pytest.raises(ValueError, match="session"):
        index_change(sample().iloc[-1:], report)
    with pytest.raises(ValueError, match="positive"):
        index_change(sample(old=0), report)


def test_filters_do_not_change_breadth_or_disappear():
    with (
        patch("dotenv.dotenv_values", return_value={}),
        patch("requests.get", side_effect=AssertionError("HTTP")),
        patch("sqlite3.connect", side_effect=AssertionError("SQLite")),
    ):
        app = AppTest.from_file(str(APP), default_timeout=25).run()
        app.segmented_control(key="workspace").set_value("Screener").run()
        app.radio(key="screen_logic").set_value("OR").run()
        app.checkbox(key="screen_only").check().run()
        assert len(app.dataframe[0].value) == 5
        app.number_input(key="screen_Trend and momentum_1_value_macd").set_value(0.5).run()
        app.segmented_control(key="workspace").set_value("Market").run()
        assert [m.value for m in app.metric][:4] == ["6", "2", "0", "+0.43%"]
        assert len(app.dataframe[-1].value) == 8
        app.run()
        app.run()
        app.segmented_control(key="workspace").set_value("Screener").run()
        assert app.checkbox(key="screen_only").value and app.radio(key="screen_logic").value == "OR"
        app.run()
        assert app.number_input(key="screen_Trend and momentum_1_value_macd").value == 0.5
        assert not app.exception and not app.error and not app.warning


@pytest.mark.parametrize("status", [200, 401])
def test_nse_reuses_prices_and_benchmark_is_optional(tmp_path, status):
    cfg = {
        "DEMO_MODE": "false",
        "UPSTOX_ACCESS_TOKEN": "test",
        "DATABASE_PATH": str(tmp_path / "db"),
    }
    directory = {"LT": Stock("LT", "Larsen & Toubro", "NSE_EQ|INE018A01030")}
    with (
        patch("dotenv.dotenv_values", return_value=cfg),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=directory),
        patch("requests.get") as http,
    ):
        http.return_value.status_code = 200
        http.return_value.json.return_value = {
            "status": "success",
            "data": {
                "candles": [
                    ["2025-01-06T00:00:00+05:30", 100, 105, 99, 102, 1500, 0],
                    ["2025-01-03T00:00:00+05:30", 99, 101, 95, 100, 1200, 0],
                ]
            },
        }
        app = AppTest.from_file(str(APP), default_timeout=25).run()
        app.segmented_control(key="workspace").set_value("Screener").run()
        app.button[0].click().run()
        app.segmented_control(key="workspace").set_value("Market").run()
        assert http.call_count == 1 and app.metric[3].value == "+2.00%"
        http.return_value.status_code = status
        app.button(key="compare_nifty").click().run()
        assert http.call_count == 2 and NIFTY_INDEX == "NSE_INDEX|Nifty 50"
        assert http.call_args.args[0].endswith(
            "/NSE_INDEX%7CNifty%2050/days/1/2025-01-06/2025-01-03"
        )
        assert not app.exception and app.metric[3].value == "+2.00%"
        if status == 200:
            assert app.metric[-1].value == "+0.00 pp"
            app.run()
            assert http.call_count == 2
        else:
            assert "Access denied" in app.warning[0].value
