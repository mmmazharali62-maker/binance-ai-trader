"""Explainable multi-timeframe decision scoring.

Deterministic rule-based analysis, not an LLM or a probability of profit.
It never connects to an exchange account or places orders.
"""
from __future__ import annotations

import math


def score_setup(trend_15m: str, trend_4h: str, rsi_1h: float) -> dict:
    """Return a transparent alignment score from 0 to 100."""
    allowed = {"UP", "DOWN", "FLAT"}
    if trend_15m not in allowed or trend_4h not in allowed:
        raise ValueError("Trends must be UP, DOWN, or FLAT.")
    if not math.isfinite(float(rsi_1h)) or not 0 <= float(rsi_1h) <= 100:
        raise ValueError("RSI must be a finite number between 0 and 100.")

    rsi = float(rsi_1h)
    score = 0
    reasons: list[str] = []
    warnings: list[str] = []
    breakdown = {"trend_4h": 0, "trend_15m": 0, "rsi_1h": 0}

    if trend_4h == "UP":
        breakdown["trend_4h"] = 35
        reasons.append("4h EMA trend is upward (+35).")
    else:
        warnings.append("4h trend is not upward.")

    if trend_15m == "UP":
        breakdown["trend_15m"] = 25
        reasons.append("15m EMA trend is upward (+25).")
    else:
        warnings.append("15m trend is not upward.")

    if 50 <= rsi <= 65:
        breakdown["rsi_1h"] = 40
        reasons.append("1h RSI is in the 50–65 momentum band (+40).")
    elif 65 < rsi <= 70:
        breakdown["rsi_1h"] = 20
        reasons.append("1h RSI is positive but approaching the upper band (+20).")
        warnings.append("Momentum may be extended; avoid chasing.")
    elif rsi > 70:
        warnings.append("1h RSI is above 70; overbought-condition warning.")
    else:
        warnings.append("1h RSI is below the preferred momentum band.")

    score = min(sum(breakdown.values()), 100)
    if score >= 80:
        assessment = "STRONG ALIGNMENT"
    elif score >= 60:
        assessment = "PARTIAL ALIGNMENT"
    else:
        assessment = "WEAK ALIGNMENT"

    if trend_4h == "UP" and trend_15m == "UP" and 50 <= rsi <= 65:
        summary = "All configured trend and momentum checks align; monitor only, no order is implied."
    elif trend_4h == "DOWN":
        summary = "The higher-timeframe trend is down; the setup is not suitable for a Spot buy watchlist."
    elif rsi > 70:
        summary = "Momentum is extended; wait for conditions to cool rather than chase price."
    else:
        summary = "The configured checks are mixed; wait for clearer alignment."

    return {
        "alignment_score": score,
        "assessment": assessment,
        "breakdown": breakdown,
        "summary": summary,
        "reasons": reasons,
        "warnings": warnings,
        "score_type": "rule-based alignment; not win probability",
        "orders_enabled": False,
    }
