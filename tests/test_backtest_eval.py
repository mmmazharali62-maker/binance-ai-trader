import json

from automation.backtest_eval import evaluate_symbols, write_reports


class FakeClient:
    def __init__(self):
        self.requested = []

    def server_time(self):
        return 100000

    def klines(self, symbol, interval="1h", limit=500):
        self.requested.append((symbol, interval, limit))
        rows = []
        for i in range(90):
            price = 100 + i * 0.25
            rows.append({
                "open_time": i,
                "open": price,
                "high": price + 1,
                "low": price - 1,
                "close": price,
                "volume": 1000,
                "close_time": 100 + i,
            })
        rows[-1]["close_time"] = 100000  # forming candle: must be excluded
        return rows


def test_evaluation_uses_public_hourly_candles_and_never_enables_orders():
    client = FakeClient()
    payload = evaluate_symbols(client, symbols=("BTCUSDT",))
    assert client.requested == [("BTCUSDT", "1h", 500)]
    assert payload["mode"] == "HISTORICAL BACKTEST ONLY"
    assert payload["orders_enabled"] is False
    assert payload["results"][0]["mode"] == "HISTORICAL BACKTEST ONLY"
    assert payload["results"][0]["candles"] == 89
    assert payload["results"][0]["orders_enabled"] is False


def test_backtest_report_is_saved_as_json_and_markdown(tmp_path):
    payload = evaluate_symbols(FakeClient(), symbols=("ETHUSDT",))
    write_reports(payload, tmp_path)
    saved = json.loads((tmp_path / "backtest_latest.json").read_text())
    assert saved["orders_enabled"] is False
    assert (tmp_path / "backtest_latest.md").exists()
    assert "Max drawdown" in (tmp_path / "backtest_latest.md").read_text()
