"""Command-line sanity check for the safe starter."""
from config.settings import SETTINGS
from risk.guardrails import RiskLimits

if __name__ == "__main__":
    RiskLimits().validate()
    print(f"Binance AI Trader starter ready. Mode={SETTINGS.trading_mode}. Live trading is not available.")
