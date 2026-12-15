# Binance AI Trader (Safe Starter)

A beginner-friendly Binance Spot research and paper-trading project. **Live orders are intentionally not implemented or enabled.**

## Safety first
- Default mode is paper trading; no exchange API keys are required.
- No futures, margin, borrowing, or leverage.
- Signals are educational examples, not financial advice or guaranteed-profit strategies.
- Never commit API keys. If exchange connectivity is added later, use read-only/testnet keys first, disable withdrawals, and keep secrets in environment variables.
- Paper results do not predict live results. Test with realistic fees, slippage, outages, and out-of-sample data before considering any real-money use.

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run dashboard/app.py
```

The dashboard currently generates a transparent sample signal from public market candles. It does not place orders.

## Initial strategy prototype
- Markets: BTC/USDT and ETH/USDT
- Timeframes: 1h signal with 4h trend context
- Indicators: EMA 7/25, RSI 14, and volume context
- Risk limits are displayed as planning guardrails only; this prototype does not size or execute live orders.

## Roadmap
1. Safe project skeleton and indicator tests.
2. Public market-data adapter with retries and caching.
3. Historical backtesting with fees and slippage.
4. Persistent paper portfolio and audit log.
5. Binance Spot Testnet adapter, only after review.
6. Optional deployment with monitored secrets and explicit operator controls.

No automatic live trading will be enabled by default.
