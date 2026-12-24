from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from quantlens.data.uploads import read_prices

HEADER = b"date,open,high,low,close,volume\n"
ROWS = b"2025-01-03,10,12,8,11,100\n2025-01-02,10,11,9,10,120\n"


def test_upload_sorts():
    prices = read_prices(b"\xef\xbb\xbf" + HEADER.upper() + ROWS)["UPLOAD"]
    assert prices.close.tolist() == [10, 11]


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff",
        HEADER,
        HEADER + ROWS * 2,
        HEADER + ROWS.replace(b"12", b"NaN"),
        HEADER + ROWS.replace(b"100", b"-1"),
        HEADER + ROWS.replace(b",8,", b",13,"),
        HEADER + ROWS.replace(b"2025", b"bad"),
        b" " * 2000001,
        HEADER + b"bad",
        b"symbol," + HEADER + b"=X," + ROWS,
        HEADER + b'"broken',
        b"symbol,"
        + HEADER
        + b"".join(f"S{i},".encode() + ROWS.splitlines(True)[0] for i in range(51)),
    ],
)
def test_bad_upload(data):
    with pytest.raises(ValueError):
        read_prices(data)


def test_visitor_session():
    entry = Path(__file__).resolve().parents[1] / "src/public_demo.py"
    with (
        patch("streamlit.file_uploader", return_value=BytesIO(HEADER + ROWS)) as upload,
        patch("sqlite3.connect", side_effect=AssertionError("Database")),
    ):
        app = AppTest.from_file(str(entry), default_timeout=25).run()
        app.radio(key="public_source").set_value("Upload CSV").run()
        for page in ("Stock Analyzer", "Screener", "Market", "Indicator Lab"):
            app.segmented_control(key="workspace").set_value(page).run()
            assert not app.exception and not app.error and app.metric
            assert not any(b.label == "Compare Nifty 50" for b in app.button)
        upload.return_value = BytesIO(b"bad")
        app.run()
        assert app.error and not app.metric
        upload.return_value = None
        app.run()
        assert not app.error and not app.metric
