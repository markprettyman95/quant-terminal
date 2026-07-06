"""End-to-end smoke demo of the data client layer.

    python scripts/demo.py                  # quote + chain for AAPL
    python scripts/demo.py MSFT             # a different symbol
    python scripts/demo.py AAPL --stream 15 # also stream ticks for 15 seconds

With no POLYGON_API_KEY set, this transparently uses the yfinance dev fallback.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import date

from qtt.config import load_settings
from qtt.data import create_provider, create_stream
from qtt.data.schema import OptionChain, OptionContract, Trade
from qtt.engines.enrichment import enrich_chain


def _nearest_atm(chain: OptionChain) -> OptionContract | None:
    if chain.underlying_price is None:
        return None
    calls = chain.calls()
    if not calls:
        return None
    return min(calls, key=lambda c: abs(c.strike - chain.underlying_price))


async def _stream(settings: object, symbol: str, seconds: float) -> None:
    stream = create_stream(settings)  # type: ignore[arg-type]
    print("-" * 64)
    print(f"Streaming {symbol} for {seconds:.0f}s via {stream.name} ...")

    def on_trade(t: Trade) -> None:
        print(f"  TICK {t.symbol} {t.price} x{t.size} @ {t.timestamp:%H:%M:%S}")

    stream.on_trade(on_trade)
    await stream.subscribe([symbol])
    task = asyncio.create_task(stream.run())
    await asyncio.sleep(seconds)
    await stream.stop()
    try:
        await asyncio.wait_for(task, timeout=5)
    except asyncio.TimeoutError:
        task.cancel()


def main() -> None:
    ap = argparse.ArgumentParser(description="qtt data-client smoke demo")
    ap.add_argument("symbol", nargs="?", default="AAPL")
    ap.add_argument("--stream", type=float, default=0.0, help="stream ticks for N seconds")
    args = ap.parse_args()
    symbol = args.symbol.upper()

    settings = load_settings()
    provider = create_provider(settings)
    print(f"Provider: {provider.name}  (QTT_PROVIDER={settings.provider.value})")
    print("=" * 64)

    try:
        q = provider.get_quote(symbol)
        print(f"{symbol} quote: last={q.last} bid={q.bid} ask={q.ask} mid={q.mid}")
    except Exception as exc:  # noqa: BLE001
        print(f"quote failed: {exc}")

    try:
        exps = provider.get_expirations(symbol)
        print(f"{symbol} expirations: {len(exps)} found; next few: {exps[:3]}")
        if exps:
            # Skip 0DTE fronts: their quotes are stale/crossed and IV is noise.
            target = next(
                (e for e in exps if (e - date.today()).days >= 5), exps[0]
            )
            chain = provider.get_option_chain(symbol, expiration=target)
            print(
                f"chain @ {target}: {len(chain)} contracts "
                f"({len(chain.calls())} calls / {len(chain.puts())} puts), "
                f"spot={chain.underlying_price}"
            )
            atm = _nearest_atm(chain)
            if atm is not None:
                print(
                    f"  ~ATM {atm.option_type.value} K={atm.strike}: "
                    f"bid={atm.bid} ask={atm.ask} IV={atm.implied_volatility} "
                    f"greeks={atm.greeks}"
                )
                enriched = enrich_chain(chain, risk_free_rate=settings.risk_free_rate)
                match = next(
                    (
                        c
                        for c in enriched.contracts
                        if c.strike == atm.strike and c.option_type is atm.option_type
                    ),
                    None,
                )
                if match is not None and match.greeks is not None:
                    g = match.greeks
                    print(
                        f"  engine (r={settings.risk_free_rate:.2%}): "
                        f"IV={match.implied_volatility:.4f} "
                        f"Δ={g.delta:.3f} Γ={g.gamma:.4f} Θ={g.theta:.3f}/day "
                        f"vega={g.vega:.3f} rho={g.rho:.3f}"
                    )
    except Exception as exc:  # noqa: BLE001
        print(f"chain failed: {exc}")

    if args.stream > 0:
        asyncio.run(_stream(settings, symbol, args.stream))


if __name__ == "__main__":
    main()
