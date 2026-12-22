import sqlite3
from pathlib import Path

from dotenv import dotenv_values

import quantlens


def test_package_location():
    project_root = Path(__file__).resolve().parents[1]
    expected_path = project_root / "src" / "quantlens"

    assert Path(quantlens.__file__).resolve().parent == expected_path


def test_sqlite_connection():
    connection = sqlite3.connect(":memory:")

    try:
        result = connection.execute("SELECT 1").fetchone()
        assert result == (1,)
    finally:
        connection.close()


def test_environment_template():
    project_root = Path(__file__).resolve().parents[1]
    config = dotenv_values(project_root / ".env.example")

    assert config["UPSTOX_ACCESS_TOKEN"] == ""
    assert config["DATABASE_PATH"] == "data/quantlens.db"
    assert config["DEMO_MODE"] == "true"