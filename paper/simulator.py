"""A small deterministic paper wallet simulator; no real orders."""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class PaperWallet:
    quote_balance: float = 1000.0
    base_balance: float = 0.0
    fee_rate: float = 0.001

    def __post_init__(self) -> None:
        if self.quote_balance < 0 or self.base_balance < 0:
            raise ValueError("Balances cannot be negative")
        if not 0 <= self.fee_rate < 0.05:
            raise ValueError("Fee rate must be between 0 and 5 percent")

    def buy(self, price: float, quote_amount: float) -> dict:
        if price <= 0 or quote_amount <= 0:
            raise ValueError("price and quote_amount must be positive")
        if quote_amount > self.quote_balance:
            raise ValueError("Insufficient paper quote balance")
        fee = quote_amount * self.fee_rate
        quantity = (quote_amount - fee) / price
        self.quote_balance -= quote_amount
        self.base_balance += quantity
        return {"side": "PAPER_BUY", "price": price, "quote_spent": quote_amount,
                "quantity": quantity, "fee_quote": fee}

    def sell(self, price: float, base_amount: float) -> dict:
        if price <= 0 or base_amount <= 0:
            raise ValueError("price and base_amount must be positive")
        if base_amount > self.base_balance:
            raise ValueError("Insufficient paper base balance")
        gross = price * base_amount
        fee = gross * self.fee_rate
        proceeds = gross - fee
        self.base_balance -= base_amount
        self.quote_balance += proceeds
        return {"side": "PAPER_SELL", "price": price, "base_sold": base_amount,
                "quote_received": proceeds, "fee_quote": fee}

    def equity(self, mark_price: float) -> float:
        if mark_price <= 0:
            raise ValueError("mark_price must be positive")
        return self.quote_balance + self.base_balance * mark_price

    def snapshot(self, mark_price: float) -> dict:
        return {**asdict(self), "mark_price": mark_price, "equity": self.equity(mark_price),
                "mode": "PAPER ONLY", "real_orders_enabled": False}
