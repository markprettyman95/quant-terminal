"""Normalized schema -> JSON dicts for the UI.

Conventions (mirrored exactly by the Swift Codable models):
- keys are snake_case,
- datetimes are epoch **seconds** (float) — no ISO-parsing ambiguity in Swift,
- pure dates (expirations) are "YYYY-MM-DD" strings,
- absent values are explicit nulls.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from qtt.data.schema import Bar, Greeks, OptionChain, OptionContract, Quote, Trade
from qtt.engines.strategies import StrategyLeg, StrategyPreset
from qtt.glossary import GlossaryEntry

Json = dict[str, Any]


def _ts(dt: datetime | None) -> float | None:
    return dt.timestamp() if dt is not None else None


def quote(q: Quote) -> Json:
    return {
        "symbol": q.symbol,
        "ts": _ts(q.timestamp),
        "bid": q.bid,
        "ask": q.ask,
        "bid_size": q.bid_size,
        "ask_size": q.ask_size,
        "last": q.last,
        "mid": q.mid,
    }


def greeks(g: Greeks | None) -> Json | None:
    if g is None:
        return None
    return {"delta": g.delta, "gamma": g.gamma, "theta": g.theta, "vega": g.vega, "rho": g.rho}


def contract(c: OptionContract) -> Json:
    return {
        "symbol": c.symbol,
        "underlying": c.underlying,
        "expiration": c.expiration.isoformat(),
        "strike": c.strike,
        "option_type": c.option_type.value,
        "bid": c.bid,
        "ask": c.ask,
        "mid": c.mid,
        "last": c.last,
        "volume": c.volume,
        "open_interest": c.open_interest,
        "implied_volatility": c.implied_volatility,
        "greeks": greeks(c.greeks),
        "ts": _ts(c.timestamp),
    }


def chain(ch: OptionChain) -> Json:
    return {
        "underlying": ch.underlying,
        "as_of": _ts(ch.as_of),
        "underlying_price": ch.underlying_price,
        "expirations": [d.isoformat() for d in ch.expirations()],
        "contracts": [contract(c) for c in ch.contracts],
    }


def bar(b: Bar) -> Json:
    return {
        "t": _ts(b.timestamp),
        "open": b.open,
        "high": b.high,
        "low": b.low,
        "close": b.close,
        "volume": b.volume,
        "vwap": b.vwap,
    }


def trade_message(t: Trade) -> Json:
    return {
        "type": "trade",
        "symbol": t.symbol,
        "price": t.price,
        "size": t.size,
        "ts": _ts(t.timestamp),
    }


def quote_message(q: Quote) -> Json:
    return {
        "type": "quote",
        "symbol": q.symbol,
        "bid": q.bid,
        "ask": q.ask,
        "last": q.last,
        "ts": _ts(q.timestamp),
    }


def leg(x: StrategyLeg) -> Json:
    return {
        "action": x.action.value,
        "instrument": x.instrument.value,
        "quantity": x.quantity,
        "strike_pct": x.strike_pct,
        "dte": x.dte,
        "hint": x.hint,
    }


def strategy(p: StrategyPreset) -> Json:
    return {
        "key": p.key,
        "name": p.name,
        "category": p.category,
        "direction": p.direction,
        "summary": p.summary,
        "detail": p.detail,
        "max_gain": p.max_gain,
        "max_loss": p.max_loss,
        "breakeven": p.breakeven,
        "legs": [leg(x) for x in p.legs],
        "glossary_terms": list(p.glossary_terms),
    }


def glossary_entry(e: GlossaryEntry) -> Json:
    return {
        "key": e.key,
        "term": e.term,
        "short": e.short,
        "detail": e.detail,
        "formula": e.formula,
        "related": list(e.related),
    }
