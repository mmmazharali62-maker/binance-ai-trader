import pandas as pd
import pytest

from automation.market_scan import keep_closed_candles


def test_keep_closed_candles_excludes_currently_forming_candle():
    frame = pd.DataFrame({
        "open_time": [0, 60_000, 120_000],
        "close_time": [59_999, 119_999, 179_999],
        "close": [10.0, 11.0, 12.0],
    })
    result = keep_closed_candles(frame, server_time_ms=150_000)
    assert result["close"].tolist() == [10.0, 11.0]
    assert result["open_time"].tolist() == [0, 60_000]


def test_keep_closed_candles_refuses_missing_close_time():
    with pytest.raises(ValueError, match="missing close_time"):
        keep_closed_candles(pd.DataFrame({"close": [10.0]}), 100_000)


def test_keep_closed_candles_refuses_when_none_are_closed():
    frame = pd.DataFrame({"close_time": [100, 200], "close": [10.0, 11.0]})
    with pytest.raises(RuntimeError, match="No fully closed candles"):
        keep_closed_candles(frame, server_time_ms=100)
