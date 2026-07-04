from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from qtt.data.schema import Bar
from qtt.engines import indicators as ind


def _bars(closes: list[float], volume: float = 100.0) -> list[Bar]:
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        Bar(
            symbol="TEST",
            timestamp=t0 + timedelta(days=i),
            open=c,
            high=c + 1.0,
            low=c - 1.0,
            close=c,
            volume=volume,
        )
        for i, c in enumerate(closes)
    ]


def test_sma_basic() -> None:
    assert ind.sma([1, 2, 3, 4, 5], 3) == [None, None, 2.0, 3.0, 4.0]


def test_ema_seeded_with_sma() -> None:
    out = ind.ema([1, 2, 3, 4], 2)
    assert out[0] is None
    assert out[1] == 1.5  # SMA seed
    assert out[2] == pytest.approx(2.5)  # 2/3*3 + 1/3*1.5
    assert out[3] == pytest.approx(3.5)


def test_bollinger_constant_series_collapses() -> None:
    bands = ind.bollinger([5.0] * 25, 20, 2.0)
    assert bands["mid"][-1] == 5.0
    assert bands["upper"][-1] == 5.0
    assert bands["lower"][-1] == 5.0


def test_bollinger_known_window() -> None:
    bands = ind.bollinger([1.0, 2.0], 2, 1.0)
    # mean 1.5, population sd 0.5
    assert bands["upper"][1] == pytest.approx(2.0)
    assert bands["lower"][1] == pytest.approx(1.0)


def test_rsi_extremes_and_definition_point() -> None:
    up = ind.rsi(list(range(1, 21)), 14)
    down = ind.rsi(list(range(20, 0, -1)), 14)
    flat = ind.rsi([7.0] * 20, 14)
    assert up[:14] == [None] * 14  # undefined until period prices+1
    assert up[14] == 100.0
    assert down[-1] == 0.0
    assert flat[-1] == 50.0


def test_macd_is_ema_difference() -> None:
    closes = [float(i) for i in range(1, 61)]
    out = ind.macd(closes, 12, 26, 9)
    e12, e26 = ind.ema(closes, 12), ind.ema(closes, 26)
    for i in range(len(closes)):
        if out["macd"][i] is not None:
            assert out["macd"][i] == pytest.approx(e12[i] - e26[i])  # type: ignore[operator]
        if out["hist"][i] is not None:
            assert out["hist"][i] == pytest.approx(
                out["macd"][i] - out["signal"][i]  # type: ignore[operator]
            )
    assert out["signal"][-1] is not None


def test_vwap_equal_volume_is_running_mean_of_typicals() -> None:
    bars = _bars([10.0, 20.0, 30.0])  # typical price == close here (h+l+c)/3 = c
    assert ind.vwap(bars) == [pytest.approx(10.0), pytest.approx(15.0), pytest.approx(20.0)]


def test_atr_flat_ranges() -> None:
    bars = _bars([50.0] * 20)  # every bar spans 2.0, no gaps
    out = ind.atr(bars, 14)
    assert out[12] is None
    assert out[13] == pytest.approx(2.0)
    assert out[-1] == pytest.approx(2.0)


def test_parse_overlay_token_defaults_and_errors() -> None:
    assert ind.parse_overlay_token("bb-20-2") == ("bb", (20.0, 2.0))
    assert ind.parse_overlay_token("bb-10") == ("bb", (10.0, 2.0))  # default mult
    assert ind.parse_overlay_token("sma") == ("sma", (20.0,))
    assert ind.parse_overlay_token("vwap") == ("vwap", ())
    with pytest.raises(ValueError):
        ind.parse_overlay_token("nope-5")
    with pytest.raises(ValueError):
        ind.parse_overlay_token("vwap-3")  # too many params
    with pytest.raises(ValueError):
        ind.parse_overlay_token("sma-abc")


def test_compute_overlay_shapes() -> None:
    bars = _bars([float(i) for i in range(1, 41)])
    out = ind.compute_overlay("bb-20-2", bars)
    assert out["kind"] == "overlay"
    assert out["label"] == "Bollinger Bands (20,2)"
    series = out["series"]
    assert isinstance(series, dict)
    assert set(series) == {"mid", "upper", "lower"}
    assert all(len(s) == len(bars) for s in series.values())

    pane = ind.compute_overlay("rsi-14", bars)
    assert pane["kind"] == "pane"
    assert len(pane["series"]["rsi"]) == len(bars)  # type: ignore[index]
