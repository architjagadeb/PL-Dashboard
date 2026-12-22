"""Run the API on this machine only: uv run python -m backend.api [--port 8000] [--database PATH]

Binds to 127.0.0.1 and accepts only loopback Host headers (API_DESIGN 10). With --public HOST it instead
serves the built website and the API together to that one host name (backend/api/public.py).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from backend.api.account import AccountCheck
from backend.api.app import DEFAULT_FRONTEND_ORIGIN, DEFAULT_PORT, create_app, loopback_hosts
from backend.api.public import create_public_app
from backend.similarity.read_model import DEFAULT_DATABASE

HOST = "127.0.0.1"  # the local API is never reachable from other machines
PUBLIC_BIND = "0.0.0.0"  # only with --public: a hosting service reaches the process from outside


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m backend.api")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    ap.add_argument("--frontend-origin", default=DEFAULT_FRONTEND_ORIGIN)
    ap.add_argument("--public", metavar="HOST", help="serve the public site under this host name, for example pl-dashboard.example")
    ap.add_argument("--accounts", metavar="URL", help="the Supabase address: scout data then needs a signed-in user (ADR-0006)")
    args = ap.parse_args(argv)
    account = AccountCheck(args.accounts) if args.accounts else None
    if args.public:
        uvicorn.run(create_public_app(args.database, args.public, account=account), host=PUBLIC_BIND, port=args.port, log_level="info",
                    access_log=False)  # no record of visitors' addresses
        return
    app = create_app(args.database, allowed_hosts=loopback_hosts(args.port), frontend_origin=args.frontend_origin,
                     account=account)
    uvicorn.run(app, host=HOST, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
