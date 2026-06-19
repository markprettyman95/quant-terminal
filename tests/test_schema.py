from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone

import pytest

from qtt.data.schema import OptionChain, OptionContract, OptionType, Quote


def _contract(strike: float, typ: OptionType, exp: date = date(2025, 1, 17)) -> OptionContract:
    return OptionContract(
        symbol=f"x{strike}",
        underlying="AAPL",
        expiration=exp,
        strike=strike,
        option_type=typ,
    )


def test_quote_mid_and_spread() -> None:
    q = Quote(symbol="AAPL", timestamp=datetime.now(timezone.utc), bid=10.0, ask=10.4)
    assert q.mid == 10.2
    assert round(q.spread, 4) == 0.4


def test_quote_mid_none_when_one_side_missing() -> None:
    q = Quote(symbol="AAPL", timestamp=datetime.now(timezone.utc), bid=10.0)
    assert q.mid is None
    assert q.spread is None


def test_chain_helpers() -> None:
    chain = OptionChain(
        underlying="AAPL",
        as_of=datetime.now(timezone.utc),
        contracts=(
            _contract(150, OptionType.CALL),
            _contract(155, OptionType.CALL),
            _contract(150, OptionType.PUT, date(2025, 2, 21)),
        ),
        underlying_price=152.0,
    )
    assert len(chain) == 3
    assert len(chain.calls()) == 2
    assert len(chain.puts()) == 1
    assert chain.strikes() == (150.0, 155.0)
    assert chain.expirations() == (date(2025, 1, 17), date(2025, 2, 21))
    assert len(chain.by_expiration(date(2025, 2, 21))) == 1


def test_contracts_are_immutable() -> None:
    c = _contract(150, OptionType.CALL)
    with pytest.raises(FrozenInstanceError):
        c.strike = 999  # type: ignore[misc]  # frozen dataclass
