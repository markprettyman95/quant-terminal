"""FastAPI application factory for the local terminal API.

REST endpoints run as sync `def`s (FastAPI executes them in a threadpool, so the
synchronous provider clients never block the event loop); the tick WebSocket
bridges the async TickStream. Providers and streams are injectable for tests.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from qtt import __version__
from qtt.config import Settings, load_settings
from qtt.data.factory import create_provider, create_stream
from qtt.data.provider import MarketDataProvider, TickStream
from qtt.engines.indicators import OVERLAYS, compute_overlay
from qtt.engines.strategies import PRESETS
from qtt.errors import (
    AuthenticationError,
    NotFoundError,
    ProviderError,
    RateLimitError,
)
from qtt.glossary import GLOSSARY
from qtt.server import serializers as ser

logger = logging.getLogger(__name__)

DEFAULT_PORT = 8756


def create_app(
    settings: Settings | None = None,
    provider: MarketDataProvider | None = None,
    stream_factory: Callable[[], TickStream] | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    provider = provider or create_provider(settings)
    make_stream: Callable[[], TickStream] = stream_factory or (
        lambda: create_stream(settings)
    )

    app = FastAPI(title="qtt terminal API", version=__version__)

    # -- provider error mapping ---------------------------------------------
    def _handler(status: int) -> Callable[[Request, Exception], JSONResponse]:
        def handle(_req: Request, exc: Exception) -> JSONResponse:
            return JSONResponse(status_code=status, content={"detail": str(exc)})

        return handle

    app.add_exception_handler(NotFoundError, _handler(404))
    app.add_exception_handler(RateLimitError, _handler(429))
    app.add_exception_handler(AuthenticationError, _handler(502))
    app.add_exception_handler(ProviderError, _handler(502))

    # -- meta -----------------------------------------------------------------
    @app.get("/api/meta")
    def meta() -> dict[str, Any]:
        return {
            "version": __version__,
            "provider": provider.name,
            "has_polygon_key": settings.has_polygon_key,
        }

    # -- market data ----------------------------------------------------------
    @app.get("/api/quote/{symbol}")
    def get_quote(symbol: str) -> dict[str, Any]:
        return ser.quote(provider.get_quote(symbol))

    @app.get("/api/expirations/{symbol}")
    def get_expirations(symbol: str) -> dict[str, Any]:
        exps = provider.get_expirations(symbol)
        return {"symbol": symbol.upper(), "expirations": [d.isoformat() for d in exps]}

    @app.get("/api/chain/{symbol}")
    def get_chain(symbol: str, expiration: str | None = None) -> dict[str, Any]:
        exp: date | None = None
        if expiration:
            try:
                exp = date.fromisoformat(expiration)
            except ValueError as exc:
                raise HTTPException(400, f"bad expiration {expiration!r}") from exc
        return ser.chain(provider.get_option_chain(symbol, expiration=exp))

    @app.get("/api/bars/{symbol}")
    def get_bars(
        symbol: str,
        days: int = Query(180, ge=2, le=2000),
        timespan: str = Query("day"),
        overlays: str = Query("", description="comma tokens, e.g. sma-20,bb-20-2"),
    ) -> dict[str, Any]:
        end = date.today()
        start = end - timedelta(days=days)
        bars = provider.get_bars(symbol, start=start, end=end, timespan=timespan)
        computed: list[dict[str, Any]] = []
        for token in (t.strip() for t in overlays.split(",") if t.strip()):
            try:
                computed.append(compute_overlay(token, bars))
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
        return {
            "symbol": symbol.upper(),
            "timespan": timespan,
            "bars": [ser.bar(b) for b in bars],
            "overlays": computed,
        }

    # -- registries -------------------------------------------------------------
    @app.get("/api/overlays")
    def list_overlays() -> dict[str, Any]:
        return {
            "overlays": [
                {
                    "key": o.key,
                    "name": o.name,
                    "kind": o.kind,
                    "param_names": list(o.param_names),
                    "defaults": list(o.defaults),
                    "summary": o.summary,
                    "glossary_terms": list(o.glossary_terms),
                }
                for o in OVERLAYS.values()
            ]
        }

    @app.get("/api/strategies")
    def list_strategies() -> dict[str, Any]:
        return {"strategies": [ser.strategy(p) for p in PRESETS.values()]}

    @app.get("/api/strategies/{key}")
    def get_strategy(key: str) -> dict[str, Any]:
        preset = PRESETS.get(key)
        if preset is None:
            raise HTTPException(404, f"unknown strategy {key!r}")
        return ser.strategy(preset)

    @app.get("/api/glossary")
    def list_glossary() -> dict[str, Any]:
        return {"entries": [ser.glossary_entry(e) for e in GLOSSARY.values()]}

    @app.get("/api/glossary/{key}")
    def get_glossary(key: str) -> dict[str, Any]:
        entry = GLOSSARY.get(key)
        if entry is None:
            raise HTTPException(404, f"unknown term {key!r}")
        return ser.glossary_entry(entry)

    # -- live ticks -----------------------------------------------------------
    @app.websocket("/ws/ticks")
    async def ws_ticks(websocket: WebSocket) -> None:
        await websocket.accept()
        raw = websocket.query_params.get("symbols", "")
        symbols = [s.strip().upper() for s in raw.split(",") if s.strip()]
        if not symbols:
            await websocket.close(code=4400, reason="no symbols")
            return

        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=1024)

        def enqueue(item: dict[str, Any]) -> None:
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(item)

        stream = make_stream()
        stream.on_trade(lambda t: enqueue(ser.trade_message(t)))
        stream.on_quote(lambda q: enqueue(ser.quote_message(q)))
        await stream.subscribe(symbols)

        async def pump_out() -> None:
            while True:
                await websocket.send_json(await queue.get())

        async def pump_in() -> None:
            # We expect no client messages; this exists to observe disconnects.
            while True:
                await websocket.receive_text()

        runner = asyncio.create_task(stream.run())
        sender = asyncio.create_task(pump_out())
        receiver = asyncio.create_task(pump_in())
        try:
            done, _pending = await asyncio.wait(
                {runner, sender, receiver}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in done:  # surface unexpected stream/send errors to the log
                exc = task.exception()
                if exc is not None and not isinstance(exc, WebSocketDisconnect):
                    logger.warning("tick websocket ended: %s", exc)
        except WebSocketDisconnect:
            pass
        finally:
            for task in (sender, receiver):
                task.cancel()
            with contextlib.suppress(Exception):
                await stream.stop()
            runner.cancel()
            for task in (runner, sender, receiver):
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task

    return app
