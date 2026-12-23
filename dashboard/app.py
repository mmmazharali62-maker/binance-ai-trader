"""Read-only Binance market and paper portfolio dashboard.

Displays repository reports only. It has no exchange credentials or order functions.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import websocket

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

LIVE_SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")
LIVE_STREAM_URL = "wss://data-stream.binance.vision/stream?streams=" + "/".join(
    f"{symbol.lower()}@trade" for symbol in LIVE_SYMBOLS
)


@st.cache_resource
def get_live_manager():
    """Keep one read-only Binance WebSocket worker across Streamlit reruns."""
    lock = threading.Lock()
    cache = {}
    state = {"status": "STARTING", "last_message": None, "error": None}

    def worker():
        delay = 2
        while True:
            def on_open(_ws):
                nonlocal delay
                delay = 2
                with lock:
                    state.update(status="CONNECTED", error=None)

            def on_message(_ws, message):
                try:
                    payload = json.loads(message).get("data", {})
                    symbol = payload["s"]
                    if symbol not in LIVE_SYMBOLS:
                        return
                    tick = {
                        "price": float(payload["p"]),
                        "event_ms": int(payload["T"]),
                        "received_ms": int(time.time() * 1000),
                    }
                    with lock:
                        cache[symbol] = tick
                        state.update(
                            status="CONNECTED",
                            last_message=tick["event_ms"],
                            error=None,
                        )
                except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                    return

            def on_error(_ws, error):
                with lock:
                    state.update(status="RECONNECTING", error=str(error)[:240])

            def on_close(_ws, _code, _message):
                with lock:
                    state["status"] = "RECONNECTING"

            try:
                client = websocket.WebSocketApp(
                    LIVE_STREAM_URL,
                    on_open=on_open,
                    on_message=on_message,
                    on_error=on_error,
                    on_close=on_close,
                )
                client.run_forever(
                    ping_interval=20,
                    ping_timeout=10,
                    skip_utf8_validation=True,
                )
            except Exception as exc:
                with lock:
                    state.update(status="RECONNECTING", error=str(exc)[:240])

            time.sleep(delay)
            delay = min(delay * 2, 30)

    thread = threading.Thread(
        target=worker,
        name="binance-public-trade-stream",
        daemon=True,
    )
    thread.start()

    def snapshot():
        with lock:
            return dict(state), {symbol: dict(tick) for symbol, tick in cache.items()}

    return snapshot



st.title("📈 Binance Spot Trading Lab")
st.success("Dashboard is running.")
st.warning(
    "SAFE MODE — PAPER / READ-ONLY. No API keys, account connection, "
    "or real Binance orders are used."
)

# Refresh the dashboard view periodically; source reports update on GitHub's schedule.
st_autorefresh(interval=3_000, key="zavora_binance_dashboard_refresh")
st.caption("Dashboard view refreshes every 3 seconds. Live trade cards update when Binance sends trades; the scanner report still updates only when the GitHub scan workflow completes (normally every 5 minutes, subject to delays).")
st.caption("This dashboard displays the latest report committed by GitHub Actions.")

st.divider()
st.subheader("Live Binance Spot prices")
st.caption("Public trade stream; prices update when Binance reports an actual trade. No account connection or orders.")
_live_snapshot = get_live_manager()
_live_state, _live_prices = _live_snapshot()
_live_cols = st.columns(5)
for _index, _symbol in enumerate(LIVE_SYMBOLS):
    _tick = _live_prices.get(_symbol)
    if _tick:
        _age = max(0, int(time.time() * 1000) - _tick["received_ms"])
        _event_time = datetime.fromtimestamp(_tick["event_ms"] / 1000, tz=timezone.utc)
        _live_cols[_index].metric(_symbol, f'{_tick["price"]:,.6g} USDT')
        _age_label = f"{_age // 1000}s ago"
        if _age > 30_000:
            _live_cols[_index].caption(f"Last trade: {_event_time:%H:%M:%S} UTC · {_age_label} · DELAYED")
        else:
            _live_cols[_index].caption(f"Last trade: {_event_time:%H:%M:%S} UTC · {_age_label}")
    else:
        _live_cols[_index].metric(_symbol, "Waiting for trade…")
        _live_cols[_index].caption("No trade received yet")
if _live_state.get("status") == "CONNECTED":
    st.success("Binance public WebSocket connected.")
elif _live_state.get("status") == "RECONNECTING":
    st.warning("Binance stream reconnecting. " + (_live_state.get("error") or ""))
else:
    st.info("Connecting to Binance public trade stream…")
if _live_state.get("error"):
    st.caption("Connection diagnostic: " + _live_state["error"])
st.caption("Feed is event-driven: a symbol updates when a trade occurs, not on a guaranteed one-second timer. A last trade older than 30 seconds is marked DELAYED. Streamlit may sleep when inactive.")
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
                "Live spot (USDT)": (
                    _live_prices[item["symbol"]]["price"]
                    if item["symbol"] in _live_prices else None
                ),
                "Last closed 1h (USDT)": item["price"],
                "Live vs 1h close (%)": (
                    round(
                        (_live_prices[item["symbol"]]["price"] / item["price"] - 1) * 100,
                        3,
                    )
                    if item["symbol"] in _live_prices and item["price"] else None
                ),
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

    st.divider()
    st.subheader("Signal outcome tracking")
    st.caption(
        "Tracks historical WATCH BUY observations at the first later scan at/after 1h and 4h. "
        "Raw price changes only; not fee-adjusted trades, win probabilities, or forecasts."
    )
    signal_stats = report.get("signal_performance", {})
    perf_cols = st.columns(2)
    for col, horizon in zip(perf_cols, ("1h", "4h")):
        stats = signal_stats.get(horizon, {})
        evaluated = int(stats.get("evaluated", 0))
        rate = stats.get("positive_rate_pct")
        average = stats.get("average_return_pct")
        col.metric(
            f"{horizon} positive outcomes",
            f"{rate:.1f}%" if rate is not None else "Not enough data",
            help=f"{evaluated} evaluated WATCH BUY observations; excludes fees and slippage.",
        )
        col.caption(
            f"Evaluated: {evaluated} · UP: {stats.get('up', 0)} · "
            f"DOWN: {stats.get('down', 0)} · FLAT: {stats.get('flat', 0)}"
        )
        if average is not None:
            col.caption(f"Average raw return: {average:+.3f}%")

    signal_rows = []
    for observation in reversed(report.get("signal_history", [])):
        if observation.get("signal") != "WATCH BUY":
            continue
        one = observation.get("evaluation_1h", {})
        four = observation.get("evaluation_4h", {})
        signal_rows.append({
            "Pair": observation.get("symbol"),
            "Recorded (UTC)": observation.get("recorded_at"),
            "Signal candle": observation.get("candle_time"),
            "Entry reference": observation.get("price"),
            "Alignment": observation.get("alignment_score"),
            "1h outcome": (
                f"{one.get('outcome')} ({one.get('return_pct', 0):+.2f}%)"
                if one.get("status") == "EVALUATED" else "Pending"
            ),
            "4h outcome": (
                f"{four.get('outcome')} ({four.get('return_pct', 0):+.2f}%)"
                if four.get("status") == "EVALUATED" else "Pending"
            ),
        })
        if len(signal_rows) >= 20:
            break
    if signal_rows:
        st.dataframe(signal_rows, use_container_width=True, hide_index=True)
    else:
        st.info("No WATCH BUY observations have been recorded in the available signal history yet.")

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
        risk_status = state.get("risk_status", {})
        st.subheader("Paper risk guard")
        if risk_status:
            risk_cols = st.columns(4)
            risk_cols[0].metric(
                "Daily realized P/L",
                f"{float(risk_status.get('daily_realized_pnl', 0)):+,.2f} USDT",
            )
            risk_cols[1].metric(
                "Daily loss limit",
                f"{float(risk_status.get('daily_loss_limit_quote', 0)):,.2f} USDT",
            )
            risk_cols[2].metric(
                "Consecutive losses",
                str(risk_status.get("consecutive_losses", 0)),
            )
            risk_cols[3].metric(
                "Entry status",
                "PAUSED" if risk_status.get("entries_paused") else "ACTIVE",
            )
            if risk_status.get("entries_paused"):
                st.error(
                    "New paper entries are paused: "
                    + "; ".join(risk_status.get("pause_reasons", []))
                )
            else:
                st.success("Risk guard active — no entry-pause threshold reached.")
            st.caption(
                f"Risk day: {risk_status.get('utc_day', 'unknown')} UTC · "
                "Daily loss threshold: 2% of starting equity · "
                "Consecutive-loss threshold: 3 trades."
            )
        else:
            st.info("Risk guard status will appear after the next successful paper scan.")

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
