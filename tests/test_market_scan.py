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



def test_signal_evaluation_uses_only_watch_buy_and_records_horizons():
    from automation.market_scan import evaluate_signal_history, summarize_signal_performance

    signals = [
        {"symbol": "BTCUSDT", "candle_time": "2026-12-17T11:00:00+00:00", "recorded_at": "2026-12-17T12:00:00+00:00", "signal": "WATCH BUY", "price": 100.0},
        {"symbol": "ETHUSDT", "candle_time": "2026-12-17T11:00:00+00:00", "recorded_at": "2026-12-17T12:00:00+00:00", "signal": "WAIT", "price": 100.0},
    ]
    current = [
        {"symbol": "BTCUSDT", "candle_time": "2026-12-17T12:00:00+00:00", "price": 102.0},
        {"symbol": "ETHUSDT", "candle_time": "2026-12-17T12:00:00+00:00", "price": 110.0},
    ]
    evaluate_signal_history(signals, current, "2026-12-17T13:00:00+00:00")

    assert signals[0]["evaluation_1h"]["outcome"] == "UP"
    assert signals[0]["evaluation_1h"]["return_pct"] == 2.0
    assert signals[0]["evaluation_1h"]["evaluation_lag_minutes"] == 0.0
    assert signals[0]["evaluation_1h"]["mark_observed_at"] == "2026-12-17T13:00:00+00:00"
    assert signals[0]["evaluation_1h"]["method"] == "first observed scan at or after target horizon"
    assert "evaluation_1h" not in signals[1]
    stats = summarize_signal_performance(signals)
    assert stats["1h"]["evaluated"] == 1
    assert stats["1h"]["positive_rate_pct"] == 100.0
    assert signals[0]["evaluation_1h"]["net_return_pct"] < 2.0
    assert signals[0]["evaluation_1h"]["net_return_pct"] > 0.0
    assert signals[0]["evaluation_1h"]["net_outcome"] == "UP"
    assert signals[0]["evaluation_1h"]["fee_rate_per_side"] == 0.001
    assert signals[0]["evaluation_1h"]["adverse_slippage_rate_per_side"] == 0.0005
    assert stats["1h"]["net_evaluated"] == 1
    assert stats["1h"]["net_positive_rate_pct"] == 100.0
    assert stats["1h"]["average_net_return_pct"] == signals[0]["evaluation_1h"]["net_return_pct"]
    assert stats["4h"]["evaluated"] == 0
    assert stats["4h"]["net_evaluated"] == 0


def test_signal_evaluation_reports_lag_when_scan_misses_target_horizon():
    from automation.market_scan import evaluate_signal_history

    signals = [{
        "symbol": "BTCUSDT",
        "candle_time": "2026-12-17T11:00:00+00:00",
        "recorded_at": "2026-12-17T12:00:00+00:00",
        "signal": "WATCH BUY",
        "price": 100.0,
    }]
    evaluate_signal_history(
        signals,
        [{"symbol": "BTCUSDT", "candle_time": "2026-12-17T13:05:00+00:00", "price": 103.0}],
        "2026-12-17T13:05:00+00:00",
    )

    result = signals[0]["evaluation_1h"]
    assert result["return_pct"] == 3.0
    assert result["elapsed_minutes"] == 65.0
    assert result["evaluation_lag_minutes"] == 5.0
    assert result["method"] == "first observed scan at or after target horizon"


def test_signal_evaluation_excludes_scans_that_miss_the_target_window():
    from automation.market_scan import evaluate_signal_history, summarize_signal_performance

    signals = [{
        "symbol": "BTCUSDT",
        "recorded_at": "2026-12-17T12:00:00+00:00",
        "signal": "WATCH BUY",
        "price": 100.0,
    }]
    evaluate_signal_history(
        signals,
        [{"symbol": "BTCUSDT", "candle_time": "2026-12-17T18:00:00+00:00", "price": 106.0}],
        "2026-12-17T18:00:00+00:00",
    )

    assert signals[0]["evaluation_1h"]["status"] == "MISSED_WINDOW"
    assert signals[0]["evaluation_4h"]["status"] == "MISSED_WINDOW"
    assert "return_pct" not in signals[0]["evaluation_1h"]
    stats = summarize_signal_performance(signals)
    assert stats["1h"]["evaluated"] == 0
    assert stats["1h"]["missed_window"] == 1
    assert stats["4h"]["evaluated"] == 0
    assert stats["4h"]["missed_window"] == 1


