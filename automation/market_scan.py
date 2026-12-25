"""Scheduled Binance Spot market scanner.

Public market data only. This module never authenticates or submits orders.
The analysis is deterministic indicator logic, not an external LLM.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
import time
from pathlib import Path

import pandas as pd

from exchange.public_client import BinancePublicClient
from strategy.indicators import add_indicators, classify_signal
from strategy.levels import add_atr, support_resistance
from risk.trade_plan import build_spot_plan
from paper.engine import load_state, process_scan, save_state
from strategy.decision import score_setup

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")
SIGNAL_EVALUATION_MAX_LAG_MS = 15 * 60 * 1000


def keep_closed_candles(frame: pd.DataFrame, server_time_ms: int) -> pd.DataFrame:
    """Drop the currently-forming candle using Binance close timestamps."""
    if "close_time" not in frame.columns:
        raise ValueError("Kline data is missing close_time; refusing to analyse an unverified candle.")
    close_times = pd.to_numeric(frame["close_time"], errors="coerce")
    closed = frame.loc[close_times < int(server_time_ms)].copy()
    if closed.empty:
        raise RuntimeError("No fully closed candles are available yet.")
    return closed



def evaluate_signal_history(
    signals: list[dict], results: list[dict], observed_at: str
) -> None:
    """Evaluate WATCH BUY observations at the first scan observed at/after 1h/4h.

    Horizons are measured from recorded_at (the actual scan observation time),
    never from candle_time (the candle's opening timestamp). This prevents a
    newly generated signal from being evaluated prematurely just because its
    source hourly candle opened an hour earlier.
    A result is accepted only when the first scan arrives within 15 minutes
    after its target horizon. Later scans are marked MISSED_WINDOW and excluded
    from performance statistics instead of mislabeling a late price as a 1h/4h result.
    Returns are illustrative price changes, not a probability of future profit.
    """
    current = {item["symbol"]: item for item in results}
    try:
        observed_ms = int(datetime.fromisoformat(observed_at.replace("Z", "+00:00")).timestamp() * 1000)
    except (TypeError, ValueError, OverflowError):
        return
    for signal in signals:
        # Historical records present during the v2 migration are excluded:
        # their original target-horizon observation was not captured reliably.
        if signal.get("evaluation_excluded"):
            continue
        item = current.get(signal.get("symbol"))
        if not item or signal.get("signal") != "WATCH BUY":
            continue
        try:
            origin_ms = int(datetime.fromisoformat(signal["recorded_at"].replace("Z", "+00:00")).timestamp() * 1000)
            entry = float(signal["price"])
            mark = float(item["price"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if entry <= 0 or observed_ms < origin_ms or mark <= 0:
            continue
        current_ms = observed_ms
        elapsed = current_ms - origin_ms
        for label, horizon_ms in (("1h", 3_600_000), ("4h", 14_400_000)):
            key = f"evaluation_{label}"
            if key in signal or elapsed < horizon_ms:
                continue
            lag_ms = elapsed - horizon_ms
            if lag_ms > SIGNAL_EVALUATION_MAX_LAG_MS:
                signal[key] = {
                    "status": "MISSED_WINDOW",
                    "mark_observed_at": observed_at,
                    "elapsed_minutes": round(elapsed / 60_000.0, 2),
                    "evaluation_lag_minutes": round(lag_ms / 60_000.0, 2),
                    "max_allowed_lag_minutes": SIGNAL_EVALUATION_MAX_LAG_MS / 60_000.0,
                    "method": "target horizon missed; late price excluded from performance statistics",
                }
                continue
            change = (mark / entry - 1.0) * 100.0
            outcome = "UP" if change > 0 else "DOWN" if change < 0 else "FLAT"
            # Conservative illustrative round-trip costs: 0.10% fee and
            # 0.05% adverse slippage on both entry and exit. This is a
            # forward signal diagnostic, not a fill-level execution simulation.
            net_factor = (
                mark * (1.0 - 0.0005) * (1.0 - 0.001)
                / (entry * (1.0 + 0.0005))
            ) * (1.0 - 0.001)
            net_change = (net_factor - 1.0) * 100.0
            net_outcome = "UP" if net_change > 0 else "DOWN" if net_change < 0 else "FLAT"
            signal[key] = {
                "status": "EVALUATED",
                "mark_price": mark,
                "mark_candle_time": str(item["candle_time"]),
                "mark_observed_at": observed_at,
                "elapsed_minutes": round(elapsed / 60_000.0, 2),
                "evaluation_lag_minutes": round((elapsed - horizon_ms) / 60_000.0, 2),
                "method": "first observed scan at or after target horizon",
                "return_pct": round(change, 6),
                "outcome": outcome,
                "net_return_pct": round(net_change, 6),
                "net_outcome": net_outcome,
                "fee_rate_per_side": 0.001,
                "adverse_slippage_rate_per_side": 0.0005,
            }


def summarize_signal_performance(signals: list[dict]) -> dict:
    summary = {}
    for label in ("1h", "4h"):
        evaluated = [
            signal[f"evaluation_{label}"]
            for signal in signals
            if signal.get("signal") == "WATCH BUY"
            and signal.get(f"evaluation_{label}", {}).get("status") == "EVALUATED"
        ]
        up = sum(item["outcome"] == "UP" for item in evaluated)
        down = sum(item["outcome"] == "DOWN" for item in evaluated)
        flat = sum(item["outcome"] == "FLAT" for item in evaluated)
        count = len(evaluated)
        missed_window = sum(
            signal.get(f"evaluation_{label}", {}).get("status") == "MISSED_WINDOW"
            for signal in signals if signal.get("signal") == "WATCH BUY"
        )
        net_evaluated = [item for item in evaluated if item.get("net_return_pct") is not None]
        net_up = sum(item.get("net_outcome") == "UP" for item in net_evaluated)
        net_count = len(net_evaluated)
        summary[label] = {
            "evaluated": count,
            "missed_window": missed_window,
            "up": up,
            "down": down,
            "flat": flat,
            "positive_rate_pct": round(up / count * 100.0, 2) if count else None,
            "average_return_pct": round(sum(item["return_pct"] for item in evaluated) / count, 6) if count else None,
            "net_evaluated": net_count,
            "net_up": net_up,
            "net_down": sum(item.get("net_outcome") == "DOWN" for item in net_evaluated),
            "net_positive_rate_pct": round(net_up / net_count * 100.0, 2) if net_count else None,
            "average_net_return_pct": round(sum(item["net_return_pct"] for item in net_evaluated) / net_count, 6) if net_count else None,
            "net_cost_assumption": "0.10% fee + 0.05% adverse slippage per side",
            "method": "raw close-to-close price change plus separate illustrative cost-adjusted estimate",
        }
    return summary


def update_history(history_path: Path, timestamp: str, portfolio: dict, results: list[dict]) -> dict:
    """Persist bounded equity snapshots and one signal record per closed hourly candle."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    if history_path.exists():
        history = json.loads(history_path.read_text(encoding="utf-8"))
    else:
        history = {"equity": [], "signals": []}

    # Versions 1 and 2 may contain outcomes from the old timing rule or pre-exclusion
    # migration. Exclude those legacy records from new statistics exactly once.
    if history.get("signal_evaluation_version") != 3:
        for signal in history.setdefault("signals", []):
            signal.pop("evaluation_1h", None)
            signal.pop("evaluation_4h", None)
            signal["evaluation_excluded"] = True
        history["signal_evaluation_version"] = 3

    equity_point = {
        "timestamp": timestamp,
        "equity": float(portfolio["equity"]),
        "quote_balance": float(portfolio["quote_balance"]),
        "realized_pnl": float(portfolio["realized_pnl"]),
        "unrealized_pnl": float(portfolio.get("unrealized_pnl", 0.0)),
        "open_positions": int(portfolio["open_positions"]),
    }
    equity = history.setdefault("equity", [])
    if not equity or equity[-1].get("timestamp") != timestamp:
        equity.append(equity_point)
    history["equity"] = equity[-1000:]

    signals = history.setdefault("signals", [])
    evaluate_signal_history(signals, results, timestamp)
    seen = {(item.get("symbol"), str(item.get("candle_time"))) for item in signals}
    for result in results:
        key = (result["symbol"], str(result.get("candle_time", timestamp)))
        if key in seen:
            continue
        signals.append({
            "symbol": result["symbol"],
            "candle_time": key[1],
            "recorded_at": timestamp,
            "signal": result["signal"],
            "price": float(result["price"]),
            "alignment_score": int(result.get("decision", {}).get("alignment_score", 0)),
        })
        seen.add(key)
    history["signals"] = signals[-1000:]
    history_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    return history

def summarize_paper_performance(trades: list[dict], equity_history: list[dict]) -> dict:
    """Summarize closed paper trades, recorded fees, and sampled equity drawdown."""
    closed = [
        trade for trade in trades
        if trade.get("side") == "PAPER_SELL" and trade.get("pnl_quote") is not None
    ]
    pnls = [float(trade["pnl_quote"]) for trade in closed]
    wins = [value for value in pnls if value > 0]
    losses = [value for value in pnls if value < 0]
    gross_wins = sum(wins)
    gross_losses = abs(sum(losses))
    equity_values = [
        float(point["equity"])
        for point in equity_history
        if point.get("equity") is not None and float(point["equity"]) > 0
    ]
    peak = 0.0
    max_drawdown = 0.0
    for value in equity_values:
        peak = max(peak, value)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - value) / peak * 100.0)

    total_fees = sum(float(trade.get("fee_quote", 0.0)) for trade in trades)
    return {
        "closed_trades": len(closed),
        "winning_trades": len(wins),
        "losing_trades": len(losses),
        "breakeven_trades": len(closed) - len(wins) - len(losses),
        "win_rate_pct": round(len(wins) / len(closed) * 100.0, 2) if closed else None,
        "gross_profit_quote": round(gross_wins, 8),
        "gross_loss_quote": round(gross_losses, 8),
        "profit_factor": round(gross_wins / gross_losses, 4) if gross_losses > 0 else None,
        "net_realized_pnl_quote": round(sum(pnls), 8),
        "total_recorded_fees_quote": round(total_fees, 8),
        "max_sampled_drawdown_pct": round(max_drawdown, 4),
        "drawdown_method": "peak-to-trough from sampled virtual equity history",
        "profit_factor_note": "null means no losing closed trades yet or no closed trades",
    }


