"""Verify the screener UI, the existing SQLite integration and per-symbol failures."""

from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from streamlit.testing.v1 import AppTest

from quantlens.data.cache import TTL_SECONDS, load_history
from quantlens.data.demo import demo_history
from quantlens.data.nse import Stock
from quantlens.screening.universe import load_watchlist

APP = Path(__file__).resolve().parents[1] / "app.py"
LT = Stock("LT", "Larsen & Toubro", "NSE_EQ|INE018A01030")
TCS = Stock("TCS", "Tata Consultancy Services", "NSE_EQ|INE467B01029")
INFY = Stock("INFY", "Infosys", "NSE_EQ|INE009A01021")
END = date(2025, 12, 31)


def open_screen():
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    app.segmented_control(key="workspace").set_value("Screener").run()
    assert not app.exception
    return app


def response(status=200, days=260):
    reply = Mock(status_code=status)
    if status == 200:
        prices = demo_history("Uptrend").iloc[:days]
        candles = [
            [f"{day.date()}T00:00:00+05:30", *row, 0] for day, *row in prices.itertuples(name=None)
        ]
        reply.json.return_value = {"status": "success", "data": {"candles": candles[::-1]}}
    return reply


def test_offline_inspection_and_custom_comparisons():
    with (
        patch("dotenv.dotenv_values", return_value={}),
        patch("requests.sessions.Session.request", side_effect=AssertionError("HTTP")),
        patch("sqlite3.connect", side_effect=AssertionError("SQLite")),
    ):
        app = open_screen()
        assert [m.value for m in app.metric] == ["8", "4", "3", "1"]
        app.selectbox(key="screen_inspect").select("DIP").run()
        assert app.dataframe[1].value.Result.tolist() == ["Pass", "Fail"]
        app.radio(key="screen_logic").set_value("OR").run()
        assert [m.value for m in app.metric] == ["8", "5", "2", "1"]
        app.checkbox(key="screen_only").check().run()
        assert app.dataframe[0].value.Symbol.tolist() == [
            "CROSS",
            "DIP",
            "HOLD",
            "REBOUND",
            "TREND",
        ]
        app.selectbox(key="screen_preset").select("Fresh EMA crossover").run()
        assert app.dataframe[0].value.Symbol.tolist() == ["CROSS"]
        app.selectbox(key="screen_Fresh EMA crossover_0_op").select(">").run()
        assert "HOLD" in app.dataframe[0].value.Symbol.tolist()
        app.selectbox(key="screen_preset").select("RSI below 30").run()
        assert app.dataframe[0].value.Symbol.tolist() == ["DIP", "SLIDE"]
        app.number_input(key="screen_RSI below 30_0_value_rsi").set_value(0.0).run()
        assert not app.dataframe and app.info
        app.checkbox(key="screen_only").uncheck().run()
        app.number_input(key="screen_count_RSI below 30").set_value(3).run()
        assert len(app.dataframe[1].value) == 3
        app.selectbox(key="screen_RSI below 30_2_left").select("macd").run()
        app.selectbox(key="screen_RSI below 30_2_right_macd").select("signal").run()
        assert app.dataframe[1].value.Condition.iloc[2] == "MACD > Signal"
        assert not app.exception and not app.error


@pytest.fixture
def market(tmp_path):
    config = {
        "DEMO_MODE": "false",
        "UPSTOX_ACCESS_TOKEN": "fake-only",
        "DATABASE_PATH": str(tmp_path / "prices.db"),
    }
    directory = {s.symbol: s for s in (LT, TCS, INFY)}
    with (
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=directory),
        patch("requests.get") as http,
    ):
        app = open_screen()
        app.date_input(key="screen_end").set_value(END).run()
        assert not app.metric
        http.assert_not_called()
        yield app, http


def test_nse_single_load_for_all_rules_and_cache_reuse(market):
    app, http = market
    http.return_value = response()
    app.button[0].click().run()
    assert http.call_count == 3
    assert all(c.args[0].endswith("/days/1/2025-12-31/2020-01-01") for c in http.call_args_list)
    assert app.metric[1].value == "3"
    app.selectbox(key="screen_preset").select("Fresh EMA crossover").run()
    app.radio(key="screen_logic").set_value("OR").run()
    app.selectbox(key="screen_inspect").select("TCS").run()
    assert http.call_count == 3 and not app.exception
    app.button[0].click().run()
    assert any("3 from SQLite" in c.value for c in app.caption)
    assert http.call_count == 3
    app.multiselect(key="screen_symbols").set_value(["LT"]).run()
    assert not app.metric and not app.dataframe and not app.get("download_button")
    app.button[0].click().run()
    assert app.dataframe[0].value.Symbol.tolist() == ["LT"]
    app.date_input(key="screen_end").set_value(date(2025, 12, 30)).run()
    assert not app.metric and http.call_count == 3


def test_stale_and_failed_symbols_do_not_replace_valid_rows(market):
    app, http = market
    http.side_effect = [response(), response(days=259), response(500)]
    app.button[0].click().run()
    assert [m.value for m in app.metric] == ["3", "1", "0", "2"]
    assert app.dataframe[0].value.Result.tolist() == ["Match", "Stale"]
    assert app.selectbox(key="screen_inspect").options == ["LT"]
    assert app.warning and app.info and not app.exception
    assert any("INFY" in m.value and "500" in m.value for m in app.text)
    app.checkbox(key="screen_only").check().run()
    assert app.dataframe[0].value.Symbol.tolist() == ["LT"]
    assert http.call_count == 3


def test_expired_prices_disappear_and_require_explicit_load(market):
    app, http = market
    http.return_value = response()
    app.button[0].click().run()
    fetched = app.session_state["screen_loaded_batch"][1].oldest_fetch
    with patch("quantlens.ui.screener.time", return_value=fetched + TTL_SECONDS):
        app.run()
        assert not app.metric and not app.get("download_button")
        assert http.call_count == 3 and not app.exception


@pytest.mark.parametrize("status", [401, 403, 429])
def test_blocked_requests_stop_network_but_preserve_cached_stock(tmp_path, status):
    db = tmp_path / "prices.db"
    progress = []
    with patch("requests.get") as http:
        http.return_value = response()
        load_history(TCS.instrument_key, date(2020, 1, 1), END, db_path=db, access_token="test")
        http.reset_mock()
        http.return_value = response(status)
        batch = load_watchlist(
            [LT, TCS, INFY],
            END,
            db_path=db,
            access_token="test",
            progress=lambda i, n: progress.append((i, n)),
        )
        http.assert_called_once()
    assert batch.cached == 1 and list(batch.tables) == ["TCS"]
    assert list(batch.failures) == ["LT", "INFY"]
    assert batch.failures["LT"] == batch.failures["INFY"]
    assert progress == [(1, 3), (2, 3), (3, 3)]


def test_empty_selection_and_denied_access_do_not_show_results(market):
    app, http = market
    http.return_value = response(401)
    app.button[0].click().run()
    http.assert_called_once()
    assert app.warning and not app.metric and not app.get("download_button")
    assert any("Access denied" in t.value for t in app.text)
    app.multiselect(key="screen_symbols").set_value([]).run()
    assert app.button[0].disabled and not app.warning and not app.exception
    app.radio[0].set_value("Offline demo").run()
    assert app.metric[0].value == "8"
    http.assert_called_once()
