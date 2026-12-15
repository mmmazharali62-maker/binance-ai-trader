"""Pure indicator functions; no exchange access or order execution."""
import pandas as pd


def add_indicators(frame: pd.DataFrame, fast: int = 7, slow: int = 25, rsi_period: int = 14) -> pd.DataFrame:
    required = {"close", "volume"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    if fast <= 0 or slow <= 0 or rsi_period <= 0:
        raise ValueError("Indicator periods must be positive")

    out = frame.copy()
    close = pd.to_numeric(out["close"], errors="coerce")
    out["ema_fast"] = close.ewm(span=fast, adjust=False).mean()
    out["ema_slow"] = close.ewm(span=slow, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / rsi_period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / rsi_period, adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    # No losses means RSI 100; a flat series (no gains or losses) is neutral at 50.
    rsi = rsi.mask((loss == 0) & (gain > 0), 100)
    rsi = rsi.mask((loss == 0) & (gain == 0), 50)
    out["rsi"] = rsi
    out["volume_sma"] = pd.to_numeric(out["volume"], errors="coerce").rolling(20).mean()
    return out


def classify_signal(frame: pd.DataFrame) -> str:
    """Conservative illustrative signal; never submits an order."""
    if len(frame) < 30:
        return "WAIT"
    row = frame.iloc[-1]
    if pd.isna(row["ema_fast"]) or pd.isna(row["ema_slow"]) or pd.isna(row["rsi"]):
        return "WAIT"
    if row["ema_fast"] > row["ema_slow"] and 50 <= row["rsi"] <= 68:
        return "WATCH LONG"
    if row["ema_fast"] < row["ema_slow"] and 32 <= row["rsi"] <= 50:
        return "WATCH SHORT"
    return "WAIT"
