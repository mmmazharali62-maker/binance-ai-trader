"""Scheduled Binance Spot market scanner.

Public market data only. This module never authenticates or submits orders.
The current analysis is deterministic indicator logic, not an external LLM.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from exchange.public_client import BinancePublicClient
from strategy.indicators import add_indicators, classify_signal

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")


def analyse_symbol(client: BinancePublicClient, symbol: str) -> dict:
    hourly = pd.DataFrame(client.klines(symbol, interval="1h", limit=200))
    four_hour = pd.DataFrame(client.klines(symbol, interval="4h", limit=200))
    if len(hourly) < 40 or len(four_hour) < 40:
        raise RuntimeError(f"Not enough candles returned for {symbol}")

    h1 = add_indicators(hourly).iloc[-1]
    h4 = add_indicators(four_hour).iloc[-1]
    raw_signal = classify_signal(add_indicators(hourly))
    higher_timeframe_up = bool(h4["ema_fast"] > h4["ema_slow"])
    higher_timeframe_down = bool(h4["ema_fast"] < h4["ema_slow"])

    # Spot-only watchlist: never generate short-selling instructions.
    if raw_signal == "WATCH LONG" and higher_timeframe_up:
        signal = "WATCH BUY"
        reason = "1h momentum is positive and 4h EMA trend confirms."
    elif raw_signal == "WATCH SHORT" or higher_timeframe_down:
        signal = "WAIT"
        reason = "Higher-timeframe trend is not bullish; no Spot entry is suggested."
    else:
        signal = "WAIT"
        reason = "The indicator conditions are not aligned."

    return {
        "symbol": symbol,
        "price": float(hourly.iloc[-1]["close"]),
        "rsi_1h": round(float(h1["rsi"]), 2),
        "ema_fast_1h": round(float(h1["ema_fast"]), 8),
        "ema_slow_1h": round(float(h1["ema_slow"]), 8),
        "trend_4h": "UP" if higher_timeframe_up else "DOWN" if higher_timeframe_down else "FLAT",
        "signal": signal,
        "reason": reason,
    }


def run_scan(output_dir: Path) -> list[dict]:
    client = BinancePublicClient(timeout=15)
    results = []
    errors = []
    for symbol in SYMBOLS:
        try:
            results.append(analyse_symbol(client, symbol))
        except Exception as exc:  # Keep the scan useful if one pair/API call fails.
            errors.append({"symbol": symbol, "error": str(exc)})

    output_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_at_utc": generated_at,
        "mode": "PAPER / READ-ONLY",
        "orders_enabled": False,
        "analysis_type": "deterministic technical indicators; no external LLM",
        "results": results,
        "errors": errors,
    }
    (output_dir / "latest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# Binance Spot Market Scan",
        "",
        f"- Generated (UTC): {generated_at}",
        "- Mode: **PAPER / READ-ONLY**",
        "- Real orders: **DISABLED**",
        "- Analysis: EMA 7/25 + RSI 14; 1h signal confirmed by 4h trend.",
        "- This is an educational watchlist, not financial advice or a guarantee.",
        "",
        "| Pair | Price (USDT) | RSI 1h | 4h trend | Result |",
        "|---|---:|---:|---|---|",
    ]
    for item in results:
        lines.append(
            f"| {item['symbol']} | {item['price']:.8g} | {item['rsi_1h']:.2f} | "
            f"{item['trend_4h']} | {item['signal']} |"
        )
    if errors:
        lines.extend(["", "## Data errors", ""])
        lines.extend(f"- {item['symbol']}: {item['error']}" for item in errors)
    lines.extend(["", "## Notes", ""])
    lines.extend(f"- **{item['symbol']}** — {item['reason']}" for item in results)
    (output_dir / "latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if errors:
        print(f"Data errors for {len(errors)} pair(s); details saved in latest.json and latest.md.")
        for item in errors:
            print(f"{item['symbol']}: {item['error']}")
    if not results:
        print("No pairs returned usable market data. The run will preserve diagnostic reports.")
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
