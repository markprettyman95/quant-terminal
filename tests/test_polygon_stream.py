from __future__ import annotations

import pytest

from qtt.data.polygon.stream import PolygonStream, _loads
from qtt.data.schema import Quote, Trade


def test_loads_handles_array_object_and_garbage() -> None:
    assert _loads('[{"ev":"T"}]') == [{"ev": "T"}]
    assert _loads('{"ev":"status"}') == [{"ev": "status"}]
    assert _loads("not json") == []


def test_params_for_builds_channel_symbol_pairs() -> None:
    stream = PolygonStream("dummy", channels=("T", "Q"))
    assert stream._params_for({"AAPL", "MSFT"}) == "T.AAPL,T.MSFT,Q.AAPL,Q.MSFT"


@pytest.mark.asyncio
async def test_dispatch_routes_trade_to_handler() -> None:
    stream = PolygonStream("dummy")
    received: list[Trade] = []
    stream.on_trade(received.append)
    await stream._dispatch(
        {"ev": "T", "sym": "AAPL", "p": 1.5, "s": 10, "t": 1_700_000_000_000}
    )
    assert len(received) == 1
    assert isinstance(received[0], Trade)
    assert received[0].price == 1.5


@pytest.mark.asyncio
async def test_dispatch_awaits_async_handler() -> None:
    stream = PolygonStream("dummy")
    received: list[Quote] = []

    async def handler(q: Quote) -> None:
        received.append(q)

    stream.on_quote(handler)
    await stream._dispatch(
        {"ev": "Q", "sym": "AAPL", "bp": 1.0, "ap": 1.2, "t": 1_700_000_000_000}
    )
    assert len(received) == 1
    assert received[0].ask == 1.2
