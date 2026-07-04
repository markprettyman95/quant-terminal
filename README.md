# Quant Terminal

A personal quantitative trading terminal for macOS: Python engines behind a
native SwiftUI glass dashboard.

```
Data Sources ─▶ Data Client ─▶ Engines ─▶ FastAPI (localhost) ─▶ SwiftUI app
 Polygon/yF      normalize      pricing…     JSON contract        liquid glass
```

Two hard layering rules, enforced by the module boundaries:

1. **Only the data layer touches a vendor API.** Polygon and yFinance payloads
   are normalized into immutable types ([`qtt.data.schema`](src/qtt/data/schema.py))
   before anything else sees them.
2. **The UI never touches Python internals.** The SwiftUI app speaks a JSON
   contract over localhost ([`qtt/server`](src/qtt/server/server.py) ↔
   [`TerminalKit`](macapp/Sources/TerminalKit/Models.swift)).

## Quickstart

```bash
# 1. Python engines (one-time)
python3.10 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env          # optional: add your Polygon key; blank = yfinance

# 2. Run the backend
make backend                  # FastAPI on 127.0.0.1:8756

# 3. Build & launch the Mac app (separate terminal)
make app && open dist/QuantTerminal.app
```

No Xcode required — `scripts/build_app.sh` compiles with the CommandLineTools
`swiftc` and assembles the bundle by hand. (`macapp/Package.swift` also works
from a full Xcode install.)

## The app

Five sections, all glass (`NSVisualEffectView` behind-window vibrancy +
`.ultraThinMaterial` panels — the liquid-glass look, working back to macOS 13):

- **Overview** — live watchlist: streaming tick prices, 45-day sparklines.
- **Options Chain** — straddle-layout chain with IV/Δ/OI, ATM highlighting,
  ITM shading.
- **Strategies** — 14 classic presets (covered call → iron condor → PMCC) as
  cards with schematic payoff diagrams; click through for legs, risk profile,
  and breakevens.
- **Charts** — candlesticks with toggleable overlays (SMA/EMA/Bollinger/VWAP)
  plus an RSI/MACD/ATR pane, crosshair readout. All indicator math computed
  from scratch in [`qtt.engines.indicators`](src/qtt/engines/indicators.py).
- **Glossary** — 30 searchable terms. Every esoteric label in the app (greeks,
  IV rank, skew…) is clickable anywhere and pops a definition with formula and
  cross-links.

## Layout

```
src/qtt/
├── config.py                  # .env settings, provider selection
├── glossary.py                # clickable-term registry
├── data/                      # ONLY layer that touches vendor APIs
│   ├── schema.py              # normalized types (the contract)
│   ├── polygon/               # REST + WebSocket clients (hand-written)
│   └── providers/             # yfinance dev fallback
├── engines/
│   ├── indicators.py          # SMA/EMA/BB/VWAP/RSI/MACD/ATR, from scratch
│   └── strategies.py          # 14 strategy presets (legs, risk, anchors)
└── server/                    # FastAPI: REST + /ws/ticks bridge for the UI
macapp/
├── Sources/TerminalKit/       # Codable models, API client, WS client, payoff math
├── Sources/QuantTerminal/     # SwiftUI app (glass theme + 5 views)
└── Sources/qtt-smoke/         # headless contract check against a live server
```

## Verify

```bash
make check                        # ruff + mypy + pytest (46 tests, network-free)
make backend                      # then, in another shell:
./macapp/.build/qtt-smoke AAPL    # Swift↔Python contract check, live data
```

## Data connectors

See [docs/CONNECTORS.md](docs/CONNECTORS.md) for the full rundown (Polygon REST
/ WebSocket entitlements, the yFinance fallback, planned FRED + fundamentals
feeds). Short version: with no key everything runs on delayed yFinance data;
drop `POLYGON_API_KEY` into `.env` to upgrade transparently.

## License

MIT — see [LICENSE](LICENSE).

## Roadmap

- [x] Data client layer — Polygon REST + WS, yFinance fallback, normalized schema
- [x] Terminal UI — SwiftUI glass dashboard + localhost API bridge
- [x] Strategy presets, chart overlays (from-scratch indicators), glossary
- [ ] **Pricing engine** — BSM from scratch, Newton-Raphson IV, all five greeks
- [ ] Vol-arb screener · fundamentals · signal aggregator · risk manager
- [ ] Strategy builder: instantiate presets against live chains, model P/L
