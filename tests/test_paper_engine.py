import pytest

from paper.simulator import PaperWallet
from risk.trade_plan import build_spot_plan
from strategy.levels import add_atr, support_resistance
import pandas as pd


def test_paper_buy_and_sell_apply_fees():
    wallet = PaperWallet(quote_balance=1000, fee_rate=0.001)
    bought = wallet.buy(100, 100)
    assert bought["side"] == "PAPER_BUY"
    assert wallet.quote_balance == pytest.approx(900)
    assert wallet.base_balance == pytest.approx(0.999)
    sold = wallet.sell(110, wallet.base_balance)
    assert sold["side"] == "PAPER_SELL"
    assert wallet.base_balance == pytest.approx(0)
    assert wallet.quote_balance > 1000


def test_paper_wallet_rejects_overspend():
    wallet = PaperWallet(quote_balance=10)
    with pytest.raises(ValueError):
        wallet.buy(100, 11)


def test_trade_plan_is_display_only_and_positive():
    plan = build_spot_plan(100, 2, 95, 108)
    assert plan["stop_reference"] == 97
    assert plan["take_profit_reference"] == 106
    assert plan["is_order"] is False


def test_atr_and_support_resistance():
    frame = pd.DataFrame({
        "high": [10, 11, 12, 13, 14, 15],
        "low": [8, 9, 10, 11, 12, 13],
        "close": [9, 10, 11, 12, 13, 14],
    })
    out = add_atr(frame, period=3)
    assert out["atr"].iloc[-1] > 0
    levels = support_resistance(frame, lookback=5)
    assert levels["support"] == 13
    assert levels["resistance"] == 15


from paper.engine import INITIAL_QUOTE, load_state, process_scan, save_state


def scan_item(signal="WATCH BUY", candle="c1", price=100.0, high=101.0, low=99.0):
    return {
        "symbol": "BTCUSDT",
        "price": price,
        "high": high,
        "low": low,
        "candle_time": candle,
        "signal": signal,
        "trend_4h": "UP",
        "trade_plan": {"stop_reference": 95.0, "take_profit_reference": 110.0},
    }


def test_persistent_engine_buys_once_per_candle_and_restores_state(tmp_path):
    state_path = tmp_path / "state.json"
    state = load_state(state_path)
    first = process_scan(state, [scan_item()], "2026-12-17T12:00:00+00:00")
    assert len(first["state"]["positions"]) == 1
    assert first["state"]["quote_balance"] == 950.0
    assert first["state"]["real_orders_enabled"] is False

    repeated = process_scan(first["state"], [scan_item()], "2026-12-17T12:01:00+00:00")
    assert len(repeated["state"]["trades"]) == 1
    assert len(repeated["state"]["positions"]) == 1

    save_state(state_path, repeated["state"])
    restored = load_state(state_path)
    assert restored["positions"]["BTCUSDT"]["entry_price"] == 100.0
    assert restored["real_orders_enabled"] is False


def test_persistent_engine_uses_stop_first_if_both_levels_hit():
    from pathlib import Path

    state = load_state(Path("nonexistent-paper-test-state.json"))
    opened = process_scan(state, [scan_item()], "2026-12-17T12:00:00+00:00")
    opened_quantity = opened["state"]["positions"]["BTCUSDT"]["quantity"]
    closed = process_scan(
        opened["state"],
        [scan_item(signal="WAIT", candle="c2", price=100.0, high=111.0, low=94.0)],
        "2026-12-17T13:00:00+00:00",
    )
    assert closed["state"]["positions"] == {}
    closed_trade = closed["state"]["trades"][-1]
    assert closed_trade["reason"] == "STOP_LOSS"
    assert closed_trade["side"] == "PAPER_SELL"
    assert closed_trade["trade_id"] == opened["state"]["trades"][0]["trade_id"]
    assert closed_trade["opened_at"] == "2026-12-17T12:00:00+00:00"
    assert closed_trade["closed_at"] == "2026-12-17T13:00:00+00:00"
    assert closed_trade["entry_price"] == pytest.approx(100.0)
    assert closed_trade["exit_price"] == pytest.approx(95.0)
    assert closed_trade["quantity"] == pytest.approx(opened_quantity)
    assert closed_trade["gross_pnl_quote"] == pytest.approx(
        (closed_trade["exit_price"] - closed_trade["entry_price"]) * closed_trade["quantity"]
    )
    assert closed_trade["total_fees_quote"] == pytest.approx(
        closed_trade["entry_fee_quote"] + closed_trade["exit_fee_quote"]
    )
    assert closed_trade["pnl_quote"] == pytest.approx(
        closed_trade["gross_pnl_quote"] - closed_trade["total_fees_quote"]
    )


