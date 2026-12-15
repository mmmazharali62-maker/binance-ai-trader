import pandas as pd
from strategy.indicators import add_indicators, classify_signal
from risk.guardrails import RiskLimits

def test_indicators_add_columns():
    df = pd.DataFrame({"close": range(1, 61), "volume": [100] * 60})
    result = add_indicators(df)
    assert {"ema_fast", "ema_slow", "rsi", "volume_sma"}.issubset(result.columns)

def test_short_history_waits():
    df = pd.DataFrame({"close": range(1, 10), "volume": [100] * 9})
    assert classify_signal(add_indicators(df)) == "WAIT"

def test_risk_limits_are_valid():
    RiskLimits().validate()
