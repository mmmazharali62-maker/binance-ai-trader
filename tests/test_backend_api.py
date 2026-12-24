from fastapi.testclient import TestClient

from backend.app import _live_prices, _stream_state, app

client = TestClient(app)


def test_health_is_read_only():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["orders_enabled"] is False
    assert data["trading_mode"] == "read_only"
    assert data["market_stream"]["status"] in {"connected", "stale", "reconnecting"}
    assert data["market_stream"]["data_fresh"] is False or data["market_stream"]["age_ms"] is not None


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


def test_live_endpoint_reports_cached_trades_without_orders():
    _live_prices.clear()
    _live_prices["BTCUSDT"] = {
        "symbol": "BTCUSDT",
        "price": 67000.5,
        "trade_time_ms": 1797525875000,
        "received_at_ms": 1797525875100,
    }
    _stream_state.update(status="connected", connected=True, last_message_ms=1797525875100, last_error=None)

    response = client.get("/market/live")
    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is True
    assert data["data_fresh"] is False
    assert data["status"] == "stale"
    assert data["prices"][0]["symbol"] == "BTCUSDT"
    assert data["prices"][0]["price"] == 67000.5
    assert data["orders_enabled"] is False
    _live_prices.clear()


def test_backend_rotates_public_binance_stream_hosts():
    from backend.app import BINANCE_WS, BINANCE_WS_HOSTS

    assert BINANCE_WS == "wss://data-stream.binance.vision/stream"
    assert BINANCE_WS_HOSTS == (
        "wss://data-stream.binance.vision/stream",
        "wss://stream.binance.com:9443/stream",
        "wss://stream.binance.com:443/stream",
    )

    
def test_live_endpoint_marks_recent_trade_data_fresh():
    import time

    now_ms = int(time.time() * 1000)
    _stream_state.update(
        status="connected",
        connected=True,
        last_message_ms=now_ms,
        last_error=None,
    )
    response = client.get("/market/live")
    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is True
    assert data["data_fresh"] is True
    assert data["status"] == "connected"
    assert data["age_ms"] <= data["stale_after_ms"]



def test_live_endpoint_never_reports_fresh_without_a_message():
    _live_prices.clear()
    _stream_state.update(status="connected", connected=True, last_message_ms=None, last_error=None)

    response = client.get("/market/live")
    assert response.status_code == 200
    data = response.json()
    assert data["connected"] is True
    assert data["data_fresh"] is False
    assert data["status"] == "stale"
    assert data["prices"] == []

    _stream_state.update(status="starting", connected=False, last_message_ms=None, last_error=None)



def test_prices_endpoint_returns_502_when_binance_is_unavailable(monkeypatch):
    import requests

    def fail_get(*args, **kwargs):
        raise requests.Timeout("simulated timeout")

    monkeypatch.setattr("backend.app.requests.get", fail_get)
    response = client.get("/market/prices")
    assert response.status_code == 502
    assert response.json()["detail"] == "Binance REST market data unavailable"
