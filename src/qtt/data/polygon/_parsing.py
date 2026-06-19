"""Pure functions mapping raw Polygon JSON into the normalized schema.

No I/O here, so these can be unit-tested against captured payloads without a
network or an API key. If Polygon renames a field, this is the only file that
changes — the field map is intentionally explicit rather than clever.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from qtt.data.schema import (
    Bar,
    Greeks,
    OptionChain,
    OptionContract,
    OptionType,
    Quote,
    Trade,
)


def ns_to_dt(ns: int | None) -> datetime | None:
    """Polygon REST snapshot timestamps are nanoseconds since the Unix epoch."""
    if ns is None:
        return None
    return datetime.fromtimestamp(ns / 1_000_000_000, tz=timezone.utc)


def ms_to_dt(ms: int | None) -> datetime | None:
    """Polygon WebSocket + aggregate timestamps are milliseconds since epoch."""
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1_000, tz=timezone.utc)


def _f(value: Any) -> float | None:
    return float(value) if value is not None else None


def _i(value: Any) -> int | None:
    return int(value) if value is not None else None


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- REST: GET /v3/snapshot/options/{underlying} ---------------------------

def parse_option_snapshot(result: dict[str, Any], underlying: str) -> OptionContract:
    details = result.get("details", {})
    quote = result.get("last_quote", {})
    trade = result.get("last_trade", {})
    day = result.get("day", {})
    raw_greeks = result.get("greeks") or {}
    underlying_asset = result.get("underlying_asset", {})

    greeks = None
    if raw_greeks:
        greeks = Greeks(
            delta=_f(raw_greeks.get("delta")),
            gamma=_f(raw_greeks.get("gamma")),
            theta=_f(raw_greeks.get("theta")),
            vega=_f(raw_greeks.get("vega")),
            rho=_f(raw_greeks.get("rho")),
        )

    return OptionContract(
        symbol=details.get("ticker", ""),
        underlying=underlying,
        expiration=date.fromisoformat(details["expiration_date"]),
        strike=float(details["strike_price"]),
        option_type=OptionType(details["contract_type"]),
        bid=_f(quote.get("bid")),
        ask=_f(quote.get("ask")),
        last=_f(trade.get("price")),
        volume=_i(day.get("volume")),
        open_interest=_i(result.get("open_interest")),
        implied_volatility=_f(result.get("implied_volatility")),
        greeks=greeks,
        underlying_price=_f(underlying_asset.get("price")),
        timestamp=ns_to_dt(quote.get("last_updated"))
        or ns_to_dt(trade.get("sip_timestamp")),
    )


def parse_option_chain(
    results: list[dict[str, Any]], underlying: str, as_of: datetime | None = None
) -> OptionChain:
    contracts = tuple(parse_option_snapshot(r, underlying) for r in results)
    underlying_price = next(
        (c.underlying_price for c in contracts if c.underlying_price is not None), None
    )
    return OptionChain(
        underlying=underlying,
        as_of=as_of or _now(),
        contracts=contracts,
        underlying_price=underlying_price,
    )


# --- REST: GET /v2/snapshot/.../tickers/{ticker} ---------------------------

def parse_ticker_snapshot(payload: dict[str, Any]) -> Quote:
    """Single-ticker snapshot. Note the abbreviated lastQuote keys (a Polygon
    quirk): P=ask price, p=bid price, S=ask size, s=bid size."""
    t = payload.get("ticker", payload)  # accept the envelope or the inner object
    last_quote = t.get("lastQuote", {})
    last_trade = t.get("lastTrade", {})
    return Quote(
        symbol=t.get("ticker", ""),
        timestamp=ns_to_dt(last_quote.get("t")) or ns_to_dt(t.get("updated")) or _now(),
        bid=_f(last_quote.get("p")),
        ask=_f(last_quote.get("P")),
        bid_size=_f(last_quote.get("s")),
        ask_size=_f(last_quote.get("S")),
        last=_f(last_trade.get("p")),
    )


# --- REST: GET /v2/aggs/ticker/{ticker}/range/... --------------------------

def parse_aggregate(bar: dict[str, Any], symbol: str) -> Bar:
    return Bar(
        symbol=symbol,
        timestamp=ms_to_dt(bar.get("t")) or _now(),
        open=float(bar["o"]),
        high=float(bar["h"]),
        low=float(bar["l"]),
        close=float(bar["c"]),
        volume=float(bar.get("v", 0.0)),
        vwap=_f(bar.get("vw")),
        trades=_i(bar.get("n")),
    )


# --- WebSocket events ------------------------------------------------------

def parse_ws_trade(msg: dict[str, Any]) -> Trade:
    """Trade event, ev='T'."""
    return Trade(
        symbol=msg.get("sym", ""),
        price=float(msg["p"]),
        size=float(msg.get("s", 0.0)),
        timestamp=ms_to_dt(msg.get("t")) or _now(),
        exchange=_i(msg.get("x")),
        conditions=tuple(msg.get("c", []) or ()),
    )


def parse_ws_quote(msg: dict[str, Any]) -> Quote:
    """Quote event, ev='Q': bp/bs = bid, ap/as = ask."""
    return Quote(
        symbol=msg.get("sym", ""),
        timestamp=ms_to_dt(msg.get("t")) or _now(),
        bid=_f(msg.get("bp")),
        ask=_f(msg.get("ap")),
        bid_size=_f(msg.get("bs")),
        ask_size=_f(msg.get("as")),
    )


def parse_ws_agg(msg: dict[str, Any]) -> Bar:
    """Aggregate event, ev='A' (per-second) or 'AM' (per-minute)."""
    return Bar(
        symbol=msg.get("sym", ""),
        timestamp=ms_to_dt(msg.get("s")) or _now(),
        open=float(msg["o"]),
        high=float(msg["h"]),
        low=float(msg["l"]),
        close=float(msg["c"]),
        volume=float(msg.get("v", 0.0)),
        vwap=_f(msg.get("vw")),
    )
