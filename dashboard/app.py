"""Read-only Binance market and paper portfolio dashboard.

Displays repository reports only. It has no exchange credentials or order functions.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
from streamlit_autorefresh import st_autorefresh

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "reports" / "latest.json"
STATE_PATH = ROOT / "paper" / "state.json"
BACKTEST_PATH = ROOT / "reports" / "backtest_latest.json"

st.set_page_config(
    page_title="Binance Spot Trading Lab",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Binance Spot Trading Lab")
st.success("Dashboard is running.")
st.warning(
    "SAFE MODE — PAPER / READ-ONLY. No API keys, account connection, "
    "or real Binance orders are used."
)

# Refresh the dashboard view periodically; source reports update on GitHub's schedule.
st_autorefresh(interval=60_000, key="zavora_binance_dashboard_refresh")
st.caption("Dashboard auto-refreshes every 60 seconds. Market data itself updates when the GitHub scan workflow completes (normally every 5 minutes; GitHub may delay scheduled runs).")
st.caption("This dashboard displays the latest report committed by GitHub Actions.")
if REPORT_PATH.exists():
    try:
        report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        report = {}
        st.error(f"Could not read latest market report: {exc}")
else:
    report = {}
    st.info("No committed market scan report yet. Run the Scheduled Binance market scan workflow.")

if report:
    st.caption(f"Last scan (UTC): {report.get('generated_at_utc', 'unknown')}")
    if report.get("errors"):
        st.warning(f"Market data errors for {len(report['errors'])} pair(s). See the report in GitHub.")
    portfolio = report.get("paper_portfolio", {})
    st.subheader("Virtual portfolio")
    cols = st.columns(4)
    cols[0].metric("Virtual equity", f"{portfolio.get('equity', 1000):,.2f} USDT")
    cols[1].metric("Available USDT", f"{portfolio.get('quote_balance', 1000):,.2f}")
    cols[2].metric("Open positions", str(portfolio.get("open_positions", 0)))
    cols[3].metric("Realized P/L", f"{portfolio.get('realized_pnl', 0):+,.2f} USDT")

    st.subheader("Market scanner")
    st.caption("Alignment score measures rule agreement, not probability of profit.")
    results = report.get("results", [])
    if results:
        st.dataframe(
            [{
                "Pair": item["symbol"],
                "Price (USDT)": item["price"],
                "RSI 1h": item["rsi_1h"],
                "15m trend": item["trend_15m"],
                "4h trend": item["trend_4h"],
                "Support": item.get("support"),
                "Resistance": item.get("resistance"),
                "Alignment": f"{item.get('decision', {}).get('alignment_score', 0)}/100",
                "Assessment": item.get("decision", {}).get("assessment", "N/A"),
                "Watchlist": item["signal"],
            } for item in results],
            use_container_width=True,
            hide_index=True,
        )
        for item in results:
            decision = item.get("decision", {})
            with st.expander(f"{item['symbol']} — decision explanation"):
                st.write(decision.get("summary", "No explanation in this report."))
                st.write(f"Alignment: {decision.get('alignment_score', 0)}/100")
                st.json(decision.get("breakdown", {}))
                for reason in decision.get("reasons", []):
                    st.write(f"✓ {reason}")
                for warning in decision.get("warnings", []):
                    st.warning(warning)
                st.caption("Rule-based explanation only; not an AI prediction or probability of profit.")
    else:
        st.info("The latest scan did not return usable market data.")

    events = portfolio.get("events", [])
    if events:
        st.subheader("Latest paper events")
        for event in events:
            st.write(f"• {event}")

st.divider()
st.subheader("Paper positions and trade history")
if STATE_PATH.exists():
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        positions = state.get("positions", {})
        if positions:
            st.write("Open virtual positions")
            st.dataframe(
                [{"Pair": symbol, **position} for symbol, position in positions.items()],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No open virtual positions.")
        trades = state.get("trades", [])
        if trades:
            st.write("Recent simulated trades")
            st.dataframe(list(reversed(trades[-30:])), use_container_width=True, hide_index=True)
        st.caption(f"Virtual wallet last updated: {state.get('updated_at', 'not yet updated')}")
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read paper wallet state: {exc}")
else:
    st.info("Paper wallet will appear after the first successful scan.")

st.divider()
st.subheader("Historical strategy evaluation")
st.caption("Historical simulation only. Results are not predictions and do not imply future profitability.")
if BACKTEST_PATH.exists():
    try:
        backtest = json.loads(BACKTEST_PATH.read_text(encoding="utf-8"))
        st.caption(f"Last evaluation (UTC): {backtest.get('generated_at_utc', 'unknown')}")
        if backtest.get("results"):
            st.dataframe(
                [{
                    "Pair": item["symbol"],
                    "Strategy return": f"{item['return_pct']:.2f}%",
                    "Buy & hold": f"{item['buy_hold_return_pct']:.2f}%",
                    "Max drawdown": f"{item['max_drawdown_pct']:.2f}%",
                    "Closed trades": item["closed_trades"],
                    "Win rate": f"{item['win_rate_pct']:.1f}%",
                    "Fees": f"{item['total_fees_quote']:.4f} USDT",
                } for item in backtest["results"]],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No pair produced a valid historical evaluation.")
        for error in backtest.get("errors", []):
            st.warning(f"{error['symbol']}: {error['error']}")
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        st.error(f"Could not read historical evaluation: {exc}")
else:
    st.info("No historical evaluation report yet. Run the Historical strategy evaluation workflow in GitHub Actions.")

st.divider()
st.subheader("System safeguards")
st.write("Trading mode: PAPER ONLY")
st.write("Real Binance orders: DISABLED")
st.write("External AI model: NOT CONNECTED")
st.caption(
    "Signals and simulated fills are educational estimates. They do not guarantee "
    "execution prices or profitability. GitHub scheduled runs are periodic, not 24/7."
)
