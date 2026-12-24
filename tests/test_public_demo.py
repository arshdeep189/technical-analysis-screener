"""Run against a checkout with only runtime requirements, before installing QuantLens."""

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "src" / "public_demo.py"


def test_public_demo():
    with (
        patch("dotenv.dotenv_values", side_effect=AssertionError("Local .env read")) as env,
        patch("requests.sessions.Session.request", side_effect=AssertionError("HTTP")) as http,
        patch("sqlite3.connect", side_effect=AssertionError("Database opened")) as db,
    ):
        app = AppTest.from_file(str(APP), default_timeout=30)
        app.session_state["data_mode"] = "NSE stocks"
        app.run()
        assert not app.exception and not app.error
        assert app.metric[0].value == "₹166.14"
        for page in ("Stock Analyzer", "Screener", "Market", "Indicator Lab"):
            app.segmented_control(key="workspace").set_value(page).run()
            assert not app.exception and not app.error
            assert all(radio.key != "data_mode" for radio in app.radio)
            assert any(f"<h1>{page}</h1>" in node.proto.body for node in app.get("html"))
            if page == "Screener":
                assert [m.value for m in app.metric] == ["8", "4", "3", "1"]
                app.checkbox(key="screen_only").check().run()
                assert len(app.dataframe[0].value) == 4
            elif page == "Market":
                assert [m.value for m in app.metric][:4] == ["6", "2", "0", "+0.43%"]
            else:
                assert app.get("plotly_chart")
        # Exercise the actual widget API before installing development packages.
        app.radio(key="public_source").set_value("Upload CSV").run()
        assert not app.exception and not app.error
        assert len(app.file_uploader) == 1
        sample = (APP.parents[1] / "examples" / "two-stocks.csv").read_bytes()
        app.file_uploader[0].set_value(("sample.csv", sample, "text/csv")).run()
        assert not app.exception and not app.error
        assert app.selectbox(key="csv_symbol").options == ["RISE", "FLAT"]
        env.assert_not_called()
        http.assert_not_called()
        db.assert_not_called()


if __name__ == "__main__":
    test_public_demo()
    print("Public demo passed for all four workspaces.")
