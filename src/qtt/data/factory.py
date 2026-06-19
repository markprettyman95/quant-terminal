"""Construct providers / streams from Settings, with automatic dev fallback.

This is the single seam between configuration and concrete vendor clients.
Heavy/optional imports are deferred into the branches so that, e.g., choosing
Polygon never imports yfinance and vice-versa.
"""
from __future__ import annotations

import logging

from qtt.config import ProviderName, Settings, load_settings
from qtt.data.provider import MarketDataProvider, TickStream

logger = logging.getLogger(__name__)


def create_provider(settings: Settings | None = None) -> MarketDataProvider:
    settings = settings or load_settings()
    want = settings.resolved_provider()

    if want is ProviderName.POLYGON and settings.has_polygon_key:
        from qtt.data.polygon.rest import PolygonRESTClient

        assert settings.polygon_api_key is not None
        return PolygonRESTClient(
            settings.polygon_api_key,
            base_url=settings.polygon_rest_base,
            timeout=settings.request_timeout,
            max_pages=settings.max_chain_pages,
        )

    if want is ProviderName.POLYGON:
        logger.warning(
            "Polygon requested but POLYGON_API_KEY is missing/placeholder; "
            "using the yfinance dev fallback."
        )

    from qtt.data.providers.yfinance_provider import YFinanceProvider

    return YFinanceProvider()


def create_stream(settings: Settings | None = None) -> TickStream:
    settings = settings or load_settings()
    want = settings.resolved_provider()

    if want is ProviderName.POLYGON and settings.has_polygon_key:
        from qtt.data.polygon.stream import PolygonStream

        assert settings.polygon_api_key is not None
        return PolygonStream(settings.polygon_api_key, url=settings.polygon_ws_url)

    if want is ProviderName.POLYGON:
        logger.warning(
            "Polygon stream requested but POLYGON_API_KEY is missing/placeholder; "
            "using the yfinance polling pseudo-stream."
        )

    from qtt.data.providers.yfinance_provider import YFinancePollingStream

    return YFinancePollingStream()
