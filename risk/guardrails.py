"""Display-only risk guardrails. This module does not place or size orders."""
from dataclasses import dataclass

@dataclass(frozen=True)
class RiskLimits:
    risk_per_trade_pct: float = 0.5
    daily_loss_limit_pct: float = 1.5
    max_open_positions: int = 2

    def validate(self) -> None:
        if not 0 < self.risk_per_trade_pct <= 0.5:
            raise ValueError("Per-trade risk must be between 0 and 0.5 percent.")
        if not 0 < self.daily_loss_limit_pct <= 1.5:
            raise ValueError("Daily loss limit must be between 0 and 1.5 percent.")
        if not 1 <= self.max_open_positions <= 2:
            raise ValueError("Maximum open positions must be 1 or 2.")
