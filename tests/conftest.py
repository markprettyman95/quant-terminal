"""Sample Polygon payloads for network-free normalization tests.

Shapes mirror the live Polygon responses; timestamp 1_700_000_000 (s) is
2023-11-14, used here in both ns and ms forms.
"""
from __future__ import annotations

import pytest

_NS = 1_700_000_000_000_000_000  # nanoseconds
_MS = 1_700_000_000_000  # milliseconds


@pytest.fixture
def option_snapshot_result() -> dict:
    return {
        "details": {
            "contract_type": "call",
            "exercise_style": "american",
            "expiration_date": "2025-01-17",
            "shares_per_contract": 100,
            "strike_price": 150,
            "ticker": "O:AAPL250117C00150000",
        },
        "day": {"volume": 1234, "vwap": 5.1, "close": 5.0},
        "greeks": {"delta": 0.55, "gamma": 0.02, "theta": -0.03, "vega": 0.12},
        "implied_volatility": 0.2734,
        "last_quote": {
            "ask": 5.2,
            "bid": 5.0,
            "ask_size": 10,
            "bid_size": 12,
            "last_updated": _NS,
        },
        "last_trade": {"price": 5.1, "size": 3, "sip_timestamp": _NS},
        "open_interest": 4567,
        "underlying_asset": {"price": 152.3, "ticker": "AAPL"},
    }


@pytest.fixture
def ticker_snapshot_payload() -> dict:
    return {
        "status": "OK",
        "ticker": {
            "ticker": "AAPL",
            # Polygon's abbreviated keys: P=ask, p=bid, S=ask size, s=bid size
            "lastQuote": {"P": 152.35, "p": 152.30, "S": 2, "s": 5, "t": _NS},
            "lastTrade": {"p": 152.33, "s": 100, "t": _NS},
            "updated": _NS,
        },
    }


@pytest.fixture
def aggregate_bar() -> dict:
    return {
        "v": 1_000_000,
        "vw": 151.2,
        "o": 150.0,
        "c": 152.0,
        "h": 153.0,
        "l": 149.5,
        "t": _MS,
        "n": 5000,
    }
