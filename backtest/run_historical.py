"""Run reproducible historical Spot backtests from public Binance candles."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from backtest.engine import run_backtest
from exchange.public_client import BinancePublicClient

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")


def run_historical_evaluation(
    client: BinancePublicClient,
    output_path: Path,
    symbols: tuple[str, ...] = SYMBOLS,
    interval: str = "1h",
    limit: int = 1000,
    initial_cash: float = 1000.0,
    fee_rate: float = 0.001,
) -> dict:
    """Backtest each symbol independently using only fully closed candles."""
    if interval not in {"15m", "1h", "4h", "1d"}:
        raise ValueError("Unsupported interval")
    if not 40 <= limit <= 1000:
        raise ValueError("limit must be between 40 and 1000")

    server_time = client.server_time()
    results, errors = [], []
    for symbol in symbols:
        try:
            rows = client.klines(symbol, interval=interval, limit=limit)
            frame = pd.DataFrame(rows)
            if "close_time" not in frame:
                raise ValueError("Kline data missing close_time")
            close_times = pd.to_numeric(frame["close_time"], errors="coerce")
            frame = frame.loc[close_times < server_time].copy()
            if len(frame) < 40:
                raise ValueError("Fewer than 40 fully closed candles available")
            metrics = run_backtest(frame, fee_rate=fee_rate, initial_cash=initial_cash)
            results.append({
                "symbol": symbol,
                "interval": interval,
                "candles": int(len(frame)),
                "start_time_utc": datetime.fromtimestamp(
                    int(frame.iloc[0]["open_time"]) / 1000, tz=timezone.utc
                ).isoformat(),
                "end_time_utc": datetime.fromtimestamp(
                    int(frame.iloc[-1]["close_time"]) / 1000, tz=timezone.utc
                ).isoformat(),
                **metrics,
            })
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc)})

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "HISTORICAL BACKTEST ONLY",
        "orders_enabled": False,
        "exchange": "Binance Spot public market data",
        "interval": interval,
        "requested_candles_per_symbol": limit,
        "initial_cash_per_symbol": initial_cash,
        "fee_rate_per_side": fee_rate,
        "method": "EMA 7/25 and RSI 14; prior closed candle signal, next candle open fill; fee-aware long-only simulation.",
        "results": results,
        "errors": errors,
        "warning": (
            "Historical research only. Excludes spread, slippage, market impact, latency, "
            "partial fills and taxes. Results do not predict future performance."
        ),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only Binance historical backtest")
    parser.add_argument("--out", default="reports/backtest_latest.json")
    parser.add_argument("--interval", default="1h", choices=("15m", "1h", "4h", "1d"))
    parser.add_argument("--limit", type=int, default=1000)
    args = parser.parse_args()
    report = run_historical_evaluation(
        BinancePublicClient(timeout=20),
        Path(args.out),
        interval=args.interval,
        limit=args.limit,
    )
    print(
        f"Backtest complete: {len(report['results'])} pairs, "
        f"{len(report['errors'])} data errors. Historical only; no orders."
    )
    for item in report["results"]:
        print(
            f"{item['symbol']}: {item['return_pct']:+.2f}% strategy, "
            f"{item['buy_hold_return_pct']:+.2f}% buy/hold, "
            f"{item['closed_trades']} closed trades"
        )


if __name__ == "__main__":
    main()
