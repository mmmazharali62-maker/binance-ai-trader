# Binance Spot Market Scan

- Generated (UTC): 2026-12-18T22:15:21.428989+00:00
- Mode: **PAPER / READ-ONLY**
- Real orders: **DISABLED**
- Analysis: EMA 7/25 + RSI 14; 15m/1h/4h trend check; ATR risk references.
- Levels and signals are educational estimates, not trade recommendations.

| Pair | Price (USDT) | RSI 1h | 15m | 4h | Alignment | Result |
|---|---:|---:|---|---|---:|---|
| BTCUSDT | 46027.35 | 63.22 | UP | DOWN | 65/100 | WAIT |
| ETHUSDT | 1528.19 | 73.87 | UP | UP | 60/100 | WAIT |
| BNBUSDT | 446.3 | 66.14 | UP | UP | 80/100 | WATCH BUY |
| SOLUSDT | 58.21 | 65.67 | UP | UP | 80/100 | WATCH BUY |
| XRPUSDT | 0.7771 | 61.12 | UP | UP | 100/100 | WATCH BUY |

## Paper portfolio (virtual funds only)

- Virtual equity: 999.7732 USDT
- Available USDT: 798.1394
- Open positions: 4
- Realized P/L: -1.8606 USDT
- Real Binance orders: **DISABLED**
- BNBUSDT: simulated buy at 446.3 USDT; no real order sent
- SOLUSDT: simulated buy at 58.21 USDT; no real order sent

## Explainable decision notes

- **BTCUSDT** — The higher-timeframe trend is down; the setup is not suitable for a Spot buy watchlist. Score 65/100 (PARTIAL ALIGNMENT).
  - Risk flag: 4h trend is not upward.
- **ETHUSDT** — Momentum is extended; wait for conditions to cool rather than chase price. Score 60/100 (PARTIAL ALIGNMENT).
  - Risk flag: 1h RSI is above 70; overbought-condition warning.
- **BNBUSDT** — The configured checks are mixed; wait for clearer alignment. Score 80/100 (STRONG ALIGNMENT).
  - Risk flag: Momentum may be extended; avoid chasing.
- **SOLUSDT** — The configured checks are mixed; wait for clearer alignment. Score 80/100 (STRONG ALIGNMENT).
  - Risk flag: Momentum may be extended; avoid chasing.
- **XRPUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).

## Signal notes

- **BTCUSDT** — Trend conditions are not suitable for a Spot buy watchlist.
- **ETHUSDT** — The multi-timeframe conditions are not aligned.
- **BNBUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **SOLUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **XRPUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.

## Illustrative risk plans (not orders)

- **BTCUSDT**: entry ref 46027.35, stop ref 45209.29592982, target ref 47663.45814036; support 45855.58, resistance 46222.0.
- **ETHUSDT**: entry ref 1528.19, stop ref 1496.0675416, target ref 1592.4349168; support 1496.34, resistance 1539.77.
- **BNBUSDT**: entry ref 446.3, stop ref 439.77404875, target ref 459.3519025; support 445.0, resistance 446.5.
- **SOLUSDT**: entry ref 58.21, stop ref 57.09206559, target ref 60.44586881; support 57.86, resistance 58.51.
- **XRPUSDT**: entry ref 0.7771, stop ref 0.76384892, target ref 0.80360216; support 0.7757, resistance 0.7777.
