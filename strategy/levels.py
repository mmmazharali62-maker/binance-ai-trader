"""Simple, transparent support/resistance and ATR calculations."""
from __future__ import annotations

import pandas as pd


def add_atr(frame: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    required = {"high", "low", "close"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    if period <= 0:
        raise ValueError("ATR period must be positive")
    out = frame.copy()
    high = pd.to_numeric(out["high"], errors="coerce")
    low = pd.to_numeric(out["low"], errors="coerce")
    close = pd.to_numeric(out["close"], errors="coerce")
    previous_close = close.shift(1)
    true_range = pd.concat(
        [(high - low), (high - previous_close).abs(), (low - previous_close).abs()],
        axis=1,
    ).max(axis=1)
    out["atr"] = true_range.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    return out


def support_resistance(frame: pd.DataFrame, lookback: int = 50) -> dict[str, float | None]:
    """Return recent rolling swing extremes; these are estimates, not guaranteed levels."""
    if lookback < 5:
        raise ValueError("lookback must be at least 5")
    if not {"high", "low", "close"}.issubset(frame.columns):
        raise ValueError("Frame must contain high, low and close columns")
    sample = frame.tail(lookback)
    price = float(sample["close"].iloc[-1])
    lows = pd.to_numeric(sample["low"], errors="coerce").dropna()
    highs = pd.to_numeric(sample["high"], errors="coerce").dropna()
    below = lows[lows < price]
    above = highs[highs > price]
    return {
        "support": float(below.max()) if not below.empty else None,
        "resistance": float(above.min()) if not above.empty else None,
    }
