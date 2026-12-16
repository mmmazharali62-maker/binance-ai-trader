"""Public Binance Spot market-data client. No credentials or trading endpoints."""
from __future__ import annotations
import time
from typing import Any
import requests

BASE_URL = "https://data-api.binance.vision"

class BinancePublicClient:
    def __init__(self, timeout: int = 10, session: requests.Session | None = None):
        self.timeout = timeout
        self.session = session or requests.Session()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        response = self.session.get(f"{BASE_URL}{path}", params=params, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def klines(self, symbol: str, interval: str = "1h", limit: int = 500) -> list[dict]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        rows = self._get("/api/v3/klines", {"symbol": symbol.upper(), "interval": interval, "limit": limit})
        return [{
            "open_time": int(r[0]), "open": float(r[1]), "high": float(r[2]),
            "low": float(r[3]), "close": float(r[4]), "volume": float(r[5]),
            "close_time": int(r[6]), "quote_volume": float(r[7]),
            "trades": int(r[8]),
        } for r in rows]

    def exchange_info(self, symbol: str) -> dict:
        data = self._get("/api/v3/exchangeInfo", {"symbol": symbol.upper()})
        if not data.get("symbols"):
            raise ValueError(f"Unknown Binance Spot symbol: {symbol}")
        item = data["symbols"][0]
        filters = {f["filterType"]: f for f in item.get("filters", [])}
        notional = filters.get("NOTIONAL") or filters.get("MIN_NOTIONAL") or {}
        return {
            "symbol": item["symbol"],
            "status": item["status"],
            "spot_allowed": item.get("isSpotTradingAllowed", False),
            "min_notional": float(notional.get("minNotional", 0) or 0),
            "filters": filters,
            "order_types": item.get("orderTypes", []),
        }

    def server_time(self) -> int:
        return int(self._get("/api/v3/time")["serverTime"])
