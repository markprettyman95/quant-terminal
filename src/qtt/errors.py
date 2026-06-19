"""Exception hierarchy for the data layer.

Provider clients raise these (never raw httpx/websockets errors) so callers can
handle failures without knowing which vendor produced them.
"""
from __future__ import annotations


class QttError(Exception):
    """Base class for all qtt errors."""


class ProviderError(QttError):
    """A market-data provider failed to return usable data."""


class AuthenticationError(ProviderError):
    """API credentials missing, invalid, or rejected."""


class RateLimitError(ProviderError):
    """Provider rejected the request due to rate limiting (HTTP 429)."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class NotFoundError(ProviderError):
    """Requested symbol or resource does not exist."""


class StreamError(QttError):
    """A streaming (WebSocket) client error."""
