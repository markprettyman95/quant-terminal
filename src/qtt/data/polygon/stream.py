"""Polygon.io WebSocket client for live trades / quotes / aggregates.

Handles the auth handshake, (re)subscription, exponential-backoff reconnect, and
dispatch to registered handlers. Raw frames are normalized via `_parsing` before
they reach a handler, so consumers only ever see Trade / Quote / Bar.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import websockets

from qtt.data.polygon import _parsing as parsing
from qtt.data.provider import BarHandler, QuoteHandler, TradeHandler
from qtt.errors import AuthenticationError, StreamError

logger = logging.getLogger(__name__)

# Polygon channel prefixes.
CH_TRADE = "T"
CH_QUOTE = "Q"
CH_AGG_SECOND = "A"
CH_AGG_MINUTE = "AM"


class PolygonStream:
    """Async live-tick client implementing the TickStream protocol."""

    name = "polygon"

    def __init__(
        self,
        api_key: str,
        *,
        url: str = "wss://socket.polygon.io/stocks",
        channels: tuple[str, ...] = (CH_TRADE, CH_QUOTE),
        max_backoff: float = 30.0,
    ) -> None:
        if not api_key:
            raise AuthenticationError("Polygon API key is required for streaming")
        self._key = api_key
        self._url = url
        self._channels = channels
        self._max_backoff = max_backoff

        self._symbols: set[str] = set()
        self._trade_handlers: list[TradeHandler] = []
        self._quote_handlers: list[QuoteHandler] = []
        self._bar_handlers: list[BarHandler] = []

        self._ws: Any | None = None
        self._stop = asyncio.Event()

    # -- handler registration ----------------------------------------------
    def on_trade(self, handler: TradeHandler) -> None:
        self._trade_handlers.append(handler)

    def on_quote(self, handler: QuoteHandler) -> None:
        self._quote_handlers.append(handler)

    def on_bar(self, handler: BarHandler) -> None:
        self._bar_handlers.append(handler)

    # -- subscription -------------------------------------------------------
    def _params_for(self, symbols: set[str]) -> str:
        return ",".join(f"{ch}.{sym}" for ch in self._channels for sym in sorted(symbols))

    async def subscribe(self, symbols: list[str]) -> None:
        wanted = {s.upper() for s in symbols}
        new = wanted - self._symbols
        self._symbols |= wanted
        if new and self._ws is not None:
            await self._send({"action": "subscribe", "params": self._params_for(new)})

    async def _send(self, payload: dict[str, Any]) -> None:
        if self._ws is None:
            raise StreamError("WebSocket is not connected")
        await self._ws.send(json.dumps(payload))

    # -- lifecycle ----------------------------------------------------------
    async def run(self) -> None:
        """Connect and dispatch until `stop()`; reconnect with backoff."""
        backoff = 1.0
        while not self._stop.is_set():
            try:
                async with websockets.connect(self._url) as ws:
                    self._ws = ws
                    await self._authenticate(ws)
                    if self._symbols:
                        await self._send(
                            {"action": "subscribe", "params": self._params_for(self._symbols)}
                        )
                    backoff = 1.0  # reset after a clean connect
                    await self._consume(ws)
            except (AuthenticationError, asyncio.CancelledError):
                raise
            except Exception as exc:  # noqa: BLE001 - reconnect on any transport error
                if self._stop.is_set():
                    break
                logger.warning(
                    "Polygon stream error: %s; reconnecting in %.1fs", exc, backoff
                )
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self._max_backoff)
            finally:
                self._ws = None

    async def _authenticate(self, ws: Any) -> None:
        await ws.send(json.dumps({"action": "auth", "params": self._key}))
        # Polygon greets with a 'connected' status, then 'auth_success'/'auth_failed'.
        async for raw in ws:
            for event in _loads(raw):
                if event.get("ev") != "status":
                    continue
                status = event.get("status")
                if status == "auth_success":
                    return
                if status == "auth_failed":
                    raise AuthenticationError(
                        event.get("message", "Polygon authentication failed")
                    )

    async def _consume(self, ws: Any) -> None:
        async for raw in ws:
            if self._stop.is_set():
                break
            for event in _loads(raw):
                await self._dispatch(event)

    async def _dispatch(self, event: dict[str, Any]) -> None:
        ev = event.get("ev")
        if ev == CH_TRADE:
            await self._emit(self._trade_handlers, parsing.parse_ws_trade(event))
        elif ev == CH_QUOTE:
            await self._emit(self._quote_handlers, parsing.parse_ws_quote(event))
        elif ev in (CH_AGG_SECOND, CH_AGG_MINUTE):
            await self._emit(self._bar_handlers, parsing.parse_ws_agg(event))
        elif ev == "status":
            logger.debug("Polygon status: %s", event.get("message"))

    @staticmethod
    async def _emit(handlers: list[Any], item: Any) -> None:
        for handler in handlers:
            result = handler(item)
            if asyncio.iscoroutine(result):
                await result

    async def stop(self) -> None:
        self._stop.set()
        if self._ws is not None:
            await self._ws.close()


def _loads(raw: Any) -> list[dict[str, Any]]:
    """Polygon frames are JSON arrays of events (occasionally a lone object)."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    return []
