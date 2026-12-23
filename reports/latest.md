# Binance Spot Market Scan

- Generated (UTC): 2026-12-23T18:11:13.167556+00:00
- Mode: **PAPER / READ-ONLY**
- Real orders: **DISABLED**
- Analysis: EMA 7/25 + RSI 14; 15m/1h/4h trend check; ATR risk references.
- Levels and signals are educational estimates, not trade recommendations.

| Pair | Price (USDT) | RSI 1h | 15m | 4h | Alignment | Result |
|---|---:|---:|---|---|---:|---|
| BTCUSDT | 46948.54 | 52.73 | DOWN | UP | 75/100 | WAIT |
| ETHUSDT | 1514.32 | 52.03 | UP | UP | 100/100 | WAIT |
| BNBUSDT | 451.1 | 52.76 | UP | UP | 100/100 | WATCH BUY |
| SOLUSDT | 59.08 | 54.19 | UP | UP | 100/100 | WATCH BUY |
| XRPUSDT | 0.7672 | 54.11 | UP | DOWN | 65/100 | WAIT |

## Paper portfolio (virtual funds only)

- Virtual equity: 994.1361 USDT
- Available USDT: 844.5352
- Open positions: 3
- Realized P/L: -5.4648 USDT
- Real Binance orders: **DISABLED**
- BNBUSDT: simulated buy at 451.1 USDT; no real order sent
- SOLUSDT: simulated buy at 59.08 USDT; no real order sent

## Explainable decision notes

- **BTCUSDT** — The configured checks are mixed; wait for clearer alignment. Score 75/100 (PARTIAL ALIGNMENT).
  - Risk flag: 15m trend is not upward.
- **ETHUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **BNBUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **SOLUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **XRPUSDT** — The higher-timeframe trend is down; the setup is not suitable for a Spot buy watchlist. Score 65/100 (PARTIAL ALIGNMENT).
  - Risk flag: 4h trend is not upward.

## Signal notes

- **BTCUSDT** — The multi-timeframe conditions are not aligned.
- **ETHUSDT** — The multi-timeframe conditions are not aligned.
- **BNBUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **SOLUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **XRPUSDT** — Trend conditions are not suitable for a Spot buy watchlist.

## Illustrative risk plans (not orders)

- **BTCUSDT**: entry ref 46948.54, stop ref 46199.13390654, target ref 48447.35218693; support 46938.51, resistance 46957.81.
- **ETHUSDT**: entry ref 1514.32, stop ref 1489.48595989, target ref 1563.98808023; support 1513.92, resistance 1514.89.
- **BNBUSDT**: entry ref 451.1, stop ref 445.41201316, target ref 462.47597368; support 451.0, resistance 451.3.
- **SOLUSDT**: entry ref 59.08, stop ref 58.04198956, target ref 61.15602089; support 59.04, resistance 59.19.
- **XRPUSDT**: entry ref 0.7672, stop ref 0.7558653, target ref 0.78986939; support 0.7665, resistance 0.7679.
