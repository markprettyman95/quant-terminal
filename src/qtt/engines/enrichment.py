"""Apply the pricing engine to normalized option chains.

This is where `greeks: None` stops being a thing: for every contract with a
usable market price we invert implied volatility (Newton-Raphson) and compute
the five greeks from our own model. Provider-supplied IV/greeks are preserved
by default — the engine fills gaps (the whole yfinance chain) rather than
silently overwriting a vendor's model; pass `recompute=True` to trust only the
engine.

Everything stays immutable: enriched contracts are `dataclasses.replace`
copies, and unpriceable contracts (no quotes, expired, no spot) pass through
untouched rather than failing the whole chain.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from qtt.data.schema import OptionChain, OptionContract
from qtt.engines import pricing

# Below ~5 minutes to the close, IV inversion is numerically meaningless.
_MIN_YEARS = 5.0 / (60.0 * 24.0 * pricing.DAYS_PER_YEAR)

# Provider IVs at or below this are placeholders, not measurements (yfinance
# reports 1e-05 on dead or near-expiry quotes). Treat them as missing.
_JUNK_IV = 1e-3


def price_basis(contract: OptionContract) -> float | None:
    """The market price we invert: mid when both sides exist, else last trade.
    Zero/negative marks (dead quotes) are unusable."""
    basis = contract.mid if contract.mid is not None else contract.last
    if basis is None or basis <= 0.0:
        return None
    return basis


def enrich_contract(
    contract: OptionContract,
    *,
    spot: float,
    as_of: datetime,
    risk_free_rate: float,
    dividend_yield: float = 0.0,
    recompute: bool = False,
) -> OptionContract:
    """Return a copy with implied_volatility and greeks filled where possible."""
    t = pricing.year_fraction(contract.expiration, as_of)
    if t <= _MIN_YEARS:
        return contract

    provider_iv = contract.implied_volatility
    if provider_iv is not None and provider_iv <= _JUNK_IV:
        provider_iv = None

    iv = provider_iv if not recompute else None
    if iv is None:
        basis = price_basis(contract)
        if basis is not None:
            try:
                iv = pricing.implied_volatility(
                    basis, contract.option_type, spot, contract.strike,
                    t, risk_free_rate, dividend_yield,
                )
            except ValueError:
                iv = provider_iv  # inversion refused; fall back if vendor had one

    if iv is None or iv <= 0.0:
        return contract  # nothing to compute greeks from

    greeks = contract.greeks if not recompute else None
    if greeks is None:
        greeks = pricing.compute_greeks(
            contract.option_type, spot, contract.strike,
            t, risk_free_rate, iv, dividend_yield,
        )

    return replace(contract, implied_volatility=iv, greeks=greeks)


def enrich_chain(
    chain: OptionChain,
    *,
    risk_free_rate: float,
    dividend_yield: float = 0.0,
    recompute: bool = False,
) -> OptionChain:
    """Enrich every contract that has a usable spot. Contracts carry their own
    underlying_price when the provider supplied one (Polygon does); otherwise
    the chain-level spot applies. No spot at all -> chain returned unchanged."""
    if chain.underlying_price is None and all(
        c.underlying_price is None for c in chain.contracts
    ):
        return chain

    enriched = tuple(
        enrich_contract(
            c,
            spot=spot,
            as_of=chain.as_of,
            risk_free_rate=risk_free_rate,
            dividend_yield=dividend_yield,
            recompute=recompute,
        )
        if (spot := c.underlying_price or chain.underlying_price) is not None
        else c
        for c in chain.contracts
    )
    return replace(chain, contracts=enriched)
