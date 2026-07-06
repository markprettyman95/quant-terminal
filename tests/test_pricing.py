"""The pricing engine's trust suite.

Four independent lines of evidence that the from-scratch math is right:
1. golden values from the literature (Hull's canonical example),
2. put-call parity holding as an identity across a parameter grid,
3. every analytic greek matching central finite differences of our own pricer,
4. implied-vol round-trips σ → price → σ recovering the input to 1e-6.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timezone

import pytest

from qtt.data.schema import OptionType
from qtt.engines import pricing as pr

CALL, PUT = OptionType.CALL, OptionType.PUT


# ---------------------------------------------------------------------------
# Normal primitives
# ---------------------------------------------------------------------------

def test_norm_cdf_known_values() -> None:
    assert pr.norm_cdf(0.0) == pytest.approx(0.5)
    assert pr.norm_cdf(1.96) == pytest.approx(0.9750021, abs=1e-6)
    assert pr.norm_cdf(-1.6449) == pytest.approx(0.05, abs=1e-4)
    for x in (-2.3, -0.7, 0.4, 1.9):
        assert pr.norm_cdf(x) + pr.norm_cdf(-x) == pytest.approx(1.0, abs=1e-14)


def test_norm_pdf_peak_and_symmetry() -> None:
    assert pr.norm_pdf(0.0) == pytest.approx(1.0 / math.sqrt(2 * math.pi))
    assert pr.norm_pdf(1.3) == pytest.approx(pr.norm_pdf(-1.3), abs=1e-15)


# ---------------------------------------------------------------------------
# Golden values
# ---------------------------------------------------------------------------

def test_hull_textbook_example() -> None:
    """Hull's classic: S=42, K=40, r=10%, σ=20%, T=0.5 → C≈4.76, P≈0.81."""
    c = pr.bsm_price(CALL, 42, 40, 0.5, 0.10, 0.20)
    p = pr.bsm_price(PUT, 42, 40, 0.5, 0.10, 0.20)
    assert c == pytest.approx(4.759, abs=5e-3)
    assert p == pytest.approx(0.808, abs=5e-3)


def test_atm_zero_rate_exact() -> None:
    """S=K=100, r=q=0, σ=0.2, T=1: C = P = 100·(2·N(0.1) − 1) ≈ 7.9656."""
    c = pr.bsm_price(CALL, 100, 100, 1.0, 0.0, 0.2)
    p = pr.bsm_price(PUT, 100, 100, 1.0, 0.0, 0.2)
    assert c == pytest.approx(7.9656, abs=1e-3)
    assert c == pytest.approx(p, abs=1e-12)  # parity with r=q=0, S=K


# ---------------------------------------------------------------------------
# Structural identities
# ---------------------------------------------------------------------------

GRID_S = 100.0
GRID = [
    (k, t, r, sigma, q)
    for k in (70.0, 95.0, 100.0, 105.0, 140.0)
    for t in (0.05, 0.5, 2.0)
    for r in (0.0, 0.05)
    for sigma in (0.15, 0.6)
    for q in (0.0, 0.02)
]


def test_put_call_parity_across_grid() -> None:
    """C − P = S·e^(−qT) − K·e^(−rT), to near machine precision."""
    for k, t, r, sigma, q in GRID:
        c = pr.bsm_price(CALL, GRID_S, k, t, r, sigma, q)
        p = pr.bsm_price(PUT, GRID_S, k, t, r, sigma, q)
        rhs = GRID_S * math.exp(-q * t) - k * math.exp(-r * t)
        assert c - p == pytest.approx(rhs, abs=1e-9), (k, t, r, sigma, q)


def test_price_monotone_in_vol_and_within_bounds() -> None:
    for opt in (CALL, PUT):
        last = -1.0
        for sigma in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6):
            price = pr.bsm_price(opt, 100, 105, 0.5, 0.03, sigma)
            assert price > last
            lower, upper = pr.no_arbitrage_bounds(opt, 100, 105, 0.5, 0.03)
            assert lower - 1e-12 <= price <= upper + 1e-12
            last = price


# ---------------------------------------------------------------------------
# Greeks vs finite differences of our own pricer
# ---------------------------------------------------------------------------

