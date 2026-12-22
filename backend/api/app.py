"""The FastAPI application (C8). Read-only, local-only, RFC 9457 errors (API_DESIGN 7 and 10)."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
import pandas as pd

from fastapi import Depends, FastAPI, Path as P, Query as Q, Request, Response
from pydantic import StringConstraints
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.api import directory, gameweeks, leaders, next_star, profile
from backend.api import metrics as metric_view
from backend.api import comparison as comparison_view
from backend.api import reference as reference_view
from backend.api import insights as insights_view
from backend.api import similar as similar_view
from backend.api.account import AccountCheck, KeysUnavailable, SignInRequired
from backend.api.insight_schemas import ForecastResponse, PercentilesResponse, SimilarOptions, TypesResponse
from backend.insights.store import InsightStore, default_dir
from backend.api.data import DataSource, NoDataset, StoreUnavailable
from backend.api.schemas import (Abstention, LookupResponse, Club, ComparisonRequest, ComparisonResponse, Confidence, Contribution,
                                 ColumnValue, DirectoryItem, DirectoryResponse, EmptyReason, Explanation, GameweeksResponse, LeaderItem,
                                 LeadersResponse, Market, Meta, MetricOption, NextItem, NextResponse, Period, PlayerSummary, Pool,
                                 ProfileResponse, ReferenceResponse, SimilarResponse, SimilarResult, SimilarityMeta,
                                 StatValue)
from backend.similarity.read_model import DEFAULT_DATABASE
from backend.similarity.service import EXCLUDED, similar_players
from backend.similarity.settings import SimilaritySettings

log = logging.getLogger("backend.api")

DEFAULT_PORT = 8000
DEFAULT_FRONTEND_ORIGIN = "http://localhost:5173"       # Vite's default dev server (ADR-0004)
LIMIT_DEFAULT, LIMIT_MAX = 50, 200                      # API_DESIGN 3: set in Phase 6
SIMILAR_LIMIT_MAX = 50
LOOKUP_MAX = 100                                        # API_DESIGN 5.5: maximum IDs per lookup
PROBLEM = "application/problem+json"
PRIVATE = "private, no-store"                           # answers for signed-in users: never kept by a shared cache


def problem(status: int, code: str, title: str, detail: str, errors: list | None = None, **extra) -> JSONResponse:
    """RFC 9457 problem details; `extra` adds extension members (for example `unknown_ids`)."""
    body = {"type": f"https://pl-dashboard.local/problems/{code.replace('_', '-')}", "title": title,
            "status": status, "detail": detail, "code": code}
    if errors is not None:
        body["errors"] = errors
    body.update(extra)
    return JSONResponse(body, status_code=status, media_type=PROBLEM)


def loopback_hosts(port: int) -> set[str]:
    return {f"{h}:{port}" for h in ("localhost", "127.0.0.1", "[::1]")}


def NOT_FOUND():
    return problem(404, "player_not_found", "Player not found", "There is no player with this ID.")


def resolve_id(player_id: str, ds) -> int | None:
    """Opaque IDs (A-8): only the exact canonical string of a known player matches ("0012" is not 12)."""
    if not (player_id.isascii() and player_id.isdigit() and len(player_id) < 19):
        return None
    pid = int(player_id)
    return pid if str(pid) == player_id and pid in ds.model.players.index else None


def summary(pid, r, as_of: date) -> PlayerSummary:
    """API_DESIGN 4.3, from a read-model player row."""
    age = directory.ages(pd.Series([r["birth_date"]]), as_of).iloc[0]
    return PlayerSummary(
        player_id=str(pid), display_name=r["name"], first_name=r["first_name"], last_name=r["last_name"],
        club=Club(club_id=str(int(r["club_id"])), name=r["club_name"], short_name=r["club"]),
        position=r["position"], age=StatValue.of(None if np.isnan(age) else int(age)),
        minutes=StatValue.of(r["minutes"]), lifecycle_status=r["lifecycle_status"],
        availability=r["availability"] if isinstance(r["availability"], str) else None)


def market(ds, pid) -> Market:
    m = ds.model.market.loc[pid]
    return Market(price=StatValue.of(m["price"]), selected_by=StatValue.of(m["selected_by"]))


def invalid(field: str, message: str) -> JSONResponse:
    return problem(422, "validation_error", "Invalid request", "One or more parameters are invalid.",
                   [{"location": "query", "field": field, "message": message}])


def create_app(database: Path = DEFAULT_DATABASE, *, allowed_hosts: set[str] | None = None,
               frontend_origin: str = DEFAULT_FRONTEND_ORIGIN,
               similarity_settings: SimilaritySettings | None = None,
               insights_dir: Path | None = None, account: AccountCheck | None = None) -> FastAPI:
    """similarity_settings exists for tests on small synthetic data; the server always uses the frozen
    V1 default (SimilaritySettings()), and no request parameter can change it. insights_dir defaults to
    insights/ next to the database (written by the batch step, ml/serve). account, when given, makes the
    scout data (map, trends, forecast) need a signed-in user; without it everything is open (ADR-0006)."""
    app = FastAPI(title="PL-Dashboard API", version="v1", docs_url="/api/v1/docs", openapi_url="/api/v1/openapi.json")
    source = DataSource(database)
    insight_store = InsightStore(insights_dir if insights_dir is not None else default_dir(database))
    frozen_settings = similarity_settings or SimilaritySettings()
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
        if any(e.get("type") == "json_invalid" for e in exc.errors()):           # malformed JSON: 400 (section 7)
            return problem(400, "bad_request", "Bad request", "The request body is not valid JSON.")
        errors = [{"location": str(e["loc"][0]), "field": str(e["loc"][1]) if len(e["loc"]) > 1 else "",
                   "message": e["msg"]} for e in exc.errors()]
        return problem(422, "validation_error", "Invalid request", "One or more parameters are invalid.", errors)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return problem(404, "not_found", "Not found", "There is no such endpoint.")
        return problem(exc.status_code, "bad_request", "Bad request", "The request could not be processed.")

    @app.exception_handler(SignInRequired)
    async def sign_in_required(_: Request, __: SignInRequired):
        r = problem(401, "sign_in_required", "Sign in required", "Sign in to use this scout tool.")
        r.headers["WWW-Authenticate"], r.headers["Cache-Control"] = "Bearer", PRIVATE
        return r

    @app.exception_handler(KeysUnavailable)
    async def keys_unavailable(_: Request, exc: KeysUnavailable):
        log.error("sign-in check unavailable: %s", exc)
        r = problem(503, "sign_in_unavailable", "Sign-in unavailable", "Your sign-in could not be checked. Try again shortly.")
        r.headers["Cache-Control"] = PRIVATE
        return r

    def signed_in(request: Request, response: Response) -> None:
        if account is not None:
            account.check(request.headers.get("authorization"))
            response.headers["Cache-Control"] = PRIVATE

    scout_only = [Depends(signed_in)]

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
        sort: Annotated[str, Q(max_length=64, description="name, age, minutes, price, selected_by or a metric_id")] = "name",
        order: Literal["asc", "desc"] | None = None,
        basis: Literal["total", "per_90"] = "total",
        min_minutes: Annotated[int | None, Q(ge=0)] = None,
        age_min: Annotated[int | None, Q(ge=0, le=99)] = None,
        age_max: Annotated[int | None, Q(ge=0, le=99)] = None,
        price_max: Annotated[float | None, Q(ge=0, description="millions of pounds")] = None,
        column: Annotated[list[Annotated[str, StringConstraints(max_length=64)]],
                          Q(max_length=4, description="metric_id to include in each item")] = [],  # noqa: B006
        stat_min: Annotated[list[Annotated[str, StringConstraints(max_length=96)]],
                            Q(max_length=3, description="metric_id:value, on `basis`")] = [],  # noqa: B006
    ):
        ds = source.current()
        meta = ds.meta
        known = metric_view.known(ds.model)
        if sort not in directory.PLAIN_SORTS and sort not in known:
            return invalid("sort", f"Unknown sort: {sort}")
        columns = list(dict.fromkeys(column))
        if bad := [c for c in columns if c not in known]:
            return invalid("column", "Unknown metric_id: " + ", ".join(bad))
        try:
            minimums = tuple(directory.parse_minimum(s, known) for s in stat_min)
        except ValueError as e:
            return invalid("stat_min", str(e))
        as_of = date.fromisoformat(meta["data_as_of"][:10])
        page = directory.search(ds.model, directory.Query(
            q=q, club=tuple(club), position=tuple(position), include_inactive=include_inactive,
            limit=limit, offset=offset, sort=sort, order=order, basis=basis, min_minutes=min_minutes,
            age_min=age_min, age_max=age_max, price_max=price_max, stat_min=minimums), as_of)
        shown = {(c, b): metric_view.values(ds.model, c, b) for c in columns for b in ("total", "per_90")}
        items = [DirectoryItem(**summary(pid, r, as_of).model_dump(), market=market(ds, pid),
                               stats=[ColumnValue(metric_id=c, total=metric_view.stat(ds.model, c, "total", shown[c, "total"][pid]),
                                                  per_90=metric_view.stat(ds.model, c, "per_90", shown[c, "per_90"][pid]))
                                      for c in columns])
                 for pid, r in page.rows.iterrows()]
        return DirectoryResponse(meta=Meta(**meta), total=page.total,
                                 excluded_missing_count=page.excluded_missing, items=items,
                                 empty_reason=EmptyReason(**page.empty_reason) if page.empty_reason else None)

    @app.get("/api/v1/players/{player_id}", response_model=ProfileResponse,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def player_profile(player_id: Annotated[str, P(max_length=64)]):
        ds = source.current()
        pid = resolve_id(player_id, ds)
        if pid is None:
            return NOT_FOUND()
        meta = ds.meta
        stats = profile.season_stats(ds.model, pid)
        return ProfileResponse(
            meta=Meta(**meta),
            player=summary(pid, ds.model.players.loc[pid], date.fromisoformat(meta["data_as_of"][:10])),
            period=Period(**profile.period(ds.model)),
            appearances=StatValue.of(ds.model.totals.at[pid, "appearances"]),
            season_stats=stats, percentiles=[], market=market(ds, pid), notices=profile.notices(ds.model, pid, stats))

    def similar_response(ds, pid: int, settings: SimilaritySettings, limit: int | None) -> SimilarResponse:
        """One Similar Player Search response for ``settings`` (the frozen default, or its V1.1 opt-in copy)."""
        model = ds.model
        result = similar_players(model, pid, settings, k=limit)
        meta = ds.meta
        as_of = date.fromisoformat(meta["data_as_of"][:10])
        code_of = {label: code for code, label in model.labels.items()}
        abstained = result.outcome == EXCLUDED
        pool = None
        if result.pool:
            pool = Pool(position=result.pool["position"],
                        eligible_candidates=None if abstained else result.pool["eligible"] - 1,
                        min_minutes=settings.min_minutes, validated_min_minutes=settings.validated_min_minutes,
                        features=[code_of.get(f, f) for f in result.pool.get("features", [])],
                        features_dropped=[code_of.get(f, f) for f in result.pool.get("features_dropped", [])],
                        excluded_missing_data=len(result.pool.get("excluded_missing_data", [])), filters_applied=[])
        players = model.players
        results = [SimilarResult(
            rank=c.rank, player=summary(c.player_id, players.loc[c.player_id], as_of), score=round(c.distance, 4),
            below_validated_minutes=c.below_validated_minutes,
            explanation=Explanation(matches_on=c.matches_on, differs_on=c.differs_on),
            contributions=[Contribution(metric_id=f, label=model.labels.get(f, f),
                                        query_value=StatValue.of(round(players.at[pid, f], 4)),
                                        candidate_value=StatValue.of(round(players.at[c.player_id, f], 4)),
                                        contribution=round(share, 4))
                           for f, share in sorted(c.contributions.items(), key=lambda kv: -kv[1])])
            for c in result.candidates]
        return SimilarResponse(
            meta=SimilarityMeta(**meta, similarity_configuration_version=settings.name),
            configuration_status=result.configuration_status,
            query_player=summary(pid, players.loc[pid], as_of),
            status="abstained" if abstained else "ok",
            abstention_reason=Abstention(code=similar_view.abstention_code(result), message=result.reasons[-1])
            if abstained else None,
            pool=pool, results=results,
            confidence=Confidence(category=None if abstained else result.confidence,
                                  reasons=[] if abstained else result.reasons),
            notices=similar_view.notices(model, result))

    @app.get("/api/v1/players/{player_id}/similar", response_model=SimilarResponse,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def similar(player_id: Annotated[str, P(max_length=64)],
                limit: Annotated[int | None, Q(ge=1, le=SIMILAR_LIMIT_MAX,
                                               description="Results; default per position group")] = None):
        ds = source.current()
        pid = resolve_id(player_id, ds)
        if pid is None:
            return NOT_FOUND()
        return similar_response(ds, pid, frozen_settings, limit)       # the frozen V1 configuration, unchanged

    def opt_in(ds) -> int:
        gws = int(ds.meta["latest_final_gameweek"] or 0)
        return insights_view.opt_in_minutes(gws, frozen_settings.floor_min_minutes, frozen_settings.min_minutes)

    @app.get("/api/v1/players/{player_id}/similar/extended", response_model=SimilarResponse,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def similar_extended(player_id: Annotated[str, P(max_length=64)],
                         limit: Annotated[int | None, Q(ge=1, le=SIMILAR_LIMIT_MAX,
                                                        description="Results; default per position group")] = None):
        """V1.1 opt-in (PROPOSAL_FEWER_MINUTES_TOGGLE): the same V1 method on a larger pool, every player with
        at least the opt-in minutes (30% of the minutes possible, at least the 450 floor, at most 900).
        The frozen settings are copied with one field changed, never edited; lists are low confidence."""
        ds = source.current()
        pid = resolve_id(player_id, ds)
        if pid is None:
            return NOT_FOUND()
        return similar_response(ds, pid, replace(frozen_settings, min_minutes=opt_in(ds)), limit)

    @app.get("/api/v1/players/{player_id}/next", response_model=NextResponse,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def next_players(player_id: Annotated[str, P(max_length=64)],
                     age_max: Annotated[int, Q(ge=16, le=30)] = 23,
                     limit: Annotated[int, Q(ge=1, le=20)] = 5):
        """Young players closest to a star (next_star.py): V1's ranking on the opt-in pool, filtered by age."""
        ds = source.current()
        pid = resolve_id(player_id, ds)
        if pid is None:
            return NOT_FOUND()
        settings = replace(frozen_settings, min_minutes=opt_in(ds))
        result = similar_players(ds.model, pid, settings, k=len(ds.model.players))
        as_of = date.fromisoformat(ds.meta["data_as_of"][:10])
        abstained = result.outcome == EXCLUDED
        found = next_star.young_matches(ds.model, result, pid, age_max, limit, as_of)
        items = [NextItem(player=summary(i["player_id"], ds.model.players.loc[i["player_id"]], as_of),
                          **{k: v for k, v in i.items() if k != "player_id"}) for i in found.pop("items")]
        return NextResponse(
            meta=SimilarityMeta(**ds.meta, similarity_configuration_version=settings.name),
            star=summary(pid, ds.model.players.loc[pid], as_of), status="abstained" if abstained else "ok",
            reason=result.reasons[-1] if abstained else None, age_max=age_max, min_minutes=settings.min_minutes,
            items=items, **found)

    @app.get("/api/v1/similar/options", response_model=SimilarOptions)
    def similar_options():
        ds = source.current()
        minutes = opt_in(ds)
        available = minutes < frozen_settings.min_minutes
        return SimilarOptions(
            meta=Meta(**ds.meta), default_min_minutes=frozen_settings.min_minutes, opt_in_min_minutes=minutes,
            floor_min_minutes=frozen_settings.floor_min_minutes,
            final_gameweeks=int(ds.meta["latest_final_gameweek"] or 0), available=available,
            description=(f"Adds players with {minutes}+ minutes. These lists were not part of the validated review "
                         "and are shown as low confidence.") if available else
                        "Every player with a list already has one at the default threshold.")

    def player_or_404(player_id: str):
        ds = source.current()
        pid = resolve_id(player_id, ds)
        return ds, pid

    @app.get("/api/v1/players/{player_id}/percentiles", response_model=PercentilesResponse,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def player_percentiles(player_id: Annotated[str, P(max_length=64)]):
        ds, pid = player_or_404(player_id)
        if pid is None:
            return NOT_FOUND()
        r = ds.model.players.loc[pid]
        body = insights_view.percentiles(insight_store.current(), pid, r["position"], float(r["minutes"]),
                                         ds.model.labels, ds.meta["dataset_version"])
        return PercentilesResponse(meta=Meta(**ds.meta), **body)

    @app.get("/api/v1/players/{player_id}/forecast", response_model=ForecastResponse, dependencies=scout_only,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def player_forecast(player_id: Annotated[str, P(max_length=64)]):
        ds, pid = player_or_404(player_id)
        if pid is None:
            return NOT_FOUND()
        r = ds.model.players.loc[pid]
        body = insights_view.forecast(insight_store.current(), pid, r["position"], r["lifecycle_status"] == "active",
                                      ds.model.labels, ds.meta["dataset_version"])
        return ForecastResponse(meta=Meta(**ds.meta), **body)

    @app.get("/api/v1/players/{player_id}/gameweeks", response_model=GameweeksResponse, dependencies=scout_only,
             responses={404: {"description": "Unknown player (problem details, code player_not_found)"}})
    def player_gameweeks(player_id: Annotated[str, P(max_length=64)]):
        ds, pid = player_or_404(player_id)
        if pid is None:
            return NOT_FOUND()
        return GameweeksResponse(meta=Meta(**ds.meta), player_id=str(pid), period=Period(**profile.period(ds.model)),
                                 metrics=metric_view.options(ds.model), items=gameweeks.season(ds.model, pid))

    @app.get("/api/v1/types", response_model=TypesResponse, dependencies=scout_only)
    def player_types(position: Literal["GKP", "DEF", "MID", "FWD"]):
        ds = source.current()
        return TypesResponse(meta=Meta(**ds.meta), **insights_view.types(
            insight_store.current(), position, ds.model.labels, ds.meta["dataset_version"]))

    @app.post("/api/v1/comparison", response_model=ComparisonResponse,
              responses={404: {"description": "Unknown player IDs (problem details, code player_not_found)"}})
    def comparison(body: ComparisonRequest):
        ids, had_duplicates = comparison_view.dedupe(body.player_ids)            # 1. deduplicate (AC-065)
        if not comparison_view.MIN_PLAYERS <= len(ids) <= comparison_view.MAX_PLAYERS:   # 2. count (A-7)
            return problem(422, "validation_error", "Invalid request", "One or more parameters are invalid.",
                           [{"location": "body", "field": "player_ids",
                             "message": f"Compare 2 to 4 different players (got {len(ids)})"}])
        ds = source.current()                                                    # one dataset for the response
        if body.metric_ids is not None:
            metric_ids = list(dict.fromkeys(body.metric_ids))
            known = set(ds.model.statistics["statistic_code"])
            bad = [m for m in metric_ids if m not in known]
            if bad or not metric_ids:
                return problem(422, "validation_error", "Invalid request", "One or more parameters are invalid.",
                               [{"location": "body", "field": "metric_ids",
                                 "message": "Unknown metric_id: " + ", ".join(bad) if bad else "No metrics given"}])
        else:
            metric_ids = None
        pids = {i: resolve_id(i, ds) for i in ids}                               # 3. existence
        unknown = [i for i, pid in pids.items() if pid is None]
        if unknown:
            return problem(404, "player_not_found", "Player not found", "Some players were not found.",
                           unknown_ids=unknown)
        order = [pids[i] for i in ids]
        built = comparison_view.compare(ds.model, order, metric_ids, insight_store.current())
        notices = built["notices"]
        if had_duplicates:
            notices.insert(1, {"code": "duplicates_removed",
                               "message": "A player was listed more than once; each player is shown once."})
        as_of = date.fromisoformat(ds.meta["data_as_of"][:10])
        return ComparisonResponse(meta=Meta(**ds.meta),
                                  players=[summary(pid, ds.model.players.loc[pid], as_of) for pid in order],
                                  period=Period(**profile.period(ds.model)), metrics=built["metrics"],
                                  comparability=built["comparability"], notices=notices)

    @app.get("/api/v1/lookup/players", response_model=LookupResponse)
    def lookup_players(
        player_id: Annotated[list[Annotated[str, StringConstraints(max_length=64)]],
                             Q(min_length=1, max_length=LOOKUP_MAX,
                               description="player_id; repeat for several (shortlists)")],
    ) -> LookupResponse:
        """Players by ID in request order, duplicates once; unknown IDs are listed, not an error (5.5)."""
        ds = source.current()
        as_of = date.fromisoformat(ds.meta["data_as_of"][:10])
        found, not_found = [], []
        for raw in dict.fromkeys(player_id):
            pid = resolve_id(raw, ds)
            if pid is None:
                not_found.append(raw)
            else:
                found.append(summary(pid, ds.model.players.loc[pid], as_of))
        return LookupResponse(meta=Meta(**ds.meta), found=found, not_found=not_found)

    @app.get("/api/v1/reference", response_model=ReferenceResponse)
    def reference():
        ds = source.current()
        return ReferenceResponse(meta=Meta(**ds.meta), clubs=reference_view.clubs(ds.model),
                                 positions=reference_view.POSITIONS, metrics=reference_view.metrics(ds.model))

    @app.get("/api/v1/leaders", response_model=LeadersResponse)
    def leaderboard(
        metric: Annotated[str, Q(max_length=64, description="metric_id")],
        basis: Literal["total", "per_90"] = "total",
        order: Literal["asc", "desc"] = "desc",
        position: Annotated[list[Literal["GKP", "DEF", "MID", "FWD"]], Q()] = [],  # noqa: B006
        window: Annotated[int | None, Q(ge=1, le=38, description="latest final gameweeks; default the season")] = None,
        min_minutes: Annotated[int | None, Q(ge=0, description="default depends on basis and window")] = None,
        limit: Annotated[int, Q(ge=1, le=50)] = 10,
    ):
        ds = source.current()
        option = metric_view.known(ds.model).get(metric)
        if option is None:
            return invalid("metric", f"Unknown metric_id: {metric}")
        if basis == "per_90" and not option["per_90"]:
            return invalid("basis", f"{option['label']} has no per-90 value")
        board = leaders.board(ds.model, metric, basis=basis, order=order, positions=tuple(position), window=window,
                              min_minutes=min_minutes, limit=limit)
        as_of = date.fromisoformat(ds.meta["data_as_of"][:10])
        return LeadersResponse(
            meta=Meta(**ds.meta), metric=MetricOption(**option), basis=basis, order=order,
            period=Period(**board.period), min_minutes=board.min_minutes, ranked=board.ranked,
            items=[LeaderItem(place=int(r.place), player=summary(pid, ds.model.players.loc[pid], as_of),
                              value=StatValue.of(round(float(r.value), 4)), minutes=int(r.minutes))
                   for pid, r in board.rows.iterrows()])

    return app
