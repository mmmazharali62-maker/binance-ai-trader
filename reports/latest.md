# Binance Spot Market Scan

- Generated (UTC): 2026-12-20T13:11:21.348826+00:00
- Mode: **PAPER / READ-ONLY**
- Real orders: **DISABLED**
- Analysis: EMA 7/25 + RSI 14; 15m/1h/4h trend check; ATR risk references.
- Levels and signals are educational estimates, not trade recommendations.

| Pair | Price (USDT) | RSI 1h | 15m | 4h | Alignment | Result |
|---|---:|---:|---|---|---:|---|
| BTCUSDT | 46511.36 | 45.46 | DOWN | UP | 35/100 | WAIT |
| ETHUSDT | 1555.34 | 56.38 | UP | UP | 100/100 | WATCH BUY |
| BNBUSDT | 450.5 | 46.64 | DOWN | UP | 35/100 | WAIT |
| SOLUSDT | 60.04 | 57.91 | UP | UP | 100/100 | WATCH BUY |
| XRPUSDT | 0.7844 | 47.26 | UP | UP | 60/100 | WAIT |

## Paper portfolio (virtual funds only)

- Virtual equity: 1001.4177 USDT
- Available USDT: 851.3548
- Open positions: 3
- Realized P/L: 1.3548 USDT
- Real Binance orders: **DISABLED**
- SOLUSDT: simulated buy at 60.04 USDT; no real order sent

## Explainable decision notes

- **BTCUSDT** — The configured checks are mixed; wait for clearer alignment. Score 35/100 (WEAK ALIGNMENT).
  - Risk flag: 15m trend is not upward.
  - Risk flag: 1h RSI is below the preferred momentum band.
- **ETHUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **BNBUSDT** — The configured checks are mixed; wait for clearer alignment. Score 35/100 (WEAK ALIGNMENT).
  - Risk flag: 15m trend is not upward.
  - Risk flag: 1h RSI is below the preferred momentum band.
- **SOLUSDT** — All configured trend and momentum checks align; monitor only, no order is implied. Score 100/100 (STRONG ALIGNMENT).
- **XRPUSDT** — The configured checks are mixed; wait for clearer alignment. Score 60/100 (PARTIAL ALIGNMENT).
  - Risk flag: 1h RSI is below the preferred momentum band.

## Signal notes

- **BTCUSDT** — Trend conditions are not suitable for a Spot buy watchlist.
- **ETHUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **BNBUSDT** — Trend conditions are not suitable for a Spot buy watchlist.
- **SOLUSDT** — 1h momentum is positive and both 15m and 4h EMA trends confirm.
- **XRPUSDT** — Trend conditions are not suitable for a Spot buy watchlist.

## Illustrative risk plans (not orders)

- **BTCUSDT**: entry ref 46511.36, stop ref 46085.97355582, target ref 47362.13288836; support 46491.49, resistance 46530.0.
- **ETHUSDT**: entry ref 1555.34, stop ref 1537.47884427, target ref 1591.06231146; support 1554.71, resistance 1557.59.
- **BNBUSDT**: entry ref 450.5, stop ref 446.72313, target ref 458.05373999; support 450.3, resistance 450.7.
- **SOLUSDT**: entry ref 60.04, stop ref 59.35653684, target ref 61.40692632; support 60.03, resistance 60.05.
- **XRPUSDT**: entry ref 0.7844, stop ref 0.77703295, target ref 0.7991341; support 0.7839, resistance 0.7845.