def test_persistent_engine_never_buys_wait_signal():
    from pathlib import Path

    state = load_state(Path("nonexistent-paper-wait-state.json"))
    result = process_scan(state, [scan_item(signal="WAIT")], "2026-12-17T12:00:00+00:00")
    assert result["state"]["positions"] == {}
    assert result["state"]["trades"] == []
    assert result["state"]["quote_balance"] == INITIAL_QUOTE
    assert result["state"]["realized_pnl"] == 0.0


def test_risk_sizing_records_stop_risk_within_half_percent_equity():
    from pathlib import Path
    from paper.engine import MAX_RISK_PER_TRADE

    state = load_state(Path("nonexistent-risk-sizing-state.json"))
    result = process_scan(state, [scan_item()], "2026-12-17T12:00:00+00:00")
    position = result["state"]["positions"]["BTCUSDT"]
    assert position["planned_stop_risk_quote"] <= position["risk_budget_quote"]
    assert position["risk_budget_quote"] == pytest.approx(1000.0 * MAX_RISK_PER_TRADE)
    assert position["planned_stop_risk_quote"] <= 5.0


def test_paper_engine_caps_open_positions_at_three():
    from pathlib import Path

    state = load_state(Path("nonexistent-position-cap-state.json"))
    state["positions"] = {
        "ETHUSDT": {"entry_price": 100.0, "quantity": 0.1, "cost_quote": 10.0,
                    "stop_price": 90.0, "target_price": 120.0},
        "BNBUSDT": {"entry_price": 100.0, "quantity": 0.1, "cost_quote": 10.0,
                    "stop_price": 90.0, "target_price": 120.0},
        "SOLUSDT": {"entry_price": 100.0, "quantity": 0.1, "cost_quote": 10.0,
                    "stop_price": 90.0, "target_price": 120.0},
    }
    candidate = scan_item()
    candidate["symbol"] = "BTCUSDT"
    result = process_scan(state, [candidate], "2026-12-17T12:00:00+00:00")
    assert "BTCUSDT" not in result["state"]["positions"]
    assert "maximum open positions reached" in result["events"][0]


def test_paper_engine_pauses_after_three_consecutive_losses():
    from pathlib import Path

    state = load_state(Path("nonexistent-loss-streak-state.json"))
    state["trades"] = [
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T08:00:00+00:00"},
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T09:00:00+00:00"},
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T10:00:00+00:00"},
    ]
    result = process_scan(state, [scan_item()], "2026-12-23T11:00:00+00:00")
    assert result["state"]["positions"] == {}
    assert result["state"]["risk_status"]["entries_paused"] is True
    assert "three consecutive losing paper trades" in result["state"]["risk_status"]["pause_reasons"]


def test_consecutive_loss_streak_carries_across_utc_midnight():
    from pathlib import Path

    state = load_state(Path("nonexistent-cross-day-streak-state.json"))
    state["trades"] = [
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T22:00:00+00:00"},
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T23:00:00+00:00"},
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-24T00:10:00+00:00"},
    ]
    result = process_scan(state, [scan_item()], "2026-12-24T01:00:00+00:00")

    assert result["state"]["positions"] == {}
    assert result["state"]["risk_status"]["consecutive_losses"] == 3
    assert result["state"]["risk_status"]["entries_paused"] is True
    assert "three consecutive losing paper trades" in result["state"]["risk_status"]["pause_reasons"]


