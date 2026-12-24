"""Regression checks for navigation, data labels and inline market summaries."""

from base64 import b64decode
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quantlens.analytics.analyzer import price_history
from quantlens.data.demo import demo_history
from quantlens.data.nse import Stock
from quantlens.indicators.engine import IndicatorSettings
from quantlens.indicators.trend import ema, sma
from quantlens.ui.workspace import WORKSPACES, empty_view, fraction, plot, sparkline, stock_rows
from quantlens.visualization.analyzer import analyzer_chart
from quantlens.visualization.moving_averages import moving_average_chart

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_all_four_workspaces_are_usable_without_credentials_or_a_database():
    with (
        patch("dotenv.dotenv_values", return_value={}),
        patch("sqlite3.connect", side_effect=AssertionError("Unexpected database access")),
    ):
        app = AppTest.from_file(str(APP), default_timeout=25).run()
        for page in WORKSPACES:
            app.segmented_control(key="workspace").set_value(page).run()
            assert not app.exception and not app.error
            assert app.radio(key="data_mode").value == "Offline demo"
            assert app.metric
            assert any(f"<h1>{page}</h1>" in node.proto.body for node in app.get("html"))


def test_unloaded_nse_view_never_displays_the_previous_demo_snapshot():
    stocks = {"EX": Stock("EX", "Example", "NSE_EQ|INE000000000")}
    with (
        patch("dotenv.dotenv_values", return_value={}),
        patch("quantlens.ui.stock_picker.load_stocks", return_value=stocks),
        patch("sqlite3.connect", side_effect=AssertionError("Unexpected database access")),
    ):
        app = AppTest.from_file(str(APP), default_timeout=25).run()
        app.radio(key="data_mode").set_value("NSE stocks").run()
        assert not app.exception and not app.metric and not app.get("plotly_chart")
        assert any("Explore EX" in node.proto.body for node in app.get("html"))
        app.radio(key="data_mode").set_value("Offline demo").run()
        assert app.metric and app.get("plotly_chart")


def test_empty_view_escapes_external_text():
    with patch("quantlens.ui.workspace.st.html") as html:
        empty_view("<input>", "test & check")
    body = html.call_args.args[0]
    assert "&lt;input&gt;" in body and "test &amp; check" in body


def points(series):
    image = sparkline(series, "mint")
    data = image.split("base64,", 1)[1].split('"')[0]
    node = ElementTree.fromstring(b64decode(data)).find("{*}polyline")
    return [tuple(map(float, p.split(","))) for p in node.get("points").split()]


def test_sparkline_uses_a_bounded_contiguous_history():
    assert len(points(range(90))) == 28
    assert points([999, float("nan"), 1, 2, 3]) == points([1, 2, 3])
    assert points([500] * 3) == [(2, 17), (50, 17), (98, 17)]
    assert points([1, 2])[0][1] > points([1, 2])[1][1]


@pytest.mark.parametrize("values", [[], [1], [1, 2, float("nan")], [1, float("inf"), 4]])
def test_avoid_drawing_unavailable_or_single_readings(values):
    assert sparkline(values, "purple") == ""


def test_share_uses_the_supplied_denominator_and_handles_no_eligible_stocks():
    card = Mock()
    fraction(card, 5, 7, "up")
    assert "71.4%" in card.html.call_args.args[0]
    fraction(card, 0, 0, "neutral")
    assert "No comparable moves" in card.html.call_args.args[0]


def test_table_colors_keep_the_original_values_and_order():
    raw = pd.DataFrame({"Result": ["Match", "No match", "Stale"], "Change %": [1.2255, -0.1, None]})
    copy = raw.copy()
    with patch("quantlens.ui.workspace.st") as streamlit:
        streamlit.context.theme.type = "light"
        streamlit.session_state = {"ql_theme": "light"}
        styled = stock_rows(raw)
    pd.testing.assert_frame_equal(styled.data, copy, check_exact=True)
    pd.testing.assert_frame_equal(raw, copy, check_exact=True)


@pytest.mark.parametrize(
    ("theme", "blue", "gold"),
    [("dark", "#68A8FF", "#FFBA62"), ("light", "#2777DD", "#B76408")],
)
def test_moving_average_styles_follow_the_indicator_in_both_views(theme, blue, gold):
    prices = demo_history("Uptrend")
    settings = IndicatorSettings(sma_period=50, ema_period=20)
    history = price_history(prices, settings).tail(60)
    lab = prices.tail(60).join([sma(prices.close, 20), ema(prices.close, 20)])
    charts = (
        moving_average_chart(lab, 20),
        analyzer_chart(history, settings, ["SMA", "EMA"], [], volume=False),
    )
    with patch("quantlens.ui.workspace.st") as streamlit:
        streamlit.session_state = {"ql_theme": theme}
        for chart in charts:
            plot(chart)
    for chart, sma_name in zip(charts, ("SMA 20", "SMA 50"), strict=True):
        traces = {trace.name: trace for trace in chart.data}
        assert (traces[sma_name].line.color, traces[sma_name].line.dash) == (blue, "dash")
        assert (traces["EMA 20"].line.color, traces["EMA 20"].line.dash) == (gold, "solid")
        if sma_name == "SMA 50":
            assert list(traces[sma_name].y) == history["sma"].tolist()
            assert list(traces["EMA 20"].y) == history["ema"].tolist()