def test_signal_evaluation_does_not_use_candle_open_time_as_signal_time():
    from automation.market_scan import evaluate_signal_history

    signals = [{
        "symbol": "BTCUSDT",
        "candle_time": "2026-12-17T11:00:00+00:00",
        "recorded_at": "2026-12-17T12:55:00+00:00",
        "signal": "WATCH BUY",
        "price": 100.0,
    }]
    # The candle opened almost two hours ago, but the signal was observed
    # only five minutes ago; neither horizon should be evaluated yet.
    evaluate_signal_history(
        signals,
        [{"symbol": "BTCUSDT", "candle_time": "2026-12-17T13:00:00+00:00", "price": 102.0}],
        "2026-12-17T13:00:00+00:00",
    )
    assert "evaluation_1h" not in signals[0]
    assert "evaluation_4h" not in signals[0]


def test_signal_evaluation_does_not_rewrite_existing_evaluation():
    from automation.market_scan import evaluate_signal_history

    signals = [{
        "symbol": "BTCUSDT",
        "candle_time": "2026-12-17T11:00:00+00:00",
        "recorded_at": "2026-12-17T12:00:00+00:00",
        "signal": "WATCH BUY",
        "price": 100.0,
        "evaluation_1h": {"status": "EVALUATED", "return_pct": 1.0, "outcome": "UP"},
    }]
    evaluate_signal_history(
        signals,
        [{"symbol": "BTCUSDT", "candle_time": "2026-12-17T16:00:00+00:00", "price": 80.0}],
        "2026-12-17T16:00:00+00:00",
    )
    assert signals[0]["evaluation_1h"]["return_pct"] == 1.0
    assert signals[0]["evaluation_4h"]["outcome"] == "DOWN"


def test_paper_performance_metrics_include_fees_win_rate_and_drawdown():
    from automation.market_scan import summarize_paper_performance

    trades = [
        {"side": "PAPER_BUY", "fee_quote": 0.05},
        {"side": "PAPER_SELL", "fee_quote": 0.06, "pnl_quote": 4.0},
        {"side": "PAPER_BUY", "fee_quote": 0.05},
        {"side": "PAPER_SELL", "fee_quote": 0.04, "pnl_quote": -2.0},
    ]
    equity = [
        {"equity": 1000.0},
        {"equity": 1050.0},
        {"equity": 1008.0},
        {"equity": 1020.0},
    ]

    stats = summarize_paper_performance(trades, equity)

    assert stats["closed_trades"] == 2
    assert stats["winning_trades"] == 1
    assert stats["losing_trades"] == 1
    assert stats["win_rate_pct"] == 50.0
    assert stats["gross_profit_quote"] == 4.0
    assert stats["gross_loss_quote"] == 2.0
    assert stats["profit_factor"] == 2.0
    assert stats["net_realized_pnl_quote"] == 2.0
    assert stats["total_recorded_fees_quote"] == 0.2
    assert stats["max_sampled_drawdown_pct"] == 4.0


def test_paper_performance_handles_no_closed_trades():
    from automation.market_scan import summarize_paper_performance

    stats = summarize_paper_performance(
        [{"side": "PAPER_BUY", "fee_quote": 0.1}],
        [{"equity": 999.9}],
    )

    assert stats["closed_trades"] == 0
    assert stats["win_rate_pct"] is None
    assert stats["profit_factor"] is None
    assert stats["net_realized_pnl_quote"] == 0.0
    assert stats["total_recorded_fees_quote"] == 0.1
    assert stats["max_sampled_drawdown_pct"] == 0.0



def test_paper_engine_skips_partial_scan_without_mutating_portfolio():
    from copy import deepcopy
    from automation.market_scan import process_paper_scan_safely, SYMBOLS
    from paper.engine import load_state
    from pathlib import Path

    state = load_state(Path("nonexistent-partial-paper-state.json"))
    state["positions"]["BTCUSDT"] = {
        "entry_price": 100.0,
        "quantity": 0.5,
        "cost_quote": 50.0,
        "stop_price": 95.0,
        "target_price": 110.0,
        "opened_at": "2026-12-24T09:00:00+00:00",
    }
    before = deepcopy(state)
    partial_results = [
        {
            "symbol": symbol, "price": 100.0, "high": 101.0, "low": 99.0,
            "candle_time": "new-candle", "signal": "WATCH BUY",
            "trade_plan": {"stop_reference": 95.0, "take_profit_reference": 110.0},
        }
        for symbol in SYMBOLS[:-1]
    ]
    errors = [{"symbol": SYMBOLS[-1], "error": "temporary API timeout"}]

    result = process_paper_scan_safely(
        state, partial_results, errors, "2026-12-24T10:00:00+00:00"
    )

    assert result["skipped"] is True
    assert result["scan_health"]["status"] == "PARTIAL"
    assert result["state"] == before
    assert len(result["state"]["trades"]) == 0
    assert "portfolio state was left unchanged" in result["events"][0]


