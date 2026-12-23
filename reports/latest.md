# Binance Spot Market Scan

- Generated (UTC): 2026-12-23T06:38:20.275821+00:00
- Mode: **PAPER / READ-ONLY**
- Real orders: **DISABLED**
- Analysis: EMA 7/25 + RSI 14; 15m/1h/4h trend check; ATR risk references.
- Levels and signals are educational estimates, not trade recommendations.

| Pair | Price (USDT) | RSI 1h | 15m | 4h | Alignment | Result |
|---|---:|---:|---|---|---:|---|
| BTCUSDT | 47110.88 | 56.86 | DOWN | UP | 75/100 | WAIT |
| ETHUSDT | 1521.91 | 55.63 | UP | UP | 100/100 | WATCH BUY |
| BNBUSDT | 449.2 | 50.12 | DOWN | UP | 75/100 | WAIT |
| SOLUSDT | 58.4 | 48.74 | DOWN | UP | 35/100 | WAIT |
| XRPUSDT | 0.7644 | 53.28 | DOWN | DOWN | 40/100 | WAIT |

## Paper portfolio (virtual funds only)

- Virtual equity: 994.4852 USDT
- Available USDT: 944.5352
- Open positions: 1
- Realized P/L: -5.4648 USDT
- Real Binance orders: **DISABLED**
- ETHUSDT: simulated buy at 1521.91 USDT; no real order sent
- BNBUSDT: simulated exit (STOP_LOSS), P/L -0.9005 USDT
- SOLUSDT: simulated exit (STOP_LOSS), P/L -1.2126 USDT

## Explainable decision notes

- **BTCUSDT** — The configured checks are mixed; wait for clearer alignment. Score 75/100 (PARTIAL ALIGNMENT).
  - Risk flag: 15m trend is not upward.
- **ETHUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **BNBUSDT** — The configured checks are mixed; wait for clearer alignment. Score 75/100 (PARTIAL ALIGNMENT).
  - Risk flag: 15m trend is not upward.
- **SOLUSDT** — The configured checks are mixed; wait for clearer alignment. Score 35/100 (WEAK ALIGNMENT).
  - Risk flag: 15m trend is not upward.
  - Risk flag: 1h RSI is below the preferred momentum band.
- **XRPUSDT** — The higher-timeframe trend is down; the setup is not suitable for a Spot buy watchlist. Score 40/100 (WEAK ALIGNMENT).
  - Risk flag: 4h trend is not upward.
  - Risk flag: 15m trend is not upward.

## Signal notes

- **BTCUSDT** — The multi-timeframe conditions are not aligned.
- **ETHUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **BNBUSDT** — The multi-timeframe conditions are not aligned.
- **SOLUSDT** — The multi-timeframe conditions are not aligned.
- **XRPUSDT** — Trend conditions are not suitable for a Spot buy watchlist.

## Illustrative risk plans (not orders)

- **BTCUSDT**: entry ref 47110.88, stop ref 46185.80658409, target ref 48961.02683182; support 47093.33, resistance 47264.96.
- **ETHUSDT**: entry ref 1521.91, stop ref 1492.68046787, target ref 1580.36906426; support 1520.84, resistance 1524.46.
- **BNBUSDT**: entry ref 449.2, stop ref 441.84120888, target ref 463.91758223; support 448.5, resistance 451.3.
- **SOLUSDT**: entry ref 58.4, stop ref 57.12127391, target ref 60.95745218; support 58.31, resistance 58.69.
- **XRPUSDT**: entry ref 0.7644, stop ref 0.75079817, target ref 0.79160367; support 0.7614, resistance 0.7667.
