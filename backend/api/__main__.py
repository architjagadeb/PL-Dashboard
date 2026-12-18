"""Run the API on this machine only: uv run python -m backend.api [--port 8000] [--database PATH]

Binds to 127.0.0.1 and accepts only loopback Host headers (BR-11, API_DESIGN 10).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from backend.api.app import DEFAULT_FRONTEND_ORIGIN, DEFAULT_PORT, create_app, loopback_hosts
from backend.similarity.read_model import DEFAULT_DATABASE

HOST = "127.0.0.1"  # never 0.0.0.0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m backend.api")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    ap.add_argument("--frontend-origin", default=DEFAULT_FRONTEND_ORIGIN)
    args = ap.parse_args(argv)
    app = create_app(args.database, allowed_hosts=loopback_hosts(args.port), frontend_origin=args.frontend_origin)
    uvicorn.run(app, host=HOST, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
