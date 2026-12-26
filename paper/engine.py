"""Persistent paper-only portfolio engine. It has no exchange order capability."""
from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from pathlib import Path

FEE_RATE = 0.001
INITIAL_QUOTE = 1000.0
TRADE_ALLOCATION = 0.05  # Hard cap: 5% of initial virtual balance per position
MAX_RISK_PER_TRADE = 0.005  # Planned stop risk capped at 0.5% of current equity
MAX_OPEN_POSITIONS = 3
MAX_DAILY_REALIZED_LOSS = 0.02  # Pause entries after 2% of UTC-day starting equity
MAX_CONSECUTIVE_LOSSES = 3
STATE_VERSION = 1


def load_state(path: Path) -> dict:
    if path.exists():
        state = json.loads(path.read_text(encoding="utf-8"))
        if state.get("version") != STATE_VERSION:
            raise ValueError("Unsupported paper state version; preserve the file and inspect it.")
        # Backfill fields when opening state files created by earlier versions.
        state.setdefault("mode", "PAPER ONLY")
        state.setdefault("real_orders_enabled", False)
        state.setdefault("initial_quote_balance", INITIAL_QUOTE)
        state.setdefault("quote_balance", INITIAL_QUOTE)
        state.setdefault("positions", {})
        state.setdefault("trades", [])
        state.setdefault("last_processed", {})
        state.setdefault("realized_pnl", 0.0)
        state.setdefault("unrealized_pnl", 0.0)
        state.setdefault("equity", state["quote_balance"])
        state.setdefault("risk_day_utc", None)
        state.setdefault("risk_day_start_equity", state["equity"])
        return state
    return {
        "version": STATE_VERSION,
        "mode": "PAPER ONLY",
        "real_orders_enabled": False,
        "initial_quote_balance": INITIAL_QUOTE,
        "quote_balance": INITIAL_QUOTE,
        "positions": {},
        "trades": [],
        "last_processed": {},
        "equity": INITIAL_QUOTE,
        "realized_pnl": 0.0,
        "unrealized_pnl": 0.0,
        "risk_day_utc": None,
        "risk_day_start_equity": INITIAL_QUOTE,
    }


def _risk_status(state: dict, timestamp: str) -> dict:
    """Calculate entry pauses from closed paper trades in the current UTC day."""
    now = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    day = now.astimezone(timezone.utc).date().isoformat()
    if state.get("risk_day_utc") != day:
        state["risk_day_utc"] = day
        state["risk_day_start_equity"] = float(state.get("equity", state["quote_balance"]))
    todays_exits = [
        trade for trade in state.get("trades", [])
        if trade.get("side") == "PAPER_SELL"
        and str(trade.get("closed_at", "")).startswith(day)
    ]
    daily_realized = sum(float(trade.get("pnl_quote", 0.0)) for trade in todays_exits)
    consecutive_losses = 0
    # A losing streak must carry across UTC midnight. Only the daily P/L
    # limit resets each day; a profitable close breaks the streak.
    all_exits = sorted(
        (
            trade for trade in state.get("trades", [])
            if trade.get("side") == "PAPER_SELL" and trade.get("closed_at")
        ),
        key=lambda trade: str(trade.get("closed_at", "")),
    )
    for trade in reversed(all_exits):
        if float(trade.get("pnl_quote", 0.0)) < 0:
            consecutive_losses += 1
        else:
            break
    daily_limit = float(state["risk_day_start_equity"]) * MAX_DAILY_REALIZED_LOSS
    reasons = []
    if daily_realized <= -daily_limit:
        reasons.append("daily realized loss limit reached")
    if consecutive_losses >= MAX_CONSECUTIVE_LOSSES:
        reasons.append("three consecutive losing paper trades")
    return {
        "utc_day": day,
        "daily_realized_pnl": round(daily_realized, 8),
        "daily_loss_limit_quote": round(daily_limit, 8),
        "consecutive_losses": consecutive_losses,
        "entries_paused": bool(reasons),
        "pause_reasons": reasons,
    }


