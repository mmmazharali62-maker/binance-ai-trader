# Binance Spot Market Scan

- Generated (UTC): 2026-12-17T22:28:12.703023+00:00
- Mode: **PAPER / READ-ONLY**
- Real orders: **DISABLED**
- Analysis: EMA 7/25 + RSI 14; 15m/1h/4h trend check; ATR risk references.
- Levels and signals are educational estimates, not trade recommendations.

| Pair | Price (USDT) | RSI 1h | 15m | 4h | Alignment | Result |
|---|---:|---:|---|---|---:|---|
| BTCUSDT | 45990.49 | 59.85 | UP | DOWN | 65/100 | WAIT |
| ETHUSDT | 1490.99 | 76.28 | UP | UP | 60/100 | WAIT |
| BNBUSDT | 445.8 | 68.18 | UP | UP | 80/100 | WAIT |
| SOLUSDT | 57.91 | 64.42 | UP | UP | 100/100 | WATCH BUY |
| XRPUSDT | 0.7803 | 65.85 | UP | UP | 80/100 | WATCH BUY |

## Paper portfolio (virtual funds only)

- Virtual equity: 999.9000 USDT
- Available USDT: 900.0000
- Open positions: 2
- Realized P/L: 0.0000 USDT
- Real Binance orders: **DISABLED**
- SOLUSDT: simulated buy at 57.91 USDT; no real order sent
- XRPUSDT: simulated buy at 0.7803 USDT; no real order sent

## Explainable decision notes

- **BTCUSDT** — The higher-timeframe trend is down; the setup is not suitable for a Spot buy watchlist. Score 65/100 (PARTIAL ALIGNMENT).
  - Risk flag: 4h trend is not upward.
- **ETHUSDT** — Momentum is extended; wait for conditions to cool rather than chase price. Score 60/100 (PARTIAL ALIGNMENT).
  - Risk flag: 1h RSI is above 70; overbought-condition warning.
- **BNBUSDT** — The configured checks are mixed; wait for clearer alignment. Score 80/100 (STRONG ALIGNMENT).
  - Risk flag: Momentum may be extended; avoid chasing.
- **SOLUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **XRPUSDT** — The configured checks are mixed; wait for clearer alignment. Score 80/100 (STRONG ALIGNMENT).
  - Risk flag: Momentum may be extended; avoid chasing.

## Signal notes

- **BTCUSDT** — Trend conditions are not suitable for a Spot buy watchlist.
- **ETHUSDT** — The multi-timeframe conditions are not aligned.
- **BNBUSDT** — The multi-timeframe conditions are not aligned.
- **SOLUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **XRPUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.

## Illustrative risk plans (not orders)

- **BTCUSDT**: entry ref 45990.49, stop ref 45212.29564932, target ref 47546.87870136; support 45855.58, resistance 46223.66.
- **ETHUSDT**: entry ref 1490.99, stop ref 1464.74162723, target ref 1543.48674553; support 1487.73, resistance 1492.57.
- **BNBUSDT**: entry ref 445.8, stop ref 440.07889642, target ref 457.24220716; support 445.0, resistance 446.5.
- **SOLUSDT**: entry ref 57.91, stop ref 56.96278448, target ref 59.80443104; support 57.86, resistance 57.95.
- **XRPUSDT**: entry ref 0.7803, stop ref 0.76709503, target ref 0.80670994; support 0.7796, resistance 0.7807.
