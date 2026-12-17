# Binance AI Trader — Project Specification

## Purpose
Build a transparent Binance Spot market-monitoring and, only after validation and explicit authorization, automated trading system. The goal is to monitor markets continuously, evaluate setups, enforce risk limits, and manage orders with a complete audit trail. Profit is not guaranteed.

## Current implementation (verified in repository)
- GitHub Pages dashboard for reports and paper portfolio.
- GitHub Actions scheduled scanner (5-minute cron; best effort, not real-time or guaranteed).
- Public Binance Spot market data for BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT.
- Deterministic EMA/RSI/ATR and multi-timeframe rule-based analysis. This is not an LLM that predicts prices.
- Browser-side public Binance WebSocket trade stream for live price display. The browser stream is separate from the periodic scanner.
- Paper trading state and performance summaries.
- Historical backtest and walk-forward evaluation.
- Real exchange order placement is not implemented/enabled.
- FastAPI read-only backend scaffold exposes `/health` and `/market/prices`; browser CORS is restricted to the GitHub Pages origin. Backend is not yet deployed.

## Data freshness definitions
- Live price: event-driven public WebSocket updates when a trade occurs; not a fixed one-second update guarantee.
- Strategy report: updated by GitHub Actions scheduled scans, normally targeted every five minutes but subject to queue delays.
- A WebSocket price update does not automatically recalculate closed-candle indicators or create an order.
- GitHub Pages is static hosting. It does not run a persistent process or securely hold exchange API credentials.

## Target architecture
1. Public market-data adapter: WebSocket trade and kline streams, reconnect logic, heartbeat, stale-feed detection, and REST recovery.
2. Persistent backend worker: always-on process in a suitable cloud host; owns strategy scheduling and exchange connectivity.
3. Browser integration: configure the deployed backend URL in the dashboard and display API health/data age; fail closed when unavailable.
4. Strategy service: closed-candle calculations, multi-timeframe confirmation, explicit entry/exit rules, and versioned strategy configuration.
5. Risk service: maximum per-trade risk, daily loss cap, position limits, symbol allowlist, quantity/precision checks, and kill switch.
6. Execution adapter: Binance Spot signed API requests, idempotent client order IDs, order-state reconciliation, and exchange-side protective orders where supported.
7. Database: encrypted secrets outside source control; durable orders, fills, balances, positions, signals, and audit events.
8. Dashboard: live feed status, per-symbol last trade time, signal rationale, paper/live mode separation, order status, and emergency stop.

## Delivery stages
- Stage 1 — Dashboard and read-only scanner: implemented.
- Stage 2 — Live browser price feed and visible feed health: in progress; browser verification still required.
- Stage 3 — Persistent backend and secure secret management: not implemented.
- Stage 4 — Paper execution parity, monitoring, and operational tests: not complete.
- Stage 5 — Binance Spot test environment integration and order reconciliation: not implemented.
- Stage 6 — Limited real Spot execution: blocked until the user explicitly authorizes it after test results and risk controls are reviewed.

## Safety defaults
- orders_enabled=false
- real_orders_enabled=false
- No withdrawal permission on exchange API keys.
- No futures, margin, or leverage in the initial scope.
- Never commit API keys or secrets to GitHub.
- Do not describe paper orders as real orders or a signal as a guaranteed prediction.
- A strategy must pass out-of-sample and forward paper testing before any live deployment. The existing historical research gate previously failed; it must be rerun and pass before considering real funds.

## Acceptance criteria for automated trading
- Stable backend operation with restart recovery and alerting.
- Live feed health and stale-data protection.
- Reproducible backtests and forward paper results including fees, spread, slippage, and realistic execution assumptions.
- Hard risk limits tested under failure scenarios.
- Binance test-order lifecycle fully reconciled (submit, partial fill, fill, cancel, reject, timeout).
- Explicit user authorization before enabling real orders.
