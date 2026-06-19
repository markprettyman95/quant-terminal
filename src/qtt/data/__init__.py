"""Data client layer — the public surface the engine layer imports from.

    from qtt.data import create_provider, OptionChain
    provider = create_provider()           # Polygon if keyed, else yfinance
    chain = provider.get_option_chain("AAPL")
"""
from __future__ import annotations

from qtt.data.factory import create_provider, create_stream
from qtt.data.provider import MarketDataProvider, TickStream
from qtt.data.schema import (
    Bar,
    Greeks,
    OptionChain,
    OptionContract,
    OptionType,
    Quote,
    Trade,
)

__all__ = [
    "create_provider",
    "create_stream",
    "MarketDataProvider",
    "TickStream",
    "Bar",
    "Greeks",
    "OptionChain",
    "OptionContract",
    "OptionType",
    "Quote",
    "Trade",
]