def _fd_checks(opt: OptionType, k: float, t: float, r: float, sigma: float,
               q: float) -> None:
    s = GRID_S
    hs = s * 1e-4
    hv = 1e-5
    hr = 1e-5
    ht = min(1e-5, t / 10)

    def price(s_=s, t_=t, r_=r, sig_=sigma) -> float:
        return pr.bsm_price(opt, s_, k, t_, r_, sig_, q)

    fd_delta = (price(s_=s + hs) - price(s_=s - hs)) / (2 * hs)
    assert pr.bsm_delta(opt, s, k, t, r, sigma, q) == pytest.approx(
        fd_delta, rel=1e-4, abs=1e-7
    )

    fd_gamma = (price(s_=s + hs) - 2 * price() + price(s_=s - hs)) / (hs * hs)
    assert pr.bsm_gamma(s, k, t, r, sigma, q) == pytest.approx(
        fd_gamma, rel=1e-3, abs=1e-7
    )

    fd_vega = (price(sig_=sigma + hv) - price(sig_=sigma - hv)) / (2 * hv)
    assert pr.bsm_vega(s, k, t, r, sigma, q) == pytest.approx(
        fd_vega, rel=1e-4, abs=1e-7
    )

    fd_rho = (price(r_=r + hr) - price(r_=r - hr)) / (2 * hr)
    assert pr.bsm_rho(opt, s, k, t, r, sigma, q) == pytest.approx(
        fd_rho, rel=1e-4, abs=1e-7
    )

    # Calendar decay: value change as time-to-expiry shrinks.
    fd_theta = (price(t_=t - ht) - price(t_=t + ht)) / (2 * ht)
    assert pr.bsm_theta(opt, s, k, t, r, sigma, q) == pytest.approx(
        fd_theta, rel=1e-3, abs=1e-6
    )


def test_all_greeks_match_finite_differences() -> None:
    for k, t, r, sigma, q in GRID:
        for opt in (CALL, PUT):
            _fd_checks(opt, k, t, r, sigma, q)


def test_greek_identities_and_signs() -> None:
    s, k, t, r, sigma, q = 100.0, 100.0, 0.5, 0.05, 0.25, 0.01
    dc = pr.bsm_delta(CALL, s, k, t, r, sigma, q)
    dp = pr.bsm_delta(PUT, s, k, t, r, sigma, q)
    assert 0.0 < dc < 1.0
    assert -1.0 < dp < 0.0
    assert dc - dp == pytest.approx(math.exp(-q * t), abs=1e-12)
    assert pr.bsm_gamma(s, k, t, r, sigma, q) > 0
    assert pr.bsm_vega(s, k, t, r, sigma, q) > 0
    assert pr.bsm_theta(CALL, s, k, t, r, sigma, q) < 0  # long ATM call bleeds


def test_compute_greeks_trader_conventions() -> None:
    s, k, t, r, sigma = 100.0, 110.0, 0.75, 0.04, 0.3
    g = pr.compute_greeks(CALL, s, k, t, r, sigma)
    assert g.theta == pytest.approx(pr.bsm_theta(CALL, s, k, t, r, sigma) / 365.0)
    assert g.vega == pytest.approx(pr.bsm_vega(s, k, t, r, sigma) / 100.0)
    assert g.rho == pytest.approx(pr.bsm_rho(CALL, s, k, t, r, sigma) / 100.0)
    assert g.delta == pytest.approx(pr.bsm_delta(CALL, s, k, t, r, sigma))
    assert g.gamma == pytest.approx(pr.bsm_gamma(s, k, t, r, sigma))


# ---------------------------------------------------------------------------
# Degenerate inputs stay total
# ---------------------------------------------------------------------------

