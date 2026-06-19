"""Provider-agnostic interfaces the engine layer codes against.

Engines depend on these Protocols, never on a concrete vendor client. Swapping
Polygon for yFinance (or a future broker feed) is a one-line change in the
factory, invisible to everything upstream.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any, Protocol, runtime_checkable

from qtt.data.schema import Bar, OptionChain, Quote, Trade


@runtime_checkable
class MarketDataProvider(Protocol):
    """Synchronous request/response market data (REST-style)."""

    name: str

    def get_quote(self, symbol: str) -> Quote:
        """Current top-of-book quote for an underlying."""
        ...

    def get_option_chain(
        self, underlying: str, expiration: date | None = None
    ) -> OptionChain:
        """Full (or single-expiration) option chain, normalized."""
        ...

    def get_expirations(self, underlying: str) -> list[date]:
        """Available option expiration dates for an underlying."""
        ...

    def get_bars(
        self,
        symbol: str,
        *,
        start: date,
        end: date,
        timespan: str = "day",
        multiplier: int = 1,
    ) -> list[Bar]:
        """Historical OHLCV aggregates."""
        ...


# Handlers may be plain functions or coroutine functions; the stream awaits the
# result when it is awaitable. `Any` return keeps both shapes type-clean.
TradeHandler = Callable[[Trade], Any]
QuoteHandler = Callable[[Quote], Any]
BarHandler = Callable[[Bar], Any]


@runtime_checkable
class TickStream(Protocol):
    """Asynchronous live market data (WebSocket-style)."""

    name: str

    def on_trade(self, handler: TradeHandler) -> None: ...
    def on_quote(self, handler: QuoteHandler) -> None: ...
    def on_bar(self, handler: BarHandler) -> None: ...

    async def subscribe(self, symbols: list[str]) -> None: ...

    async def run(self) -> None:
        """Connect, authenticate, and dispatch events until stopped."""
        ...

    async def stop(self) -> None: ...
