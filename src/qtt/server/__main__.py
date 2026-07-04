"""Run the terminal API server:  python -m qtt.server [--port 8756]"""
from __future__ import annotations

import argparse

import uvicorn

from qtt.server.server import DEFAULT_PORT, create_app


def main() -> None:
    ap = argparse.ArgumentParser(description="qtt terminal API server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--log-level", default="info")
    args = ap.parse_args()
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level=args.log_level)


if __name__ == "__main__":
    main()
