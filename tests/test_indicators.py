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

def test_rsi_is_defined_for_monotonically_rising_prices():
    df = pd.DataFrame({"close": [100 + i * 0.5 for i in range(80)], "volume": [100] * 80})
    result = add_indicators(df)
    assert result["rsi"].iloc[-1] == 100

def test_rsi_is_neutral_for_flat_prices():
    df = pd.DataFrame({"close": [100] * 80, "volume": [100] * 80})
    result = add_indicators(df)
    assert result["rsi"].iloc[-1] == 50
