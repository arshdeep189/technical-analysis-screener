"""Exercise both analyzer sources without credentials or outbound HTTP calls."""

from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quantlens.analytics.analyzer import OVERLAYS, PANELS, analyzer_history
from quantlens.data.nse import Stock

APP = Path(__file__).resolve().parents[1] / "app.py"


def open_analyzer():
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    app.segmented_control(key="workspace").set_value("Stock Analyzer").run()
    assert not app.exception
    return app


def test_demo_window_changes_keep_readings_and_lab_independent():
    with (
        patch("dotenv.dotenv_values", return_value={}),
        patch("requests.sessions.Session.request", side_effect=AssertionError("Network")),
        patch("sqlite3.connect", side_effect=AssertionError("SQLite")),
    ):
        app = open_analyzer()
        assert app.metric[0].value == "₹166.14"
        assert len(app.dataframe[-1].value) == 132
        assert app.dataframe[0].value["Indicator"].tolist() == ["SMA 50", "EMA 20", "RSI 14"]
        app.multiselect(key="price_overlays").set_value(list(OVERLAYS)).run()
        app.multiselect(key="panels").set_value(list(PANELS)).run()
        readings = app.dataframe[0].value
        assert len(readings) == 10
        app.segmented_control(key="chart_window").set_value("1M").run()
        assert len(app.dataframe[-1].value) == 23
        pd.testing.assert_frame_equal(app.dataframe[0].value, readings)
        app.number_input(key="analyzer_sma_period").set_value(200).run()
        assert app.dataframe[0].value.iloc[0]["Indicator"] == "SMA 200"
        assert app.dataframe[0].value.iloc[0]["Last value"] != "—"
        app.checkbox(key="show_volume").uncheck().run()
        assert len(app.get("download_button")) == 1
        app.multiselect(key="panels").set_value([]).run()
        app.multiselect(key="price_overlays").set_value([]).run()
        assert len(app.dataframe) == 1 and not app.number_input
        app.segmented_control(key="workspace").set_value("Indicator Lab").run()
        assert app.radio[1].value == "Trend & RSI" and app.number_input[0].value == 20
        assert not app.exception and not app.error


def test_custom_end_controls_every_reading_including_prior_close():
    with patch("dotenv.dotenv_values", return_value={}):
        app = open_analyzer()
        app.segmented_control(key="chart_window").set_value("Custom").run()
        app.date_input[0].set_value(date(2025, 12, 5)).run()
        app.date_input[1].set_value(date(2025, 12, 5)).run()
        sample = analyzer_history("Uptrend").loc[:"2025-12-05"]
        close, prior = sample.close.iloc[-1], sample.close.iloc[-2]
        assert app.metric[0].value == f"₹{close:,.2f}"
        assert app.metric[0].delta == f"{(close / prior - 1):+.2%} daily"
        assert app.metric[1].value == "—"
        assert (
            app.dataframe[0].value.iloc[0]["Last value"] == f"₹{sample.close.tail(50).mean():,.2f}"
        )
        assert len(app.dataframe[-1].value) == 1
        app.date_input[0].set_value(date(2025, 12, 6)).run()
        assert "start date" in app.warning[0].value and not app.metric
        app.date_input[1].set_value(date(2025, 12, 7)).run()
        assert "No trading" in app.warning[0].value
        assert not app.dataframe and not app.get("download_button")
        app.segmented_control(key="chart_window").set_value("5Y").run()
        assert len(app.dataframe[-1].value) > 1200 and not app.exception


def test_macd_bad_period_can_be_corrected():
    with patch("dotenv.dotenv_values", return_value={}):
        app = open_analyzer()
        app.multiselect(key="panels").set_value(["MACD"]).run()
        app.number_input(key="analyzer_fast").set_value(26).run()
        assert "fast" in app.warning[0].value and not app.metric
        app.number_input(key="analyzer_slow").set_value(42).run()
        assert not app.warning and not app.exception
        assert app.dataframe[0].value.iloc[-1]["Indicator"] == "MACD 26/42/9"


@pytest.fixture
def nse(tmp_path):
    config = {
        "DEMO_MODE": "false",
        "DATABASE_PATH": str(tmp_path / "prices.db"),
        "UPSTOX_ACCESS_TOKEN": "test-only",
    }
    stocks = {
        "LT": Stock("LT", "Larsen & Toubro", "NSE_EQ|INE018A01030"),
        "TCS": Stock("TCS", "Tata Consultancy Services", "NSE_EQ|INE467B01029"),
    }
    with (
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=stocks),
        patch("requests.get") as http,
    ):
        http.return_value.status_code = 200
        http.return_value.json.return_value = {
            "status": "success",
            "data": {
                "candles": [
                    ["2025-01-03T00:00:00+05:30", 100, 106, 97, 103, 3000, 0],
                    ["2025-01-02T00:00:00+05:30", 101, 109, 99, 105, 1500, 0],
                ]
            },
        }
        app = open_analyzer()
        app.date_input(key="analyzer_end").set_value(date(2025, 1, 31)).run()
        assert not app.metric
        http.assert_not_called()
        app.button[0].click().run()
        assert not app.exception and not app.error
        assert http.call_args.args[0].endswith("/days/1/2025-01-31/2019-02-01")
        assert app.metric[0].delta == "-1.90% daily"
        yield app, http


def test_chart_edits_use_loaded_prices_and_repeat_load_uses_sqlite(nse):
    app, http = nse
    assert any("Upstox API" in caption.value for caption in app.caption)
    app.segmented_control(key="chart_window").set_value("1M").run()
    app.multiselect(key="panels").set_value(["MACD", "RVOL"]).run()
    app.number_input(key="analyzer_ema_period").set_value(2).run()
    assert app.dataframe[0].value.iloc[1]["Last value"] == "₹104.00"
    assert app.dataframe[0].value.iloc[2]["Last value"] == "—"
    app.button[0].click().run()
    assert any("SQLite cache" in caption.value for caption in app.caption)
    http.assert_called_once()
    app.selectbox[0].select("LT").run()
    assert not app.metric and not app.get("download_button")
    http.assert_called_once()
    app.button[0].click().run()
    assert "INE018A01030" in http.call_args.args[0]
    assert http.call_count == 2 and not app.exception
    app.date_input(key="analyzer_end").set_value(date(2025, 1, 30)).run()
    assert not app.metric and not app.dataframe
    assert http.call_count == 2


def test_failed_refresh_hides_previous_readings_and_allows_cache_recovery(nse):
    app, http = nse
    http.return_value.status_code = 401
    app.button[1].click().run()
    assert "Access denied" in app.error[0].value
    assert not app.metric and not app.dataframe and not app.exception
    app.button[0].click().run()
    assert any("SQLite cache" in caption.value for caption in app.caption)
    assert http.call_count == 2 and app.metric[0].value == "₹103.00"