def mark_to_market(state: dict, prices: dict[str, float]) -> float:
    equity = float(state["quote_balance"])
    for symbol, position in state["positions"].items():
        equity += float(position["quantity"]) * float(prices.get(symbol, position["entry_price"]))
    return round(equity, 8)


def _validate_scan_results(results: list[dict], timestamp: str) -> None:
    """Reject malformed market data before any portfolio state is mutated."""
    if not isinstance(results, list):
        raise ValueError("scan results must be a list")
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("scan timestamp must be a valid ISO-8601 timestamp") from exc

    seen_symbols = set()
    for index, item in enumerate(results):
        if not isinstance(item, dict):
            raise ValueError(f"scan result {index} must be an object")
        symbol = item.get("symbol")
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError(f"scan result {index} has an invalid symbol")
        if symbol in seen_symbols:
            raise ValueError(f"duplicate symbol in scan results: {symbol}")
        seen_symbols.add(symbol)

        values = {}
        for field in ("price", "high", "low"):
            try:
                value = float(item[field])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{symbol}: {field} must be a finite positive number") from exc
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{symbol}: {field} must be a finite positive number")
            values[field] = value

        if values["high"] < values["low"]:
            raise ValueError(f"{symbol}: candle high is below candle low")
        if not values["low"] <= values["price"] <= values["high"]:
            raise ValueError(f"{symbol}: price must lie within candle low/high")


