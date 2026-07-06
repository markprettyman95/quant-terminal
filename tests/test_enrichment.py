from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from qtt.data.schema import Greeks, OptionChain, OptionContract, OptionType
from qtt.engines import pricing
from qtt.engines.enrichment import enrich_chain, enrich_contract, price_basis

AS_OF = datetime(2026, 7, 1, 14, 0, tzinfo=timezone.utc)
EXP = date(2026, 8, 21)  # ~7 weeks out
R = 0.04


def _contract(
    option_type: OptionType = OptionType.CALL,
    strike: float = 100.0,
    bid: float | None = 4.8,
    ask: float | None = 5.2,
    last: float | None = None,
    iv: float | None = None,
    greeks: Greeks | None = None,
    underlying_price: float | None = None,
    expiration: date = EXP,
) -> OptionContract:
    return OptionContract(
        symbol=f"O:TEST-{strike}-{option_type.value}",
        underlying="TEST",
        expiration=expiration,
        strike=strike,
        option_type=option_type,
        bid=bid,
        ask=ask,
        last=last,
        implied_volatility=iv,
        greeks=greeks,
        underlying_price=underlying_price,
    )


def test_price_basis_prefers_mid_then_last() -> None:
    assert price_basis(_contract(bid=4.8, ask=5.2)) == 5.0
    assert price_basis(_contract(bid=None, ask=None, last=3.3)) == 3.3
    assert price_basis(_contract(bid=None, ask=None, last=None)) is None
    assert price_basis(_contract(bid=0.0, ask=0.0)) is None  # dead quote


def test_enrich_fills_iv_and_greeks_consistently() -> None:
    c = enrich_contract(_contract(), spot=100.0, as_of=AS_OF, risk_free_rate=R)
    assert c.implied_volatility is not None and 0.05 < c.implied_volatility < 3.0
    assert c.greeks is not None and c.greeks.delta is not None
    assert 0.0 < c.greeks.delta < 1.0  # ATM-ish call
    # The engine IV must re-price back to the mid we inverted from.
    t = pricing.year_fraction(EXP, AS_OF)
    reprice = pricing.bsm_price(
        OptionType.CALL, 100.0, 100.0, t, R, c.implied_volatility
    )
    assert reprice == pytest.approx(5.0, abs=1e-6)


def test_enrich_preserves_provider_values_by_default() -> None:
    provider_greeks = Greeks(delta=0.42, gamma=0.01, theta=-0.02, vega=0.1, rho=0.03)
    original = _contract(iv=0.31, greeks=provider_greeks)
    c = enrich_contract(original, spot=100.0, as_of=AS_OF, risk_free_rate=R)
    assert c.implied_volatility == 0.31
    assert c.greeks == provider_greeks


def test_enrich_recompute_overrides_provider_values() -> None:
    provider_greeks = Greeks(delta=0.42, gamma=0.01, theta=-0.02, vega=0.1, rho=0.03)
    original = _contract(iv=0.31, greeks=provider_greeks)
    c = enrich_contract(
        original, spot=100.0, as_of=AS_OF, risk_free_rate=R, recompute=True
    )
    assert c.implied_volatility != 0.31  # engine inverted from mid, not vendor IV
    assert c.greeks != provider_greeks
    assert c.greeks is not None and c.greeks.gamma is not None and c.greeks.gamma > 0


def test_enrich_skips_unpriceable_and_expired() -> None:
    quoteless = _contract(bid=None, ask=None, last=None)
    assert enrich_contract(quoteless, spot=100.0, as_of=AS_OF, risk_free_rate=R) is quoteless

    expired = _contract(expiration=date(2026, 6, 20))  # before AS_OF
    assert enrich_contract(expired, spot=100.0, as_of=AS_OF, risk_free_rate=R) is expired


def test_enrich_treats_placeholder_iv_as_missing() -> None:
    # yfinance stuffs 1e-05 into dying contracts; the engine must invert from
    # the mid instead of trusting the placeholder.
    junk = _contract(iv=1e-05)
    c = enrich_contract(junk, spot=100.0, as_of=AS_OF, risk_free_rate=R)
    assert c.implied_volatility is not None and c.implied_volatility > 0.01
    assert c.greeks is not None and c.greeks.delta is not None
    assert 0.3 < c.greeks.delta < 0.7  # sane ATM delta, not a σ≈0 step


def test_enrich_keeps_provider_iv_when_inversion_impossible() -> None:
    # Mid of 200 on a 100-strike call with spot 100 violates no-arbitrage
    # bounds; the provider IV should survive as the fallback.
    absurd = _contract(bid=199.0, ask=201.0, iv=0.5)
    c = enrich_contract(absurd, spot=100.0, as_of=AS_OF, risk_free_rate=R)
    assert c.implied_volatility == 0.5
    assert c.greeks is not None  # computed from the fallback IV


def test_enrich_chain_uses_contract_spot_over_chain_spot() -> None:
    # Priced coherently for spot 130 (intrinsic ≈ 30.6); against the chain spot
    # of 100 this mid would violate no-arbitrage and enrichment would refuse.
    deep_itm_by_contract_spot = _contract(
        strike=100.0, underlying_price=130.0, bid=31.8, ask=32.2
    )
    atm_by_chain_spot = _contract(strike=100.0)
    chain = OptionChain(
        underlying="TEST",
        as_of=AS_OF,
        contracts=(deep_itm_by_contract_spot, atm_by_chain_spot),
        underlying_price=100.0,
    )
    enriched = enrich_chain(chain, risk_free_rate=R)
    d_itm = enriched.contracts[0].greeks
    d_atm = enriched.contracts[1].greeks
    assert d_itm is not None and d_atm is not None
    assert d_itm.delta is not None and d_atm.delta is not None
    assert d_itm.delta > 0.9  # spot 130 vs strike 100: deep ITM
    assert 0.3 < d_atm.delta < 0.7


def test_enrich_chain_without_any_spot_is_a_noop() -> None:
    chain = OptionChain(
        underlying="TEST",
        as_of=AS_OF,
        contracts=(_contract(),),
        underlying_price=None,
    )
    assert enrich_chain(chain, risk_free_rate=R) is chain
