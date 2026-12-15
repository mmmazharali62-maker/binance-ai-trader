# Binance Spot Trading Lab (Safe Starter)

A beginner-friendly Binance Spot market-research and paper-trading project. **Real-money orders are not implemented and cannot be enabled in this version.**

## Safety first
- Public market data only; no Binance API key or secret is needed.
- No futures, margin, borrowing, or leverage.
- Indicator states are educational examples, not trade recommendations.
- Never commit API keys. Do not share API secrets, passwords, or 2FA codes in chat.
- Paper results do not predict live results or guarantee profit.

## Run the dashboard
See [DEPLOYMENT.md](DEPLOYMENT.md) for Streamlit Community Cloud and Windows setup instructions.

Main app: `dashboard/app.py`

## Current features
- Public Binance Spot candles for selected trading pairs and timeframes.
- EMA/RSI indicators and exchange symbol/filter information.
- Simplified historical backtesting with a fee assumption.
- Session-only simulated wallet with paper BUY/SELL and trade history.
- Automated unit tests via GitHub Actions.

## Current limitations
- Paper wallet is in-memory for the current Streamlit session; it is not a persistent database.
- Backtesting omits spread, slippage, latency, partial fills, taxes, and full portfolio/exchange execution constraints.
- No Binance account connection, Spot Testnet order adapter, or live order execution exists.
- A green CI check confirms automated tests passed; it does not mean the app is deployed or proven profitable.

## Roadmap
1. Validate market-data and dashboard behavior in a hosted environment.
2. Expand paper-trading tests, persistence, and audit logs.
3. Add a separately reviewed Binance Spot Testnet adapter with strict limits.
4. Consider any real-money functionality only after extensive testing and explicit user approval.

No automatic live trading will be enabled by default.