def summarize_scan_health(results: list[dict], errors: list[dict]) -> dict:
    """Require the exact configured symbol set, not merely the expected count."""
    expected = set(SYMBOLS)
    scanned = sorted({item.get("symbol") for item in results if item.get("symbol")})
    failed = sorted({item.get("symbol") for item in errors if item.get("symbol")})
    scanned_set = set(scanned)
    missing = sorted(expected - scanned_set)
    unexpected = sorted(scanned_set - expected)
    if scanned_set == expected and not failed:
        status = "HEALTHY"
    elif scanned:
        status = "PARTIAL"
    else:
        status = "FAILED"
    return {
        "status": status,
        "symbols_expected": len(expected),
        "symbols_scanned": len(scanned),
        "scanned_symbols": scanned,
        "missing_symbols": missing,
        "unexpected_symbols": unexpected,
        "failed_symbols": failed,
    }



def process_paper_scan_safely(
    state: dict,
    results: list[dict],
    errors: list[dict],
    timestamp: str,
) -> dict:
    """Do not advance paper positions or risk state on an incomplete market scan."""
    health = summarize_scan_health(results, errors)
    if health["status"] != "HEALTHY":
        return {
            "state": state,
            "events": [
                "Paper engine paused: scan incomplete "
                f"({health['symbols_scanned']}/{health['symbols_expected']} symbols); "
                "portfolio state was left unchanged."
            ],
            "skipped": True,
            "scan_health": health,
        }
    processed = process_scan(state, results, timestamp)
    return {**processed, "skipped": False, "scan_health": health}


