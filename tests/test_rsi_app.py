"""Check RSI on a demo series and a simulated Upstox response."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import rsi_history
from quantlens.data.nse import Stock
from quantlens.indicators.momentum import rsi
from quantlens.indicators.trend import ema, sma
from quantlens.visualization.momentum import price_and_rsi

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_rsi_chart_has_its_own_axis_and_warmup():
    prices = rsi_history()
    close = prices["close"]
    table = prices.join([sma(close, 3), ema(close, 3), rsi(close, 3)])
    fig = price_and_rsi(table, 3, 3, lesson=True)
    assert fig.data[-1].yaxis == "y2"
    assert fig.data[-1].x == fig.data[0].x
    assert list(fig.layout.yaxis2.tickvals) == [0, 30, 50, 70, 100]
    np.testing.assert_allclose(fig.data[-1].y, [np.nan, np.nan, np.nan, 75, 48, 48])
    table["RSI_5"] = rsi(close, 5)
    assert "markers" in price_and_rsi(table, 3, 5).data[-1].mode


def test_walkthrough_independent_periods_and_short_history():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("RSI walkthrough").run()
        assert not app.exception and not app.error
        assert app.number_input[1].value == 3
        assert app.metric[1].value == "48.00"
        np.testing.assert_allclose(app.dataframe[1].value["avg_gain"].iloc[3:], [2, 4 / 3, 8 / 9])
        app.number_input[0].set_value(5).run()
        assert app.metric[1].value == "48.00"
        app.number_input[1].set_value(14).run()
        assert app.metric[1].value == "—"
        assert any("15 closes" in msg.value for msg in app.info)
        assert app.dataframe[0].value["SMA_5"].count() == 2
        http.assert_not_called()


def test_nse_rsi_change_reuses_prices(tmp_path):
    config = {
        "DEMO_MODE": "false",
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "UPSTOX_ACCESS_TOKEN": "test-only",
    }
    stocks = {"LT": Stock("LT", "Larsen & Toubro", "NSE_EQ|INE018A01030")}
    with (
        patch("dotenv.dotenv_values", return_value=config),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=stocks),
        patch("requests.get") as http,
    ):
        candles = [
            [f"{day.date()}T00:00:00+05:30", *values, 0]
            for day, *values in rsi_history().itertuples(name=None)
        ]
        http.return_value.status_code = 200
        http.return_value.json.return_value = {"status": "success", "data": {"candles": candles}}
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.button[0].click().run()
        assert app.metric[1].value == "—"
        app.number_input[1].set_value(3).run()
        assert not app.exception and not app.error
        assert app.metric[1].value == "48.00"
        http.assert_called_once()
        app.button[0].click().run()
        assert "SQLite cache" in app.caption[-1].value
        assert app.metric[1].value == "48.00"
        http.assert_called_once()
