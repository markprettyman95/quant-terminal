"""API contract tests against a fake provider/stream — no network, no keys."""
from __future__ import annotations

import asyncio
import math
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from qtt.config import ProviderName, Settings
from qtt.data.provider import BarHandler, QuoteHandler, TradeHandler
from qtt.data.schema import (
    Bar,
    Greeks,
    OptionChain,
    OptionContract,
    OptionType,
    Quote,
    Trade,
)
from qtt.server import create_app

_T0 = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)


class FakeProvider:
    name = "fake"

    def get_quote(self, symbol: str) -> Quote:
        return Quote(symbol=symbol.upper(), timestamp=_T0, bid=99.5, ask=100.5, last=100.0)

    def get_expirations(self, underlying: str) -> list[date]:
        return [date(2026, 7, 17), date(2026, 8, 21)]

    def get_option_chain(self, underlying: str, expiration: date | None = None) -> OptionChain:
        exp = expiration or date(2026, 7, 17)
        call = OptionContract(
            symbol="O:TEST",
            underlying=underlying.upper(),
            expiration=exp,
            strike=100.0,
            option_type=OptionType.CALL,
            bid=2.0,
            ask=2.2,
            implied_volatility=0.25,
            greeks=Greeks(delta=0.52, gamma=0.04, theta=-0.03, vega=0.11, rho=0.05),
            underlying_price=100.0,
            timestamp=_T0,
        )
        put = OptionContract(
            symbol="O:TEST2",
            underlying=underlying.upper(),
            expiration=exp,
            strike=100.0,
            option_type=OptionType.PUT,
            bid=1.9,
            ask=2.1,
        )
        return OptionChain(
            underlying=underlying.upper(),
            as_of=_T0,
            contracts=(call, put),
            underlying_price=100.0,
        )

    def get_bars(
        self,
        symbol: str,
        *,
        start: date,
        end: date,
        timespan: str = "day",
        multiplier: int = 1,
    ) -> list[Bar]:
        out: list[Bar] = []
        for i in range(40):
            c = 100.0 + 5.0 * math.sin(i / 5.0)
            out.append(
                Bar(
                    symbol=symbol.upper(),
                    timestamp=_T0 + timedelta(days=i),
                    open=c,
                    high=c + 1,
                    low=c - 1,
                    close=c,
                    volume=1000.0,
                )
            )
        return out


class FakeStream:
    """Emits one trade + one quote, then idles until stopped."""

    name = "fake"

    def __init__(self) -> None:
        self._trade_handlers: list[TradeHandler] = []
        self._quote_handlers: list[QuoteHandler] = []
        self._bar_handlers: list[BarHandler] = []
        self.subscribed: list[str] = []
        self._stop = asyncio.Event()

    def on_trade(self, handler: TradeHandler) -> None:
        self._trade_handlers.append(handler)

    def on_quote(self, handler: QuoteHandler) -> None:
        self._quote_handlers.append(handler)

    def on_bar(self, handler: BarHandler) -> None:
        self._bar_handlers.append(handler)

    async def subscribe(self, symbols: list[str]) -> None:
        self.subscribed.extend(symbols)

    async def run(self) -> None:
        for handler in self._trade_handlers:
            handler(Trade(symbol="AAPL", price=101.25, size=10.0, timestamp=_T0))
        for handler in self._quote_handlers:
            handler(Quote(symbol="AAPL", timestamp=_T0, bid=101.2, ask=101.3))
        await self._stop.wait()

    async def stop(self) -> None:
        self._stop.set()


def _client(stream: FakeStream | None = None) -> TestClient:
    settings = Settings(polygon_api_key=None, provider=ProviderName.YFINANCE)
    app = create_app(
        settings=settings,
        provider=FakeProvider(),
        stream_factory=(lambda: stream) if stream else None,  # type: ignore[return-value]
    )
    return TestClient(app)


def test_meta_reports_injected_provider() -> None:
    r = _client().get("/api/meta")
    assert r.status_code == 200
    body = r.json()
    assert body["provider"] == "fake"
    assert body["has_polygon_key"] is False
    assert body["risk_free_rate"] == 0.04