def analyse_symbol(client: BinancePublicClient, symbol: str) -> dict:
    # Use Binance server time, not the runner clock, to avoid timezone/clock drift.
    server_time_ms = client.server_time()
    fifteen = keep_closed_candles(
        pd.DataFrame(client.klines(symbol, interval="15m", limit=200)), server_time_ms
    )
    hourly = keep_closed_candles(
        pd.DataFrame(client.klines(symbol, interval="1h", limit=200)), server_time_ms
    )
    four_hour = keep_closed_candles(
        pd.DataFrame(client.klines(symbol, interval="4h", limit=200)), server_time_ms
    )
    if min(len(fifteen), len(hourly), len(four_hour)) < 40:
        raise RuntimeError(f"Not enough candles returned for {symbol}")

    ind15 = add_indicators(fifteen)
    ind1 = add_atr(add_indicators(hourly))
    ind4 = add_indicators(four_hour)
    row15, row1, row4 = ind15.iloc[-1], ind1.iloc[-1], ind4.iloc[-1]
    levels = support_resistance(hourly, lookback=50)
    plan = None
    if pd.notna(row1["atr"]) and float(row1["atr"]) > 0:
        plan = build_spot_plan(
            entry=float(hourly.iloc[-1]["close"]),
            atr=float(row1["atr"]),
            support=levels["support"],
            resistance=levels["resistance"],
        )

    up15 = bool(row15["ema_fast"] > row15["ema_slow"])
    up4 = bool(row4["ema_fast"] > row4["ema_slow"])
    down4 = bool(row4["ema_fast"] < row4["ema_slow"])
    raw_signal = classify_signal(ind1)

    trend15 = "UP" if up15 else "DOWN" if row15["ema_fast"] < row15["ema_slow"] else "FLAT"
    trend4 = "UP" if up4 else "DOWN" if down4 else "FLAT"
    decision = score_setup(trend15, trend4, float(row1["rsi"]))

    if raw_signal == "WATCH LONG" and up15 and up4:
        signal = "WATCH BUY"
        reason = "1h momentum is positive and both 15m and 4h EMA trends confirm."
    elif raw_signal == "WATCH SHORT" or down4:
        signal = "WAIT"
        reason = "Trend conditions are not suitable for a Spot buy watchlist."
    else:
        signal = "WAIT"
        reason = "The multi-timeframe conditions are not aligned."

    return {
        "symbol": symbol,
        "price": float(hourly.iloc[-1]["close"]),
        "high": float(hourly.iloc[-1]["high"]),
        "low": float(hourly.iloc[-1]["low"]),
        "candle_time": str(hourly.iloc[-1].get("open_time", hourly.index[-1])),
        "rsi_1h": round(float(row1["rsi"]), 2),
        "trend_15m": trend15,
        "trend_4h": trend4,
        "decision": decision,
        "support": levels["support"],
        "resistance": levels["resistance"],
        "trade_plan": plan,
        "signal": signal,
        "reason": reason,
    }


