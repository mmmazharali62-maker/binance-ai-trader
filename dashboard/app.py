"""Minimal, dependency-light Binance Spot dashboard smoke test.

This page intentionally avoids importing the project's other modules until the
basic Streamlit UI is proven to render. It never places or manages orders.
"""
import streamlit as st

st.set_page_config(
    page_title="Binance Spot Trading Lab",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Binance Spot Trading Lab")
st.success("Dashboard is running.")
st.warning(
    "SAFE MODE — public market data only. No Binance account connection, "
    "API keys, or real orders are used."
)

st.subheader("Market overview")
st.write(
    "This is the first stable deployment screen. Once this page is visible, "
    "we can safely add market charts and paper-trading features in separate steps."
)

pair = st.selectbox(
    "Select a Spot pair",
    ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"],
)
if st.button("Load public Binance price", type="primary"):
    try:
        import requests

        response = requests.get(
            "https://api.binance.com/api/v3/ticker/price",
            params={"symbol": pair},
            timeout=10,
        )
        response.raise_for_status()
        price = response.json()["price"]
        st.metric(f"{pair} latest price", f"{float(price):,.8g} USDT")
        st.caption("Public ticker response from Binance. Not a trading signal.")
    except Exception as exc:
        st.error(f"Could not load public Binance price: {exc}")

st.divider()
st.subheader("Project status")
st.write("Deployment smoke test: UI rendering")
st.write("Trading mode: PAPER / READ-ONLY")
st.write("Live orders: DISABLED")
st.caption("Research software only. No profitability or execution guarantee.")
