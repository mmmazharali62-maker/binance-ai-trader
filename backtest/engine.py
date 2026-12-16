"""Simple, transparent long-only research backtest; not a live execution engine."""
from __future__ import annotations
import sys
from pathlib import Path

# Ensure imports work when Streamlit Cloud launches the dashboard from a subfolder.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
from strategy.indicators import add_indicators

def run_backtest(candles: pd.DataFrame, fee_rate: float = 0.001, initial_cash: float = 1000.0) -> dict:
    if fee_rate < 0 or initial_cash <= 0:
        raise ValueError("fee_rate must be non-negative and initial_cash must be positive")
    if not {"close", "volume"}.issubset(candles.columns):
        raise ValueError("candles must contain close and volume columns")
    if len(candles) < 40:
        raise ValueError("At least 40 candles are required")
    data = add_indicators(candles).dropna().copy()
    cash, units, entry_cost = float(initial_cash), 0.0, 0.0
    trades = []
    # Signal is calculated on candle close; position change applies to the next candle.
    for i in range(1, len(data)):
        prev = data.iloc[i - 1]
        price = float(data.iloc[i]["open"]) if "open" in data.columns else float(data.iloc[i]["close"])
        if units == 0 and prev["ema_fast"] > prev["ema_slow"] and 50 <= prev["rsi"] <= 68:
            spend = cash
            if spend > 0:
                units = (spend * (1 - fee_rate)) / price
                entry_cost = spend
                cash = 0.0
        elif units > 0 and (prev["ema_fast"] < prev["ema_slow"] or prev["rsi"] > 72 or prev["rsi"] < 35):
            proceeds = units * price * (1 - fee_rate)
            trades.append({"entry_cost": entry_cost, "exit_value": proceeds, "pnl": proceeds - entry_cost})
            cash, units, entry_cost = proceeds, 0.0, 0.0
    last_price = float(data.iloc[-1]["close"])
    equity = cash + units * last_price
    return {
        "initial_cash": float(initial_cash),
        "final_equity": float(equity),
        "return_pct": (equity / initial_cash - 1) * 100,
        "closed_trades": len(trades),
        "win_rate_pct": (sum(t["pnl"] > 0 for t in trades) / len(trades) * 100) if trades else 0.0,
        "trades": trades,
        "open_position_value": units * last_price,
        "note": "Simplified research model; excludes spread, market impact, partial fills, and tax. Not predictive.",
    }

# Streamlit Community Cloud currently points to this file as the app entrypoint.
# Keep the backtest importable for tests, but render the safe dashboard when
# this file is executed directly by Streamlit.
if __name__ == "__main__":
    from dashboard import app as _dashboard_app  # noqa: F401
