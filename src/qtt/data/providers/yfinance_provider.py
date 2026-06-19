"""yFinance fallback provider for offline / no-key development.

yFinance gives delayed data and — importantly — no greeks or trustworthy IV,
which is precisely why the pricing engine exists. We still normalize into the
same schema, so engines can't tell the difference at the type level.

yfinance is imported lazily so importing this module (e.g. in the factory) never
pulls in the heavy dependency unless a yfinance-backed object is constructed.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from typing import Any

from qtt.data.provider import BarHandler, QuoteHandler, TradeHandler
from qtt.data.schema import Bar, OptionChain, OptionContract, OptionType, Quote, Trade
from qtt.errors import NotFoundError, ProviderError

_TIMESPAN_TO_YF = {
    "minute": "1m",
    "hour": "1h",
    "day": "1d",
    "week": "1wk",
    "month": "1mo",
}


def _lazy_yf() -> Any:
    try:
        import yfinance as yf
    except ImportError as exc:  # pragma: no cover
        raise ProviderError("yfinance is not installed; run `pip install yfinance`") from exc
    return yf


def _safe_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        f = float(value)
        return f if f == f else None  # drop NaN (NaN != NaN)
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any) -> int | None:
    f = _safe_float(value)
    return int(f) if f is not None else None


class YFinanceProvider:
    """Synchronous MarketDataProvider backed by yfinance."""

    name = "yfinance"

    def __init__(self) -> None:
        self._yf = _lazy_yf()
        self._tickers: dict[str, Any] = {}

    def _ticker(self, symbol: str) -> Any:
        key = symbol.upper()
        if key not in self._tickers:
            self._tickers[key] = self._yf.Ticker(key)
        return self._tickers[key]

    def get_quote(self, symbol: str) -> Quote:
        ticker = self._ticker(symbol)
        try:
            last = float(ticker.fast_info["last_price"])
        except Exception as exc:  # noqa: BLE001 - yfinance raises a zoo of errors
            raise NotFoundError(f"yfinance has no quote for {symbol!r}: {exc}") from exc
        return Quote(symbol=symbol.upper(), timestamp=datetime.now(timezone.utc), last=last)

    def get_expirations(self, underlying: str) -> list[date]:
        ticker = self._ticker(underlying)
        return [date.fromisoformat(d) for d in (ticker.options or ())]

    def get_option_chain(
        self, underlying: str, expiration: date | None = None
    ) -> OptionChain:
        ticker = self._ticker(underlying)
        available = ticker.options or ()
        if not available:
            raise NotFoundError(f"yfinance has no options for {underlying!r}")
        targets = [expiration.isoformat()] if expiration else list(available)

        spot: float | None = None
        try:
            spot = float(ticker.fast_info["last_price"])
        except Exception:  # noqa: BLE001
            pass

        contracts: list[OptionContract] = []
        for exp_str in targets:
            chain = ticker.option_chain(exp_str)
            exp = date.fromisoformat(exp_str)
            contracts.extend(self._rows(chain.calls, OptionType.CALL, underlying, exp, spot))
            contracts.extend(self._rows(chain.puts, OptionType.PUT, underlying, exp, spot))

        return OptionChain(
            underlying=underlying.upper(),
            as_of=datetime.now(timezone.utc),
            contracts=tuple(contracts),
            underlying_price=spot,
        )

    @staticmethod
    def _rows(
        df: Any,
        option_type: OptionType,
        underlying: str,
        expiration: date,
        spot: float | None,
    ) -> list[OptionContract]:
        out: list[OptionContract] = []
        for row in df.itertuples(index=False):
            d = row._asdict()
            out.append(
                OptionContract(
                    symbol=str(d.get("contractSymbol", "")),
                    underlying=underlying.upper(),
                    expiration=expiration,
                    strike=float(d["strike"]),
                    option_type=option_type,
                    bid=_safe_float(d.get("bid")),
                    ask=_safe_float(d.get("ask")),
                    last=_safe_float(d.get("lastPrice")),
                    volume=_safe_int(d.get("volume")),
                    open_interest=_safe_int(d.get("openInterest")),
                    implied_volatility=_safe_float(d.get("impliedVolatility")),
                    greeks=None,  # yfinance does not provide greeks
                    underlying_price=spot,
                    timestamp=datetime.now(timezone.utc),
                )
            )
        return out

    def get_bars(
        self,
        symbol: str,
        *,
        start: date,
        end: date,
        timespan: str = "day",
        multiplier: int = 1,
    ) -> list[Bar]:
        ticker = self._ticker(symbol)
        interval = _TIMESPAN_TO_YF.get(timespan, "1d")
        hist = ticker.history(start=start.isoformat(), end=end.isoformat(), interval=interval)
        bars: list[Bar] = []
        for ts, row in hist.iterrows():
            bars.append(
                Bar(
                    symbol=symbol.upper(),
                    timestamp=ts.to_pydatetime(),
                    open=float(row["Open"]),
                    high=float(row["High"]),
                    low=float(row["Low"]),
                    close=float(row["Close"]),
                    volume=float(row["Volume"]),
                )
            )
        return bars


class YFinancePollingStream:
    """Dev-only pseudo-stream: polls yfinance quotes on an interval and emits
    them as synthetic Trade ticks.

    This is NOT real-time market data — it exists so the streaming code path
    (engines subscribing to live ticks) can be exercised without a Polygon
    subscription.
    """

    name = "yfinance"

    def __init__(
        self, provider: YFinanceProvider | None = None, *, interval: float = 5.0
    ) -> None:
        self._provider = provider or YFinanceProvider()
        self._interval = interval
        self._symbols: set[str] = set()
        self._trade_handlers: list[TradeHandler] = []
        self._quote_handlers: list[QuoteHandler] = []
        self._bar_handlers: list[BarHandler] = []
        self._stop = asyncio.Event()

    def on_trade(self, handler: TradeHandler) -> None:
        self._trade_handlers.append(handler)

    def on_quote(self, handler: QuoteHandler) -> None:
        self._quote_handlers.append(handler)

    def on_bar(self, handler: BarHandler) -> None:
        self._bar_handlers.append(handler)

    async def subscribe(self, symbols: list[str]) -> None:
        self._symbols |= {s.upper() for s in symbols}

    async def run(self) -> None:
        while not self._stop.is_set():
            for sym in sorted(self._symbols):
                try:
                    quote = await asyncio.to_thread(self._provider.get_quote, sym)
                except Exception:  # noqa: BLE001 - skip transient yfinance hiccups
                    continue
                if quote.last is not None:
                    tick = Trade(
                        symbol=sym, price=quote.last, size=0.0, timestamp=quote.timestamp
                    )
                    await self._emit(self._trade_handlers, tick)
                await self._emit(self._quote_handlers, quote)
            # Sleep, but wake immediately if stopped.
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._interval)
            except asyncio.TimeoutError:
                pass

    @staticmethod
    async def _emit(handlers: list[Any], item: Any) -> None:
        for handler in handlers:
            result = handler(item)
            if asyncio.iscoroutine(result):
                await result

    async def stop(self) -> None:
        self._stop.set()
