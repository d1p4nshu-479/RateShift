"""Run with:  python -m pytest   (uses sample data, no internet needed)"""
import pytest
import requests
from fastapi.testclient import TestClient

import web_app
from converter import BadInput, CurrencyEngine, ServiceDown, format_money, parse_amount

# Made-up sample rates, only for testing
RATES = {"USD": 1, "GBP": 0.8, "EUR": 0.9, "INR": 90, "JPY": 150}


class Reply:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class FakeSession:
    def __init__(self):
        self.down = False
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        if self.down:
            raise requests.ConnectionError()
        if "frankfurter" in url:
            return Reply([{"date": "2026-01-02", "base": "GBP", "quote": "USD", "rate": 1.3},
                          {"date": "2026-01-01", "base": "GBP", "quote": "USD", "rate": 1.2}])
        return Reply({"rates": RATES, "time_last_update_utc": "Thu, 01 Jan 2026 00:00:00 +0000"})


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def test_amounts():
    assert parse_amount(" 1,250.50 ") == 1250.5
    for bad in ("", "-1", "abc", "1.2.3", "nan", "inf", "1e9", "9" * 20):
        with pytest.raises(BadInput):
            parse_amount(bad)


def test_conversion_in_both_directions_and_cache():
    session = FakeSession()
    engine = CurrencyEngine(session)
    assert engine.convert("8", "GBP", "USD")["result"] == pytest.approx(10)
    assert engine.convert("10", "usd", "gbp")["result"] == pytest.approx(8)
    assert engine.convert("8", "GBP", "EUR")["result"] == pytest.approx(9)
    assert engine.latest()[1] == "01 Jan 2026"
    assert len(session.calls) == 1


def test_offline_uses_old_rates_and_says_so():
    session, clock = FakeSession(), Clock()
    engine = CurrencyEngine(session, clock)
    engine.latest()
    session.down = True
    clock.now += 7200
    assert engine.convert("1", "GBP", "USD")["stale"] is True
    with pytest.raises(ServiceDown):
        CurrencyEngine(session).latest()


def test_history_is_sorted():
    points = CurrencyEngine(FakeSession()).history("GBP", "USD", "1M")
    assert [p["rate"] for p in points] == [1.2, 1.3]


def test_small_values_are_not_shown_as_zero():
    assert format_money(1234.5) == "1,234.50"
    assert format_money(0.000012345) != "0.00"


def test_website(monkeypatch):
    monkeypatch.setattr(web_app, "engine", CurrencyEngine(FakeSession()))
    client = TestClient(web_app.app)
    assert "<title>RateShift</title>" in client.get("/").text
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/static/logo.png").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/api/convert?amount=8&from=GBP&to=USD").json()["result"] == pytest.approx(10)
    assert client.get("/api/convert?amount=x&from=GBP&to=USD").status_code == 400
    assert client.get("/api/convert?amount=1&from=ZZZ&to=USD").status_code == 400
    assert len(client.get("/api/currencies").json()) == len(RATES)
    assert client.get("/api/overview?amount=1&from=GBP").status_code == 200
    assert len(client.get("/api/history?from=GBP&to=USD&range=1M").json()) == 2
    assert client.get("/api/history?from=GBP&to=USD&range=9Y").status_code == 400
