import pandas as pd
import pytest

from automation.market_scan import keep_closed_candles


def test_keep_closed_candles_excludes_currently_forming_candle():
    frame = pd.DataFrame({
        "open_time": [0, 60_000, 120_000],
        "close_time": [59_999, 119_999, 179_999],
        "close": [10.0, 11.0, 12.0],
    })
    result = keep_closed_candles(frame, server_time_ms=150_000)
    assert result["close"].tolist() == [10.0, 11.0]
    assert result["open_time"].tolist() == [0, 60_000]


def test_keep_closed_candles_refuses_missing_close_time():
    with pytest.raises(ValueError, match="missing close_time"):
        keep_closed_candles(pd.DataFrame({"close": [10.0]}), 100_000)


def test_keep_closed_candles_refuses_when_none_are_closed():
    frame = pd.DataFrame({"close_time": [100, 200], "close": [10.0, 11.0]})
    with pytest.raises(RuntimeError, match="No fully closed candles"):
        keep_closed_candles(frame, server_time_ms=100)



def test_update_history_records_equity_and_one_signal_per_closed_candle(tmp_path):
    from automation.market_scan import update_history

    history_path = tmp_path / "history.json"
    portfolio = {
        "equity": 1001.5,
        "quote_balance": 950.0,
        "realized_pnl": 1.0,
        "unrealized_pnl": 0.5,
        "open_positions": 1,
    }
    results = [{
        "symbol": "BTCUSDT",
        "candle_time": "3600000",
        "signal": "WAIT",
        "price": 50000.0,
        "decision": {"alignment_score": 45},
    }]
    first = update_history(history_path, "2026-12-17T12:00:00+00:00", portfolio, results)
    second = update_history(history_path, "2026-12-17T12:05:00+00:00", portfolio, results)

    assert len(first["equity"]) == 1
    assert len(second["equity"]) == 2
    assert len(second["signals"]) == 1
    assert second["equity"][-1]["equity"] == 1001.5
    assert second["signals"][0]["signal"] == "WAIT"


def test_update_history_bounds_saved_points(tmp_path):
    from automation.market_scan import update_history

    history_path = tmp_path / "history.json"
    history_path.write_text(
        __import__("json").dumps({
            "equity": [{"timestamp": str(i)} for i in range(1000)],
            "signals": [{"symbol": "BTCUSDT", "candle_time": str(i)} for i in range(1000)],
        }),
        encoding="utf-8",
    )
    update_history(
        history_path,
        "new",
        {"equity": 1000, "quote_balance": 1000, "realized_pnl": 0, "open_positions": 0},
        [],
    )
    import json
    saved = json.loads(history_path.read_text(encoding="utf-8"))
    assert len(saved["equity"]) == 1000
    assert len(saved["signals"]) == 1000
    assert saved["equity"][-1]["timestamp"] == "new"
