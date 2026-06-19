"""Network-free test of the yFinance row → schema mapping.

Builds a DataFrame shaped like `yf.Ticker(...).option_chain(...).calls` and
checks normalization (incl. NaN handling and greeks=None), without importing
yfinance or hitting the network.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from qtt.data.providers.yfinance_provider import YFinanceProvider
from qtt.data.schema import OptionType


def test_rows_normalization_and_nan_handling() -> None:
    df = pd.DataFrame(
        [
            {
                "contractSymbol": "AAPL250117C00150000",
                "strike": 150.0,
                "bid": 5.0,
                "ask": 5.4,
                "lastPrice": 5.2,
                "volume": 100,
                "openInterest": 2000,
                "impliedVolatility": 0.27,
            },
            {
                "contractSymbol": "AAPL250117C00155000",
                "strike": 155.0,
                "bid": float("nan"),  # missing bid
                "ask": 3.0,
                "lastPrice": 2.9,
                "volume": float("nan"),  # missing volume
                "openInterest": 1000,
                "impliedVolatility": 0.25,
            },
        ]
    )
    rows = YFinanceProvider._rows(df, OptionType.CALL, "AAPL", date(2025, 1, 17), 152.0)

    assert len(rows) == 2
    first, second = rows
    assert first.strike == 150.0
    assert first.option_type is OptionType.CALL
    assert first.open_interest == 2000
    assert first.implied_volatility == 0.27
    assert first.greeks is None  # yfinance never supplies greeks
    assert first.underlying_price == 152.0
    assert first.expiration == date(2025, 1, 17)

    assert second.bid is None  # NaN dropped, not 'nan'
    assert second.volume is None
