"""Read-only API scaffold for the future persistent trading service.

This service deliberately exposes public market data only. It cannot place orders.
"""
from __future__ import annotations

import time
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Binance AI Trader API", version="0.1.0-readonly")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mmmazharali62-maker.github.io"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)
BINANCE_BASE = "https://api.binance.com"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT")
TIMEOUT_SECONDS = 8


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "read-only-market-api",
        "trading_mode": "read_only",
        "orders_enabled": False,
        "timestamp_ms": int(time.time() * 1000),
    }


@app.get("/market/prices")
def market_prices() -> dict[str, Any]:
    """Fetch current public Spot prices; no API credentials are used."""
    try:
        response = requests.get(
            f"{BINANCE_BASE}/api/v3/ticker/price",
            params={"symbols": __import__("json").dumps(list(SYMBOLS))},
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
        raise HTTPException(status_code=502, detail=f"Market data unavailable: {exc}") from exc
