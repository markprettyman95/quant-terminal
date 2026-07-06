"""Black-Scholes-Merton pricing, from scratch.

Everything here is derived and implemented by hand on top of stdlib `math` —
no scipy, no vendor greeks. The model (with continuous dividend yield q,
time-to-expiry t in years):

    d1 = [ln(S/K) + (r − q + σ²/2)·t] / (σ·√t)
    d2 = d1 − σ·√t
    call = S·e^(−qt)·N(d1) − K·e^(−rt)·N(d2)
    put  = K·e^(−rt)·N(−d2) − S·e^(−qt)·N(−d1)

The five greeks are the analytic partial derivatives of that price. The `_raw`
functions return exact calculus values (per year, per unit vol/rate);
`compute_greeks` converts to trader conventions (theta per calendar day, vega
and rho per 1 percentage point) — the same conventions used in the glossary and
by mainstream chains, so engine values are directly comparable to vendor ones.

Implied volatility inverts the price with Newton-Raphson (vega is exactly the
derivative being followed) inside a maintained [lo, hi] bracket, falling back
to bisection whenever a Newton step misbehaves — quadratic convergence where
vega is healthy, guaranteed convergence where it isn't (deep ITM/OTM).

N(x) is expressed via the error function identity N(x) = (1 + erf(x/√2))/2;
`math.erf` is stdlib, machine-precision, and treated as a primitive like sqrt.
"""
from __future__ import annotations

import math
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from qtt.data.schema import Greeks, OptionType

_SQRT_2PI = math.sqrt(2.0 * math.pi)
_EASTERN = ZoneInfo("America/New_York")

DAYS_PER_YEAR = 365.0


# ---------------------------------------------------------------------------
# Normal distribution primitives
# ---------------------------------------------------------------------------

def norm_pdf(x: float) -> float:
    """Standard normal density φ(x) = e^(−x²/2) / √(2π)."""
    return math.exp(-0.5 * x * x) / _SQRT_2PI