def test_expiry_and_zero_vol_limits() -> None:
    assert pr.bsm_price(CALL, 105, 100, 0.0, 0.05, 0.2) == 5.0  # intrinsic at expiry
    assert pr.bsm_price(PUT, 105, 100, 0.0, 0.05, 0.2) == 0.0
    # σ=0 before expiry: deterministic forward, discounted.
    expected = 105 - 100 * math.exp(-0.05 * 1.0)
    assert pr.bsm_price(CALL, 105, 100, 1.0, 0.05, 0.0) == pytest.approx(expected)
    assert pr.bsm_gamma(100, 100, 0.0, 0.0, 0.2) == 0.0
    assert pr.bsm_vega(100, 100, 1.0, 0.0, 0.0) == 0.0
    assert pr.bsm_delta(CALL, 105, 100, 0.0, 0.0, 0.0) == 1.0
    assert pr.bsm_delta(PUT, 105, 100, 0.0, 0.0, 0.0) == 0.0


def test_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        pr.bsm_price(CALL, -1, 100, 1, 0.0, 0.2)
    with pytest.raises(ValueError):
        pr.implied_volatility(5.0, CALL, 100, 100, 0.0, 0.0)  # expired
    with pytest.raises(ValueError):
        pr.implied_volatility(-2.0, CALL, 100, 100, 1.0, 0.0)


# ---------------------------------------------------------------------------
# Implied volatility
# ---------------------------------------------------------------------------

def test_iv_round_trip_across_grid() -> None:
    r, q = 0.04, 0.01
    for sigma in (0.05, 0.2, 0.8, 2.0):
        for k_ratio in (0.5, 0.8, 1.0, 1.2, 1.5):
            for t in (0.02, 0.25, 1.0, 2.0):
                k = GRID_S * k_ratio
                for opt in (CALL, PUT):
                    price = pr.bsm_price(opt, GRID_S, k, t, r, sigma, q)
                    lower, _ = pr.no_arbitrage_bounds(opt, GRID_S, k, t, r, q)
                    if price - lower < 1e-6:
                        continue  # vega-dead: price ≈ intrinsic floor, σ unrecoverable
                    recovered = pr.implied_volatility(price, opt, GRID_S, k, t, r, q)
                    assert recovered == pytest.approx(sigma, abs=1e-6), (
                        sigma, k_ratio, t, opt,
                    )


def test_iv_bounds_violations() -> None:
    with pytest.raises(ValueError):  # call worth more than the stock
        pr.implied_volatility(101.0, CALL, 100, 100, 0.5, 0.02)
    with pytest.raises(ValueError):  # below the intrinsic floor
        pr.implied_volatility(4.0, CALL, 110, 100, 0.5, 0.05)
    # Exactly at the floor: the only consistent vol is zero.
    lower, _ = pr.no_arbitrage_bounds(CALL, 110, 100, 0.5, 0.05)
    assert pr.implied_volatility(lower, CALL, 110, 100, 0.5, 0.05) == 0.0


def test_iv_handles_deep_otm_via_bisection_fallback() -> None:
    """Far OTM short-dated: Newton's first step from the ATM seed overshoots
    into vega-dead territory; the bracket must still converge."""
    sigma = 0.9
    price = pr.bsm_price(CALL, 100, 180, 0.1, 0.03, sigma)
    assert price > 1e-6
    recovered = pr.implied_volatility(price, CALL, 100, 180, 0.1, 0.03)
    assert recovered == pytest.approx(sigma, abs=1e-5)


# ---------------------------------------------------------------------------
# Time convention
# ---------------------------------------------------------------------------

def test_year_fraction_full_year_and_intraday() -> None:
    # 16:00 ET on Jan 2 (EST = UTC−5) → exactly 365 days to Jan 2 next year.
    as_of = datetime(2026, 1, 2, 21, 0, tzinfo=timezone.utc)
    assert pr.year_fraction(date(2027, 1, 2), as_of) == pytest.approx(1.0, abs=1e-9)
    # One hour before the close on expiry day (July: EDT = UTC−4).
    as_of = datetime(2026, 7, 6, 19, 0, tzinfo=timezone.utc)
    got = pr.year_fraction(date(2026, 7, 6), as_of)
    assert got == pytest.approx(1.0 / (365.0 * 24.0), rel=1e-6)
    # Past expiry → negative.
    as_of = datetime(2026, 7, 8, 12, 0, tzinfo=timezone.utc)
    assert pr.year_fraction(date(2026, 7, 6), as_of) < 0.0
