import pytest

from paper_trading.portfolio import PaperPortfolio


def test_buy_reduces_cash_and_records_fee():
    wallet = PaperPortfolio(starting_cash=1000, fee_rate=0.001)
    trade = wallet.buy("BTCUSDT", 100, 50000)
    assert wallet.cash == pytest.approx(900)
    assert trade["quantity"] == pytest.approx(0.001998)
    assert trade["fee"] == pytest.approx(0.1)
    assert wallet.positions["BTCUSDT"]["cost_basis"] == pytest.approx(100)


def test_sell_calculates_realized_profit_after_fees():
    wallet = PaperPortfolio(starting_cash=1000, fee_rate=0.001)
    bought = wallet.buy("BTCUSDT", 100, 50000)
    trade = wallet.sell("BTCUSDT", bought["quantity"], 55000)
    assert trade["realized_pnl"] > 0
    assert "BTCUSDT" not in wallet.positions
    assert wallet.cash > 1000


def test_partial_sell_keeps_remaining_position():
    wallet = PaperPortfolio(starting_cash=1000)
    bought = wallet.buy("ETHUSDT", 200, 2000)
    wallet.sell("ETHUSDT", bought["quantity"] / 2, 2100)
    assert wallet.positions["ETHUSDT"]["quantity"] == pytest.approx(bought["quantity"] / 2)


def test_rejects_overspending_and_overselling():
    wallet = PaperPortfolio(starting_cash=100)
    with pytest.raises(ValueError, match="Insufficient paper cash"):
        wallet.buy("BTCUSDT", 101, 50000)
    bought = wallet.buy("BTCUSDT", 50, 50000)
    with pytest.raises(ValueError, match="Insufficient paper position"):
        wallet.sell("BTCUSDT", bought["quantity"] + 1, 50000)


def test_equity_requires_price_for_each_open_position():
    wallet = PaperPortfolio()
    wallet.buy("BTCUSDT", 100, 50000)
    with pytest.raises(ValueError, match="positive mark price"):
        wallet.equity({})
    assert wallet.equity({"BTCUSDT": 50000}) > wallet.cash
