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

- The Streamlit dashboard also opens a public Binance Spot WebSocket trade stream for BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, and XRPUSDT. Live price cards refresh with the dashboard rerun (3-second interval) and change on actual trade events; there is no guarantee of one update per second. This feed is read-only and independent of the five-minute candle scanner.

## GitHub-hosted dashboard and automation

- Public dashboard: https://mmmazharali62-maker.github.io/binance-ai-trader/
- The Pages dashboard is a static website. It displays the latest committed scan and research reports; it does not run the Python scanner in the browser.
- The dashboard refresh button and its 60-second refresh cycle fetch the newest report already published to Pages; they do not trigger a new GitHub Actions scan. The embedded report is used only if the published JSON cannot be fetched.
- The dashboard marks old reports as delayed/stale and incomplete symbol scans as partial. A green live-price stream does not mean the slower indicator scanner has produced a new report.
- An optional read-only FastAPI service is scaffolded in `backend/` and can stream public Binance Spot trades. It is **not publicly deployed**; the dashboard does not depend on it for its browser-based public Binance stream.
- No paid hosting or card is required to use the current GitHub Pages dashboard and scheduled scanner. A separately hosted API is optional; providers may require billing details and free tiers may sleep, so do not assume 24/7 uptime. Only configure `api-config.js` after a backend URL is genuinely deployed and tested.
- GitHub Actions requests a read-only Binance Spot scan on a five-minute schedule. GitHub scheduled workflows are best-effort and may start late; this is not a real-time service or guaranteed uptime.
- The current scanner watches BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, and XRPUSDT. It evaluates fully closed 15m, 1h, 4h, and 1d candles.
- The scanner uses deterministic EMA/RSI/ATR and multi-timeframe alignment rules. It is not an autonomous LLM trader and an alignment score is not a probability of profit.
- A displayed WAIT is a valid result. Do not interpret a missing update as a trade signal.

## Current features
- Public Binance Spot candles for selected trading pairs and timeframes.
- EMA/RSI indicators and exchange symbol/filter information.
- Historical backtesting with fees and adverse-slippage assumptions, chronological training/validation splits, walk-forward checks, and a final untouched 20% holdout excluded from parameter comparisons.
- Persistent simulated wallet with paper BUY/SELL, stop-loss/take-profit exits, fees, and trade history.
- GitHub Actions scheduled market scans that commit the latest report and virtual wallet state to the repository.
- Automated unit tests via GitHub Actions.

## Current limitations
- The paper wallet is persisted as a versioned JSON file in the GitHub repository. This is suitable for a small educational simulation, not a production trading ledger.
- Backtesting models configurable fees and illustrative adverse slippage, but still omits spread, market impact, latency, partial fills, taxes, and full portfolio/exchange execution constraints.
- No Binance account connection, Spot Testnet order adapter, or live order execution exists.
- A green CI check confirms automated tests passed; it does not mean the app is deployed or proven profitable.

## Roadmap
1. Validate scheduled market-data scans and repository-persisted paper state.\n2. Keep the final chronological 20% holdout untouched; do not tune strategies against it.
2. Improve paper portfolio accounting, audit logs, and dashboard reporting.
3. Add optional external AI analysis only after defining provider, cost, and privacy controls.
4. Consider a separately reviewed Spot Testnet adapter only after extensive paper testing.

No automatic live trading will be enabled by default.
