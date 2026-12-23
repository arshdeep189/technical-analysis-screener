"""Check the two chart panels, the replay controls, and reuse of NSE prices."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import bollinger_history, demo_history
from quantlens.data.nse import Stock
from quantlens.indicators.volatility import bollinger_details
from quantlens.visualization.bollinger import bollinger_chart

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_chart_aligns_bandwidth_and_fills_only_between_bands():
    prices = bollinger_history()
    table = prices.join(bollinger_details(prices["close"], 5))
    fig = bollinger_chart(table, 5, lesson=True)
    traces = {trace.name: trace for trace in fig.data}
    assert list(traces)[:2] == ["Upper", "Lower"]
    assert traces["Lower"].fill == "tonexty"
    assert traces["Close"].yaxis == "y"
    assert traces["BandWidth"].yaxis == "y2"
    assert traces["BandWidth"].x == traces["Close"].x
    assert fig.layout.xaxis2.ticktext[-1] == "Day 12"
    np.testing.assert_allclose(traces["BandWidth"].y, table["bandwidth_pct"])
    assert np.isnan(traces["Upper"].y[:4]).all()


def test_short_history_draws_only_prices_until_one_full_window():
    prices = demo_history("Sideways").iloc[:20]
    table = prices.join(bollinger_details(prices["close"]))
    short = bollinger_chart(table.iloc[:-1], 20)
    assert [trace.name for trace in short.data] == ["Close"]
    chart = bollinger_chart(table, 20)
    for trace in chart.data:
        if trace.name != "Close":
            assert "markers" in trace.mode
            assert np.isfinite(trace.y[-1])
            assert np.isnan(trace.y[:-1]).all()


def test_replay_truncates_history_and_recomputes_the_last_close():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("Bollinger Bands walkthrough").run()
        assert not app.exception and not app.error
        assert app.radio[1].value == "Bollinger Bands"
        assert [m.value for m in app.metric] == [
            "₹110.00",
            "₹94.00",
            "₹102.00",
            "₹110.00",
            "1.000",
            "15.69%",
        ]
        app.slider[0].set_value(11).run()
        assert [m.value for m in app.metric][-2:] == ["—", "0.00%"]
        assert len(app.dataframe[0].value) == 11
        app.slider[0].set_value(6).run()
        assert app.metric[0].value == "₹90.00"
        assert app.metric[4].value == "0.000"
        app.slider[0].set_value(7).run()
        assert app.metric[4].value == "0.625"
        assert app.metric[5].value == "16.33%"
        app.slider[0].set_value(12).run()
        app.number_input[1].set_value(1.0).run()
        assert app.metric[4].value == "1.500"
        app.number_input[0].set_value(20).run()
        assert any("need 20 closes" in msg.value for msg in app.info)
        assert [m.value for m in app.metric][1:] == ["—"] * 5
        assert not app.exception and not app.error
        http.assert_not_called()


def test_nse_bands_controls_share_one_request_and_use_sqlite(tmp_path):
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
            for day, *values in bollinger_history().itertuples(name=None)
        ]
        http.return_value.status_code = 200
        http.return_value.json.return_value = {"status": "success", "data": {"candles": candles}}
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.button[0].click().run()
        app.radio[1].set_value("Bollinger Bands").run()
        assert [entry.value for entry in app.number_input] == [20, 2.0]
        assert not app.slider
        assert app.metric[3].value == "—"
        app.number_input[0].set_value(5).run()
        assert app.metric[3].value == "₹110.00"
        app.number_input[1].set_value(1.5).run()
        assert app.metric[3].value == "₹108.00"
        app.button[0].click().run()
        assert any("SQLite cache" in msg.value for msg in app.caption)
        assert app.metric[3].value == "₹108.00"
        app.radio[1].set_value("MACD").run()
        assert app.metric[1].label == "MACD"
        app.radio[1].set_value("Trend & RSI").run()
        assert app.metric[1].label == "RSI 14"
        assert not app.exception and not app.error
        http.assert_called_once()
