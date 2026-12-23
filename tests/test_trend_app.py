"""No credentials or network needed to test Streamlit interactions."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.nse import Stock

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_interactive_spike_and_short_history():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as get:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("One-day spike").run()
        assert not app.exception and not app.error
        assert app.number_input[0].value == 3
        assert app.metric[-1].value == "₹100.75"
        table = app.dataframe[0].value
        assert table["SMA_3"].iloc[-1] == 100
        assert table["EMA_3"].iloc[3] == 106
        app.number_input[0].set_value(20).run()
        assert not app.exception and not app.error
        assert app.metric[-1].value == "—"
        assert app.dataframe[0].value["EMA_20"].isna().all()
        assert "13 more" in app.info[-1].value
        get.assert_not_called()


def test_period_change_reuses_loaded_prices_and_stock_switch_clears_them(tmp_path):
    config = {
        "DEMO_MODE": "false",
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "UPSTOX_ACCESS_TOKEN": "fake",
    }
    stocks = {
        "TCS": Stock("TCS", "Tata Consultancy", "NSE_EQ|INE467B01029"),
        "LT": Stock("LT", "Larsen & Toubro", "NSE_EQ|INE018A01030"),
    }
    with (
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=stocks),
        patch("requests.get") as get,
    ):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {
            "status": "success",
            "data": {
                "candles": [
                    ["2025-01-02T00:00:00+05:30", 100, 105, 95, 104, 1500, 0],
                    ["2025-01-03T00:00:00+05:30", 103, 105, 99, 102, 2000, 0],
                ]
            },
        }
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.button[0].click().run()
        assert app.dataframe[0].value["SMA_20"].isna().all()
        app.number_input[0].set_value(2).run()
        assert not app.exception and not app.error
        np.testing.assert_allclose(app.dataframe[0].value["EMA_2"], [np.nan, 103])
        app.selectbox[0].select("LT").run()
        assert not app.dataframe
        get.assert_called_once()
