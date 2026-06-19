# qtt — quantitative trading terminal

A personal quant trading terminal for macOS. This repo currently implements the
**data client layer**; the engine and dashboard layers build on top of it.

```
Data Sources ─▶ Data Client ─▶ Engines ─▶ Mac Dashboard
                   ▲ you are here
```

## Design rule

**Only the data layer touches a vendor API.** Polygon and yFinance payloads are
normalized into the immutable types in [`qtt.data.schema`](src/qtt/data/schema.py)
(`Quote`, `OptionContract`, `OptionChain`, `Bar`, `Trade`, `Greeks`). Every engine
above — pricing, vol-arb, fundamentals, signals, risk — consumes only those types
and never sees a vendor field name.

## Layout

```
src/qtt/
├── config.py                     # env / .env settings, provider selection
├── errors.py                     # QttError hierarchy
├── data/
│   ├── schema.py                 # the normalized schema (the contract)
│   ├── provider.py               # MarketDataProvider / TickStream protocols
│   ├── factory.py                # build a provider/stream from settings
│   ├── polygon/
│   │   ├── rest.py               # REST: chains, quotes, aggregates
│   │   ├── stream.py             # WebSocket: live trades/quotes/aggs
│   │   └── _parsing.py           # pure raw-JSON → schema mappers (unit-tested)
│   └── providers/
│       └── yfinance_provider.py  # dev fallback (REST + polling pseudo-stream)
└── engines/                      # pricing engine next (BSM, IV, greeks)
```

## Setup

```bash
python3.10 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # then put your Polygon key in .env (optional)
```

With **no key**, everything runs on the yFinance fallback — good for dev.

## Usage

```python
from datetime import date
from qtt.data import create_provider

provider = create_provider()                 # Polygon if keyed, else yfinance
quote = provider.get_quote("AAPL")
exps  = provider.get_expirations("AAPL")
chain = provider.get_option_chain("AAPL", expiration=exps[0])
print(provider.name, quote.last, len(chain), "contracts")
```

Live ticks (async):

```python
import asyncio
from qtt.data import create_stream

async def main():
    stream = create_stream()
    stream.on_trade(lambda t: print(t.symbol, t.price))
    await stream.subscribe(["AAPL", "MSFT"])
    await stream.run()          # reconnects with backoff until stop()

asyncio.run(main())
```

End-to-end smoke demo:

```bash
python scripts/demo.py AAPL                 # quote + chain
python scripts/demo.py AAPL --stream 15     # also stream ticks for 15s
```

## Provider notes

- **Polygon free tier**: ~5 requests/min and delayed data; greeks/IV depend on
  your options entitlement. `RateLimitError` is raised on HTTP 429.
- **yFinance**: delayed, and provides **no greeks** — by design, those get
  computed by the pricing engine. The "stream" is a polling simulation, not a
  real feed.

## Tests

```bash
pytest                          # network-free: normalization + factory + schema
```

## Roadmap

- [x] Data client layer (Polygon REST + WS, yFinance fallback, normalized schema)
- [ ] Pricing engine — BSM, Newton-Raphson IV, five greeks
- [ ] Vol-arb screener · fundamentals · signal aggregator · risk manager
- [ ] Mac dashboard
