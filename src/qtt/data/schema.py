"""Normalized market-data schema.

These are the ONLY data structures the engine layer (pricing, vol-arb,
fundamentals, signals, risk) consumes. Provider clients map raw vendor payloads
into these types, so nothing above the data layer ever sees a vendor field name
or a nanosecond epoch again.

All types are immutable (`frozen=True`) and slotted for low overhead — an option
chain can be thousands of contracts flowing through hot paths.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum


class OptionType(str, Enum):
    CALL = "call"
    PUT = "put"


@dataclass(frozen=True, slots=True)
class Quote:
    """Top-of-book quote for any instrument (underlying or option)."""

    symbol: str
    timestamp: datetime
    bid: float | None = None
    ask: float | None = None
    bid_size: float | None = None
    ask_size: float | None = None
    last: float | None = None

    @property
    def mid(self) -> float | None:
        if self.bid is not None and self.ask is not None:
            return (self.bid + self.ask) / 2.0
        return None

    @property
    def spread(self) -> float | None:
        if self.bid is not None and self.ask is not None:
            return self.ask - self.bid
        return None


@dataclass(frozen=True, slots=True)
class Greeks:
    """Option sensitivities. All optional: a provider may supply none (yFinance
    supplies none), in which case the pricing engine fills them in."""

    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    rho: float | None = None


@dataclass(frozen=True, slots=True)
class OptionContract:
    """A single option contract plus its current market snapshot."""

    symbol: str  # OCC-style, e.g. "O:AAPL250117C00150000"
    underlying: str
    expiration: date
    strike: float
    option_type: OptionType

    bid: float | None = None
    ask: float | None = None
    last: float | None = None
    volume: int | None = None
    open_interest: int | None = None

    implied_volatility: float | None = None  # provider IV if any (decimal, e.g. 0.25)
    greeks: Greeks | None = None  # provider greeks if any
    underlying_price: float | None = None
    timestamp: datetime | None = None

    @property
    def mid(self) -> float | None:
        if self.bid is not None and self.ask is not None:
            return (self.bid + self.ask) / 2.0
        return None

    @property
    def is_call(self) -> bool:
        return self.option_type is OptionType.CALL


@dataclass(frozen=True, slots=True)
class OptionChain:
    """All contracts for one underlying, as of a point in time."""

    underlying: str
    as_of: datetime
    contracts: tuple[OptionContract, ...]
    underlying_price: float | None = None

    def calls(self) -> tuple[OptionContract, ...]:
        return tuple(c for c in self.contracts if c.option_type is OptionType.CALL)

    def puts(self) -> tuple[OptionContract, ...]:
        return tuple(c for c in self.contracts if c.option_type is OptionType.PUT)

    def expirations(self) -> tuple[date, ...]:
        return tuple(sorted({c.expiration for c in self.contracts}))

    def strikes(self) -> tuple[float, ...]:
        return tuple(sorted({c.strike for c in self.contracts}))

    def by_expiration(self, expiration: date) -> tuple[OptionContract, ...]:
        return tuple(c for c in self.contracts if c.expiration == expiration)

    def __len__(self) -> int:
        return len(self.contracts)


@dataclass(frozen=True, slots=True)
class Trade:
    """A single executed trade — the live 'tick'."""

    symbol: str
    price: float
    size: float
    timestamp: datetime
    exchange: int | None = None
    conditions: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class Bar:
    """OHLCV aggregate. `timestamp` is the start of the bar window."""

    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    vwap: float | None = None
    trades: int | None = None
