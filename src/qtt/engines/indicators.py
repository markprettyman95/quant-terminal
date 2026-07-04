"""Chart-overlay indicators, computed from scratch.

Every function is pure and hand-rolled (no pandas/ta-lib): the terminal should
never contain indicator math we can't derive. Series are returned aligned to the
input bars, padded with None where the indicator is not yet defined, so the UI
can zip them straight onto the chart.

Overlay *tokens* are the compact wire format the UI sends, e.g. "sma-20",
"bb-20-2", "macd-12-26-9". `compute_overlay` turns a token + bars into named
series ready for JSON.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from qtt.data.schema import Bar

Series = list[float | None]


# --------------------------------------------------------------------------
# Core math
# --------------------------------------------------------------------------

def sma(values: Sequence[float], period: int) -> Series:
    """Simple moving average; defined from index period-1."""
    _require(period >= 1, "period must be >= 1")
    out: Series = [None] * len(values)
    window_sum = 0.0
    for i, v in enumerate(values):
        window_sum += v
        if i >= period:
            window_sum -= values[i - period]
        if i >= period - 1:
            out[i] = window_sum / period
    return out


def ema(values: Sequence[float], period: int) -> Series:
    """Exponential moving average, seeded with the SMA of the first `period`
    values (the classic convention), alpha = 2/(period+1)."""
    _require(period >= 1, "period must be >= 1")
    out: Series = [None] * len(values)
    if len(values) < period:
        return out
    alpha = 2.0 / (period + 1.0)
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = alpha * values[i] + (1.0 - alpha) * prev
        out[i] = prev
    return out


def bollinger(
    values: Sequence[float], period: int = 20, mult: float = 2.0
) -> dict[str, Series]:
    """Bollinger bands: SMA(period) ± mult * population-stddev(period)."""
    mid = sma(values, period)
    upper: Series = [None] * len(values)
    lower: Series = [None] * len(values)
    for i in range(period - 1, len(values)):
        window = values[i - period + 1 : i + 1]
        m = mid[i]
        assert m is not None
        var = sum((v - m) ** 2 for v in window) / period
        sd = math.sqrt(var)
        upper[i] = m + mult * sd
        lower[i] = m - mult * sd
    return {"mid": mid, "upper": upper, "lower": lower}


def rsi(values: Sequence[float], period: int = 14) -> Series:
    """Relative Strength Index with Wilder's smoothing.

    First defined at index `period` (needs period+1 prices). All-gain windows
    pin to 100; a flat window (no gains, no losses) is defined as 50.
    """
    _require(period >= 1, "period must be >= 1")
    out: Series = [None] * len(values)
    if len(values) <= period:
        return out
    gains = 0.0
    losses = 0.0
    for i in range(1, period + 1):
        change = values[i] - values[i - 1]
        gains += max(change, 0.0)
        losses += max(-change, 0.0)
    avg_gain = gains / period
    avg_loss = losses / period
    out[period] = _rsi_value(avg_gain, avg_loss)
    for i in range(period + 1, len(values)):
        change = values[i] - values[i - 1]
        avg_gain = (avg_gain * (period - 1) + max(change, 0.0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-change, 0.0)) / period
        out[i] = _rsi_value(avg_gain, avg_loss)
    return out


def _rsi_value(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0.0 and avg_gain == 0.0:
        return 50.0
    if avg_loss == 0.0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def macd(
    values: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> dict[str, Series]:
    """MACD line (EMA fast − EMA slow), signal (EMA of MACD), histogram."""
    _require(fast < slow, "fast period must be < slow period")
    ema_fast = ema(values, fast)
    ema_slow = ema(values, slow)
    line: Series = [
        (f - s) if f is not None and s is not None else None
        for f, s in zip(ema_fast, ema_slow, strict=True)
    ]
    # Signal: EMA over the defined portion of the MACD line.
    defined = [(i, v) for i, v in enumerate(line) if v is not None]
    sig: Series = [None] * len(values)
    if len(defined) >= signal:
        idxs = [i for i, _ in defined]
        vals = [v for _, v in defined]
        sig_defined = ema(vals, signal)
        for j, i in enumerate(idxs):
            sig[i] = sig_defined[j]
    hist: Series = [
        (m - s) if m is not None and s is not None else None
        for m, s in zip(line, sig, strict=True)
    ]
    return {"macd": line, "signal": sig, "hist": hist}


def vwap(bars: Sequence[Bar]) -> Series:
    """Cumulative volume-weighted average price over the given window,
    using the typical price (H+L+C)/3. Anchored at the first bar."""
    out: Series = [None] * len(bars)
    pv = 0.0
    vol = 0.0
    for i, b in enumerate(bars):
        typical = (b.high + b.low + b.close) / 3.0
        pv += typical * b.volume
        vol += b.volume
        out[i] = pv / vol if vol > 0 else None
    return out


def atr(bars: Sequence[Bar], period: int = 14) -> Series:
    """Average True Range with Wilder's smoothing; first TR is high-low."""
    _require(period >= 1, "period must be >= 1")
    out: Series = [None] * len(bars)
    if len(bars) < period:
        return out
    trs: list[float] = []
    for i, b in enumerate(bars):
        if i == 0:
            trs.append(b.high - b.low)
        else:
            prev_close = bars[i - 1].close
            trs.append(
                max(b.high - b.low, abs(b.high - prev_close), abs(b.low - prev_close))
            )
    prev = sum(trs[:period]) / period
    out[period - 1] = prev
    for i in range(period, len(bars)):
        prev = (prev * (period - 1) + trs[i]) / period
        out[i] = prev
    return out


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


