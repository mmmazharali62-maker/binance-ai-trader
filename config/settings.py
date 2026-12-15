"""Central, conservative defaults for the starter application."""
from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    trading_mode: str = os.getenv("TRADING_MODE", "paper").lower()
    symbols: tuple[str, ...] = ("BTC/USDT", "ETH/USDT")
    signal_interval: str = "1h"
    confirmation_interval: str = "4h"
    fast_ema: int = 7
    slow_ema: int = 25
    rsi_period: int = 14
    max_risk_per_trade_pct: float = 0.5
    max_daily_loss_pct: float = 1.5
    max_open_positions: int = 2

SETTINGS = Settings()

if SETTINGS.trading_mode not in {"paper", "testnet"}:
    raise ValueError("Only paper or testnet modes are permitted in this starter.")
