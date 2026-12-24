from exchange.public_client import BinancePublicClient

class FakeResponse:
    def raise_for_status(self): pass
    def json(self):
        return [[1,"10","12","9","11","100",2,"1100",5,"0","0","0"]]

class FakeSession:
    def get(self, *args, **kwargs): return FakeResponse()

def test_kline_parsing():
    client = BinancePublicClient(session=FakeSession())
    rows = client.klines("BTCUSDT", limit=1)
    assert rows[0]["close"] == 11.0
    assert rows[0]["volume"] == 100.0


class SequenceResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self.payload = payload or [[1,"10","12","9","11","100",2,"1100",5,"0","0","0"]]

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error

    @property
    def headers(self):
        return {"Retry-After": "0"}

    def json(self):
        return self.payload


class SequenceSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def get(self, *args, **kwargs):
        self.calls += 1
        return self.responses.pop(0)


def test_retries_binance_rate_limit_then_succeeds(monkeypatch):
    import exchange.public_client as module

    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    session = SequenceSession([SequenceResponse(429), SequenceResponse(200)])
    client = BinancePublicClient(session=session)
    rows = client.klines("BTCUSDT", limit=1)
    assert session.calls == 2
    assert rows[0]["close"] == 11.0


def test_retries_transient_server_error_then_succeeds(monkeypatch):
    import exchange.public_client as module

    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    session = SequenceSession([SequenceResponse(503), SequenceResponse(200)])
    client = BinancePublicClient(session=session)
    rows = client.klines("ETHUSDT", limit=1)
    assert session.calls == 2
    assert rows[0]["close"] == 11.0


def test_does_not_retry_non_transient_client_error(monkeypatch):
    import exchange.public_client as module
    import pytest
    import requests

    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    session = SequenceSession([SequenceResponse(400), SequenceResponse(200)])
    client = BinancePublicClient(session=session)
    with pytest.raises(requests.HTTPError):
        client.klines("BTCUSDT", limit=1)
    assert session.calls == 1


class ExceptionThenResponseSession:
    def __init__(self):
        self.calls = 0

    def get(self, *args, **kwargs):
        import requests
        self.calls += 1
        if self.calls == 1:
            raise requests.ConnectionError("temporary network interruption")
        return SequenceResponse(200)


def test_retries_temporary_network_interruption(monkeypatch):
    import exchange.public_client as module

    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    session = ExceptionThenResponseSession()
    client = BinancePublicClient(session=session)
    rows = client.klines("BTCUSDT", limit=1)
    assert session.calls == 2
    assert rows[0]["close"] == 11.0
