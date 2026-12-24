"""Read-only API for Binance public market data; order placement is not implemented."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager, suppress
from typing import Any

import requests
import websockets
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)
BINANCE_BASE = "https://api.binance.com"
BINANCE_WS = "wss://data-stream.binance.vision/stream"
BINANCE_WS_HOSTS = (
    BINANCE_WS,
    "wss://stream.binance.com:9443/stream",
    "wss://stream.binance.com:443/stream",
)
SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")
STREAMS = "/".join(f"{symbol.lower()}@trade" for symbol in SYMBOLS)
TIMEOUT_SECONDS = 8
LIVE_STALE_AFTER_MS = 30_000
_live_prices: dict[str, dict[str, Any]] = {}
_stream_state: dict[str, Any] = {
    "status": "starting",
    "connected": False,
    "last_message_ms": None,
    "last_error": None,
}


async def _consume_binance_trades() -> None:
    """Maintain a reconnecting public Binance trade stream; cache latest trade per pair."""
    delay = 1
    host_index = 0
    while True:
        url = f"{BINANCE_WS_HOSTS[host_index]}?streams={STREAMS}"
        try:
            async with websockets.connect(
                url, ping_interval=20, ping_timeout=20, close_timeout=5
            ) as socket:
                _stream_state.update(status="connected", connected=True, last_error=None)
                delay = 1
                async for raw in socket:
                    event = json.loads(raw).get("data", {})
                    symbol = event.get("s")
                    price = event.get("p")
                    event_time = event.get("T")
                    if symbol in SYMBOLS and price is not None:
                        _live_prices[symbol] = {
                            "symbol": symbol,
                            "price": float(price),
                            "trade_time_ms": int(event_time or 0),
                            "received_at_ms": int(time.time() * 1000),
                        }
                        _stream_state["last_message_ms"] = int(time.time() * 1000)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            _stream_state.update(
                status="reconnecting", connected=False, last_error=str(exc)[:240]
            )
            logger.warning("Binance trade stream disconnected: %s", exc)
            host_index = (host_index + 1) % len(BINANCE_WS_HOSTS)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_consume_binance_trades())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="Binance AI Trader API",
    version="0.2.0-readonly",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mmmazharali62-maker.github.io"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, Any]:
    """Expose process health separately from the freshness of market data."""
    now_ms = int(time.time() * 1000)
    last_message_ms = _stream_state["last_message_ms"]
    age_ms = now_ms - last_message_ms if last_message_ms is not None else None
    data_fresh = age_ms is not None and 0 <= age_ms <= LIVE_STALE_AFTER_MS
    return {
        "status": "ok",
        "service": "read-only-market-api",
        "trading_mode": "read_only",
        "orders_enabled": False,
        "timestamp_ms": now_ms,
        "market_stream": {
            "status": "reconnecting" if not _stream_state["connected"] else "connected" if data_fresh else "stale",
            "connected": _stream_state["connected"],
            "data_fresh": data_fresh,
            "age_ms": age_ms,
            "cached_symbols": len(_live_prices),
            "last_error": _stream_state["last_error"],
        },
    }


@app.get("/market/prices")
def market_prices() -> dict[str, Any]:
    """Fetch current public Spot prices; no API credentials are used."""
    try:
        response = requests.get(
            f"{BINANCE_BASE}/api/v3/ticker/price",
            params={"symbols": json.dumps(list(SYMBOLS))},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
        prices = [
            {"symbol": item["symbol"], "price": float(item["price"])}
            for item in payload
            if item.get("symbol") in SYMBOLS
        ]
        return {
            "source": "Binance Spot public REST",
            "timestamp_ms": int(time.time() * 1000),
            "prices": prices,
            "orders_enabled": False,
        }
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise HTTPException(status_code=502, detail="Binance REST market data unavailable") from exc


@app.get("/market/live")
def market_live() -> dict[str, Any]:
    """Return latest cached executed trades and WebSocket connection health."""
    now = int(time.time() * 1000)
    prices = sorted(_live_prices.values(), key=lambda item: item["symbol"])
    last_message_ms = _stream_state["last_message_ms"]
    age_ms = now - last_message_ms if last_message_ms is not None else None
    data_fresh = age_ms is not None and 0 <= age_ms <= LIVE_STALE_AFTER_MS
    status = (
        "reconnecting" if not _stream_state["connected"]
        else "connected" if data_fresh
        else "stale"
    )
    return {
        "source": "Binance Spot public WebSocket @trade",
        "status": status,
        "connected": _stream_state["connected"],
        "data_fresh": data_fresh,
        "stale_after_ms": LIVE_STALE_AFTER_MS,
        "last_message_ms": last_message_ms,
        "age_ms": age_ms,
        "last_error": _stream_state["last_error"],
        "prices": prices,
        "orders_enabled": False,
    }
