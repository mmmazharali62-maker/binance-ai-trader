from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


def test_health_is_read_only():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["orders_enabled"] is False
    assert data["trading_mode"] == "read_only"


def test_prices_endpoint_returns_binance_symbols(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [
                {"symbol": "BTCUSDT", "price": "65000.1"},
                {"symbol": "ETHUSDT", "price": "3000.2"},
            ]

    def fake_get(*args, **kwargs):
        return FakeResponse()

    monkeypatch.setattr("backend.app.requests.get", fake_get)
    response = client.get("/market/prices")
    assert response.status_code == 200
    assert response.json()["source"] == "Binance Spot public REST"
    assert {x["symbol"] for x in response.json()["prices"]} == {"BTCUSDT", "ETHUSDT"}
    assert response.json()["orders_enabled"] is False
