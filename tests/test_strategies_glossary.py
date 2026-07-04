"""Referential-integrity tests: the UI renders straight from these registries,
so a dangling glossary key or malformed leg must fail here, not in a popover."""
from __future__ import annotations

from qtt.engines.indicators import OVERLAYS
from qtt.engines.strategies import CATEGORIES, PRESETS, LegInstrument
from qtt.glossary import GLOSSARY

DIRECTIONS = {"bullish", "bearish", "neutral", "bidirectional"}


def test_presets_wellformed() -> None:
    assert len(PRESETS) >= 12
    for key, p in PRESETS.items():
        assert p.key == key
        assert p.category in CATEGORIES
        assert p.direction in DIRECTIONS
        assert p.legs, f"{key} has no legs"
        assert p.summary and p.detail and p.max_gain and p.max_loss and p.breakeven


def test_preset_legs_have_coherent_anchors() -> None:
    for p in PRESETS.values():
        for leg in p.legs:
            assert leg.quantity >= 1
            if leg.instrument is LegInstrument.STOCK:
                assert leg.strike_pct is None and leg.dte is None
            else:
                assert leg.strike_pct is not None, f"{p.key}: option leg needs strike anchor"
                assert leg.dte is not None and leg.dte > 0


def test_iron_condor_structure() -> None:
    condor = PRESETS["iron-condor"]
    strikes = sorted(leg.strike_pct for leg in condor.legs)  # type: ignore[type-var]
    # wings outside, shorts inside: long put, short put, short call, long call
    assert strikes == [-0.10, -0.05, 0.05, 0.10]


def test_strategy_glossary_refs_resolve() -> None:
    for p in PRESETS.values():
        for term in p.glossary_terms:
            assert term in GLOSSARY, f"strategy {p.key}: dangling term {term!r}"


def test_overlay_glossary_refs_resolve() -> None:
    for o in OVERLAYS.values():
        for term in o.glossary_terms:
            assert term in GLOSSARY, f"overlay {o.key}: dangling term {term!r}"


def test_glossary_internal_links_resolve() -> None:
    for key, entry in GLOSSARY.items():
        assert entry.key == key
        assert entry.term and entry.short and entry.detail
        for rel in entry.related:
            assert rel in GLOSSARY, f"{key}: dangling related {rel!r}"
            assert rel != key, f"{key}: links to itself"