# --------------------------------------------------------------------------
# Overlay registry (what the UI can toggle onto a chart)
# --------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class OverlayInfo:
    key: str
    name: str
    kind: str  # "overlay" draws on the price chart; "pane" gets its own panel
    param_names: tuple[str, ...]
    defaults: tuple[float, ...]
    summary: str
    glossary_terms: tuple[str, ...]


OVERLAYS: dict[str, OverlayInfo] = {
    o.key: o
    for o in (
        OverlayInfo(
            "sma", "Simple MA", "overlay", ("period",), (20,),
            "Arithmetic mean of the last N closes; the baseline trend line.",
            ("sma",),
        ),
        OverlayInfo(
            "ema", "Exponential MA", "overlay", ("period",), (50,),
            "Weighted mean favoring recent closes; reacts faster than SMA.",
            ("ema", "sma"),
        ),
        OverlayInfo(
            "bb", "Bollinger Bands", "overlay", ("period", "mult"), (20, 2),
            "SMA ± k standard deviations; a rolling volatility envelope.",
            ("bollinger-bands", "sma"),
        ),
        OverlayInfo(
            "vwap", "VWAP", "overlay", (), (),
            "Volume-weighted average price, anchored to the window start.",
            ("vwap",),
        ),
        OverlayInfo(
            "rsi", "RSI", "pane", ("period",), (14,),
            "0-100 momentum oscillator; classic overbought/oversold gauge.",
            ("rsi",),
        ),
        OverlayInfo(
            "macd", "MACD", "pane", ("fast", "slow", "signal"), (12, 26, 9),
            "Fast-minus-slow EMA with a signal line; trend momentum crossovers.",
            ("macd", "ema"),
        ),
        OverlayInfo(
            "atr", "ATR", "pane", ("period",), (14,),
            "Average true range; the raw size of recent bars, a volatility ruler.",
            ("atr",),
        ),
    )
}


def parse_overlay_token(token: str) -> tuple[str, tuple[float, ...]]:
    """'bb-20-2' -> ('bb', (20.0, 2.0)); missing params fall back to defaults."""
    parts = token.strip().lower().split("-")
    key = parts[0]
    info = OVERLAYS.get(key)
    if info is None:
        raise ValueError(f"unknown overlay {key!r}")
    raw = parts[1:]
    if len(raw) > len(info.param_names):
        raise ValueError(f"overlay {key!r} takes at most {len(info.param_names)} params")
    try:
        given = tuple(float(p) for p in raw)
    except ValueError as exc:
        raise ValueError(f"bad overlay params in {token!r}") from exc
    params = given + info.defaults[len(given):]
    return key, params


def compute_overlay(token: str, bars: Sequence[Bar]) -> dict[str, object]:
    """Compute one overlay token against bars -> JSON-ready dict."""
    key, params = parse_overlay_token(token)
    info = OVERLAYS[key]
    closes = [b.close for b in bars]
    series: dict[str, Series]
    if key == "sma":
        series = {"sma": sma(closes, int(params[0]))}
    elif key == "ema":
        series = {"ema": ema(closes, int(params[0]))}
    elif key == "bb":
        series = bollinger(closes, int(params[0]), params[1])
    elif key == "vwap":
        series = {"vwap": vwap(bars)}
    elif key == "rsi":
        series = {"rsi": rsi(closes, int(params[0]))}
    elif key == "macd":
        series = macd(closes, int(params[0]), int(params[1]), int(params[2]))
    elif key == "atr":
        series = {"atr": atr(bars, int(params[0]))}
    else:  # pragma: no cover - registry and dispatch kept in sync
        raise ValueError(f"unhandled overlay {key!r}")
    label = info.name
    if params:
        label += " (" + ",".join(_fmt_param(p) for p in params) + ")"
    return {
        "token": token,
        "key": key,
        "label": label,
        "kind": info.kind,
        "series": series,
    }


def _fmt_param(p: float) -> str:
    return str(int(p)) if float(p).is_integer() else str(p)
