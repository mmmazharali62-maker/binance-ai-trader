import json

from paper.engine import load_state, process_scan, save_state


def sample(signal="WATCH BUY", price=100, high=101, low=99, candle="c1"):
    return {
        "symbol": "BTCUSDT", "price": price, "high": high, "low": low,
        "candle_time": candle, "signal": signal, "trend_4h": "UP",
        "trade_plan": {
            "entry_reference": price, "stop_reference": price * 0.97,
            "take_profit_reference": price * 1.06,
        },
    }


def test_state_persists_and_opens_only_paper_position(tmp_path):
    path = tmp_path / "paper" / "state.json"
    state = load_state(path)
    result = process_scan(state, [sample()])
    save_state(path, result["state"])
    restored = load_state(path)
    assert restored["real_orders_enabled"] is False
    assert "BTCUSDT" in restored["positions"]
    assert restored["quote_balance"] < 1000
    assert len(restored["trades"]) == 1


def test_position_closes_at_stop_loss(tmp_path):
    state = load_state(tmp_path / "state.json")
    state = process_scan(state, [sample(candle="c1")])["state"]
    exited = process_scan(state, [sample(signal="WAIT", price=96, low=96, high=97, candle="c2")])
    assert "BTCUSDT" not in exited["state"]["positions"]
    assert exited["state"]["trades"][-1]["reason"] == "STOP_LOSS"
    assert exited["state"]["trades"][-1]["side"] == "PAPER_SELL"


def test_duplicate_candle_does_not_duplicate_trade():
    state = load_state(__import__("pathlib").Path("/tmp/nonexistent-paper-state.json"))
    first = process_scan(state, [sample(candle="same")])["state"]
    second = process_scan(first, [sample(candle="same")])["state"]
    assert len(second["trades"]) == 1



def test_new_wallet_initializes_pnl_and_equity_fields(tmp_path):
    state = load_state(tmp_path / "new-state.json")
    assert state["equity"] == 1000
    assert state["realized_pnl"] == 0
    assert state["unrealized_pnl"] == 0
    assert state["real_orders_enabled"] is False


def test_older_wallet_state_is_backfilled(tmp_path):
    path = tmp_path / "older-state.json"
    path.write_text(json.dumps({
        "version": 1,
        "quote_balance": 875.0,
        "initial_quote_balance": 1000.0,
        "positions": {},
        "trades": [],
        "last_processed": {},
    }), encoding="utf-8")
    state = load_state(path)
    assert state["realized_pnl"] == 0
    assert state["unrealized_pnl"] == 0
    assert state["equity"] == 875.0
    assert state["real_orders_enabled"] is False
