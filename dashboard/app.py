import streamlit as st
import pandas as pd
from config.settings import SETTINGS
from strategy.indicators import add_indicators, classify_signal
from risk.guardrails import RiskLimits

st.set_page_config(page_title="Binance AI Trader", page_icon="📈", layout="wide")
st.title("Binance Spot — Paper Trading Lab")
st.warning("SAFE MODE: This starter does not connect to your account and cannot place real orders.")
st.caption("Educational indicator prototype. Signals are not recommendations or promises of profit.")

limits = RiskLimits()
limits.validate()
c1, c2, c3 = st.columns(3)
c1.metric("Mode", SETTINGS.trading_mode.upper())
c2.metric("Risk cap / trade", f"{limits.risk_per_trade_pct}%")
c3.metric("Daily loss guardrail", f"{limits.daily_loss_limit_pct}%")

st.subheader("Strategy configuration")
st.write(f"Markets: {', '.join(SETTINGS.symbols)}")
st.write(f"Signal timeframe: {SETTINGS.signal_interval} · Trend context: {SETTINGS.confirmation_interval}")
st.write(f"Indicators: EMA {SETTINGS.fast_ema}/{SETTINGS.slow_ema}, RSI {SETTINGS.rsi_period}")

st.subheader("Sample signal demonstration")
uploaded = st.file_uploader("Optional: upload candle CSV with close and volume columns", type=["csv"])
if uploaded:
    try:
        data = pd.read_csv(uploaded)
        enriched = add_indicators(data, SETTINGS.fast_ema, SETTINGS.slow_ema, SETTINGS.rsi_period)
        st.metric("Illustrative signal", classify_signal(enriched))
        st.line_chart(enriched[["close", "ema_fast", "ema_slow"]].tail(150))
        st.dataframe(enriched.tail(10), use_container_width=True)
    except Exception as exc:
        st.error(f"Could not process CSV: {exc}")
else:
    st.info("Upload historical candle data to inspect indicators. No orders will be sent.")

st.subheader("Next development steps")
st.markdown("- Public market-data retrieval with clear source and timestamps\n- Backtesting including fees and slippage\n- Persistent paper portfolio and trade journal\n- Testnet integration only after explicit review")
