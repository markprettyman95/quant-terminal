"""Engine layer: pricing, vol-arb screener, fundamentals, signals, risk.

Engines build exclusively on the normalized data schema in `qtt.data.schema` —
they consume Quote / OptionContract / OptionChain / Bar / Trade and never touch a
vendor API.

Next up: the pricing engine — Black-Scholes-Merton from scratch, Newton-Raphson
implied-volatility inversion, and all five greeks computed analytically (delta,
gamma, theta, vega, rho).
"""
