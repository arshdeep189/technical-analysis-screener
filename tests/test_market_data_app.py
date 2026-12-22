"""Run the Streamlit entry point without using personal credentials or real market data."""

from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import SCENARIOS
from quantlens.data.nse import Stock

APP = Path(__file__).resolve().parents[1] / "app.py"
LT = Stock("LT", "Larsen & Toubro", "NSE_EQ|INE018A01030")


def open_app():
    return AppTest.from_file(str(APP), default_timeout=20).run()


def test_demo_without_env_network_or_sqlite():
    with (
        patch("dotenv.dotenv_values", return_value={}),
        patch("requests.sessions.Session.request", side_effect=AssertionError("Network")) as http,
        patch("sqlite3.connect", side_effect=AssertionError("SQLite")) as db,
    ):
        app = open_app()
        assert app.radio[0].value == "Offline demo"
        for scenario in SCENARIOS:
            app.selectbox[0].select(scenario).run()
            assert not app.exception and not app.error
            assert app.subheader[0].value == scenario
            assert "Synthetic" in app.caption[-1].value
            assert len(app.dataframe[0].value) == 260
            assert not app.button
        http.assert_not_called()
        db.assert_not_called()


@pytest.fixture
def nse(tmp_path):
    config = {
        "DEMO_MODE": "false",
        "DATABASE_PATH": str(tmp_path / "sandbox.db"),
        "UPSTOX_ACCESS_TOKEN": "fictional-test-token",
    }
    with (
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.ui.stock_picker.load_stocks", return_value={"LT": LT}),
        patch("requests.get") as http,
    ):
        http.return_value.status_code = 200
        http.return_value.json.return_value = {
            "status": "success",
            "data": {
                "candles": [
                    ["2025-01-03T00:00:00+05:30", 103, 105, 99, 101, 2000, 0],
                    ["2025-01-02T00:00:00+05:30", 100, 105, 95, 104, 1500, 0],
                ]
            },
        }
        yield config, http


def test_switch_from_demo_to_nse_then_reopen_cache_without_token(nse):
    config, http = nse
    config["DEMO_MODE"] = "true"
    app = open_app()
    app.radio[0].set_value("NSE stocks").run()
    assert not app.dataframe
    http.assert_not_called()
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert "Upstox API" in app.caption[-1].value
    prices = app.dataframe[0].value
    assert prices["close"].tolist() == [104, 101]
    app.radio[0].set_value("Offline demo").run()
    assert len(app.dataframe[0].value) == 260

    config["UPSTOX_ACCESS_TOKEN"] = ""
    config["DEMO_MODE"] = "false"
    reopened = open_app()
    assert reopened.radio[0].value == "NSE stocks"
    reopened.button[0].click().run()
    assert "SQLite cache" in reopened.caption[-1].value
    pd.testing.assert_frame_equal(prices, reopened.dataframe[0].value)
    http.assert_called_once()


def test_custom_range_and_clear_old_result(nse):
    _, http = nse
    app = open_app()
    app.date_input[0].set_value(date(2025, 1, 2)).run()
    app.date_input[1].set_value(date(2025, 1, 3)).run()
    app.button[0].click().run()
    assert http.call_args.args[0].endswith("/days/1/2025-01-03/2025-01-02")
    assert len(app.dataframe[0].value) == 2
    app.date_input[0].set_value(date(2025, 1, 7)).run()
    assert app.warning and not app.dataframe and not app.button
    http.assert_called_once()


def test_api_denial_stays_visible_until_user_chooses_demo(nse):
    _, http = nse
    http.return_value.status_code = 401
    app = open_app()
    app.button[0].click().run()
    assert "Access denied" in app.error[0].value
    assert not app.dataframe
    app.radio[0].set_value("Offline demo").run()
    assert not app.error and not app.exception
    assert "Synthetic" in app.caption[-1].value
    http.assert_called_once()


def test_directory_outage_allows_switch_to_demo():
    with (
        patch("dotenv.dotenv_values", return_value={"DEMO_MODE": "false"}),
        patch("quantlens.ui.stock_picker.load_stocks", side_effect=RuntimeError("Unavailable")),
    ):
        app = open_app()
        assert app.error and not app.dataframe
        app.radio[0].set_value("Offline demo").run()
        assert not app.exception and not app.error
        assert len(app.dataframe[0].value) == 260
