"""Response models for the Stage 7 read-only ML endpoints (percentiles, forecast, similar options).

Kept apart from schemas.py so the existing response models are not edited."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from backend.api.schemas import Meta, Notice


class InsightModel(BaseModel):
    """Which artifact answered: model version, the data it was built from, and how old it is."""
    name: str
    model_version: str
    created_utc: str
    dataset_version: str
    data_gameweek: int
    age_hours: float
    stale: bool                 # built from an older dataset than the one the API serves now


class PercentileItem(BaseModel):
    metric_id: str
    label: str                  # the statistic's display label
    per_90: float
    percentile: float           # mid-rank, 0–100, within the pool
    pool_size: int
    others: int                 # pool_size − 1: the other players he is compared with
    lower: int                  # others with a lower per-90 value
    equal: int                  # others with the same value
    small_pool: bool
    text: str                   # the approved label: where he sits, never quality


class Withheld(BaseModel):
    metric_id: str
    label: str
    reason: str


class PercentilesResponse(BaseModel):
    meta: Meta
    player_id: str
    position: str
    status: Literal["ok", "not_in_pool", "unavailable"]
    reason: str | None
    model: InsightModel | None
    min_minutes: int | None
    pool_size: int | None
    items: list[PercentileItem]
    withheld: list[Withheld]
    notices: list[Notice]


class Range(BaseModel):
    value: float
    low: float | None           # calibrated 80% range; null if it could not be calibrated
    high: float | None


class Per90Forecast(Range):
    metric_id: str
    label: str


class PlayChance(BaseModel):
    gameweek: int
    probability: float


class ForecastResponse(BaseModel):
    meta: Meta
    player_id: str
    position: str
    status: Literal["ok", "not_forecast", "unavailable"]
    reason: str | None
    model: InsightModel | None
    origin_gameweek: int | None
    gameweeks: list[int]
    coverage: float | None      # nominal coverage of every range (0.8)
    minutes: Range | None       # total over the gameweeks
    per_90: list[Per90Forecast]
    plays: list[PlayChance]
    notices: list[Notice]


class TypeStatistic(BaseModel):
    metric_id: str
    label: str
    per_90: float               # the type's mean
    group_per_90: float         # the mean of everyone in the pool
    difference: float           # between the two, in the pool's standard deviations


class PlayerType(BaseModel):
    id: str                     # a letter, largest type first; never a role or a grade
    players: int
    statistics: list[TypeStatistic]


class TypeChecks(BaseModel):
    """Adjusted Rand index: 1 is full agreement, 0 is what chance gives."""
    refit: float                # refitted without a fifth of the players
    halves: float               # odd gameweeks against even ones
    halves_players: int
    min_refit: float
    min_halves: float


class TypesResponse(BaseModel):
    meta: Meta
    position: str
    status: Literal["ok", "not_offered", "unavailable"]
    reason: str | None
    model: InsightModel | None
    min_minutes: int | None
    pool_size: int | None
    checks: TypeChecks | None
    types: list[PlayerType]
    members: dict[str, list[float]]   # player_id -> membership of each type, in order
    notices: list[Notice]


class SimilarOptions(BaseModel):
    """What the "Include players with fewer minutes" switch would use (PROPOSAL_FEWER_MINUTES_TOGGLE 2)."""
    meta: Meta
    default_min_minutes: int
    opt_in_min_minutes: int
    floor_min_minutes: int
    final_gameweeks: int
    available: bool             # false once the opt-in threshold reaches the default (the cap)
    description: str
