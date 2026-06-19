"""Polygon.io REST client.

A thin, transparent wrapper over the Polygon HTTP API. It owns auth, pagination,
retry/backoff on 429, and error mapping — then hands every payload to the pure
normalizers in `_parsing`, so the engine layer only ever sees schema types.
"""
from __future__ import annotations

import time
from datetime import date
from typing import Any

import httpx

from qtt.data.polygon import _parsing as parsing
from qtt.data.schema import Bar, OptionChain, Quote
from qtt.errors import (
    AuthenticationError,
    NotFoundError,
    ProviderError,
    RateLimitError,
)


class PolygonRESTClient:
    """Synchronous Polygon REST client implementing MarketDataProvider."""

    name = "polygon"

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.polygon.io",
        timeout: float = 10.0,
        max_pages: int = 25,
        max_retries: int = 3,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise AuthenticationError("Polygon API key is required")
        self._key = api_key
        self._base = base_url.rstrip("/")
        self._max_pages = max_pages
        self._max_retries = max_retries
        self._client = client or httpx.Client(timeout=timeout)

    def __enter__(self) -> PolygonRESTClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # -- low-level GET with retry + error mapping ---------------------------
    def _get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = dict(params or {})
        params["apiKey"] = self._key
        attempt = 0
        while True:
            attempt += 1
            try:
                resp = self._client.get(url, params=params)
            except httpx.HTTPError as exc:
                raise ProviderError(f"HTTP request to Polygon failed: {exc}") from exc

            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (401, 403):
                raise AuthenticationError("Polygon rejected the API key (HTTP 401/403)")
            if resp.status_code == 404:
                raise NotFoundError(f"Polygon resource not found: {url}")
            if resp.status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", 1.0))
                if attempt <= self._max_retries:
                    time.sleep(retry_after)
                    continue
                raise RateLimitError(
                    "Polygon rate limit exceeded (the free tier allows 5 requests/min)",
                    retry_after=retry_after,
                )
            raise ProviderError(
                f"Polygon returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

    # -- MarketDataProvider -------------------------------------------------
    def get_quote(self, symbol: str) -> Quote:
        url = (
            f"{self._base}/v2/snapshot/locale/us/markets/stocks/tickers/"
            f"{symbol.upper()}"
        )
        data = self._get(url)
        if not data.get("ticker"):
            raise NotFoundError(f"No snapshot for {symbol!r}")
        return parsing.parse_ticker_snapshot(data)

    def get_option_chain(
        self, underlying: str, expiration: date | None = None
    ) -> OptionChain:
        url: str | None = f"{self._base}/v3/snapshot/options/{underlying.upper()}"
        params: dict[str, Any] = {"limit": 250}
        if expiration is not None:
            params["expiration_date"] = expiration.isoformat()

        next_params: dict[str, Any] | None = params
        results: list[dict[str, Any]] = []
        pages = 0
        while url and pages < self._max_pages:
            data = self._get(url, next_params)
            results.extend(data.get("results", []))
            pages += 1
            url = data.get("next_url")
            next_params = None  # next_url already carries the cursor query string
        return parsing.parse_option_chain(results, underlying.upper())

    def get_expirations(self, underlying: str) -> list[date]:
        # The reference endpoint is far lighter than pulling the whole chain.
        url = f"{self._base}/v3/reference/options/contracts"
        params = {
            "underlying_ticker": underlying.upper(),
            "limit": 1000,
            "expired": "false",
        }
        data = self._get(url, params)
        seen = {
            r["expiration_date"]
            for r in data.get("results", [])
            if r.get("expiration_date")
        }
        return sorted(date.fromisoformat(d) for d in seen)

    def get_bars(
        self,
        symbol: str,
        *,
        start: date,
        end: date,
        timespan: str = "day",
        multiplier: int = 1,
    ) -> list[Bar]:
        url = (
            f"{self._base}/v2/aggs/ticker/{symbol.upper()}/range/"
            f"{multiplier}/{timespan}/{start.isoformat()}/{end.isoformat()}"
        )
        data = self._get(url, {"adjusted": "true", "sort": "asc", "limit": 50000})
        return [parsing.parse_aggregate(b, symbol.upper()) for b in data.get("results", [])]
