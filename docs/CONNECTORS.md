# API connectors

What feeds the terminal, what each connector needs, and where the seams are.
The golden rule everywhere: **only `qtt/data/` touches a vendor; everything
above consumes the normalized schema** (`Quote`, `OptionContract`,
`OptionChain`, `Bar`, `Trade`, `Greeks`).

```
Polygon REST ──┐
Polygon WS  ───┤→ qtt.data (normalize) → engines → FastAPI (localhost) → SwiftUI app
yFinance    ───┘
```

## 1. Polygon.io REST — `qtt/data/polygon/rest.py`

| Endpoint | Used for |
|---|---|
| `/v3/snapshot/options/{underlying}` | full option-chain snapshot: quotes, OI, **IV + greeks**, paginated via `next_url` |
| `/v3/reference/options/contracts` | listed expirations (lightweight) |
| `/v2/snapshot/.../tickers/{ticker}` | stock top-of-book quote |
| `/v2/aggs/ticker/{t}/range/...` | historical OHLCV bars |

- **Auth:** `POLYGON_API_KEY` in `.env` (gitignored — never in code or chat).
- **Entitlements:** free tier ≈ 5 req/min, delayed data, and **no options
  snapshots** — chains/IV/greeks need an Options plan (Starter+). Stock aggs
  work broadly. The client maps HTTP 429 → `RateLimitError` with retry/backoff.
- Provider greeks/IV are stored when present, but the in-house pricing engine
  recomputes them — vendor greeks become a cross-check, not a dependency.

## 2. Polygon.io WebSocket — `qtt/data/polygon/stream.py`

- URL: `wss://socket.polygon.io/stocks` (real-time entitlement) or
  `wss://delayed.polygon.io/stocks` (15-min delayed tiers) — set via
  `POLYGON_WS_URL`.
- Channels: `T.*` trades, `Q.*` quotes, `A./AM.` second/minute aggregates.
- Handles the auth handshake, resubscribe-on-reconnect, exponential backoff.
- Options flow (`wss://socket.polygon.io/options`) is a future connector for
  live option trades/quotes.

## 3. yFinance fallback — `qtt/data/providers/yfinance_provider.py`

- **No key, no cost** — the development default (`QTT_PROVIDER=auto` picks it
  whenever no Polygon key is present).
- Delayed data; option chains include IV but **no greeks** — by design the
  pricing engine fills those.
- "Streaming" is a polite fiction: `YFinancePollingStream` polls quotes every
  few seconds and emits synthetic ticks so the live-tick code path works
  end-to-end without a paid feed.

## 4. Localhost bridge — `qtt/server/`

Not a vendor, but the contract the UI depends on: FastAPI on
`http://127.0.0.1:8756` (REST + `/ws/ticks`). The SwiftUI app reads
`QTT_SERVER_URL` if the port ever moves. Interactive API docs at
`http://127.0.0.1:8756/docs` while the backend runs.

## 5. Planned connectors

| Connector | Feeds | Notes |
|---|---|---|
| **FRED** (`DGS3MO`/SOFR) | risk-free rate `r` for BSM + rho | free API key, one call/day cached |
| Fundamentals (Polygon `/vX/reference/financials` or similar) | Fundamentals engine | vendor TBD |
| Earnings calendar | IV-crush awareness in the vol screener | vendor TBD |

## Environment reference

```bash
POLYGON_API_KEY=            # empty → yfinance fallback
QTT_PROVIDER=auto           # auto | polygon | yfinance
POLYGON_REST_BASE=https://api.polygon.io
POLYGON_WS_URL=wss://socket.polygon.io/stocks   # or delayed.polygon.io
QTT_SERVER_URL=http://127.0.0.1:8756            # read by the Swift app
```
