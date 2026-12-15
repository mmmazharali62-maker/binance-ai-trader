import pandas as pd
import pytest
from backtest.engine import run_backtest

def test_backtest_rejects_short_history():
    df = pd.DataFrame({"close": range(1, 10), "volume": [100] * 9})
    with pytest.raises(ValueError):
        run_backtest(df)

def test_backtest_returns_metrics():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    result = run_backtest(df)
    assert "return_pct" in result
    assert result["final_equity"] > 0
