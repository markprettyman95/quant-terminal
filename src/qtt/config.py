"""Runtime configuration, loaded from environment variables / a .env file.

Secrets live in a gitignored `.env` (see `.env.example`) — never in code and
never in source control.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is a declared dep, but degrade gracefully
    def load_dotenv(*_args: object, **_kwargs: object) -> bool:  # type: ignore[misc]
        return False


# Values that mean "no real key" — guards against firing requests with a
# forgotten placeholder (e.g. the literal "[YOUR KEY]" from a setup snippet).
_PLACEHOLDER_KEYS = {"", "[YOUR KEY]", "YOUR_KEY", "your_key", "changeme", "xxx"}


class ProviderName(str, Enum):
    POLYGON = "polygon"
    YFINANCE = "yfinance"
    AUTO = "auto"  # Polygon if a key is present, otherwise the yfinance fallback


@dataclass(frozen=True)
class Settings:
    polygon_api_key: str | None
    provider: ProviderName
    polygon_rest_base: str = "https://api.polygon.io"
    polygon_ws_url: str = "wss://socket.polygon.io/stocks"
    request_timeout: float = 10.0
    max_chain_pages: int = 25  # safety cap on options-snapshot pagination
    # Annualized risk-free rate for BSM pricing / IV inversion. A config knob
    # until the FRED connector lands; roughly track the 3-month T-bill.
    risk_free_rate: float = 0.04

    @property
    def has_polygon_key(self) -> bool:
        return bool(self.polygon_api_key)

    def resolved_provider(self) -> ProviderName:
        """Collapse AUTO into a concrete provider based on credentials."""
        if self.provider is ProviderName.AUTO:
            return ProviderName.POLYGON if self.has_polygon_key else ProviderName.YFINANCE
        return self.provider


def load_settings(dotenv_path: str | None = None) -> Settings:
    """Load settings from environment (and a .env file if one is found)."""
    load_dotenv(dotenv_path)

    key = os.getenv("POLYGON_API_KEY")
    if key is not None and key.strip() in _PLACEHOLDER_KEYS:
        key = None

    provider_raw = os.getenv("QTT_PROVIDER", "auto").strip().lower()
    try:
        provider = ProviderName(provider_raw)
    except ValueError:
        provider = ProviderName.AUTO

    try:
        risk_free_rate = float(os.getenv("QTT_RISK_FREE_RATE", "0.04"))
    except ValueError:
        risk_free_rate = 0.04

    return Settings(
        polygon_api_key=key,
        provider=provider,
        polygon_rest_base=os.getenv("POLYGON_REST_BASE", "https://api.polygon.io"),
        polygon_ws_url=os.getenv("POLYGON_WS_URL", "wss://socket.polygon.io/stocks"),
        risk_free_rate=risk_free_rate,
    )
