from __future__ import annotations

from qtt.config import ProviderName, Settings
from qtt.data.factory import create_provider, create_stream


def _settings(provider: ProviderName, key: str | None = None) -> Settings:
    return Settings(polygon_api_key=key, provider=provider)


def test_auto_without_key_uses_yfinance() -> None:
    assert create_provider(_settings(ProviderName.AUTO)).name == "yfinance"


def test_auto_with_key_uses_polygon() -> None:
    assert create_provider(_settings(ProviderName.AUTO, key="abc123")).name == "polygon"


def test_explicit_polygon_without_key_falls_back() -> None:
    assert create_provider(_settings(ProviderName.POLYGON)).name == "yfinance"


def test_explicit_yfinance() -> None:
    assert create_provider(_settings(ProviderName.YFINANCE, key="abc123")).name == "yfinance"


def test_stream_selection() -> None:
    assert create_stream(_settings(ProviderName.AUTO, key="abc123")).name == "polygon"
    assert create_stream(_settings(ProviderName.AUTO)).name == "yfinance"


def test_resolved_provider_logic() -> None:
    assert _settings(ProviderName.AUTO).resolved_provider() is ProviderName.YFINANCE
    assert _settings(ProviderName.AUTO, "k").resolved_provider() is ProviderName.POLYGON
