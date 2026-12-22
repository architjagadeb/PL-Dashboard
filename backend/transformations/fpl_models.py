"""Shape checks for the FPL fields C1 uses (T-5: Pydantic inside C1 only).

Strict types; unused fields are ignored. A response that does not fit is an
``unexpected_structure`` failure (SYSTEM_ARCHITECTURE 10)."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, create_model

from backend.transformations.canonical import DECIMAL_STATISTICS, STATISTICS

DecimalText = Annotated[str, StringConstraints(pattern=r"^-?\d+(\.\d+)?$")]
SeasonName = Annotated[str, StringConstraints(pattern=r"^\d{4}/\d{2}$")]


class _Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore", frozen=True)


_STAT_FIELDS = {s: (DecimalText if s in DECIMAL_STATISTICS else int, ...) for s in STATISTICS}
_Stats = create_model("_Stats", __base__=_Strict, **_STAT_FIELDS)


class Element(_Stats):
    id: int
    code: int
    first_name: str
    second_name: str
    web_name: str
    team: int
    element_type: int
    birth_date: str | None
    status: str
    now_cost: int | None = None                     # tenths of a million
    selected_by_percent: DecimalText | None = None


class Team(_Strict):
    id: int
    code: int | None
    name: str
    short_name: str


class ElementType(_Strict):
    id: int
    singular_name_short: str


class Event(_Strict):
    id: int
    deadline_time: str
    finished: bool
    data_checked: bool
    is_current: bool


class Bootstrap(_Strict):
    elements: list[Element]
    teams: list[Team]
    element_types: list[ElementType]
    events: list[Event]


class FixtureStatValue(_Strict):
    value: int
    element: int


class FixtureStat(_Strict):
    identifier: str
    a: list[FixtureStatValue]
    h: list[FixtureStatValue]


class Fixture(_Strict):
    id: int
    code: int | None
    event: int | None
    kickoff_time: str | None
    team_h: int
    team_a: int
    team_h_score: int | None
    team_a_score: int | None
    stats: list[FixtureStat] = []


class HistoryRow(_Stats):
    element: int
    fixture: int
    opponent_team: int
    was_home: bool
    kickoff_time: str | None
    team_h_score: int | None
    team_a_score: int | None
    round: int


class PastRow(_Stats):
    season_name: SeasonName
    element_code: int | None


class ElementSummary(_Strict):
    history: list[HistoryRow]
    history_past: list[PastRow]


class LiveElement(_Strict):
    id: int
    stats: _Stats


class EventLive(_Strict):
    elements: list[LiveElement]