def test_paper_engine_processes_complete_scan():
    from automation.market_scan import process_paper_scan_safely, SYMBOLS
    from paper.engine import load_state
    from pathlib import Path

    state = load_state(Path("nonexistent-complete-paper-state.json"))
    complete_results = [
        {
            "symbol": symbol, "price": 100.0, "high": 101.0, "low": 99.0,
            "candle_time": "new-candle", "signal": "WAIT",
            "trend_4h": "UP", "trade_plan": None,
        }
        for symbol in SYMBOLS
    ]

    result = process_paper_scan_safely(
        state, complete_results, [], "2026-12-24T10:00:00+00:00"
    )

    assert result["skipped"] is False
    assert result["scan_health"]["status"] == "HEALTHY"
    assert result["state"]["updated_at"] == "2026-12-24T10:00:00+00:00"


def test_scan_health_distinguishes_healthy_partial_and_failed():
    from automation.market_scan import summarize_scan_health, SYMBOLS

    full = [{"symbol": symbol} for symbol in SYMBOLS]
    healthy = summarize_scan_health(full, [])
    assert healthy["status"] == "HEALTHY"
    assert healthy["symbols_scanned"] == len(SYMBOLS)
    assert healthy["missing_symbols"] == []
    assert healthy["unexpected_symbols"] == []

    # A same-sized list containing an unknown market must not pass as complete.
    substituted = [{"symbol": symbol} for symbol in SYMBOLS[:-1]] + [{"symbol": "FAKEUSDT"}]
    invalid = summarize_scan_health(substituted, [])
    assert invalid["status"] == "PARTIAL"
    assert invalid["missing_symbols"] == [SYMBOLS[-1]]
    assert invalid["unexpected_symbols"] == ["FAKEUSDT"]

    partial = summarize_scan_health(full[:-1], [{"symbol": SYMBOLS[-1], "error": "timeout"}])
    assert partial["status"] == "PARTIAL"
    assert partial["symbols_scanned"] == len(SYMBOLS) - 1
    assert partial["failed_symbols"] == [SYMBOLS[-1]]

    failed = summarize_scan_health([], [{"symbol": symbol, "error": "timeout"} for symbol in SYMBOLS])
    assert failed["status"] == "FAILED"
    assert failed["symbols_scanned"] == 0



def test_update_history_invalidates_legacy_signal_evaluations_once(tmp_path):
    import json
    from automation.market_scan import update_history

    history_path = tmp_path / "history.json"
    history_path.write_text(json.dumps({
        "equity": [],
        "signals": [{
            "symbol": "BTCUSDT",
            "candle_time": "1797505200000",
            "recorded_at": "2026-12-17T12:00:00+00:00",
            "signal": "WATCH BUY",
            "price": 100.0,
            "evaluation_1h": {"status": "EVALUATED", "outcome": "UP", "return_pct": 3.0},
            "evaluation_4h": {"status": "EVALUATED", "outcome": "UP", "return_pct": 5.0},
        }],
    }), encoding="utf-8")

    portfolio = {"equity": 1000, "quote_balance": 1000, "realized_pnl": 0, "open_positions": 0}
    saved = update_history(history_path, "2026-12-17T12:05:00+00:00", portfolio, [])

    assert saved["signal_evaluation_version"] == 3
    assert "evaluation_1h" not in saved["signals"][0]
    assert "evaluation_4h" not in saved["signals"][0]
    assert saved["signals"][0]["evaluation_excluded"] is True




def test_signal_evaluation_skips_legacy_records_excluded_during_migration():
    from automation.market_scan import evaluate_signal_history, summarize_signal_performance

    signals = [{
        "symbol": "BTCUSDT",
        "recorded_at": "2026-12-17T12:00:00+00:00",
        "signal": "WATCH BUY",
        "price": 100.0,
        "evaluation_excluded": True,
    }]
    evaluate_signal_history(
        signals,
        [{"symbol": "BTCUSDT", "price": 80.0}],
        "2026-12-23T18:30:00+00:00",
    )
    assert "evaluation_1h" not in signals[0]
    assert "evaluation_4h" not in signals[0]
    assert summarize_signal_performance(signals)["1h"]["evaluated"] == 0


def test_flat_forward_signal_is_negative_after_round_trip_costs():
    from automation.market_scan import evaluate_signal_history, summarize_signal_performance

    signals = [{
        "symbol": "BTCUSDT",
        "recorded_at": "2026-12-17T12:00:00+00:00",
        "signal": "WATCH BUY",
        "price": 100.0,
    }]
    evaluate_signal_history(
        signals,
        [{"symbol": "BTCUSDT", "price": 100.0, "candle_time": "same-price"}],
        "2026-12-17T13:00:00+00:00",
    )
    result = signals[0]["evaluation_1h"]
    stats = summarize_signal_performance(signals)["1h"]

    assert result["return_pct"] == 0.0
    assert result["net_return_pct"] < 0.0
    assert result["net_outcome"] == "DOWN"
    assert stats["net_positive_rate_pct"] == 0.0
    assert stats["average_net_return_pct"] == result["net_return_pct"]
