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