def process_scan(state: dict, results: list[dict], timestamp: str | None = None) -> dict:
    """Process each hourly candle once; reject invalid scans before changing state."""
    timestamp = timestamp or datetime.now(timezone.utc).isoformat()
    _validate_scan_results(results, timestamp)
    events = []
    # Establish a new UTC day's opening equity using current marks, not the
    # previous scan's potentially stale mark-to-market value.
    opening_prices = {item["symbol"]: float(item["price"]) for item in results}
    state["equity"] = mark_to_market(state, opening_prices)
    _risk_status(state, timestamp)
    for item in results:
        symbol = item["symbol"]
        price = float(item["price"])
        high = float(item.get("high", price))
        low = float(item.get("low", price))
        candle_id = str(item.get("candle_time", timestamp))
        if state["last_processed"].get(symbol) == candle_id:
            continue
        state["last_processed"][symbol] = candle_id

        position = state["positions"].get(symbol)
        if position:
            stop, target = float(position["stop_price"]), float(position["target_price"])
            exit_reason = None
            exit_price = None
            if low <= stop:
                exit_reason, exit_price = "STOP_LOSS", stop
            elif high >= target:
                exit_reason, exit_price = "TAKE_PROFIT", target
            elif item.get("signal") == "WAIT" and item.get("trend_4h") == "DOWN":
                exit_reason, exit_price = "TREND_EXIT", price
            if exit_reason:
                gross = float(position["quantity"]) * exit_price
                fee = gross * FEE_RATE
                proceeds = gross - fee
                state["quote_balance"] += proceeds
                pnl = proceeds - float(position["cost_quote"])
                entry_price = float(position["entry_price"])
                quantity = float(position["quantity"])
                entry_notional = entry_price * quantity
                entry_fee = max(0.0, float(position["cost_quote"]) - entry_notional)
                gross_pnl = (exit_price - entry_price) * quantity
                total_fees = entry_fee + fee
                trade_id = position.get("trade_id") or uuid.uuid4().hex
                state["trades"].append({
                    "trade_id": trade_id,
                    "symbol": symbol,
                    "side": "PAPER_SELL",
                    "reason": exit_reason,
                    "entry_price": entry_price,
                    "exit_price": exit_price,
                    "price": exit_price,
                    "quantity": round(quantity, 12),
                    "entry_notional_quote": round(entry_notional, 8),
                    "gross_pnl_quote": round(gross_pnl, 8),
                    "entry_fee_quote": round(entry_fee, 8),
                    "exit_fee_quote": round(fee, 8),
                    "fee_quote": round(fee, 8),  # legacy dashboard/report compatibility
                    "total_fees_quote": round(total_fees, 8),
                    "pnl_quote": round(pnl, 8),
                    "opened_at": position.get("opened_at"),
                    "closed_at": timestamp,
                })
                del state["positions"][symbol]
                events.append(f"{symbol}: simulated exit ({exit_reason}), P/L {pnl:.4f} USDT")
            continue

        if item.get("signal") != "WATCH BUY" or not item.get("trade_plan"):
            continue
        risk_status = _risk_status(state, timestamp)
        if risk_status["entries_paused"]:
            events.append("{}: paper entry paused; {}".format(symbol, ", ".join(risk_status["pause_reasons"])))
            continue
        if len(state["positions"]) >= MAX_OPEN_POSITIONS:
            events.append(f"{symbol}: paper entry skipped; maximum open positions reached")
            continue
        plan = item["trade_plan"]
        stop_price = float(plan["stop_reference"])
        target_price = float(plan["take_profit_reference"])
        if stop_price <= 0 or stop_price >= price or target_price <= price:
            events.append(f"{symbol}: paper entry skipped; invalid stop/target references")
            continue

        equity_before_entry = mark_to_market(state, {
            x["symbol"]: float(x["price"]) for x in results
        })
        risk_budget = equity_before_entry * MAX_RISK_PER_TRADE
        stop_distance_pct = (price - stop_price) / price
        if stop_distance_pct <= 0:
            continue
        risk_limited_notional = risk_budget / stop_distance_pct
        allocation_cap = float(state["initial_quote_balance"]) * TRADE_ALLOCATION
        allocation = min(allocation_cap, float(state["quote_balance"]), risk_limited_notional)
        if allocation <= 0:
            continue
        fee = allocation * FEE_RATE
        quantity = (allocation - fee) / price
        planned_stop_risk = quantity * (price - stop_price) + fee
        if planned_stop_risk > risk_budget + 1e-8:
            events.append(f"{symbol}: paper entry skipped; planned risk exceeds risk budget")
            continue
        state["quote_balance"] -= allocation
        trade_id = uuid.uuid4().hex
        state["positions"][symbol] = {
            "trade_id": trade_id,
            "entry_price": price,
            "quantity": quantity,
            "cost_quote": allocation,
            "stop_price": stop_price,
            "target_price": target_price,
            "risk_budget_quote": round(risk_budget, 8),
            "planned_stop_risk_quote": round(planned_stop_risk, 8),
            "opened_at": timestamp,
        }
        state["trades"].append({
            "trade_id": trade_id,
            "symbol": symbol,
            "side": "PAPER_BUY",
            "price": price,
            "entry_price": price,
            "quantity": round(quantity, 12),
            "cost_quote": round(allocation, 8),
            "entry_notional_quote": round(quantity * price, 8),
            "entry_fee_quote": round(fee, 8),
            "fee_quote": round(fee, 8),
            "opened_at": timestamp,
        })
        events.append(f"{symbol}: simulated buy at {price:.8g} USDT; no real order sent")

    prices = {x["symbol"]: float(x["price"]) for x in results}
    state["updated_at"] = timestamp
    state["equity"] = mark_to_market(state, prices)
    state["realized_pnl"] = round(
        sum(float(t.get("pnl_quote", 0)) for t in state["trades"] if t["side"] == "PAPER_SELL"),
        8,
    )
    state["unrealized_pnl"] = round(
        state["equity"] - float(state["initial_quote_balance"]) - state["realized_pnl"],
        8,
    )
    state["mode"] = "PAPER ONLY"
    state["real_orders_enabled"] = False
    state["risk_status"] = _risk_status(state, timestamp)
    return {"state": state, "events": events}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)
