import pandas as pd
import pytest
from backtest.engine import run_backtest
from automation.backtest_eval import compare_strategy_parameters, evaluate_untouched_holdout
from strategy.indicators import add_indicators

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



def test_backtest_reports_risk_and_benchmark_metrics():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    result = run_backtest(df, fee_rate=0.001, initial_cash=1000)
    assert result["mode"] == "HISTORICAL BACKTEST ONLY"
    assert result["orders_enabled"] is False
    assert "max_drawdown_pct" in result
    assert "buy_hold_return_pct" in result
    assert "total_fees_quote" in result
    assert isinstance(result["equity_curve"], list)


def test_backtest_rejects_invalid_fee_rate():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({"close": close, "volume": [100] * len(close)})
    with pytest.raises(ValueError):
        run_backtest(df, fee_rate=1.0)


def test_backtest_rejects_non_positive_prices():
    close = [100 + i * 0.5 for i in range(80)]
    close[50] = 0
    df = pd.DataFrame({"close": close, "volume": [100] * len(close)})
    with pytest.raises(ValueError):
        run_backtest(df)


def test_backtest_counts_fees_and_never_enables_orders():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    result = run_backtest(df)
    assert result["total_fees_quote"] >= 0
    assert result["orders_enabled"] is False


def test_out_of_sample_mode_only_trades_after_chronological_split():
    close = [100 + i * 0.5 for i in range(120)]
    df = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    split = 80
    result = run_backtest(df, start_index=split)
    assert all(t["entry_index"] >= split and t["exit_index"] >= split for t in result["trades"])
    assert len(result["equity_curve"]) == len(df) - split - 1  # first RSI row is dropped during warm-up
    assert result["orders_enabled"] is False

def test_out_of_sample_start_index_must_be_valid():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({"close": close, "volume": [100] * len(close)})
    with pytest.raises(ValueError):
        run_backtest(df, start_index=0)


def test_adverse_slippage_reduces_backtest_equity():
    close = [100 + i * 0.5 for i in range(120)]
    df = pd.DataFrame({'open': close, 'close': close, 'volume': [100] * len(close)})
    baseline = run_backtest(df, fee_rate=0.001, slippage_rate=0.0)
    stressed = run_backtest(df, fee_rate=0.001, slippage_rate=0.001)
    assert stressed['final_equity'] <= baseline['final_equity']
    assert stressed['slippage_rate_per_side'] == 0.001
    assert stressed['orders_enabled'] is False


def test_backtest_rejects_invalid_slippage_rate():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({'close': close, 'volume': [100] * len(close)})
    with pytest.raises(ValueError):
        run_backtest(df, slippage_rate=1.0)



def test_backtest_rejects_duplicate_open_time():
    close = [100 + i * 0.5 for i in range(80)]
    open_time = list(range(80))
    open_time[40] = open_time[39]
    df = pd.DataFrame({
        "open_time": open_time,
        "close": close,
        "volume": [100] * len(close),
    })
    with pytest.raises(ValueError, match="duplicate candles"):
        run_backtest(df)


def test_backtest_rejects_non_chronological_open_time():
    close = [100 + i * 0.5 for i in range(80)]
    open_time = list(range(80))
    open_time[40], open_time[41] = open_time[41], open_time[40]
    df = pd.DataFrame({
        "open_time": open_time,
        "close": close,
        "volume": [100] * len(close),
    })
    with pytest.raises(ValueError, match="chronological"):
        run_backtest(df)


def test_backtest_rejects_inconsistent_ohlc():
    close = [100 + i * 0.5 for i in range(80)]
    df = pd.DataFrame({
        "open": close,
        "high": [value + 1 for value in close],
        "low": [value - 1 for value in close],
        "close": close,
        "volume": [100] * len(close),
    })
    df.loc[40, "high"] = df.loc[40, "close"] - 1
    with pytest.raises(ValueError, match="High price is inconsistent"):
        run_backtest(df)



def test_backtest_accepts_explicit_indicator_parameters():
    close = [100 + i * 0.5 for i in range(120)]
    df = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    result = run_backtest(df, fast_period=9, slow_period=30, rsi_period=10)
    assert result["strategy_parameters"] == {"fast_ema": 9, "slow_ema": 30, "rsi_period": 10}
    assert result["orders_enabled"] is False


@pytest.mark.parametrize("kwargs", [
    {"fast_period": 0},
    {"slow_period": -1},
    {"rsi_period": 0},
    {"fast_period": 25, "slow_period": 25},
    {"fast_period": 30, "slow_period": 10},
])
def test_backtest_rejects_invalid_indicator_parameters(kwargs):
    close = [100 + i * 0.5 for i in range(120)]
    df = pd.DataFrame({"close": close, "volume": [100] * len(close)})
    with pytest.raises(ValueError):
        run_backtest(df, **kwargs)



def test_strategy_parameter_comparison_uses_same_costs_and_oos_window():
    close = [100 + i * 0.2 + (i % 7) * 0.1 for i in range(180)]
    frame = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    results = compare_strategy_parameters(frame, split_index=120)
    assert len(results) == 4
    assert {item["name"] for item in results} == {
        "EMA 7/25 + RSI 14 (baseline)", "EMA 9/30 + RSI 14",
        "EMA 12/36 + RSI 14", "EMA 5/20 + RSI 10",
    }
    assert all(item["fee_rate_per_side"] == 0.001 for item in results)
    assert all(item["slippage_rate_per_side"] == 0.0005 for item in results)
    assert all("oos_return_pct" in item and "oos_max_drawdown_pct" in item for item in results)



def test_untouched_holdout_only_trades_after_final_split_and_reports_costs():
    close = [100 + i * 0.2 + (i % 9) * 0.15 for i in range(240)]
    frame = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    prepared_length = len(add_indicators(frame).dropna(subset=["ema_fast", "ema_slow", "rsi"]))
    split = int(prepared_length * 0.80)
    result = evaluate_untouched_holdout(frame, holdout_start_index=split)
    assert result["history_fraction_pct"] == pytest.approx(80.0, abs=0.1)
    assert result["test_candles"] > 0
    assert result["fee_rate_per_side"] == 0.001
    assert result["slippage_rate_per_side"] == 0.0005
    assert "untouched final 20%" in result["method"]


def test_untouched_holdout_rejects_invalid_split():
    close = [100 + i * 0.2 for i in range(120)]
    frame = pd.DataFrame({"open": close, "close": close, "volume": [100] * len(close)})
    with pytest.raises(ValueError):
        evaluate_untouched_holdout(frame, holdout_start_index=10)
