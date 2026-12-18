"""Response models owned by C8 (API_DESIGN sections 4 and 5.3)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

State = Literal["recorded", "missing", "not_recorded", "undefined"]


class StatValue(BaseModel):
    """A value with its state (API_DESIGN 4.2, A-2). `value` is null unless the state is `recorded`."""
    value: int | float | None
    state: State

    @classmethod
    def of(cls, value, missing: State = "missing") -> "StatValue":
        if value is None or value != value:  # None or NaN
            return cls(value=None, state=missing)
        f = float(value)
        return cls(value=int(f) if f.is_integer() else f, state="recorded")   # whole numbers stay integers


class Meta(BaseModel):
    dataset_version: str
    data_as_of: str
    latest_final_gameweek: int | None
    metric_definitions_version: str


class Club(BaseModel):
    club_id: str
    name: str
    short_name: str


class PlayerSummary(BaseModel):
    player_id: str
    display_name: str
    first_name: str
    last_name: str
    club: Club
    position: Literal["GKP", "DEF", "MID", "FWD"]
    age: StatValue
    minutes: StatValue
    lifecycle_status: Literal["active", "inactive"]
    availability: str | None


class EmptyReason(BaseModel):
    code: str
    message: str


class DirectoryResponse(BaseModel):
    meta: Meta
    total: int
    excluded_missing_count: int
    items: list[PlayerSummary]
    empty_reason: EmptyReason | None = None


class Period(BaseModel):
    """API_DESIGN 4.4."""
    kind: Literal["current_season", "past_season", "gameweek_range"]
    season: str
    from_gameweek: int | None
    to_gameweek: int | None


class Notice(BaseModel):
    """API_DESIGN 4.5."""
    code: str
    message: str


class SeasonStat(BaseModel):
    metric_id: str
    label: str          # additive (AC-034: unit and period shown with every statistic)
    unit: str
    total: StatValue
    per_90: StatValue


class ProfileResponse(BaseModel):
    """API_DESIGN 5.4."""
    meta: Meta
    player: PlayerSummary
    period: Period
    appearances: StatValue
    season_stats: list[SeasonStat]
    percentiles: list[dict]   # empty until the percentile methodology is approved (FR-17 is P1)
    notices: list[Notice]
