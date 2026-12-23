"""The walkthrough, price chart, history length messages and cached NSE path."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import demo_history, directional_history
from quantlens.data.nse import Stock
from quantlens.indicators.directional import directional_details
from quantlens.visualization.directional import directional_chart

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_shared_sessions_and_distinct_axes():
    prices = directional_history()
    table = prices.join(directional_details(prices.high, prices.low, prices.close, 3))
    fig = directional_chart(table, 3, lesson=True)
    traces = {trace.name: trace for trace in fig.data}
    assert traces["Price"].type == "candlestick"
    assert traces["Price"].yaxis == "y"
    assert traces["True Range"].type == "bar"
    assert traces["True Range"].yaxis == traces["ATR 3"].yaxis == "y2"
    assert traces["+DI"].yaxis == traces["−DI"].yaxis == traces["ADX 3"].yaxis == "y3"
    assert all(trace.x == traces["Price"].x for trace in traces.values())
    assert fig.layout.xaxis3.ticktext[-1] == "Day 10"
    assert fig.layout.xaxis.rangeslider.visible is False
    np.testing.assert_allclose(traces["ADX 3"].y, table["adx"])


def test_progressively_show_only_available_indicators():
    prices = demo_history("Sideways").iloc[:28]
    table = prices.join(directional_details(prices.high, prices.low, prices.close))
    assert len(directional_chart(table.iloc[:1], 14).data) == 1
    assert len(directional_chart(table.iloc[:14], 14).data) == 2
    partial = directional_chart(table.iloc[:15], 14)
    assert len(partial.data) == 5
    assert "markers" in partial.data[2].mode
    first_adx = directional_chart(table, 14).data[-1]
    assert first_adx.name == "ADX 14"
    assert "markers" in first_adx.mode
    assert np.isnan(first_adx.y[:-1]).all()
    assert np.isfinite(first_adx.y[-1])


def test_walkthrough_replay_and_period_changes_are_offline():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("ATR & ADX walkthrough").run()
        assert not app.exception and not app.error
        assert app.radio[1].value == "ATR & ADX"
        assert [m.value for m in app.metric] == [
            "₹88.00",
            "₹5.00",
            "₹4.91",
            "5.44",
            "73.52",
            "71.75",
        ]
        app.slider[0].set_value(4).run()
        assert [m.value for m in app.metric] == ["₹110.00", "₹8.00", "₹5.00", "71.05", "0.00", "—"]
        assert app.dataframe[0].value["previous"].iloc[-1] == 104
        assert len(app.dataframe[1].value) == 4
        app.slider[0].set_value(6).run()
        assert app.metric[-1].value == "54.76"
        app.number_input[0].set_value(14).run()
        assert any("ADX needs 28 sessions" in msg.value for msg in app.caption)
        assert [m.value for m in app.metric][2:] == ["—"] * 4
        app.number_input[0].set_value(2).run()
        assert app.metric[-1].value != "—"
        app.radio[1].set_value("Bollinger Bands").run()
        assert app.metric[-1].label == "BandWidth"
        assert not app.exception and not app.error
        http.assert_not_called()


def test_nse_23_session_history_reuses_prices_while_adjusting_period(tmp_path):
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
        app.radio[1].set_value("ATR & ADX").run()
        assert app.number_input[0].value == 14
        assert not app.slider
        assert app.metric[2].value != "—"
        assert app.metric[-1].value == "—"
        assert any("5 more for ADX" in msg.value for msg in app.caption)
        app.number_input[0].set_value(10).run()
        strength = app.metric[-1].value
        assert strength != "—"
        app.button[0].click().run()
        assert any("SQLite cache" in msg.value for msg in app.caption)
        assert app.metric[-1].value == strength
        app.radio[1].set_value("MACD").run()
        assert app.metric[1].label == "MACD"
        assert not app.exception and not app.error
        http.assert_called_once()