def run_scan(output_dir: Path, paper_state_path: Path = Path('paper/state.json')) -> list[dict]:
    scan_started = time.perf_counter()
    client = BinancePublicClient(timeout=15)
    results, errors = [], []
    for symbol in SYMBOLS:
        try:
            results.append(analyse_symbol(client, symbol))
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc)})

    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    scan_duration_ms = round((time.perf_counter() - scan_started) * 1000, 2)
    payload = {
        "generated_at_utc": generated_at,
        "scan_duration_ms": scan_duration_ms,
        "mode": "PAPER / READ-ONLY",
        "orders_enabled": False,
        "analysis_type": "deterministic EMA/RSI/ATR plus explainable alignment scoring; no external LLM",
        "results": results,
        "errors": errors,
        "scan_health": summarize_scan_health(results, errors),
    }
    paper_state = load_state(paper_state_path)
    paper_result = process_paper_scan_safely(paper_state, results, errors, generated_at)
    save_state(paper_state_path, paper_result["state"])
    payload["paper_portfolio"] = {
        "equity": paper_result["state"]["equity"],
        "quote_balance": paper_result["state"]["quote_balance"],
        "open_positions": len(paper_result["state"]["positions"]),
        "closed_trades": sum(1 for trade in paper_result["state"]["trades"] if trade["side"] == "PAPER_SELL"),
        "realized_pnl": paper_result["state"]["realized_pnl"],
        "events": paper_result["events"],
    }
    payload["paper_risk_status"] = paper_result["state"].get("risk_status", {})
    payload["open_positions_detail"] = [
        {
            "symbol": symbol,
            "entry_price": position["entry_price"],
            "quantity": position["quantity"],
            "stop_price": position["stop_price"],
            "target_price": position["target_price"],
            "opened_at": position["opened_at"],
        }
        for symbol, position in paper_result["state"]["positions"].items()
    ]
    payload["recent_trades"] = paper_result["state"]["trades"][-10:]
    history = update_history(
        output_dir / "history.json",
        generated_at,
        {
            **payload["paper_portfolio"],
            "unrealized_pnl": paper_result["state"]["unrealized_pnl"],
        },
        results,
    )
    payload["equity_history"] = history["equity"][-200:]
    payload["signal_history"] = history["signals"][-100:]
    payload["signal_performance"] = summarize_signal_performance(history["signals"])
    payload["paper_performance"] = summarize_paper_performance(
        paper_result["state"]["trades"], history["equity"]
    )
    (output_dir / "latest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# Binance Spot Market Scan", "",
        f"- Generated (UTC): {generated_at}",
        "- Mode: **PAPER / READ-ONLY**",
        "- Real orders: **DISABLED**",
        "- Analysis: EMA 7/25 + RSI 14; 15m/1h/4h trend check; ATR risk references.",
        "- Levels and signals are educational estimates, not trade recommendations.",
        "",
        "| Pair | Price (USDT) | RSI 1h | 15m | 4h | Alignment | Result |",
        "|---|---:|---:|---|---|---:|---|",
    ]
    for item in results:
        lines.append(
            f"| {item['symbol']} | {item['price']:.8g} | {item['rsi_1h']:.2f} | "
            f"{item['trend_15m']} | {item['trend_4h']} | {item['decision']['alignment_score']}/100 | {item['signal']} |"
        )
    if errors:
        lines.extend(["", "## Data errors", ""])
        lines.extend(f"- {item['symbol']}: {item['error']}" for item in errors)
    lines.extend(["", "## Paper portfolio (virtual funds only)", ""])
    lines.append(f"- Virtual equity: {paper_result['state']['equity']:.4f} USDT")
    lines.append(f"- Available USDT: {paper_result['state']['quote_balance']:.4f}")
    lines.append(f"- Open positions: {len(paper_result['state']['positions'])}")
    lines.append(f"- Realized P/L: {paper_result['state']['realized_pnl']:.4f} USDT")
    lines.append("- Real Binance orders: **DISABLED**")
    lines.extend(f"- {event}" for event in paper_result["events"])
    lines.extend(["", "## Explainable decision notes", ""])
    for item in results:
        decision = item["decision"]
        lines.append(
            f"- **{item['symbol']}** — {decision['summary']} "
            f"Score {decision['alignment_score']}/100 ({decision['assessment']})."
        )
        for warning in decision["warnings"]:
            lines.append(f"  - Risk flag: {warning}")
    lines.extend(["", "## Signal notes", ""])
    lines.extend(f"- **{item['symbol']}** — {item['reason']}" for item in results)
    lines.extend(["", "## Illustrative risk plans (not orders)", ""])
    for item in results:
        plan = item.get("trade_plan")
        if plan:
            lines.append(
                f"- **{item['symbol']}**: entry ref {plan['entry_reference']}, "
                f"stop ref {plan['stop_reference']}, target ref {plan['take_profit_reference']}; "
                f"support {plan['support']}, resistance {plan['resistance']}."
            )
    (output_dir / "latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if errors:
        print(f"Data errors for {len(errors)} pair(s); details saved in reports.")
    if not results:
        print("No pairs returned usable market data. Diagnostic reports were preserved.")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only Binance Spot market scan")
    parser.add_argument("--out", default="reports", help="Output directory")
    args = parser.parse_args()
    results = run_scan(Path(args.out))
    print(f"Scan complete: {len(results)} pairs. PAPER / READ-ONLY; no orders submitted.")
    for item in results:
        print(f"{item['symbol']}: {item['signal']} | {item['price']:.8g} USDT")


if __name__ == "__main__":
    main()

# Trigger a fresh scheduled-style scan after dashboard freshness diagnostics.
