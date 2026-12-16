"""Display-only Spot trade planning. Never sizes or submits an exchange order."""
from __future__ import annotations


def build_spot_plan(
    entry: float,
    atr: float,
    support: float | None,
    resistance: float | None,
    risk_reward: float = 2.0,
) -> dict:
    if entry <= 0 or atr <= 0:
        raise ValueError("entry and ATR must be positive")
    if risk_reward < 1:
        raise ValueError("risk_reward must be at least 1")
    # ATR stop is deliberately below entry. Nearby support is informational only.
    stop = entry - (1.5 * atr)
    if stop <= 0:
        raise ValueError("Calculated stop must be positive")
    risk_per_unit = entry - stop
    target = entry + (risk_per_unit * risk_reward)
    return {
        "entry_reference": round(entry, 8),
        "stop_reference": round(stop, 8),
        "take_profit_reference": round(target, 8),
        "risk_reward": risk_reward,
        "risk_distance_pct": round((risk_per_unit / entry) * 100, 3),
        "support": round(support, 8) if support is not None else None,
        "resistance": round(resistance, 8) if resistance is not None else None,
        "method": "1.5 x ATR stop; 2R target; support/resistance shown as context",
        "is_order": False,
    }
