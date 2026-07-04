"""Clickable-term glossary for the terminal UI.

Every esoteric label in the app (greek columns, overlay names, strategy jargon)
carries a `key` into this registry; the UI shows `short` in a popover with
`detail`, an optional formula, and clickable `related` cross-links. Tests
enforce that all cross-references resolve, so a dangling key fails CI rather
than rendering a dead popover.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GlossaryEntry:
    key: str
    term: str
    short: str  # one-line tooltip text
    detail: str  # 2-4 sentence popover body
    formula: str | None = None
    related: tuple[str, ...] = ()


_ENTRIES: tuple[GlossaryEntry, ...] = (
    # --- Greeks -------------------------------------------------------------
    GlossaryEntry(
        "delta", "Delta (Δ)",
        "Price sensitivity to a $1 move in the underlying.",
        "Delta approximates both the hedge ratio and the probability-ish moneyness of "
        "an option: an 0.30-delta call gains about $0.30 per $1 rally in the stock. "
        "Calls carry delta 0→1, puts 0→−1; ATM options sit near ±0.5.",
        formula="Δ = ∂V/∂S",
        related=("gamma", "delta-neutral", "moneyness"),
    ),
    GlossaryEntry(
        "gamma", "Gamma (Γ)",
        "How fast delta itself changes as the underlying moves.",
        "Gamma is the curvature of the option price: high gamma means delta snaps "
        "around with every tick, which is why short-dated ATM options feel explosive. "
        "Long options are long gamma; short options must re-hedge as gamma moves "
        "against them.",
        formula="Γ = ∂²V/∂S²",
        related=("delta", "gamma-exposure", "theta"),
    ),
    GlossaryEntry(
        "theta", "Theta (Θ)",
        "Time decay: value the option loses per day, all else equal.",
        "Theta is the rent paid for optionality. It accelerates into expiry for "
        "at-the-money strikes, which is exactly the decay premium-selling strategies "
        "harvest and premium buyers race against.",
        formula="Θ = ∂V/∂t",
        related=("extrinsic-value", "dte", "gamma"),
    ),
    GlossaryEntry(
        "vega", "Vega",
        "Sensitivity to a 1-point change in implied volatility.",
        "Vega measures exposure to the market's volatility expectation, not to "
        "realized movement. Long options are long vega — they profit if IV expands — "
        "and it's largest for at-the-money, longer-dated contracts.",
        formula="Vega = ∂V/∂σ",
        related=("implied-volatility", "iv-crush", "term-structure"),
    ),
    GlossaryEntry(
        "rho", "Rho (ρ)",
        "Sensitivity to a 1-point change in the risk-free interest rate.",
        "The forgotten greek: usually small for short-dated trades, but meaningful "
        "for LEAPS and in high-rate regimes, where carry costs shift the fair values "
        "of calls versus puts.",
        formula="ρ = ∂V/∂r",
        related=("black-scholes", "put-call-parity"),
    ),
    # --- Volatility ----------------------------------------------------------
    GlossaryEntry(
        "implied-volatility", "Implied Volatility (IV)",
        "The volatility that makes the model price equal the market price.",
        "IV is the market's consensus forecast of movement, backed out of option "
        "prices (here via Newton-Raphson on Black-Scholes-Merton). Quoted as an "
        "annualized standard deviation: IV 25% on a $100 stock implies a ~$25 "
        "one-sigma range over a year.",
        related=("newton-raphson", "black-scholes", "iv-rank", "volatility-skew"),
    ),
    GlossaryEntry(
        "iv-rank", "IV Rank",
        "Where today's IV sits inside its own 52-week range, 0-100.",
        "IV of 30% is cheap for one ticker and rich for another; IV rank normalizes "
        "that. Premium sellers typically hunt high IV rank (sell expensive vol), "
        "premium buyers prefer it low.",
        formula="IVR = (IV − 52w low) / (52w high − 52w low) × 100",
        related=("implied-volatility", "iv-crush"),
    ),
    GlossaryEntry(
        "iv-crush", "IV Crush",
        "The sharp implied-volatility collapse after a known event resolves.",
        "Earnings, FDA decisions, and macro prints inflate IV beforehand; once the "
        "uncertainty resolves, IV deflates instantly and long-option holders can lose "
        "money even when they called the direction right.",
        related=("vega", "implied-volatility", "iv-rank"),
    ),
    GlossaryEntry(
        "volatility-skew", "Volatility Skew",
        "IV differing across strikes of the same expiry.",
        "In equities, downside puts usually trade at higher IV than upside calls — "
        "crash insurance costs more. The skew's shape encodes the market's view of "
        "tail risk and moves independently of at-the-money vol.",
        related=("implied-volatility", "term-structure"),
    ),
    GlossaryEntry(
        "term-structure", "Term Structure",
        "IV differing across expirations at the same strike.",
        "Usually upward-sloping (contango) in calm markets and inverted when "
        "near-term panic bids up front-month vol. Calendar spreads are direct trades "
        "on this curve.",
        related=("implied-volatility", "volatility-skew", "vega"),
    ),
    # --- Contract anatomy -----------------------------------------------------
    GlossaryEntry(
        "moneyness", "Moneyness (ITM/ATM/OTM)",
        "Where the strike sits relative to the current spot price.",
        "In-the-money options have intrinsic value (call strike below spot, put "
        "strike above); at-the-money strikes sit at spot and carry the most time "
        "value and gamma; out-of-the-money options are pure extrinsic value.",
        related=("intrinsic-value", "extrinsic-value", "delta"),
    ),
    GlossaryEntry(
        "intrinsic-value", "Intrinsic Value",
        "The exercise-now value: how far in the money the option is.",
        "For a call, max(spot − strike, 0); for a put, max(strike − spot, 0). "
        "Everything above intrinsic in the option's price is extrinsic (time) value.",
        formula="Call: max(S−K, 0) · Put: max(K−S, 0)",
        related=("extrinsic-value", "moneyness"),
    ),
    GlossaryEntry(
        "extrinsic-value", "Extrinsic (Time) Value",
        "Premium above intrinsic value — the price of remaining optionality.",
        "Extrinsic value is what theta decays and what IV inflates. At expiry it is "
        "exactly zero: every option finishes worth only its intrinsic value.",
        formula="Extrinsic = premium − intrinsic",
        related=("theta", "intrinsic-value", "implied-volatility"),
    ),
    GlossaryEntry(
        "dte", "DTE",
        "Days to expiration.",
        "The option's remaining lifetime. Theta decay is slow far out and steepens "
        "sharply inside ~30 DTE for near-the-money strikes — which is why income "
        "strategies concentrate in the 30-45 DTE window.",
        related=("theta", "gamma"),
    ),
    GlossaryEntry(
        "open-interest", "Open Interest",
        "Contracts currently outstanding at a strike/expiry.",
        "Unlike volume (today's trades), open interest counts live positions. High OI "
        "means tighter markets and easier fills; sparse OI warns of wide spreads and "
        "poor exits.",
        related=("bid-ask-spread", "max-pain"),
    ),
    GlossaryEntry(
        "bid-ask-spread", "Bid-Ask Spread",
        "The gap between best buyer and best seller; your round-trip friction.",
        "The mid-price is the conventional fair-value estimate, but fills happen "
        "toward the quotes. In thin option series the spread is often the largest "
        "single cost of the trade — screen for it before screening for edge.",
        related=("open-interest",),
    ),
    GlossaryEntry(
        "assignment", "Assignment",
        "Being obligated to deliver on a short option that's exercised.",
        "Short calls can be assigned (deliver shares), short puts likewise (buy "
        "shares) — American-style options at any time, most commonly near expiry or "
        "ahead of dividends when extrinsic value has drained.",
        related=("moneyness", "extrinsic-value", "dte"),
    ),
    GlossaryEntry(
        "put-call-parity", "Put-Call Parity",
        "The no-arbitrage identity linking calls, puts, spot, and carry.",
        "Same-strike, same-expiry European calls and puts are rigidly linked; if the "
        "identity breaks, an arbitrage exists. It's also the consistency check a "
        "pricing engine should pass by construction.",
        formula="C − P = S − K·e^(−rT)",
        related=("black-scholes", "rho"),
    ),
    GlossaryEntry(
        "max-pain", "Max Pain",
        "The expiry price that minimizes total option-holder payoff.",
        "The strike where the sum of in-the-money call and put value is smallest — "
        "i.e. where option writers collectively keep the most premium. A popular "
        "(and contested) pin-risk heuristic for expiry weeks.",
        related=("open-interest", "assignment"),
    ),
    # --- Positioning concepts --------------------------------------------------
    GlossaryEntry(
        "delta-neutral", "Delta-Neutral",
        "A position whose net delta is ~0: no first-order directional exposure.",
        "Vol traders neutralize delta to isolate what they actually want to trade — "
        "volatility and time. Staying neutral requires re-hedging as gamma moves the "
        "book, which is itself a cost (or a harvest).",
        related=("delta", "gamma", "vega"),
    ),
    GlossaryEntry(
        "gamma-exposure", "Gamma Exposure (GEX)",
        "Aggregate dealer gamma positioning implied by open option interest.",
        "When dealers are long gamma their hedging dampens moves (buy dips, sell "
        "rips); short gamma flips hedging to momentum-chasing and amplifies swings. "
        "A market-structure lens, estimated from open interest.",
        related=("gamma", "open-interest", "delta-neutral"),
    ),
    # --- Models & math -----------------------------------------------------------
    GlossaryEntry(
        "black-scholes", "Black-Scholes-Merton",
        "The canonical closed-form model for European option prices.",
        "Prices options from five inputs — spot, strike, time, rate, volatility — "
        "under lognormal dynamics. Its greeks are analytic derivatives, and this "
        "terminal implements the whole thing from scratch in the pricing engine.",
        formula="C = S·N(d₁) − K·e^(−rT)·N(d₂)",
        related=("implied-volatility", "newton-raphson", "put-call-parity", "rho"),
    ),
    GlossaryEntry(
        "newton-raphson", "Newton-Raphson",
        "Root-finding by following the derivative; how we invert IV.",
        "To get implied volatility we solve model price(σ) = market price. "
        "Newton-Raphson iterates σ ← σ − f(σ)/f′(σ), where f′ is vega — typically "
        "converging in a handful of steps for liquid options.",
        formula="σₙ₊₁ = σₙ − (BSM(σₙ) − price) / vega(σₙ)",
        related=("implied-volatility", "black-scholes", "vega"),
    ),
    # --- Chart overlays ------------------------------------------------------------
    GlossaryEntry(
        "sma", "Simple Moving Average",
        "Arithmetic mean of the last N closes.",
        "The baseline trend gauge: smooths noise at the cost of lag. Price above a "
        "rising SMA is the simplest definition of an uptrend; crossovers of two SMAs "
        "are the classic (if blunt) regime signal.",
        formula="SMAₙ = (Σ last n closes) / n",
        related=("ema", "bollinger-bands"),
    ),
    GlossaryEntry(
        "ema", "Exponential Moving Average",
        "A moving average that weights recent closes more heavily.",
        "Reacts faster than the SMA with the same window, at the cost of more "
        "whipsaw. The 12/26 EMA pair is the machinery inside MACD.",
        formula="EMAₜ = α·close + (1−α)·EMAₜ₋₁, α = 2/(n+1)",
        related=("sma", "macd"),
    ),
    GlossaryEntry(
        "bollinger-bands", "Bollinger Bands",
        "SMA ± k standard deviations: a rolling volatility envelope.",
        "The bands widen with realized volatility and contract in quiet tape. "
        "Touches aren't signals by themselves — the width (a 'squeeze') is often the "
        "more informative read.",
        formula="Band = SMAₙ ± k·σₙ",
        related=("sma", "atr"),
    ),
    GlossaryEntry(
        "vwap", "VWAP",
        "Volume-weighted average price since the anchor point.",
        "The institutional benchmark: where the average share actually traded. "
        "Intraday algos work orders around it; on daily charts an anchored VWAP "
        "tracks the average holder's cost basis from a chosen event.",
        formula="VWAP = Σ(price·volume) / Σ(volume)",
        related=("sma",),
    ),
    GlossaryEntry(
        "rsi", "RSI",
        "0-100 momentum oscillator built from average gains vs losses.",
        "Wilder's Relative Strength Index: above ~70 is conventionally overbought, "
        "below ~30 oversold — but in strong trends RSI can stay pinned, so "
        "divergences against price are often the more useful read.",
        formula="RSI = 100 − 100/(1+RS), RS = avg gain / avg loss",
        related=("macd", "ema"),
    ),
    GlossaryEntry(
        "macd", "MACD",
        "Fast-minus-slow EMA, with a signal line and histogram.",
        "Trend momentum in one picture: the MACD line crossing its signal line marks "
        "momentum shifts, and the histogram shows that gap changing bar by bar. "
        "Standard parameters are 12/26/9.",
        formula="MACD = EMA₁₂ − EMA₂₆; signal = EMA₉(MACD)",
        related=("ema", "rsi"),
    ),
    GlossaryEntry(
        "atr", "ATR",
        "Average True Range: the typical size of a bar, gaps included.",
        "A pure volatility ruler with no direction. Traders size positions and set "
        "stops in ATR multiples so risk scales with how much the instrument actually "
        "moves.",
        formula="TR = max(H−L, |H−C₋₁|, |L−C₋₁|); ATR = Wilder avg",
        related=("bollinger-bands",),
    ),
)

GLOSSARY: dict[str, GlossaryEntry] = {e.key: e for e in _ENTRIES}
