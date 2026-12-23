"""Exercise the chart, walkthrough and price reuse without network access."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import demo_history, macd_history
from quantlens.data.nse import Stock
from quantlens.indicators.macd import macd_details
from quantlens.visualization.macd import macd_chart

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_macd_chart_matches_dates_and_signed_values():
    prices = macd_history()
    table = prices.join(macd_details(prices["close"], 3, 5, 3))
    fig = macd_chart(table, 3, 5, 3, lesson=True)
    traces = {trace.name: trace for trace in fig.data}
    assert traces["Close"].yaxis == "y"
    for label in ("MACD", "Signal 3", "Histogram"):
        assert traces[label].yaxis == "y2"
        assert traces[label].x == traces["Close"].x
    bars = traces["Histogram"]
    np.testing.assert_allclose(bars.y, [np.nan] * 6 + [2, 0.5, -0.5])
    assert bars.marker.color[-2] != bars.marker.color[-1]
    assert fig.layout.xaxis2.ticktext[-1] == "Day 9"


def test_chart_shows_single_point_without_faking_previous_values():
    prices = demo_history("Sideways").iloc[:34]
    table = prices.join(macd_details(prices["close"]))
    short = macd_chart(table.iloc[:-1], 12, 26, 9)
    assert [trace.name for trace in short.data] == ["Close", "Fast EMA 12", "Slow EMA 26"]
    full = macd_chart(table, 12, 26, 9)
    for trace in full.data[-2:]:
        assert "markers" in trace.mode
        assert np.isnan(trace.y[:-1]).all()
        assert np.isfinite(trace.y[-1])


def test_walkthrough_controls_and_recovery():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("MACD walkthrough").run()
        assert not app.exception and not app.error
        assert app.radio[1].value == "MACD"
        assert [entry.value for entry in app.number_input] == [3, 5, 3]
        assert [m.value for m in app.metric] == ["₹112.00", "1.50", "2.00", "-0.50"]
        assert app.dataframe[0].value["spread"].count() == 5
        app.number_input[0].set_value(5).run()
        assert "smaller" in app.warning[0].value
        assert not app.metric
        app.number_input[0].set_value(3).run()
        app.number_input[2].set_value(9).run()
        assert any("needs 13 closes" in msg.value for msg in app.info)
        assert [m.value for m in app.metric][1:] == ["—", "—", "—"]
        app.radio[1].set_value("Trend & RSI").run()
        assert app.metric[1].label == "RSI 3"
        assert not app.exception and not app.error
        http.assert_not_called()


def test_nse_switch_and_recalculate_reuse_loaded_prices(tmp_path):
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
            for day, *values in macd_history().itertuples(name=None)
        ]
        http.return_value.status_code = 200
        http.return_value.json.return_value = {"status": "success", "data": {"candles": candles}}
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.button[0].click().run()
        app.radio[1].set_value("MACD").run()
        assert [entry.value for entry in app.number_input] == [12, 26, 9]
        assert any("needs 34 closes" in msg.value for msg in app.info)
        for i, value in enumerate([3, 5, 3]):
            app.number_input[i].set_value(value).run()
        assert app.metric[3].value == "-0.50"
        app.button[0].click().run()
        assert "SQLite cache" in app.caption[-1].value
        assert app.metric[3].value == "-0.50"
        assert not app.exception and not app.error
        http.assert_called_once()
