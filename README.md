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
- Persistent simulated wallet with paper BUY/SELL, stop-loss/take-profit exits, fees, and trade history.
- GitHub Actions scheduled market scans that commit the latest report and virtual wallet state to the repository.
- Automated unit tests via GitHub Actions.

## Current limitations
- The paper wallet is persisted as a versioned JSON file in the GitHub repository. This is suitable for a small educational simulation, not a production trading ledger.
- Backtesting omits spread, slippage, latency, partial fills, taxes, and full portfolio/exchange execution constraints.
- No Binance account connection, Spot Testnet order adapter, or live order execution exists.
- A green CI check confirms automated tests passed; it does not mean the app is deployed or proven profitable.

## Roadmap
1. Validate scheduled market-data scans and repository-persisted paper state.
2. Improve paper portfolio accounting, audit logs, and dashboard reporting.
3. Add optional external AI analysis only after defining provider, cost, and privacy controls.
4. Consider a separately reviewed Spot Testnet adapter only after extensive paper testing.

No automatic live trading will be enabled by default.
