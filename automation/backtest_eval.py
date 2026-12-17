"""Fetch public historical candles and save research-only backtest metrics."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from backtest.engine import run_backtest
from exchange.public_client import BinancePublicClient

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")


def evaluate_symbols(
    client: BinancePublicClient,
    symbols: tuple[str, ...] = SYMBOLS,
    interval: str = "1h",
    limit: int = 500,
) -> dict:
    """Evaluate each pair on fully closed candles using Binance server time."""
    if interval not in {"15m", "1h", "4h", "1d"}:
        raise ValueError("Unsupported interval")
    if not 40 <= limit <= 1000:
        raise ValueError("limit must be between 40 and 1000")

    server_time_ms = client.server_time()
    results = []
    errors = []
    for symbol in symbols:
        try:
            rows = client.klines(symbol, interval=interval, limit=limit)
            frame = pd.DataFrame(rows)
            if "close_time" not in frame.columns:
                raise ValueError("Kline data missing close_time; cannot verify candle closure")
            close_times = pd.to_numeric(frame["close_time"], errors="coerce")
            frame = frame.loc[close_times < server_time_ms].copy()
            if len(frame) < 40:
                raise ValueError("Fewer than 40 fully closed candles available")
            metrics = run_backtest(frame, fee_rate=0.001, initial_cash=1000.0)
            results.append({
                "symbol": symbol,
                "interval": interval,
                "candles": int(len(frame)),
                "start_time_utc": datetime.fromtimestamp(
                    int(frame.iloc[0]["open_time"]) / 1000, tz=timezone.utc
                ).isoformat() if "open_time" in frame.columns else None,
                "end_time_utc": datetime.fromtimestamp(
                    int(frame.iloc[-1]["close_time"]) / 1000, tz=timezone.utc
                ).isoformat(),
                **metrics,
            })
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc)})

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "HISTORICAL BACKTEST ONLY",
        "orders_enabled": False,
        "timeframe": interval,
        "candles_requested": limit,
        "fee_rate_per_side": 0.001,
        "results": results,
        "errors": errors,
        "disclaimer": (
            "Historical simulation only. Not a prediction. Excludes spread, slippage, "
            "market impact, latency, partial fills, and taxes. No orders are submitted."
        ),
    }

def write_reports(payload: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "backtest_latest.json").write_text(
        json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8"
    )
    lines = [
        "# Historical Strategy Evaluation",
        "",
        f"- Generated (UTC): {payload['generated_at_utc']}",
        "- Mode: **HISTORICAL BACKTEST ONLY**",
        "- Real orders: **DISABLED**",
        "- Timeframe: 1h; last potentially incomplete candle excluded.",
        "- Starting virtual cash: 1,000 USDT per pair.",
        "- Fee assumption: 0.1% per side.",
        "",
        "| Pair | Return | Buy & hold | Max drawdown | Closed trades | Win rate | Fees |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in payload["results"]:
        lines.append(
            f"| {item['symbol']} | {item['return_pct']:.2f}% | "
            f"{item['buy_hold_return_pct']:.2f}% | {item['max_drawdown_pct']:.2f}% | "
            f"{item['closed_trades']} | {item['win_rate_pct']:.1f}% | "
            f"{item['total_fees_quote']:.4f} USDT |"
        )
    if not payload["results"]:
        lines.append("| No successful pair results | — | — | — | — | — | — |")
    if payload["errors"]:
        lines.extend(["", "## Data errors", ""])
        lines.extend(f"- {x['symbol']}: {x['error']}" for x in payload["errors"])
    lines.extend(["", "## Limitations", "", payload["disclaimer"]])
    (output_dir / "backtest_latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    client = BinancePublicClient(timeout=20)
    payload = evaluate_symbols(client)
    write_reports(payload, Path("reports"))
    print(
        f"Historical evaluation complete: {len(payload['results'])} pair(s), "
        f"{len(payload['errors'])} data error(s). No orders submitted."
    )


if __name__ == "__main__":
    main()
