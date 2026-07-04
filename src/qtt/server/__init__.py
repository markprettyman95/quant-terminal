"""Local API server: the seam between the Python engines and the native UI.

The SwiftUI app never imports Python — it speaks this JSON contract over
localhost (REST for request/response, a WebSocket for live ticks). That keeps
the layering rule intact one level up: engines never touch vendor APIs, and the
UI never touches engine internals.
"""
from __future__ import annotations

from qtt.server.server import create_app

__all__ = ["create_app"]
