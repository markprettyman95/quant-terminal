"""qtt — a personal quantitative trading terminal.

Layered architecture:
    Data Sources -> Data Client (this package's `data/`) -> Engines -> Dashboard

The cardinal rule: only the `data/` layer touches a vendor API. Everything above
it consumes the normalized schema in `qtt.data.schema`.
"""
from __future__ import annotations

__version__ = "0.1.0"
