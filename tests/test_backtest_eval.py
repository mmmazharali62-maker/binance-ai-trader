import json

import pytest

from automation.backtest_eval import evaluate_multiple_timeframes, evaluate_symbols, write_reports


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
    report = (tmp_path / "backtest_latest.md").read_text()
    assert "Max drawdown" in report
    assert "WF average" in report
    assert "WF positive folds" in report



def test_multi_timeframe_evaluation_covers_selected_intervals_and_is_compact():
    client = FakeClient()
    payload = evaluate_multiple_timeframes(
        client, symbols=("BTCUSDT",), intervals=("15m", "1h", "4h", "1d"), limit=90
    )
    assert payload["orders_enabled"] is False
    assert payload["timeframes"] == ["15m", "1h", "4h", "1d"]
    assert [item["interval"] for item in payload["results"]] == ["15m", "1h", "4h", "1d"]
    assert all(item["candles"] == 89 for item in payload["results"])
    assert all("trades" not in item and "equity_curve" not in item for item in payload["results"])
    assert client.requested == [
        ("BTCUSDT", "15m", 90),
        ("BTCUSDT", "1h", 90),
        ("BTCUSDT", "4h", 90),
        ("BTCUSDT", "1d", 90),
    ]
    
    gate = payload["research_gate"]
    assert gate["status"] in {"RESEARCH GATE PASSED", "NOT READY FOR REAL-MONEY TRADING"}
    assert gate["method"] == "Conservative research screen only; not a profitability guarantee."
    assert gate["evaluations"] == 4
    assert gate["total_oos_closed_trades"] >= 0



def test_evaluation_includes_chronological_out_of_sample_metrics():
    class LargeFakeClient(FakeClient):
        def klines(self, symbol, interval="1h", limit=500):
            self.requested.append((symbol, interval, limit))
            rows = []
            for i in range(200):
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
            rows[-1]["close_time"] = 100000
            return rows

    payload = evaluate_symbols(LargeFakeClient(), symbols=("BTCUSDT",), interval="1h", limit=200)
    result = payload["results"][0]
    oos = result["out_of_sample"]
    assert oos["train_fraction_pct"] == 70
    assert oos["test_candles"] >= 1
    assert oos["validation_end_fraction_pct"] == 80
    assert result["untouched_holdout"]["history_fraction_pct"] == pytest.approx(80.0, abs=0.3)
    assert "return_pct" in oos
    assert "max_drawdown_pct" in oos
    assert set(result["fee_sensitivity"]) == {"0.10%", "0.15%", "0.20%"}
    assert set(result["slippage_sensitivity"]) == {"0.00%", "0.05%", "0.10%"}
    assert all("out_of_sample_return_pct" in item for item in result["slippage_sensitivity"].values())
    assert all("out_of_sample_return_pct" in item for item in result["fee_sensitivity"].values())
    assert all(item["fee_rate_per_side"] in (0.001, 0.0015, 0.002) for item in result["fee_sensitivity"].values())
    assert result["orders_enabled"] is False
    walk_forward = result["walk_forward"]
    assert len(walk_forward["folds"]) == 3
    assert walk_forward["method"].startswith("three sequential expanding-history folds")
    assert all("return_pct" in fold and "max_drawdown_pct" in fold for fold in walk_forward["folds"])
