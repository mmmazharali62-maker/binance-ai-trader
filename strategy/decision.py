"""Explainable multi-timeframe decision scoring.

This is deterministic rule-based analysis, not an LLM or a probability of profit.
It never connects to an exchange account or places orders.
"""
from __future__ import annotations


def score_setup(trend_15m: str, trend_4h: str, rsi_1h: float) -> dict:
    """Return a transparent alignment score from 0 to 100."""
    score = 0
    reasons: list[str] = []
    warnings: list[str] = []

    if trend_4h == "UP":
        score += 35
        reasons.append("4h EMA trend is upward (+35).")
    else:
        warnings.append("4h trend is not upward.")

    if trend_15m == "UP":
        score += 25
        reasons.append("15m EMA trend is upward (+25).")
    else:
        warnings.append("15m trend is not upward.")

    if 50 <= rsi_1h <= 65:
        score += 40
        reasons.append("1h RSI is in the 50–65 momentum band (+40).")
    elif 65 < rsi_1h <= 70:
        score += 20
        reasons.append("1h RSI is positive but approaching the upper band (+20).")
        warnings.append("Momentum may be extended; avoid chasing.")
    elif rsi_1h > 70:
        warnings.append("1h RSI is above 70; overbought-condition warning.")
    else:
        warnings.append("1h RSI is below the preferred momentum band.")

    score = min(score, 100)
    if score >= 80:
        assessment = "STRONG ALIGNMENT"
    elif score >= 60:
        assessment = "PARTIAL ALIGNMENT"
    else:
        assessment = "WEAK ALIGNMENT"

    return {
        "alignment_score": score,
        "assessment": assessment,
        "reasons": reasons,
        "warnings": warnings,
        "score_type": "rule-based alignment; not win probability",
    }
