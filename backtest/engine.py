"""Transparent long-only historical research backtest; never places orders."""
from __future__ import annotations

import math
import sys
from pathlib import Path

# Support imports when this file is launched from a subdirectory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from strategy.indicators import add_indicators


def run_backtest(
    candles: pd.DataFrame,
    fee_rate: float = 0.001,
    slippage_rate: float = 0.0,
    initial_cash: float = 1000.0,
    start_index: int = 1,
    fast_period: int = 7,
    slow_period: int = 25,
    rsi_period: int = 14,
) -> dict:
    """Run a simple EMA/RSI Spot strategy with next-candle fills and fee accounting.

    Signal uses the previous completed candle; fills use the current candle open
    (or close if open is unavailable). Equity is marked at each candle close.
    This is an educational model, not a simulation of real execution quality.
    """
    if not math.isfinite(float(fee_rate)) or not 0 <= fee_rate < 1:
        raise ValueError("fee_rate must be finite and between 0 (inclusive) and 1 (exclusive)")
    if not math.isfinite(float(slippage_rate)) or not 0 <= slippage_rate < 1:
        raise ValueError('slippage_rate must be finite and between 0 and 1')
    if not math.isfinite(float(initial_cash)) or initial_cash <= 0:
        raise ValueError("initial_cash must be finite and positive")
    if any(isinstance(x, bool) or not isinstance(x, int) or x <= 0 for x in (fast_period, slow_period, rsi_period)):
        raise ValueError("Indicator periods must be positive integers")
    if fast_period >= slow_period:
        raise ValueError("fast_period must be smaller than slow_period")
    if not {"close", "volume"}.issubset(candles.columns):
        raise ValueError("candles must contain close and volume columns")
    if len(candles) < 40:
        raise ValueError("At least 40 candles are required")

    data = candles.copy()
    # If candle timestamps are supplied, reject duplicate or non-chronological rows.
    # Sorting silently would conceal upstream data corruption and alter indicator order.
    if "open_time" in data.columns:
        timestamps = pd.to_numeric(data["open_time"], errors="coerce")
        if timestamps.isna().any():
            raise ValueError("open_time must contain valid numeric Binance timestamps")
        if timestamps.duplicated().any():
            raise ValueError("open_time contains duplicate candles")
        if not timestamps.is_monotonic_increasing:
            raise ValueError("Candles must be in strictly chronological open_time order")
    numeric_columns = [column for column in ("open", "high", "low", "close", "volume") if column in data.columns]
    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=["close", "volume"])
    if len(data) < 40:
        raise ValueError("At least 40 valid candles are required")
    if (data["close"] <= 0).any() or (data["volume"] < 0).any():
        raise ValueError("Prices must be positive and volume cannot be negative")
    if "open" in data.columns and ((data["open"].dropna() <= 0).any()):
        raise ValueError("Open prices must be positive")
    for column in ("high", "low"):
        if column in data.columns and (data[column].dropna() <= 0).any():
            raise ValueError(f"{column.capitalize()} prices must be positive")
    if {"open", "high", "low"}.issubset(data.columns):
        valid = data.dropna(subset=["open", "high", "low", "close"])
        if (valid["high"] < valid[["open", "low", "close"]].max(axis=1)).any():
            raise ValueError("High price is inconsistent with open, low, or close")
        if (valid["low"] > valid[["open", "high", "close"]].min(axis=1)).any():
            raise ValueError("Low price is inconsistent with open, high, or close")

    data = add_indicators(data, fast=fast_period, slow=slow_period, rsi_period=rsi_period).dropna(subset=["ema_fast", "ema_slow", "rsi"]).copy()
    if len(data) < 2:
        raise ValueError("Not enough valid candles after indicator warm-up")
    if isinstance(start_index, bool) or not isinstance(start_index, int) or not 1 <= start_index < len(data):
        raise ValueError("start_index must be an integer from 1 to the final candle index")

    cash = float(initial_cash)
    units = 0.0
    entry_cost = 0.0
    entry_price = 0.0
    entry_index = None
    total_fees = 0.0
    trades: list[dict] = []
    equity_curve: list[dict] = []
    peak_equity = float(initial_cash)
    max_drawdown_pct = 0.0

    for i in range(start_index, len(data)):
        previous = data.iloc[i - 1]
        current = data.iloc[i]
        fill_price = float(current["open"]) if "open" in data.columns and pd.notna(current["open"]) else float(current["close"])
        if not math.isfinite(fill_price) or fill_price <= 0:
            continue

        buy_signal = previous["ema_fast"] > previous["ema_slow"] and 50 <= previous["rsi"] <= 68
        sell_signal = previous["ema_fast"] < previous["ema_slow"] or previous["rsi"] > 72 or previous["rsi"] < 35

        if units == 0 and buy_signal and cash > 0:
            entry_cost = cash
            entry_fee = entry_cost * float(fee_rate)
            total_fees += entry_fee
            buy_fill_price = fill_price * (1 + float(slippage_rate))
            units = (entry_cost - entry_fee) / buy_fill_price
            cash = 0.0
            entry_price = buy_fill_price
            entry_index = i
        elif units > 0 and sell_signal:
            sell_fill_price = fill_price * (1 - float(slippage_rate))
            gross = units * sell_fill_price
            exit_fee = gross * float(fee_rate)
            total_fees += exit_fee
            proceeds = gross - exit_fee
            pnl = proceeds - entry_cost
            trades.append({
                "entry_index": int(entry_index),
                "exit_index": int(i),
                "entry_price": entry_price,
                "exit_price": sell_fill_price,
                "entry_cost": entry_cost,
                "exit_value": proceeds,
                "fees_quote": round((entry_cost * float(fee_rate)) + exit_fee, 8),
                "pnl": round(pnl, 8),
                "return_pct": round((pnl / entry_cost) * 100, 6),
                "bars_held": int(i - entry_index),
            })
            cash = proceeds
            units = 0.0
            entry_cost = 0.0
            entry_price = 0.0
            entry_index = None

        close_price = float(current["close"])
        equity = cash + units * close_price
        peak_equity = max(peak_equity, equity)
        drawdown = ((peak_equity - equity) / peak_equity) * 100 if peak_equity else 0.0
        max_drawdown_pct = max(max_drawdown_pct, drawdown)
        equity_curve.append({
            "index": str(data.index[i]),
            "equity": round(equity, 8),
            "drawdown_pct": round(drawdown, 6),
        })

    last_price = float(data.iloc[-1]["close"])
    open_value = units * last_price
    final_equity = cash + open_value
    closed_pnls = [float(trade["pnl"]) for trade in trades]
    winners = [pnl for pnl in closed_pnls if pnl > 0]
    losers = [pnl for pnl in closed_pnls if pnl < 0]
    gross_profit = sum(winners)
    gross_loss = abs(sum(losers))
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)
    buy_hold_return = ((last_price / float(data.iloc[start_index - 1]["close"])) - 1) * 100

    return {
        "mode": "HISTORICAL BACKTEST ONLY",
        "orders_enabled": False,
        "strategy_parameters": {"fast_ema": fast_period, "slow_ema": slow_period, "rsi_period": rsi_period},
        "initial_cash": float(initial_cash),
        "final_equity": round(final_equity, 8),
        "return_pct": round((final_equity / float(initial_cash) - 1) * 100, 6),
        "buy_hold_return_pct": round(buy_hold_return, 6),
        "max_drawdown_pct": round(max_drawdown_pct, 6),
        "closed_trades": len(trades),
        "win_rate_pct": round((len(winners) / len(trades) * 100), 4) if trades else 0.0,
        "profit_factor": round(profit_factor, 6) if math.isfinite(profit_factor) else None,
        "gross_profit_quote": round(gross_profit, 8),
        "gross_loss_quote": round(gross_loss, 8),
        "total_fees_quote": round(total_fees, 8),
        "slippage_rate_per_side": float(slippage_rate),
        "average_trade_pnl_quote": round(sum(closed_pnls) / len(trades), 8) if trades else 0.0,
        "open_position_value": round(open_value, 8),
        "open_position": bool(units),
        "trades": trades,
        "equity_curve": equity_curve,
        "note": (
            "Research model only. Uses next-candle open fills, fees, and optional adverse slippage; excludes spread, "
            "market impact, partial fills, latency, and tax. No future performance is implied."
        ),
    }


# Streamlit Cloud compatibility: keep importable, render dashboard only when executed.
if __name__ == "__main__":
    from dashboard import app as _dashboard_app  # noqa: F401
