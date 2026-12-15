"""Read-only Binance market dashboard and research backtest. Never places orders."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from backtest.engine import run_backtest
from config.settings import SETTINGS
from exchange.public_client import BinancePublicClient
from risk.guardrails import RiskLimits
from strategy.indicators import add_indicators, classify_signal

st.set_page_config(page_title="Binance Spot Trading Lab", page_icon="📈", layout="wide")
st.title("Binance Spot — Market & Paper Trading Lab")
st.warning(
    "SAFE MODE: This dashboard reads public Binance market data only. "
    "It does not connect to your account and cannot place, cancel, or modify orders."
)
st.caption(
    "Research/education prototype. Indicator labels are not trade recommendations "
    "and backtest results do not predict future performance."
)

limits = RiskLimits()
limits.validate()
c1, c2, c3 = st.columns(3)
c1.metric("Mode", SETTINGS.trading_mode.upper())
c2.metric("Risk cap / trade", f"{limits.risk_per_trade_pct}%")
c3.metric("Daily loss guardrail", f"{limits.daily_loss_limit_pct}%")

st.subheader("Public Binance Spot market data")
client = BinancePublicClient()
symbol = st.selectbox("Trading pair", ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"])
interval = st.selectbox("Candle timeframe", ["15m", "1h", "4h", "1d"], index=1)
candle_count = st.select_slider("Historical candles", options=[100, 200, 300, 500, 750, 1000], value=500)

@st.cache_data(ttl=60, show_spinner=False)
def load_market(pair: str, timeframe: str, count: int):
    api = BinancePublicClient()
    candles = pd.DataFrame(api.klines(pair, timeframe, count))
    rules = api.exchange_info(pair)
    return candles, rules, api.server_time()

if st.button("Fetch latest public market data", type="primary"):
    try:
        with st.spinner("Fetching public candles and exchange rules…"):
            candles, rules, server_time = load_market(symbol, interval, candle_count)
        st.session_state["market_data"] = {
            "symbol": symbol, "interval": interval, "candles": candles,
            "rules": rules, "server_time": server_time,
        }
    except Exception as exc:
        st.error(f"Binance market-data request failed: {exc}")

market = st.session_state.get("market_data")
if market and market["symbol"] == symbol and market["interval"] == interval:
    candles = market["candles"].copy()
    rules = market["rules"]
    candles["close_time_utc"] = pd.to_datetime(candles["close_time"], unit="ms", utc=True)
    enriched = add_indicators(candles, SETTINGS.fast_ema, SETTINGS.slow_ema, SETTINGS.rsi_period)
    latest = enriched.iloc[-1]
    price_col, signal_col, min_col = st.columns(3)
    price_col.metric("Latest candle close", f'{latest["close"]:,.8g} USDT')
    signal_col.metric("Illustrative indicator state", classify_signal(enriched))
    min_value = rules.get("min_notional", 0)
    min_col.metric("Exchange minimum notional", f"{min_value:g} USDT" if min_value else "Not supplied")
    st.caption(
        f'Symbol status: {rules["status"]} · Spot allowed: {rules["spot_allowed"]} · '
        f'Binance server time: {pd.to_datetime(market["server_time"], unit="ms", utc=True)}'
    )
    st.line_chart(enriched.set_index("close_time_utc")[["close", "ema_fast", "ema_slow"]].tail(200))
    st.line_chart(enriched.set_index("close_time_utc")[["rsi"]].tail(200))
    with st.expander("Latest candle data"):
        st.dataframe(enriched.tail(15), use_container_width=True)
    with st.expander("Exchange order filters (reference only)"):
        st.json(rules["filters"])
    st.info(
        "Minimum notional is only one of several exchange filters. Quantity step size, "
        "price tick size, symbol status and other rules also apply. No order is being prepared or sent."
    )
else:
    st.info("Choose a pair/timeframe and fetch public market data to populate this section.")

st.divider()
st.subheader("Historical backtest (simplified research model)")
st.caption(
    "Runs on the fetched candle history only. The prototype uses a basic long-only EMA/RSI rule, "
    "a configurable fee assumption and next-candle execution approximation. It omits spread, "
    "slippage, partial fills, latency, tax and realistic portfolio constraints."
)
initial_cash = st.number_input("Hypothetical starting balance (USDT)", min_value=10.0, max_value=1000000.0, value=1000.0, step=50.0)
fee_pct = st.number_input("Assumed fee per side (%)", min_value=0.0, max_value=2.0, value=0.1, step=0.01)
if st.button("Run backtest on fetched candles"):
    if not market or market["symbol"] != symbol or market["interval"] != interval:
        st.error("Fetch market candles for the selected pair and timeframe first.")
    else:
        try:
            result = run_backtest(market["candles"], fee_rate=fee_pct / 100, initial_cash=initial_cash)
            a, b, c, d = st.columns(4)
            a.metric("Final hypothetical equity", f'{result["final_equity"]:,.2f} USDT')
            b.metric("Total return", f'{result["return_pct"]:.2f}%')
            c.metric("Closed trades", str(result["closed_trades"]))
            d.metric("Win rate", f'{result["win_rate_pct"]:.1f}%')
            st.write(f'Open position value at end: {result["open_position_value"]:,.2f} USDT')
            if result["trades"]:
                st.dataframe(pd.DataFrame(result["trades"]), use_container_width=True)
            st.warning(result["note"])
        except Exception as exc:
            st.error(f"Backtest could not run: {exc}")

st.divider()
st.subheader("Safety status")
st.markdown(
    "- Account connection: **not configured**\n"
    "- Real-money orders: **not implemented and disabled**\n"
    "- Spot Testnet order execution: **not implemented yet**\n"
    "- Futures, margin and leverage: **not supported**\n"
    "- API keys: **not required for this dashboard**"
)
