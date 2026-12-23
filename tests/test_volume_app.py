"""Verify volume replay, the combined snapshot and shared NSE requests."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import demo_history, volume_history
from quantlens.data.nse import Stock
from quantlens.indicators.volume import volume_details
from quantlens.visualization.volume import volume_chart

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_plot_uses_close_changes_and_three_distinct_axes():
    prices = volume_history()
    table = prices.join(volume_details(prices.close, prices.volume, 3))
    fig = volume_chart(table, 3, lesson=True)
    traces = {t.name: t for t in fig.data}
    assert traces["Price"].type == "candlestick"
    assert traces["Price"].yaxis == "y"
    assert traces["Volume"].yaxis == traces["Prior 3 mean"].yaxis == "y2"
    assert traces["OBV"].yaxis == "y3"
    assert traces["OBV"].x == traces["Volume"].x == traces["Price"].x
    colors = traces["Volume"].marker.color
    assert colors[0] == colors[3]
    assert colors[1] != colors[2] and colors[2] == colors[6]
    assert traces["Volume"].customdata[3] == traces["Volume"].customdata[-1] == "3.00×"
    assert fig.layout.xaxis3.ticktext[-1] == "Day 7"
    np.testing.assert_allclose(traces["OBV"].y, table["obv"])
    first = volume_chart(table.iloc[:4], 3)
    assert "markers" in first.data[2].mode
    short = volume_chart(table.iloc[:3], 3)
    assert len(short.data) == 3


def test_volume_walkthrough_and_independent_overview():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("Volume walkthrough").run()
        assert app.radio[1].value == "OBV & RVOL"
        assert [m.value for m in app.metric] == ["₹99.00", "6,000", "-3,600", "2,000.00", "3.00×"]
        app.slider[0].set_value(4).run()
        assert [m.value for m in app.metric] == ["₹101.00", "3,000", "1,400", "1,000.00", "3.00×"]
        assert len(app.dataframe[0].value) == 4
        assert app.dataframe[0].value["signed_volume"].iloc[-1] == 0
        app.number_input[0].set_value(20).run()
        assert app.metric[2].value == "1,400"
        assert app.metric[4].value == "—"
        assert any("21 sessions" in msg.value for msg in app.caption)
        app.radio[1].set_value("All indicators").run()
        assert app.metric[-1].value == "1 / 10"
        assert app.metric[2].value == "7"
        assert not app.error and not app.exception
        http.assert_not_called()


def test_all_indicators_ready_on_long_demo_without_network():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.radio[1].set_value("All indicators").run()
        assert app.metric[-1].value == "10 / 10"
        assert app.metric[2].value == "260"
        rows = app.dataframe[0].value
        assert len(rows) == 10 and rows["Status"].eq("Ready").all()
        assert rows["Previous"].ne("—").all()
        assert len(app.get("download_button")) == 1
        app.radio[1].set_value("OBV & RVOL").run()
        assert app.number_input[0].value == 20
        assert not app.error and not app.exception
        http.assert_not_called()


def test_volume_and_overview_use_one_request_then_sqlite(tmp_path):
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
        prices = demo_history("Uptrend").iloc[:23].copy()
        prices.index = prices.index.shift(-1, freq="B")
        candles = [
            [f"{day.date()}T00:00:00+05:30", *values, 0]
            for day, *values in prices.itertuples(name=None)
        ]
        http.return_value.status_code = 200
        http.return_value.json.return_value = {"status": "success", "data": {"candles": candles}}
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.button[0].click().run()
        app.radio[1].set_value("OBV & RVOL").run()
        assert app.number_input[0].value == 20
        assert not app.slider
        initial = app.metric[4].value
        assert initial != "—"
        app.number_input[0].set_value(25).run()
        assert app.metric[4].value == "—"
        app.radio[1].set_value("All indicators").run()
        assert app.metric[-1].value == "8 / 10"
        assert app.dataframe[0].value.iloc[-1]["Latest"] == initial
        assert any("11 more sessions" in msg.value for msg in app.info)
        app.button[0].click().run()
        assert any("SQLite cache" in msg.value for msg in app.caption)
        assert app.metric[-1].value == "8 / 10"
        assert not app.error and not app.exception
        http.assert_called_once()