def test_a_profitable_close_resets_cross_day_consecutive_loss_streak():
    from pathlib import Path

    state = load_state(Path("nonexistent-cross-day-streak-reset-state.json"))
    state["trades"] = [
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T20:00:00+00:00"},
        {"side": "PAPER_SELL", "pnl_quote": -1.0, "closed_at": "2026-12-23T21:00:00+00:00"},
        {"side": "PAPER_SELL", "pnl_quote": 0.5, "closed_at": "2026-12-24T00:10:00+00:00"},
    ]
    result = process_scan(state, [scan_item()], "2026-12-24T01:00:00+00:00")

    assert result["state"]["risk_status"]["consecutive_losses"] == 0
    assert result["state"]["risk_status"]["entries_paused"] is False
    assert len(result["state"]["positions"]) == 1


def test_paper_engine_pauses_after_daily_realized_loss_limit():
    from pathlib import Path

    state = load_state(Path("nonexistent-daily-loss-state.json"))
    state["trades"] = [
        {"side": "PAPER_SELL", "pnl_quote": -20.0, "closed_at": "2026-12-23T08:00:00+00:00"},
    ]
    result = process_scan(state, [scan_item()], "2026-12-23T11:00:00+00:00")
    assert result["state"]["positions"] == {}
    assert result["state"]["risk_status"]["entries_paused"] is True
    assert "daily realized loss limit reached" in result["state"]["risk_status"]["pause_reasons"]


def test_paper_engine_resets_daily_loss_reference_on_new_utc_day():
    from pathlib import Path

    state = load_state(Path("nonexistent-daily-reset-state.json"))
    state["trades"] = [
        {"side": "PAPER_SELL", "pnl_quote": -20.0, "closed_at": "2026-12-22T08:00:00+00:00"},
    ]
    result = process_scan(state, [scan_item()], "2026-12-23T11:00:00+00:00")
    assert result["state"]["risk_status"]["entries_paused"] is False
    assert len(result["state"]["positions"]) == 1


def test_new_utc_day_start_equity_uses_current_marks_for_open_positions():
    from pathlib import Path

    state = load_state(Path("nonexistent-marked-equity-reset-state.json"))
    state["quote_balance"] = 900.0
    state["equity"] = 1000.0  # previous scan's mark
    state["positions"] = {
        "ETHUSDT": {
            "entry_price": 100.0,
            "quantity": 1.0,
            "cost_quote": 100.0,
            "stop_price": 90.0,
            "target_price": 150.0,
            "opened_at": "2026-12-22T23:00:00+00:00",
        }
    }
    item = scan_item(signal="WAIT", candle="new-day-candle", price=120.0, high=121.0, low=119.0)
    item["symbol"] = "ETHUSDT"
    item["trade_plan"] = None

    result = process_scan(state, [item], "2026-12-23T00:01:00+00:00")

    assert result["state"]["risk_day_start_equity"] == pytest.approx(1020.0)
    assert result["state"]["risk_status"]["daily_loss_limit_quote"] == pytest.approx(20.4)



@pytest.mark.parametrize(
    "changes",
    [
        {"price": 0.0},
        {"price": -1.0},
        {"price": float("nan")},
        {"price": float("inf")},
        {"high": 98.0},
        {"low": 102.0},
        {"high": float("nan")},
        {"low": 0.0},
    ],
)
def test_invalid_market_candle_is_rejected_without_mutating_paper_state(changes):
    from copy import deepcopy
    from pathlib import Path

    state = load_state(Path("nonexistent-invalid-market-data-state.json"))
    before = deepcopy(state)
    item = scan_item()
    item.update(changes)

    with pytest.raises(ValueError):
        process_scan(state, [item], "2026-12-26T08:00:00+00:00")

    assert state == before


def test_duplicate_symbols_in_one_scan_are_rejected_atomically():
    from copy import deepcopy
    from pathlib import Path

    state = load_state(Path("nonexistent-duplicate-symbol-state.json"))
    before = deepcopy(state)
    with pytest.raises(ValueError, match="duplicate symbol"):
        process_scan(
            state,
            [scan_item(candle="c1"), scan_item(candle="c2")],
            "2026-12-26T08:00:00+00:00",
        )
    assert state == before


def test_invalid_scan_timestamp_is_rejected_before_state_changes():
    from copy import deepcopy
    from pathlib import Path

    state = load_state(Path("nonexistent-invalid-timestamp-state.json"))
    before = deepcopy(state)
    with pytest.raises(ValueError, match="ISO-8601"):
        process_scan(state, [scan_item()], "not-a-date")
    assert state == before
