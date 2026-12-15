import pytest
from paper_trading.portfolio import PaperPortfolio


def test_buy_and_sell_tracks_fees_and_realized_pnl():
    wallet = PaperPortfolio(starting_cash=100, fee_rate=0.01)
    bought = wallet.buy("BTCUSDT", 50, 10)
    assert bought["quantity"] == pytest.approx(4.95)
    assert wallet.cash == pytest.approx(50)
    sold = wallet.sell("BTCUSDT", bought["quantity"], 12)
    assert sold["realized_pnl"] > 0
    assert wallet.cash == pytest.approx(108.806)
    assert "BTCUSDT" not in wallet.positions


def test_rejects_overspend_and_oversell():
    wallet = PaperPortfolio(starting_cash=10)
    with pytest.raises(ValueError):
        wallet.buy("ETHUSDT", 11, 2)
    wallet.buy("ETHUSDT", 5, 2)
    with pytest.raises(ValueError):
        wallet.sell("ETHUSDT", 999, 2)


def test_equity_marks_open_positions():
    wallet = PaperPortfolio(starting_cash=100, fee_rate=0)
    wallet.buy("ETHUSDT", 20, 10)
    assert wallet.equity({"ETHUSDT": 12}) == pytest.approx(104)