def test_quote_roundtrip() -> None:
    body = _client().get("/api/quote/aapl").json()
    assert body["symbol"] == "AAPL"
    assert body["bid"] == 99.5
    assert body["mid"] == 100.0
    assert isinstance(body["ts"], float)


def test_chain_serialization_raw() -> None:
    body = _client().get("/api/chain/AAPL?expiration=2026-07-17&enrich=false").json()
    assert body["underlying"] == "AAPL"
    assert body["underlying_price"] == 100.0
    assert len(body["contracts"]) == 2
    call, put = body["contracts"]
    assert call["option_type"] == "call"
    assert call["greeks"]["delta"] == 0.52
    assert put["greeks"] is None  # missing greeks stay explicit nulls
    assert call["expiration"] == "2026-07-17"


def test_chain_enriched_by_default() -> None:
    body = _client().get("/api/chain/AAPL?expiration=2026-07-17").json()
    call, put = body["contracts"]
    # Provider values survive enrichment untouched…
    assert call["greeks"]["delta"] == 0.52
    assert call["implied_volatility"] == 0.25
    # …while the engine fills the gaps the provider left (the whole point).
    assert put["implied_volatility"] is not None and put["implied_volatility"] > 0
    assert put["greeks"] is not None
    assert -1.0 < put["greeks"]["delta"] < 0.0  # a put's delta
    assert put["greeks"]["gamma"] > 0


def test_price_endpoint_prices_and_inverts() -> None:
    client = _client()
    priced = client.get(
        "/api/price?option_type=call&s=100&k=100&t=0.5&sigma=0.2&r=0.03"
    ).json()
    assert priced["price"] > 0
    assert priced["greeks"]["delta"] is not None

    inverted = client.get(
        f"/api/price?option_type=call&s=100&k=100&t=0.5&price={priced['price']}&r=0.03"
    ).json()
    assert inverted["implied_volatility"] == pytest.approx(0.2, abs=1e-6)

    assert client.get("/api/price?option_type=call&s=100&k=100&t=0.5").status_code == 400
    assert (
        client.get("/api/price?option_type=call&s=100&k=100&t=0.5&price=500").status_code
        == 400
    )


def test_chain_rejects_bad_expiration() -> None:
    assert _client().get("/api/chain/AAPL?expiration=july").status_code == 400


def test_bars_with_overlays() -> None:
    body = _client().get("/api/bars/AAPL?days=60&overlays=sma-5,rsi-5").json()
    assert len(body["bars"]) == 40
    tokens = {o["token"]: o for o in body["overlays"]}
    assert set(tokens) == {"sma-5", "rsi-5"}
    assert tokens["rsi-5"]["kind"] == "pane"
    assert len(tokens["sma-5"]["series"]["sma"]) == 40
    assert tokens["sma-5"]["series"]["sma"][0] is None
    assert tokens["sma-5"]["series"]["sma"][-1] is not None


def test_bars_rejects_unknown_overlay() -> None:
    assert _client().get("/api/bars/AAPL?overlays=zigzag-3").status_code == 400


def test_registries_served() -> None:
    client = _client()
    strategies = client.get("/api/strategies").json()["strategies"]
    keys = {s["key"] for s in strategies}
    assert {"iron-condor", "covered-call", "pmcc"} <= keys
    assert client.get("/api/strategies/nope").status_code == 404

    entry = client.get("/api/glossary/delta").json()
    assert entry["term"].startswith("Delta")
    assert client.get("/api/glossary/nope").status_code == 404

    overlays = client.get("/api/overlays").json()["overlays"]
    assert {"sma", "bb", "macd"} <= {o["key"] for o in overlays}


def test_ws_ticks_bridges_stream() -> None:
    stream = FakeStream()
    client = _client(stream)
    with client.websocket_connect("/ws/ticks?symbols=aapl,msft") as ws:
        first = ws.receive_json()
        second = ws.receive_json()
    assert stream.subscribed == ["AAPL", "MSFT"]
    types = {first["type"], second["type"]}
    assert types == {"trade", "quote"}
    trade = first if first["type"] == "trade" else second
    assert trade["symbol"] == "AAPL"
    assert trade["price"] == 101.25
