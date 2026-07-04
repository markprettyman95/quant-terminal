"""Preset registry for well-known option strategies.

Each preset is a *template*: legs carry structural anchors (strike as a percent
offset from spot, target days-to-expiry) so the pricing engine can later
instantiate them against a live chain. Quantities are per-share ratio units
(stock leg qty 1 = 1 share, option leg qty 1 = exposure on 1 share), which keeps
payoff math textbook-simple; contract multipliers belong to the execution layer.

The UI renders these as clickable preset cards; `glossary_terms` keys feed the
popover definitions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class LegAction(str, Enum):
    BUY = "buy"
    SELL = "sell"


class LegInstrument(str, Enum):
    CALL = "call"
    PUT = "put"
    STOCK = "stock"


@dataclass(frozen=True, slots=True)
class StrategyLeg:
    action: LegAction
    instrument: LegInstrument
    quantity: int = 1
    # Strike anchor as fraction of spot: 0.0 = ATM, +0.05 = 5% above spot.
    strike_pct: float | None = None
    # Target days to expiration; None for stock legs.
    dte: int | None = None
    hint: str = ""  # human-readable placement guidance


@dataclass(frozen=True, slots=True)
class StrategyPreset:
    key: str
    name: str
    category: str  # directional | income | volatility | hedging
    direction: str  # bullish | bearish | neutral | bidirectional
    summary: str
    detail: str
    max_gain: str
    max_loss: str
    breakeven: str
    legs: tuple[StrategyLeg, ...]
    glossary_terms: tuple[str, ...] = field(default=())


def _leg(
    action: LegAction,
    instrument: LegInstrument,
    qty: int = 1,
    strike_pct: float | None = None,
    dte: int | None = None,
    hint: str = "",
) -> StrategyLeg:
    return StrategyLeg(action, instrument, qty, strike_pct, dte, hint)


B, S = LegAction.BUY, LegAction.SELL
C, P, STK = LegInstrument.CALL, LegInstrument.PUT, LegInstrument.STOCK

_PRESETS: tuple[StrategyPreset, ...] = (
    StrategyPreset(
        key="long-call",
        name="Long Call",
        category="directional",
        direction="bullish",
        summary="Buy a call: leveraged upside with loss capped at the premium.",
        detail=(
            "The simplest bullish trade. You pay premium for the right to buy at the "
            "strike; delta grows toward 1 as the option moves in the money, but theta "
            "works against you every day. Prefer when implied volatility is cheap."
        ),
        max_gain="Unlimited above the strike",
        max_loss="Premium paid",
        breakeven="Strike + premium",
        legs=(_leg(B, C, 1, 0.0, 45, "ATM, 30-60 DTE"),),
        glossary_terms=("delta", "theta", "implied-volatility", "extrinsic-value"),
    ),
    StrategyPreset(
        key="long-put",
        name="Long Put",
        category="directional",
        direction="bearish",
        summary="Buy a put: profits as the underlying falls, loss capped at premium.",
        detail=(
            "The mirror of the long call: downside exposure with defined risk. Value "
            "rises with falling spot and rising implied volatility, and bleeds theta "
            "while you wait. Also the building block of portfolio hedges."
        ),
        max_gain="Strike − premium (underlying to zero)",
        max_loss="Premium paid",
        breakeven="Strike − premium",
        legs=(_leg(B, P, 1, 0.0, 45, "ATM, 30-60 DTE"),),
        glossary_terms=("delta", "vega", "theta", "implied-volatility"),
    ),
    StrategyPreset(
        key="covered-call",
        name="Covered Call",
        category="income",
        direction="neutral",
        summary="Own the stock, sell an OTM call against it for premium income.",
        detail=(
            "Rents out upside you may not need: the short call's premium cushions "
            "small dips and converts sideways drift into yield. Above the strike your "
            "shares are called away — gains are capped, so pick strikes you'd happily "
            "sell at. Classic entry: ~30-45 DTE, delta ≈ 0.30."
        ),
        max_gain="(Strike − spot) + premium, if assigned",
        max_loss="Spot − premium (stock to zero)",
        breakeven="Spot − premium",
        legs=(
            _leg(B, STK, 1, None, None, "100 shares per short call"),
            _leg(S, C, 1, 0.05, 35, "~5% OTM, 30-45 DTE"),
        ),
        glossary_terms=("assignment", "theta", "open-interest", "moneyness"),
    ),
    StrategyPreset(
        key="cash-secured-put",
        name="Cash-Secured Put",
        category="income",
        direction="bullish",
        summary="Sell an OTM put, fully cash-backed: get paid to bid for stock.",
        detail=(
            "You collect premium for the obligation to buy at the strike. If the stock "
            "stays above it, the premium is pure income; if it falls through, you buy "
            "shares at an effective discount (strike minus premium). The put-side twin "
            "of the covered call — together they form the 'wheel'."
        ),
        max_gain="Premium received",
        max_loss="Strike − premium (underlying to zero)",
        breakeven="Strike − premium",
        legs=(_leg(S, P, 1, -0.05, 35, "~5% OTM, 30-45 DTE, cash secured"),),
        glossary_terms=("assignment", "theta", "moneyness", "implied-volatility"),
    ),
    StrategyPreset(
        key="protective-put",
        name="Protective Put",
        category="hedging",
        direction="bullish",
        summary="Own stock, buy a put beneath it: insurance with a hard floor.",
        detail=(
            "Portfolio insurance: the put caps downside at the strike while leaving "
            "upside intact. The cost is the premium — a recurring drag if rolled "
            "systematically — so it's often financed by selling a call (see Collar)."
        ),
        max_gain="Unlimited (stock upside − premium)",
        max_loss="(Spot − strike) + premium",
        breakeven="Spot + premium",
        legs=(
            _leg(B, STK, 1, None, None, "100 shares per put"),
            _leg(B, P, 1, -0.05, 60, "~5% OTM, 45-90 DTE"),
        ),
        glossary_terms=("delta", "vega", "iv-crush", "extrinsic-value"),
    ),
    StrategyPreset(
        key="collar",
        name="Collar",
        category="hedging",
        direction="neutral",
        summary="Stock + protective put financed by a covered call: banded outcomes.",
        detail=(
            "Brackets the position between the put floor and the call ceiling, often "
            "for near-zero net premium. You trade away tail upside to eliminate tail "
            "downside — a favorite around uncertain events on concentrated positions."
        ),
        max_gain="(Call strike − spot) − net premium",
        max_loss="(Spot − put strike) + net premium",
        breakeven="Spot + net premium",
        legs=(
            _leg(B, STK, 1, None, None, "100 shares"),
            _leg(B, P, 1, -0.05, 45, "~5% OTM put"),
            _leg(S, C, 1, 0.05, 45, "~5% OTM call"),
        ),
        glossary_terms=("delta", "assignment", "put-call-parity"),
    ),
    StrategyPreset(
        key="bull-call-spread",
        name="Bull Call Spread",
        category="directional",
        direction="bullish",
        summary="Buy a call, sell a higher one: cheaper bullish bet, capped payoff.",
        detail=(
            "The short call finances part of the long call, cutting both cost and "
            "breakeven at the price of a capped maximum. Risk and reward are both "
            "defined by the strike width — a clean way to express 'up, but not to "
            "the moon'."
        ),
        max_gain="Strike width − net debit",
        max_loss="Net debit",
        breakeven="Long strike + net debit",
        legs=(
            _leg(B, C, 1, 0.0, 40, "ATM"),
            _leg(S, C, 1, 0.05, 40, "~5% OTM, same expiry"),
        ),
        glossary_terms=("delta", "theta", "moneyness"),
    ),
    StrategyPreset(
        key="bear-put-spread",
        name="Bear Put Spread",
        category="directional",
        direction="bearish",
        summary="Buy a put, sell a lower one: defined-risk bearish exposure.",
        detail=(
            "Mirror of the bull call spread: the short lower put subsidizes the long "
            "put. Maximum value is reached when the underlying closes at or below the "
            "short strike at expiry."
        ),
        max_gain="Strike width − net debit",
        max_loss="Net debit",
        breakeven="Long strike − net debit",
        legs=(
            _leg(B, P, 1, 0.0, 40, "ATM"),
            _leg(S, P, 1, -0.05, 40, "~5% OTM, same expiry"),
        ),
        glossary_terms=("delta", "theta", "moneyness"),
    ),
    StrategyPreset(
        key="long-straddle",
        name="Long Straddle",
        category="volatility",
        direction="bidirectional",
        summary="Buy ATM call + put: pure bet on a big move, either direction.",
        detail=(
            "You don't pick a direction — you pick a magnitude. Profitable when the "
            "underlying moves further than the combined premium implies, or when IV "
            "expands. Heavy theta bleed near the strike makes timing (e.g. ahead of "
            "catalysts) everything; beware post-earnings IV crush."
        ),
        max_gain="Unlimited (either direction)",
        max_loss="Total premium paid",
        breakeven="Strike ± total premium",
        legs=(
            _leg(B, C, 1, 0.0, 30, "ATM"),
            _leg(B, P, 1, 0.0, 30, "ATM, same strike & expiry"),
        ),
        glossary_terms=("vega", "theta", "implied-volatility", "iv-crush", "gamma"),
    ),
    StrategyPreset(
        key="long-strangle",
        name="Long Strangle",
        category="volatility",
        direction="bidirectional",
        summary="Buy OTM call + OTM put: cheaper straddle, needs a larger move.",
        detail=(
            "Both legs out of the money makes it cheaper than a straddle, with wider "
            "breakevens in exchange. Same volatility logic: long vega, short theta, "
            "wants an outsized move or an IV expansion."
        ),
        max_gain="Unlimited (either direction)",
        max_loss="Total premium paid",
        breakeven="Call strike + premium / put strike − premium",
        legs=(
            _leg(B, C, 1, 0.05, 30, "~5% OTM call"),
            _leg(B, P, 1, -0.05, 30, "~5% OTM put"),
        ),
        glossary_terms=("vega", "theta", "implied-volatility", "gamma"),
    ),
    StrategyPreset(
        key="iron-condor",
        name="Iron Condor",
        category="income",
        direction="neutral",
        summary="Sell an OTM put spread + OTM call spread: paid for staying in range.",
        detail=(
            "The flagship range-bound income trade: collect a credit if the underlying "
            "expires between the short strikes. The long wings define the worst case. "
            "Best deployed when IV rank is high — you're selling volatility that the "
            "market is overpricing."
        ),
        max_gain="Net credit received",
        max_loss="Wing width − net credit",
        breakeven="Short put − credit / short call + credit",
        legs=(
            _leg(B, P, 1, -0.10, 35, "far OTM wing"),
            _leg(S, P, 1, -0.05, 35, "short put"),
            _leg(S, C, 1, 0.05, 35, "short call"),
            _leg(B, C, 1, 0.10, 35, "far OTM wing"),
        ),
        glossary_terms=("theta", "iv-rank", "delta-neutral", "assignment", "vega"),
    ),
    StrategyPreset(
        key="iron-butterfly",
        name="Iron Butterfly",
        category="income",
        direction="neutral",
        summary="Sell an ATM straddle, buy protective wings: max credit at the pin.",
        detail=(
            "A condor squeezed to a point: the short strikes sit at the money, so the "
            "credit is larger but the profitable range is narrower. Peak payoff comes "
            "from the underlying pinning the middle strike at expiry."
        ),
        max_gain="Net credit received",
        max_loss="Wing width − net credit",
        breakeven="Middle strike ± net credit",
        legs=(
            _leg(B, P, 1, -0.05, 30, "lower wing"),
            _leg(S, P, 1, 0.0, 30, "ATM short put"),
            _leg(S, C, 1, 0.0, 30, "ATM short call"),
            _leg(B, C, 1, 0.05, 30, "upper wing"),
        ),
        glossary_terms=("theta", "max-pain", "iv-rank", "gamma"),
    ),
    StrategyPreset(
        key="calendar-spread",
        name="Calendar Spread",
        category="volatility",
        direction="neutral",
        summary="Sell a near-dated option, buy a longer-dated one at the same strike.",
        detail=(
            "Harvests the faster theta decay of the front month against the slower "
            "back month, and is long the back month's vega. Peak profit sits near the "
            "strike at front-month expiry; the exact payoff is model-dependent because "
            "the long leg still carries time value. Also a play on term structure."
        ),
        max_gain="Model-dependent; peaks near strike at front expiry",
        max_loss="Net debit",
        breakeven="Model-dependent band around the strike",
        legs=(
            _leg(S, C, 1, 0.0, 30, "front month, ATM"),
            _leg(B, C, 1, 0.0, 75, "back month, same strike"),
        ),
        glossary_terms=("theta", "vega", "term-structure", "extrinsic-value"),
    ),
    StrategyPreset(
        key="pmcc",
        name="Poor Man's Covered Call",
        category="income",
        direction="bullish",
        summary="Deep-ITM long-dated call replaces stock; sell short calls against it.",
        detail=(
            "A diagonal spread: the deep in-the-money LEAPS call (delta ≈ 0.8) stands "
            "in for 100 shares at a fraction of the capital, while short-dated OTM "
            "calls generate income against it. Keep the short strike above the long "
            "strike plus net debit so assignment scenarios stay profitable."
        ),
        max_gain="≈ (short strike − long strike) − net debit, at assignment",
        max_loss="Net debit",
        breakeven="Model-dependent; ≈ long strike + net debit",
        legs=(
            _leg(B, C, 1, -0.15, 270, "deep ITM LEAPS, delta ~0.8"),
            _leg(S, C, 1, 0.05, 30, "~5% OTM front month"),
        ),
        glossary_terms=("delta", "extrinsic-value", "assignment", "theta"),
    ),
)

PRESETS: dict[str, StrategyPreset] = {p.key: p for p in _PRESETS}

CATEGORIES: tuple[str, ...] = ("directional", "income", "volatility", "hedging")
