import pytest

from paper.simulator import PaperWallet
from risk.trade_plan import build_spot_plan
from strategy.levels import add_atr, support_resistance
import pandas as pd


def test_paper_buy_and_sell_apply_fees():
    wallet = PaperWallet(quote_balance=1000, fee_rate=0.001)
    bought = wallet.buy(100, 100)
    assert bought["side"] == "PAPER_BUY"
    assert wallet.quote_balance == pytest.approx(900)
    assert wallet.base_balance == pytest.approx(0.999)
    sold = wallet.sell(110, wallet.base_balance)
    assert sold["side"] == "PAPER_SELL"
    assert wallet.base_balance == pytest.approx(0)
    assert wallet.quote_balance > 1000


def test_paper_wallet_rejects_overspend():
    wallet = PaperWallet(quote_balance=10)
    with pytest.raises(ValueError):
        wallet.buy(100, 11)


def test_trade_plan_is_display_only_and_positive():
    plan = build_spot_plan(100, 2, 95, 108)
    assert plan["stop_reference"] == 97
    assert plan["take_profit_reference"] == 106
    assert plan["is_order"] is False


def test_atr_and_support_resistance():
    frame = pd.DataFrame({
        "high": [10, 11, 12, 13, 14, 15],
        "low": [8, 9, 10, 11, 12, 13],
        "close": [9, 10, 11, 12, 13, 14],
    })
    out = add_atr(frame, period=3)
    assert out["atr"].iloc[-1] > 0
    levels = support_resistance(frame, lookback=5)
    assert levels["support"] == 13
    assert levels["resistance"] == 15
