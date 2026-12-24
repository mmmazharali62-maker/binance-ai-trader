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
        """GET public market data with bounded retries for transient failures."""
        url = f"{BASE_URL}{path}"
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                status = int(getattr(response, "status_code", 200))
                if status == 429 or 500 <= status <= 599:
                    response.raise_for_status()
                    raise requests.HTTPError(f"Transient Binance HTTP status {status}")
                response.raise_for_status()
                return response.json()
            except requests.RequestException as exc:
                response_obj = getattr(exc, "response", None)
                error_status = getattr(response_obj, "status_code", None)
                if error_status is not None and error_status != 429 and not 500 <= int(error_status) <= 599:
                    raise
                last_error = exc
                if attempt == 2:
                    break
                retry_after = 0.0
                if response_obj is not None:
                    try:
                        retry_after = min(5.0, max(0.0, float(response_obj.headers.get("Retry-After", 0))))
                    except (TypeError, ValueError):
                        retry_after = 0.0
                time.sleep(max(retry_after, 0.5 * (2 ** attempt)))
        assert last_error is not None
        raise last_error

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
