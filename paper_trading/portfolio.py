"""In-memory paper portfolio. This module never connects to an exchange."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PaperPortfolio:
    starting_cash: float = 1000.0
    fee_rate: float = 0.001
    cash: float = field(init=False)
    positions: dict[str, dict[str, float]] = field(default_factory=dict)
    trades: list[dict[str, float | str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.starting_cash <= 0:
            raise ValueError("starting_cash must be positive")
        if not 0 <= self.fee_rate <= 0.02:
            raise ValueError("fee_rate must be between 0 and 0.02")
        self.cash = float(self.starting_cash)

    def buy(self, symbol: str, quote_amount: float, price: float) -> dict:
        symbol = symbol.upper().strip()
        if not symbol or quote_amount <= 0 or price <= 0:
            raise ValueError("symbol, quote_amount and price must be valid and positive")
        if quote_amount > self.cash + 1e-9:
            raise ValueError("Insufficient paper cash")
        quantity = (quote_amount * (1 - self.fee_rate)) / price
        fee = quote_amount * self.fee_rate
        position = self.positions.setdefault(symbol, {"quantity": 0.0, "cost_basis": 0.0})
        position["quantity"] += quantity
        position["cost_basis"] += quote_amount
        self.cash -= quote_amount
        trade = {"side": "BUY", "symbol": symbol, "price": price, "quantity": quantity,
                 "quote_amount": quote_amount, "fee": fee, "realized_pnl": 0.0}
        self.trades.append(trade)
        return trade.copy()

    def sell(self, symbol: str, quantity: float, price: float) -> dict:
        symbol = symbol.upper().strip()
        if not symbol or quantity <= 0 or price <= 0:
            raise ValueError("symbol, quantity and price must be valid and positive")
        position = self.positions.get(symbol)
        if not position or quantity > position["quantity"] + 1e-12:
            raise ValueError("Insufficient paper position")
        gross = quantity * price
        fee = gross * self.fee_rate
        net = gross - fee
        fraction = quantity / position["quantity"]
        allocated_cost = position["cost_basis"] * fraction
        position["quantity"] -= quantity
        position["cost_basis"] -= allocated_cost
        if position["quantity"] <= 1e-12:
            self.positions.pop(symbol, None)
        self.cash += net
        trade = {"side": "SELL", "symbol": symbol, "price": price, "quantity": quantity,
                 "quote_amount": gross, "fee": fee, "realized_pnl": net - allocated_cost}
        self.trades.append(trade)
        return trade.copy()

    def equity(self, prices: dict[str, float]) -> float:
        value = self.cash
        for symbol, position in self.positions.items():
            price = prices.get(symbol)
            if price is None or price <= 0:
                raise ValueError(f"A positive mark price is required for {symbol}")
            value += position["quantity"] * price
        return value
