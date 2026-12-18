"""The FastAPI application (C8). Read-only, local-only, RFC 9457 errors (API_DESIGN 7 and 10)."""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
import pandas as pd

from fastapi import FastAPI, Path as P, Query as Q, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.api import directory, profile
from backend.api.data import DataSource, NoDataset, StoreUnavailable
from backend.api.schemas import (Club, DirectoryResponse, EmptyReason, Meta, Period, PlayerSummary, ProfileResponse,
                                 StatValue)
from backend.similarity.read_model import DEFAULT_DATABASE

log = logging.getLogger("backend.api")

DEFAULT_PORT = 8000
DEFAULT_FRONTEND_ORIGIN = "http://localhost:5173"       # Vite's default dev server (ADR-0004)
LIMIT_DEFAULT, LIMIT_MAX = 50, 200                      # API_DESIGN 3: set in Phase 6
PROBLEM = "application/problem+json"


def problem(status: int, code: str, title: str, detail: str, errors: list | None = None) -> JSONResponse:
    body = {"type": f"https://pl-dashboard.local/problems/{code.replace('_', '-')}", "title": title,
            "status": status, "detail": detail, "code": code}
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type=PROBLEM)


def loopback_hosts(port: int) -> set[str]:
    return {f"{h}:{port}" for h in ("localhost", "127.0.0.1", "[::1]")}


def summary(pid, r, as_of: date) -> PlayerSummary:
    """API_DESIGN 4.3, from a read-model player row."""
    age = directory.ages(pd.Series([r["birth_date"]]), as_of).iloc[0]
    return PlayerSummary(
        player_id=str(pid), display_name=r["name"], first_name=r["first_name"], last_name=r["last_name"],
        club=Club(club_id=str(int(r["club_id"])), name=r["club_name"], short_name=r["club"]),
        position=r["position"], age=StatValue.of(None if np.isnan(age) else int(age)),
        minutes=StatValue.of(r["minutes"]), lifecycle_status=r["lifecycle_status"],
        availability=r["availability"] if isinstance(r["availability"], str) else None)


def create_app(database: Path = DEFAULT_DATABASE, *, allowed_hosts: set[str] | None = None,
               frontend_origin: str = DEFAULT_FRONTEND_ORIGIN) -> FastAPI:
    app = FastAPI(title="PL-Dashboard API", version="v1", docs_url="/api/v1/docs", openapi_url="/api/v1/openapi.json")
    source = DataSource(database)
    hosts = allowed_hosts if allowed_hosts is not None else loopback_hosts(DEFAULT_PORT)

    # Middleware order: the Host check runs first, before CORS and routing (DNS-rebinding protection).
    app.add_middleware(CORSMiddleware, allow_origins=[frontend_origin], allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.middleware("http")
    async def check_host(request: Request, call_next):
        if request.headers.get("host", "") not in hosts:
            return problem(400, "bad_request", "Bad request", "The Host header is not an allowed local host.")
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def validation(_: Request, exc: RequestValidationError):
        errors = [{"location": str(e["loc"][0]), "field": str(e["loc"][1]) if len(e["loc"]) > 1 else "",
                   "message": e["msg"]} for e in exc.errors()]
        return problem(422, "validation_error", "Invalid request", "One or more parameters are invalid.", errors)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return problem(404, "not_found", "Not found", "There is no such endpoint.")
        return problem(exc.status_code, "bad_request", "Bad request", "The request could not be processed.")

    @app.exception_handler(NoDataset)
    async def no_dataset(_: Request, __: NoDataset):
        return problem(503, "no_dataset", "No data yet", "No dataset has been committed yet.")

    @app.exception_handler(StoreUnavailable)
    async def store(_: Request, exc: StoreUnavailable):
        log.error("store unavailable: %s", exc)
        return problem(503, "store_unavailable", "Data unavailable", "The data store cannot be read.")

    @app.exception_handler(Exception)
    async def internal(_: Request, exc: Exception):
        log.exception("unexpected error")                   # details to the log only (AC-112)
        return problem(500, "internal_error", "Internal error", "An unexpected error occurred.")

    @app.get("/api/v1/players", response_model=DirectoryResponse)
    def players(
        q: Annotated[str | None, Q(max_length=100, description="Partial name search")] = None,
        club: Annotated[list[int], Q(description="club_id; repeat for several")] = [],  # noqa: B006
        position: Annotated[list[Literal["GKP", "DEF", "MID", "FWD"]], Q()] = [],  # noqa: B006
        include_inactive: bool = False,
        limit: Annotated[int, Q(ge=1, le=LIMIT_MAX)] = LIMIT_DEFAULT,
        offset: Annotated[int, Q(ge=0)] = 0,
    ) -> DirectoryResponse:
        ds = source.current()
        meta = ds.meta
        page = directory.search(ds.model.players, directory.Query(
            q=q, club=tuple(club), position=tuple(position), include_inactive=include_inactive,
            limit=limit, offset=offset))
        as_of = date.fromisoformat(meta["data_as_of"][:10])
        items = [summary(pid, r, as_of) for pid, r in page.rows.iterrows()]
        return DirectoryResponse(meta=Meta(**meta), total=page.total, excluded_missing_count=0, items=items,
                                 empty_reason=EmptyReason(**page.empty_reason) if page.empty_reason else None)

    @app.get("/api/v1/players/{player_id}", response_model=ProfileResponse,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def player_profile(player_id: Annotated[str, P(max_length=64)]):
        ds = source.current()
        # Opaque IDs (A-8): only the exact canonical string matches ("0012" or "+12" is not player 12).
        pid = int(player_id) if player_id.isascii() and player_id.isdigit() and len(player_id) < 19 else None
        if pid is not None and str(pid) != player_id:
            pid = None
        if pid is None or pid not in ds.model.players.index:    # opaque IDs: anything unknown is not found
            return problem(404, "player_not_found", "Player not found", "There is no player with this ID.")
        meta = ds.meta
        stats = profile.season_stats(ds.model, pid)
        return ProfileResponse(
            meta=Meta(**meta),
            player=summary(pid, ds.model.players.loc[pid], date.fromisoformat(meta["data_as_of"][:10])),
            period=Period(kind="current_season", season=ds.model.dataset["latest_final_season_id"],
                          from_gameweek=1, to_gameweek=meta["latest_final_gameweek"]),
            appearances=StatValue.of(ds.model.totals.at[pid, "appearances"]),
            season_stats=stats, percentiles=[], notices=profile.notices(ds.model, pid, stats))

    return app
