from __future__ import annotations

from datetime import date, timezone

from qtt.data.polygon import _parsing as parsing
from qtt.data.schema import OptionType


def test_parse_option_snapshot(option_snapshot_result: dict) -> None:
    c = parsing.parse_option_snapshot(option_snapshot_result, "AAPL")
    assert c.symbol == "O:AAPL250117C00150000"
    assert c.underlying == "AAPL"
    assert c.expiration == date(2025, 1, 17)
    assert c.strike == 150.0
    assert c.option_type is OptionType.CALL
    assert (c.bid, c.ask) == (5.0, 5.2)
    assert c.mid == 5.1
    assert c.last == 5.1
    assert c.volume == 1234
    assert c.open_interest == 4567
    assert c.implied_volatility == 0.2734
    assert c.greeks is not None and c.greeks.delta == 0.55
    assert c.underlying_price == 152.3
    assert c.timestamp is not None and c.timestamp.tzinfo is timezone.utc


def test_parse_option_chain(option_snapshot_result: dict) -> None:
    chain = parsing.parse_option_chain([option_snapshot_result], "AAPL")
    assert len(chain) == 1
    assert chain.underlying == "AAPL"
    assert chain.underlying_price == 152.3
    assert len(chain.calls()) == 1
    assert chain.expirations() == (date(2025, 1, 17),)


def test_parse_ticker_snapshot(ticker_snapshot_payload: dict) -> None:
    q = parsing.parse_ticker_snapshot(ticker_snapshot_payload)
    assert q.symbol == "AAPL"
    assert q.bid == 152.30
    assert q.ask == 152.35
    assert q.bid_size == 5
    assert q.ask_size == 2
    assert q.last == 152.33
    assert round(q.mid, 3) == 152.325


def test_parse_aggregate(aggregate_bar: dict) -> None:
    b = parsing.parse_aggregate(aggregate_bar, "AAPL")
    assert (b.open, b.high, b.low, b.close) == (150.0, 153.0, 149.5, 152.0)
    assert b.volume == 1_000_000.0
    assert b.vwap == 151.2
    assert b.trades == 5000
    assert b.timestamp.year == 2023


def test_parse_ws_trade() -> None:
    t = parsing.parse_ws_trade(
        {
            "ev": "T", "sym": "AAPL", "p": 152.5, "s": 100,
            "t": 1_700_000_000_000, "x": 4, "c": [12, 37],
        }
    )
    assert t.symbol == "AAPL"
    assert t.price == 152.5
    assert t.size == 100.0
    assert t.exchange == 4
    assert t.conditions == (12, 37)
    assert t.timestamp.year == 2023


def test_parse_ws_quote() -> None:
    q = parsing.parse_ws_quote(
        {
            "ev": "Q", "sym": "AAPL", "bp": 152.3, "bs": 5,
            "ap": 152.4, "as": 7, "t": 1_700_000_000_000,
        }
    )
    assert q.bid == 152.3
    assert q.ask == 152.4
    assert q.bid_size == 5
    assert q.ask_size == 7


def test_parse_ws_agg() -> None:
    a = parsing.parse_ws_agg(
        {
            "ev": "A", "sym": "AAPL", "o": 1.0, "h": 2.0, "l": 0.5,
            "c": 1.5, "v": 10, "vw": 1.2, "s": 1_700_000_000_000,
        }
    )
    assert (a.open, a.high, a.low, a.close) == (1.0, 2.0, 0.5, 1.5)
    assert a.vwap == 1.2
