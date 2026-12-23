"""Chart, session replay and cached NSE integration without live market requests."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

from quantlens.data.demo import demo_history, stochastic_history
from quantlens.data.nse import Stock
from quantlens.indicators.stochastic import stochastic_details
from quantlens.visualization.stochastic import stochastic_chart

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_chart_highlights_only_the_current_price_window():
    p = stochastic_history()
    table = p.join(stochastic_details(p.high, p.low, p.close, 3, 2, 2))
    fig = stochastic_chart(table, 3, lesson=True)
    traces = {trace.name: trace for trace in fig.data}
    assert traces["Price"].type == "candlestick"
    for label in ("Raw %K", "Slow %K", "%D"):
        assert traces[label].x == traces["Price"].x
        assert traces[label].yaxis == "y2"
    assert fig.layout.xaxis2.ticktext[-1] == "Day 9"
    np.testing.assert_allclose(traces["%D"].y, table["slow_d"])
    box, *levels = fig.layout.shapes
    assert box.type == "rect" and box.y0 == 100 and box.y1 == 110
    assert 5 < box.x0 < 6 and 8 < box.x1 < 9
    assert [item.y0 for item in levels] == [20, 80]
    old = stochastic_chart(table.iloc[:3], 3, lesson=True)
    assert old.layout.shapes[0].y1 == 120


def test_chart_displays_early_values_and_short_history():
    p = demo_history("Sideways").iloc[:18]
    table = p.join(stochastic_details(p.high, p.low, p.close))
    assert len(stochastic_chart(table.iloc[:13], 14).data) == 1
    first = stochastic_chart(table.iloc[:14], 14, show_raw=False)
    assert first.data[-1].name == "Raw %K"
    assert "markers" in first.data[-1].mode
    complete = stochastic_chart(table, 14, show_raw=False)
    assert [item.name for item in complete.data] == ["Price", "Slow %K", "%D"]
    assert "markers" in complete.data[-1].mode
    assert np.isnan(complete.data[-1].y[:-1]).all()


def test_walkthrough_replay_controls_and_crossover():
    with patch("dotenv.dotenv_values", return_value={}), patch("requests.get") as http:
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        app.selectbox[0].select("Stochastic walkthrough").run()
        assert not app.exception and not app.error
        assert app.radio[1].value == "Stochastic"
        assert [x.value for x in app.number_input] == [3, 2, 2]
        assert [m.value for m in app.metric] == [
            "₹110.00",
            "₹100.00",
            "₹110.00",
            "100.00",
            "90.00",
            "65.00",
        ]
        for day, expected in (
            (3, ["50.00", "—", "—"]),
            (4, ["100.00", "75.00", "—"]),
            (5, ["40.00", "70.00", "72.50"]),
            (7, ["0.00", "5.00", "15.00"]),
            (8, ["80.00", "40.00", "22.50"]),
        ):
            app.slider[0].set_value(day).run()
            assert [m.value for m in app.metric][-3:] == expected
            assert len(app.dataframe[0].value) == day
        assert any("This is a crossover" in msg.value for msg in app.info)
        app.number_input[1].set_value(1).run()
        assert app.metric[4].value == "80.00"
        app.number_input[2].set_value(1).run()
        assert app.metric[5].value == "80.00"
        app.number_input[0].set_value(14).run()
        assert [m.value for m in app.metric][1:] == ["—"] * 5
        assert any("Raw %K needs 14" in msg.value for msg in app.caption)
        assert not app.exception and not app.error
        http.assert_not_called()


def test_nse_23_sessions_and_period_changes_reuse_one_request(tmp_path):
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
        app.radio[1].set_value("Stochastic").run()
        assert [x.value for x in app.number_input] == [14, 3, 3]
        assert not app.slider
        assert app.dataframe[0].value["slow_d"].count() == 6
        initial = app.metric[5].value
        assert initial != "—"
        app.number_input[2].set_value(10).run()
        assert app.metric[5].value == "—"
        assert app.metric[4].value != "—"
        app.number_input[2].set_value(3).run()
        app.button[0].click().run()
        assert app.metric[5].value == initial
        assert any("SQLite cache" in msg.value for msg in app.caption)
        app.radio[1].set_value("ATR & ADX").run()
        assert app.metric[2].label == "ATR 14"
        assert not app.exception and not app.error
        http.assert_called_once()