def norm_cdf(x: float) -> float:
    """Standard normal CDF via N(x) = (1 + erf(x/√2)) / 2."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ---------------------------------------------------------------------------
# Core model
# ---------------------------------------------------------------------------

def _validate(s: float, k: float) -> None:
    if s <= 0.0 or k <= 0.0:
        raise ValueError(f"spot and strike must be positive (got S={s}, K={k})")


def d1_d2(s: float, k: float, t: float, r: float, sigma: float, q: float = 0.0
          ) -> tuple[float, float]:
    """The two BSM quantiles. Requires t > 0 and sigma > 0."""
    _validate(s, k)
    if t <= 0.0 or sigma <= 0.0:
        raise ValueError("d1/d2 need t > 0 and sigma > 0")
    sig_sqrt_t = sigma * math.sqrt(t)
    d1 = (math.log(s / k) + (r - q + 0.5 * sigma * sigma) * t) / sig_sqrt_t
    return d1, d1 - sig_sqrt_t


def _deterministic_price(option_type: OptionType, s: float, k: float, t: float,
                         r: float, q: float) -> float:
    """Limit price when there is no randomness left (t=0 or sigma=0):
    at expiry it's plain intrinsic; before expiry with sigma=0 the forward is
    deterministic, so the payoff discounts exactly."""
    if t <= 0.0:
        payoff = s - k if option_type is OptionType.CALL else k - s
        return max(payoff, 0.0)
    fwd_minus_strike = s * math.exp(-q * t) - k * math.exp(-r * t)
    if option_type is OptionType.CALL:
        return max(fwd_minus_strike, 0.0)
    return max(-fwd_minus_strike, 0.0)


def bsm_price(option_type: OptionType, s: float, k: float, t: float, r: float,
              sigma: float, q: float = 0.0) -> float:
    """European option price. Degenerate inputs (t≤0, σ≤0) collapse to the
    deterministic limit rather than raising, so chain sweeps stay total."""
    _validate(s, k)
    if t <= 0.0 or sigma <= 0.0:
        return _deterministic_price(option_type, s, k, t, r, q)
    d1, d2 = d1_d2(s, k, t, r, sigma, q)
    disc_s = s * math.exp(-q * t)
    disc_k = k * math.exp(-r * t)
    if option_type is OptionType.CALL:
        return disc_s * norm_cdf(d1) - disc_k * norm_cdf(d2)
    return disc_k * norm_cdf(-d2) - disc_s * norm_cdf(-d1)


# ---------------------------------------------------------------------------
# Greeks — exact analytic derivatives (raw units)
# ---------------------------------------------------------------------------

def bsm_delta(option_type: OptionType, s: float, k: float, t: float, r: float,
              sigma: float, q: float = 0.0) -> float:
    """∂V/∂S. Degenerate case: a forward-ITM step function."""
    if t <= 0.0 or sigma <= 0.0:
        itm = s >= k if option_type is OptionType.CALL else s <= k
        sign = 1.0 if option_type is OptionType.CALL else -1.0
        return sign * math.exp(-q * max(t, 0.0)) if itm else 0.0
    d1, _ = d1_d2(s, k, t, r, sigma, q)
    if option_type is OptionType.CALL:
        return math.exp(-q * t) * norm_cdf(d1)
    return math.exp(-q * t) * (norm_cdf(d1) - 1.0)


def bsm_gamma(s: float, k: float, t: float, r: float, sigma: float,
              q: float = 0.0) -> float:
    """∂²V/∂S² — identical for calls and puts."""
    if t <= 0.0 or sigma <= 0.0:
        return 0.0
    d1, _ = d1_d2(s, k, t, r, sigma, q)
    return math.exp(-q * t) * norm_pdf(d1) / (s * sigma * math.sqrt(t))


def bsm_vega(s: float, k: float, t: float, r: float, sigma: float,
             q: float = 0.0) -> float:
    """∂V/∂σ per unit of vol (i.e. σ moving 1.00) — calls and puts alike.
    This is also the derivative Newton-Raphson follows during IV inversion."""
    if t <= 0.0 or sigma <= 0.0:
        return 0.0
    d1, _ = d1_d2(s, k, t, r, sigma, q)
    return s * math.exp(-q * t) * norm_pdf(d1) * math.sqrt(t)


def bsm_theta(option_type: OptionType, s: float, k: float, t: float, r: float,
              sigma: float, q: float = 0.0) -> float:
    """Calendar decay −∂V/∂t in value per *year* (negative for most long
    options; deep-ITM puts under positive rates can be positive)."""
    if t <= 0.0 or sigma <= 0.0:
        return 0.0
    d1, d2 = d1_d2(s, k, t, r, sigma, q)
    disc_s = s * math.exp(-q * t)
    disc_k = k * math.exp(-r * t)
    bleed = -disc_s * norm_pdf(d1) * sigma / (2.0 * math.sqrt(t))
    if option_type is OptionType.CALL:
        return bleed - r * disc_k * norm_cdf(d2) + q * disc_s * norm_cdf(d1)
    return bleed + r * disc_k * norm_cdf(-d2) - q * disc_s * norm_cdf(-d1)


def bsm_rho(option_type: OptionType, s: float, k: float, t: float, r: float,
            sigma: float, q: float = 0.0) -> float:
    """∂V/∂r per unit of rate (r moving 1.00)."""
    if t <= 0.0 or sigma <= 0.0:
        return 0.0
    _, d2 = d1_d2(s, k, t, r, sigma, q)
    disc_k_t = k * t * math.exp(-r * t)
    if option_type is OptionType.CALL:
        return disc_k_t * norm_cdf(d2)
    return -disc_k_t * norm_cdf(-d2)


def compute_greeks(option_type: OptionType, s: float, k: float, t: float,
                   r: float, sigma: float, q: float = 0.0) -> Greeks:
    """All five greeks in trader conventions (matching the glossary and
    mainstream chain displays):

    - delta, gamma: raw
    - theta: per calendar day  (raw yearly / 365)
    - vega:  per 1 vol point   (raw / 100)
    - rho:   per 1 rate point  (raw / 100)
    """
    return Greeks(
        delta=bsm_delta(option_type, s, k, t, r, sigma, q),
        gamma=bsm_gamma(s, k, t, r, sigma, q),
        theta=bsm_theta(option_type, s, k, t, r, sigma, q) / DAYS_PER_YEAR,
        vega=bsm_vega(s, k, t, r, sigma, q) / 100.0,
        rho=bsm_rho(option_type, s, k, t, r, sigma, q) / 100.0,
    )


# ---------------------------------------------------------------------------
# Implied volatility — Newton-Raphson with a bisection safety net
# ---------------------------------------------------------------------------

SIGMA_MIN = 1e-4
SIGMA_MAX = 20.0  # 2000% vol: beyond any listed market


def no_arbitrage_bounds(option_type: OptionType, s: float, k: float, t: float,
                        r: float, q: float = 0.0) -> tuple[float, float]:
    """European price bounds: [discounted intrinsic-of-forward, discounted
    spot-or-strike]. Prices outside admit arbitrage and have no implied vol."""
    disc_s = s * math.exp(-q * t)
    disc_k = k * math.exp(-r * t)
    if option_type is OptionType.CALL:
        return max(disc_s - disc_k, 0.0), disc_s
    return max(disc_k - disc_s, 0.0), disc_k


def implied_volatility(price: float, option_type: OptionType, s: float, k: float,
                       t: float, r: float, q: float = 0.0, *,
                       tol: float = 1e-8, max_iter: int = 100) -> float:
    """Invert BSM for σ such that bsm_price(σ) = price.

    Newton-Raphson (derivative = analytic vega) inside a maintained bracket;
    any step that leaves the bracket, or lands where vega has collapsed,
    becomes a bisection step instead. Raises ValueError for prices outside the
    no-arbitrage bounds or degenerate inputs.
    """
    _validate(s, k)
    if t <= 0.0:
        raise ValueError("cannot imply volatility at or past expiry (t <= 0)")
    if price <= 0.0:
        raise ValueError(f"price must be positive (got {price})")

    lower, upper = no_arbitrage_bounds(option_type, s, k, t, r, q)
    slack = 1e-9 * max(1.0, k)
    if price < lower - slack or price > upper + slack:
        raise ValueError(
            f"price {price:.6g} violates no-arbitrage bounds "
            f"[{lower:.6g}, {upper:.6g}]"
        )
    if price <= lower + slack:
        return 0.0  # only σ → 0 reproduces the intrinsic floor

    lo, hi = SIGMA_MIN, 4.0
    while bsm_price(option_type, s, k, t, r, hi, q) < price:
        hi *= 2.0
        if hi > SIGMA_MAX:
            raise ValueError("price exceeds model price even at extreme vol")

    # Brenner-Subrahmanyam ATM approximation as the Newton seed.
    sigma = min(max(math.sqrt(2.0 * math.pi / t) * price / s, lo), hi)

    for _ in range(max_iter):
        model = bsm_price(option_type, s, k, t, r, sigma, q)
        diff = model - price
        if abs(diff) < tol:
            return sigma
        if diff > 0.0:  # model too rich -> vol too high
            hi = min(hi, sigma)
        else:
            lo = max(lo, sigma)
        if hi - lo < 1e-12:  # bracket exhausted (price plateau, vega ~ 0)
            return 0.5 * (lo + hi)

        vega = bsm_vega(s, k, t, r, sigma, q)
        if vega > 1e-12:
            candidate = sigma - diff / vega
        else:
            candidate = math.nan
        if not (lo < candidate < hi):  # NaN or escaped bracket -> bisect
            candidate = 0.5 * (lo + hi)
        sigma = candidate

    raise ValueError(f"implied volatility did not converge in {max_iter} iterations")


# ---------------------------------------------------------------------------
# Time convention
# ---------------------------------------------------------------------------

def year_fraction(expiration: date, as_of: datetime) -> float:
    """Years from `as_of` to expiry, ACT/365 with intraday precision.

    Listed US options settle at the 16:00 America/New_York close; anchoring
    there keeps short-dated t sane instead of hitting 0 a day early. Naive
    `as_of` values are assumed UTC.
    """
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=timezone.utc)
    expiry_moment = datetime.combine(expiration, time(16, 0), tzinfo=_EASTERN)
    seconds = (expiry_moment - as_of).total_seconds()
    return seconds / (DAYS_PER_YEAR * 86_400.0)
