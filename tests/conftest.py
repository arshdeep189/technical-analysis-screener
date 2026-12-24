"""No test should contact a real broker, index provider or price endpoint."""

import pytest
import requests


@pytest.fixture(autouse=True)
def offline_requests(monkeypatch):
    def reject(*args, **kwargs):
        pytest.fail("Unexpected HTTP request. Provide a simulated response for this test.")

    monkeypatch.setattr(requests.sessions.Session, "request", reject)
