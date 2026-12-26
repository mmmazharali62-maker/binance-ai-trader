"""Fetch public historical candles and save research-only backtest metrics."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from backtest.engine import run_backtest
from exchange.public_client import BinancePublicClient
from strategy.indicators import add_indicators

SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")
TIMEFRAMES = ("15m", "1h", "4h", "1d")
FEE_SENSITIVITY = (0.001, 0.0015, 0.002)
SLIPPAGE_SENSITIVITY = (0.0, 0.0005, 0.001)
# Fixed, predeclared candidates; all are evaluated on identical candles and costs.
STRATEGY_CANDIDATES = (
    {"name": "EMA 7/25 + RSI 14 (baseline)", "fast_period": 7, "slow_period": 25, "rsi_period": 14},
    {"name": "EMA 9/30 + RSI 14", "fast_period": 9, "slow_period": 30, "rsi_period": 14},
    {"name": "EMA 12/36 + RSI 14", "fast_period": 12, "slow_period": 36, "rsi_period": 14},
    {"name": "EMA 5/20 + RSI 10", "fast_period": 5, "slow_period": 20, "rsi_period": 10},
)


def compare_strategy_parameters(frame: pd.DataFrame, split_index: int) -> list[dict]:
    """Compare fixed rule variants on the same chronological OOS candles and costs.

    This is a diagnostic comparison, not an optimizer or a live-strategy selector.
    Every candidate uses the same 70/30 split, 0.1% fee and 0.05% adverse
    slippage per side so results are directly comparable within a pair/interval.
    """
    comparisons = []
    for candidate in STRATEGY_CANDIDATES:
        metrics = run_backtest(
            frame,
            fee_rate=0.001,
            slippage_rate=0.0005,
            initial_cash=1000.0,
            start_index=split_index,
            fast_period=candidate["fast_period"],
            slow_period=candidate["slow_period"],
            rsi_period=candidate["rsi_period"],
        )
        comparisons.append({
            **candidate,
            "oos_return_pct": metrics["return_pct"],
            "oos_max_drawdown_pct": metrics["max_drawdown_pct"],
            "oos_closed_trades": metrics["closed_trades"],
            "oos_win_rate_pct": metrics["win_rate_pct"],
            "oos_profit_factor": metrics["profit_factor"],
            "fee_rate_per_side": 0.001,
            "slippage_rate_per_side": 0.0005,
        })
    return comparisons



def evaluate_untouched_holdout(
    frame: pd.DataFrame,
    holdout_start_index: int,
    fee_rate: float = 0.001,
    slippage_rate: float = 0.0005,
) -> dict:
    """Evaluate the final chronological 20% once, after all research comparisons.

    This final segment is excluded from parameter comparison and walk-forward
    analysis. It is a one-time research check, not a source for tuning.
    """
    prepared_length = len(add_indicators(frame).dropna(subset=["ema_fast", "ema_slow", "rsi"]))
    if not isinstance(holdout_start_index, int) or holdout_start_index < 40 or holdout_start_index >= prepared_length - 1:
        raise ValueError("holdout_start_index must leave at least 40 history and one holdout candle")
    metrics = run_backtest(
        frame,
        fee_rate=fee_rate,
        slippage_rate=slippage_rate,
        initial_cash=1000.0,
        start_index=holdout_start_index,
    )
    trades = metrics.get("trades", [])
    if any(
        trade.get("entry_index", -1) < holdout_start_index
        or trade.get("exit_index", -1) < holdout_start_index
        for trade in trades
    ):
        raise AssertionError("A holdout trade used a candle before the holdout window")
    return {
        "method": "single untouched final 20% chronological holdout; excluded from parameter comparison and walk-forward analysis",
        "history_fraction_pct": round(holdout_start_index / prepared_length * 100, 2),
        "test_candles": len(metrics["equity_curve"]),
        "return_pct": metrics["return_pct"],
        "max_drawdown_pct": metrics["max_drawdown_pct"],
        "closed_trades": metrics["closed_trades"],
        "win_rate_pct": metrics["win_rate_pct"],
        "profit_factor": metrics["profit_factor"],
        "fee_rate_per_side": fee_rate,
        "slippage_rate_per_side": slippage_rate,
    }


def walk_forward_evaluation(
    frame: pd.DataFrame,
    prepared_candles: int,
    fee_rate: float = 0.001,
    slippage_rate: float = 0.0005,
) -> list[dict]:
    """Evaluate three sequential, non-overlapping test windows with expanding history.

    Each fold starts flat with virtual cash; earlier fold trades are not carried
    into later folds. Indicators are calculated only from candles available up
    to that fold's end. This is a conservative research diagnostic, not tuning.
    """
    folds = []
    windows = ((0.50, 2 / 3), (2 / 3, 5 / 6), (5 / 6, 1.0))
    for number, (start_fraction, end_fraction) in enumerate(windows, start=1):
        raw_end = int(len(frame) * end_fraction)
        raw_start = int(len(frame) * start_fraction)
        fold_frame = frame.iloc[:raw_end].copy()
        prepared_fold = add_indicators(fold_frame).dropna(subset=["ema_fast", "ema_slow", "rsi"])
        if raw_end < 40 or prepared_fold.empty:
            continue
        start_open_time = frame.iloc[raw_start].get("open_time") if raw_start < len(frame) else None
        start_index = (
            int((prepared_fold["open_time"] < start_open_time).sum())
            if start_open_time is not None and "open_time" in prepared_fold.columns
            else int(len(prepared_fold) * start_fraction)
        )
        if start_index < 1 or start_index >= len(prepared_fold):
            continue
        fold = run_backtest(
            fold_frame,
            fee_rate=fee_rate,
            slippage_rate=slippage_rate,
            initial_cash=1000.0,
            start_index=start_index,
        )
        folds.append({
            "fold": number,
            "history_fraction_at_test_start_pct": round(start_fraction * 100, 2),
            "test_candles": len(fold["equity_curve"]),
            "return_pct": fold["return_pct"],
            "max_drawdown_pct": fold["max_drawdown_pct"],
            "closed_trades": fold["closed_trades"],
            "win_rate_pct": fold["win_rate_pct"],
        })
    return folds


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
            prepared = add_indicators(frame).dropna(subset=["ema_fast", "ema_slow", "rsi"])
            validation_start_index = int(len(prepared) * 0.70)
            holdout_start_index = int(len(prepared) * 0.80)
            if validation_start_index < 40 or holdout_start_index <= validation_start_index or holdout_start_index >= len(prepared) - 1:
                raise ValueError("Not enough candles for chronological 70/10/20 train-validation-holdout evaluation")
            holdout_open_time = prepared.iloc[holdout_start_index].get("open_time")
            raw_holdout_start = int(frame.index[frame["open_time"] >= holdout_open_time][0]) if "open_time" in frame.columns else holdout_start_index
            research_frame = frame.iloc[:raw_holdout_start].copy()
            validation = run_backtest(
                research_frame, fee_rate=0.001, slippage_rate=0.0005,
                initial_cash=1000.0, start_index=validation_start_index,
            )
            strategy_comparison = compare_strategy_parameters(research_frame, validation_start_index)
            walk_forward = walk_forward_evaluation(research_frame, len(add_indicators(research_frame).dropna(subset=["ema_fast", "ema_slow", "rsi"])))
            untouched_holdout = evaluate_untouched_holdout(
                frame, holdout_start_index, fee_rate=0.001, slippage_rate=0.0005
            )
            split_index = validation_start_index
            oos = validation
            split_open_time = prepared.iloc[split_index].get("open_time")
            split_time_utc = datetime.fromtimestamp(int(split_open_time) / 1000, tz=timezone.utc).isoformat() if pd.notna(split_open_time) else None
            fee_sensitivity = {}
            slippage_sensitivity = {}
            for sensitivity_fee in FEE_SENSITIVITY:
                fee_full = run_backtest(frame, fee_rate=sensitivity_fee, initial_cash=1000.0)
                fee_oos = run_backtest(frame, fee_rate=sensitivity_fee, initial_cash=1000.0, start_index=split_index)
                fee_label = f"{sensitivity_fee * 100:.2f}%"
                fee_sensitivity[fee_label] = {
                    "fee_rate_per_side": sensitivity_fee,
                    "full_return_pct": fee_full["return_pct"],
                    "out_of_sample_return_pct": fee_oos["return_pct"],
                    "out_of_sample_max_drawdown_pct": fee_oos["max_drawdown_pct"],
                    "out_of_sample_closed_trades": fee_oos["closed_trades"],
                    "total_fees_quote": fee_full["total_fees_quote"],
                }
            for slip in SLIPPAGE_SENSITIVITY:
                slip_oos = run_backtest(frame, fee_rate=0.001, slippage_rate=slip, initial_cash=1000.0, start_index=split_index)
                slip_label = f"{slip * 100:.2f}%"
                slippage_sensitivity[slip_label] = {
                    "slippage_rate_per_side": slip,
                    "out_of_sample_return_pct": slip_oos["return_pct"],
                    "out_of_sample_max_drawdown_pct": slip_oos["max_drawdown_pct"],
                    "out_of_sample_closed_trades": slip_oos["closed_trades"],
                }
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
                "fee_sensitivity": fee_sensitivity,
                "slippage_sensitivity": slippage_sensitivity,
                "walk_forward": {
                    "method": "three sequential expanding-history folds; each test window starts flat; no fold trades carried forward",
                    "folds": walk_forward,
                    "average_return_pct": round(sum(x["return_pct"] for x in walk_forward) / len(walk_forward), 6) if walk_forward else None,
                    "positive_folds": sum(x["return_pct"] > 0 for x in walk_forward),
                },
                "strategy_comparison": strategy_comparison,
                "untouched_holdout": untouched_holdout,
                "out_of_sample": {
                    "method": "chronological validation window from 70% to 80%; final 20% is held out and excluded from tuning and walk-forward checks",
                    "train_fraction_pct": 70,
                    "validation_end_fraction_pct": 80,
                    "test_start_time_utc": split_time_utc,
                    "test_candles": int(len(prepared) - split_index),
                    "return_pct": oos["return_pct"],
                    "buy_hold_return_pct": oos["buy_hold_return_pct"],
                    "max_drawdown_pct": oos["max_drawdown_pct"],
                    "closed_trades": oos["closed_trades"],
                    "win_rate_pct": oos["win_rate_pct"],
                    "profit_factor": oos["profit_factor"],
                    "total_fees_quote": oos["total_fees_quote"],
                },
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
            "Historical simulation only. Not a prediction. Includes illustrative adverse slippage stress; excludes spread, "
            "market impact, latency, partial fills, and taxes. No orders are submitted."
        ),
    }


def evaluate_multiple_timeframes(
    client: BinancePublicClient,
    symbols: tuple[str, ...] = SYMBOLS,
    intervals: tuple[str, ...] = TIMEFRAMES,
    limit: int = 1000,
) -> dict:
    """Compare the same Spot rule set across several candle intervals."""
    if not intervals or any(x not in TIMEFRAMES for x in intervals):
        raise ValueError("Intervals must be selected from 15m, 1h, 4h, 1d")
    if not 40 <= limit <= 1000:
        raise ValueError("limit must be between 40 and 1000")
    combined = []
    errors = []
    for interval in intervals:
        payload = evaluate_symbols(client, symbols=symbols, interval=interval, limit=limit)
        for result in payload["results"]:
            result.pop("trades", None)
            result.pop("equity_curve", None)
            combined.append(result)
        errors.extend({**item, "interval": interval} for item in payload["errors"])
    slippage_returns = [
        float(item["slippage_sensitivity"]["0.05%"]["out_of_sample_return_pct"])
        for item in combined
        if "0.05%" in item.get("slippage_sensitivity", {})
    ]
    positive_results = sum(value > 0 for value in slippage_returns)
    total_oos_trades = sum(
        int(item.get("slippage_sensitivity", {}).get("0.05%", {}).get("out_of_sample_closed_trades", 0))
        for item in combined
    )
    average_oos_return = (
        sum(slippage_returns) / len(slippage_returns) if slippage_returns else None
    )
    holdout_returns = [
        float(item["untouched_holdout"]["return_pct"])
        for item in combined if item.get("untouched_holdout")
    ]
    holdout_positive = sum(value > 0 for value in holdout_returns)
    holdout_average = sum(holdout_returns) / len(holdout_returns) if holdout_returns else None
    walk_forward_returns = [
        float(fold["return_pct"])
        for item in combined
        for fold in item.get("walk_forward", {}).get("folds", [])
    ]
    walk_forward_average = (
        sum(walk_forward_returns) / len(walk_forward_returns)
        if walk_forward_returns else None
    )
    walk_forward_positive = sum(value > 0 for value in walk_forward_returns)
    gate_reasons = []
    if errors:
        gate_reasons.append("One or more symbol/timeframe evaluations had data errors.")
    if len(combined) < 20:
        gate_reasons.append("Fewer than 20 pair/timeframe evaluations completed.")
    if average_oos_return is None or average_oos_return <= 0:
        gate_reasons.append("Average out-of-sample return at 0.05% adverse slippage per side is not positive.")
    if slippage_returns and positive_results / len(slippage_returns) < 0.60:
        gate_reasons.append("Fewer than 60% of pair/timeframe results are positive after slippage.")
    if total_oos_trades < 100:
        gate_reasons.append("Fewer than 100 out-of-sample closed trades were observed.")
    if holdout_average is None or holdout_average <= 0:
        gate_reasons.append("Average untouched final-holdout return after fees and slippage is not positive.")
    if holdout_returns and holdout_positive / len(holdout_returns) < 0.60:
        gate_reasons.append("Fewer than 60% of untouched final-holdout pair/timeframe results are positive.")
    if walk_forward_average is None or walk_forward_average <= 0:
        gate_reasons.append("Average three-fold walk-forward return after fees and slippage is not positive.")
    if walk_forward_returns and walk_forward_positive / len(walk_forward_returns) < 0.60:
        gate_reasons.append("Fewer than 60% of walk-forward folds are positive after fees and slippage.")
    research_gate = {
        "status": "RESEARCH GATE PASSED" if not gate_reasons else "NOT READY FOR REAL-MONEY TRADING",
        "method": "Conservative research screen only; not a profitability guarantee.",
        "slippage_assumption_per_side": 0.0005,
        "evaluations": len(slippage_returns),
        "positive_evaluations": positive_results,
        "positive_rate_pct": round(positive_results / len(slippage_returns) * 100, 2) if slippage_returns else None,
        "average_oos_return_pct": round(average_oos_return, 4) if average_oos_return is not None else None,
        "total_oos_closed_trades": total_oos_trades,
        "untouched_holdout_evaluations": len(holdout_returns),
        "untouched_holdout_positive_evaluations": holdout_positive,
        "untouched_holdout_average_return_pct": round(holdout_average, 4) if holdout_average is not None else None,
        "walk_forward_folds": len(walk_forward_returns),
        "walk_forward_positive_folds": walk_forward_positive,
        "walk_forward_average_return_pct": round(walk_forward_average, 4) if walk_forward_average is not None else None,
        "reasons": gate_reasons,
    }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "MULTI-TIMEFRAME HISTORICAL BACKTEST ONLY",
        "research_gate": research_gate,
        "orders_enabled": False,
        "timeframes": list(intervals),
        "candles_requested_per_pair": limit,
        "fee_rate_per_side": 0.001,
        "strategy": "EMA 7/25 + RSI 14; prior closed candle signal, next candle open fill",
        "results": combined,
        "errors": errors,
        "validation_design": {
            "training_fraction_pct": 70,
            "validation_fraction_pct": 10,
            "untouched_final_holdout_fraction_pct": 20,
            "holdout_used_for_parameter_selection": False,
            "holdout_used_for_walk_forward": False,
        },
        "disclaimer": (
            "Historical research only. Includes a final untouched 20% chronological holdout excluded from parameter comparisons and walk-forward analysis, plus a three-fold expanding-history walk-forward diagnostic; "
        "each fold starts with fresh virtual cash and trades are not carried between folds. "
        "Each timeframe covers a different calendar span "
            "at the same candle count. Results are not directly comparable across unequal "
            "periods and do not predict future performance. Includes illustrative adverse "
            "slippage sensitivity; excludes spread, market impact, latency, partial fills "
            "and taxes. No orders are submitted."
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
        f"- Timeframes: {', '.join(payload.get('timeframes', [payload.get('timeframe', '1h')]))}; only fully closed candles.",
        "- Starting virtual cash: 1,000 USDT per pair.",
        "- Fee assumption: 0.1% per side.",
        "",
        "| Pair | Timeframe | Full return | OOS @ 0.10% | OOS @ 0.15% | OOS @ 0.20% | OOS slip 0.00% | OOS slip 0.05% | OOS slip 0.10% | OOS Max drawdown | WF average | WF positive folds | Buy & hold | Full Max drawdown | Trades | Fees |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in payload["results"]:
        lines.append(
            f"| {item['symbol']} | {item.get('interval', payload.get('timeframe', '1h'))} | {item['return_pct']:.2f}% | "
            f"{item['fee_sensitivity']['0.10%']['out_of_sample_return_pct']:.2f}% | "
            f"{item['fee_sensitivity']['0.15%']['out_of_sample_return_pct']:.2f}% | "
            f"{item['fee_sensitivity']['0.20%']['out_of_sample_return_pct']:.2f}% | "
            f"{item['slippage_sensitivity']['0.00%']['out_of_sample_return_pct']:.2f}% | "
            f"{item['slippage_sensitivity']['0.05%']['out_of_sample_return_pct']:.2f}% | "
            f"{item['slippage_sensitivity']['0.10%']['out_of_sample_return_pct']:.2f}% | "
            f"{item['out_of_sample']['max_drawdown_pct']:.2f}% | "
            f"{item.get('walk_forward', {}).get('average_return_pct') if item.get('walk_forward', {}).get('average_return_pct') is not None else 0.0:.2f}% | "
            f"{item.get('walk_forward', {}).get('positive_folds', 0)}/3 | {item['buy_hold_return_pct']:.2f}% | "
            f"{item['max_drawdown_pct']:.2f}% | {item['closed_trades']} | {item['total_fees_quote']:.4f} USDT |"
        )
    if not payload["results"]:
        lines.append("| No successful pair results | — | — | — | — | — | — | — | — | — | — | — | — |")
    if payload["errors"]:
        lines.extend(["", "## Data errors", ""])
        lines.extend(f"- {x['symbol']}: {x['error']}" for x in payload["errors"])
    lines.extend(["", "## Limitations", "", payload["disclaimer"]])
    (output_dir / "backtest_latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    client = BinancePublicClient(timeout=20)
    import argparse
    parser = argparse.ArgumentParser(description="Read-only Binance historical backtest")
    parser.add_argument("--all-timeframes", action="store_true", help="Compare 15m, 1h, 4h and 1d")
    parser.add_argument("--limit", type=int, default=1000)
    args = parser.parse_args()
    payload = evaluate_multiple_timeframes(client, limit=args.limit) if args.all_timeframes else evaluate_symbols(client, limit=min(args.limit, 1000))
    write_reports(payload, Path("reports"))
    print(
        f"Historical evaluation complete: {len(payload['results'])} pair/timeframe result(s), "
        f"{len(payload['errors'])} data error(s). No orders submitted."
    )


if __name__ == "__main__":
    main()
