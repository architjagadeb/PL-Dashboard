"""Response models owned by C8 (API_DESIGN sections 4 and 5.3)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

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


class Market(BaseModel):
    """Fantasy price and ownership, as of the loaded data."""
    price: StatValue            # millions of pounds
    selected_by: StatValue      # percent of fantasy managers


class ColumnValue(BaseModel):
    metric_id: str
    total: StatValue
    per_90: StatValue


class DirectoryItem(PlayerSummary):
    market: Market
    stats: list[ColumnValue] = []      # the statistics asked for with `column`, in that order


class DirectoryResponse(BaseModel):
    meta: Meta
    total: int
    excluded_missing_count: int         # players a filter left out only because the value is missing
    items: list[DirectoryItem]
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
    percentiles: list[dict]   # always empty: percentiles have their own endpoint
    market: Market
    notices: list[Notice]


class SimilarityMeta(Meta):
    similarity_configuration_version: str


class Contribution(BaseModel):
    """One feature's part in a match (FR-26, AC-042–AC-044). Values are per 90; `contribution` is the
    feature's share of the squared distance (all shares of a result sum to 1)."""
    metric_id: str
    label: str
    query_value: StatValue
    candidate_value: StatValue
    contribution: float


class Explanation(BaseModel):
    matches_on: list[str]
    differs_on: list[str]


class SimilarResult(BaseModel):
    rank: int
    player: PlayerSummary
    score: float                       # Euclidean distance in pool-standardised per-90 units: lower = closer
    below_validated_minutes: bool
    explanation: Explanation
    contributions: list[Contribution]


class Confidence(BaseModel):
    category: Literal["normal", "low"] | None   # None when the search abstained
    reasons: list[str]


class Abstention(BaseModel):
    code: Literal["unsupported_position_group", "insufficient_reference_minutes", "insufficient_features",
                  "no_eligible_candidates"]
    message: str


class Pool(BaseModel):
    position: str
    eligible_candidates: int | None
    min_minutes: int
    validated_min_minutes: int
    features: list[str]               # metric_ids compared
    features_dropped: list[str]
    excluded_missing_data: int        # eligible players left out because a feature is missing (AC-052)
    filters_applied: list[str]        # discovery filters are not offered yet: always empty


class SimilarResponse(BaseModel):
    """API_DESIGN 5.7."""
    meta: SimilarityMeta
    configuration_status: str
    query_player: PlayerSummary
    status: Literal["ok", "abstained"]
    abstention_reason: Abstention | None
    pool: Pool | None
    results: list[SimilarResult]
    confidence: Confidence
    notices: list[Notice]


class GameweekMatch(BaseModel):
    opponent: str
    venue: Literal["home", "away"]


class GameweekItem(BaseModel):
    gameweek: int
    status: Literal["played", "did_not_play", "no_match"]
    matches: list[GameweekMatch]           # two in a double gameweek
    values: dict[str, float | None]        # by metric_id, empty unless played; null is missing


class GameweeksResponse(BaseModel):
    """One player's season, gameweek by gameweek."""
    meta: Meta
    player_id: str
    period: Period
    metrics: list[MetricOption]
    items: list[GameweekItem]


class NextItem(BaseModel):
    player: PlayerSummary
    overall_rank: int          # place among everyone compared, whatever their age
    close: bool                # in the closest quarter
    alike_on: list[str]        # labels, most alike first
    differs_on: str
    differs_higher: bool       # the young player has more of it per 90


class NextResponse(BaseModel):
    """Fan mode: the young players closest to a star, by the V1 method on the opt-in pool."""
    meta: SimilarityMeta
    star: PlayerSummary
    status: Literal["ok", "abstained"]
    reason: str | None
    age_max: int
    min_minutes: int
    others: int                # players compared with the star
    young: int                 # of those, young enough
    unknown_age: int
    items: list[NextItem]


class ComparisonRequest(BaseModel):
    """API_DESIGN 5.9 request. IDs are opaque strings; 2–4 distinct IDs are checked after deduplication."""
    model_config = {"extra": "forbid"}
    player_ids: list[Annotated[str, StringConstraints(max_length=64)]] = Field(max_length=20)
    metric_ids: list[Annotated[str, StringConstraints(max_length=64)]] | None = Field(default=None, max_length=50)


class PlayerValue(BaseModel):
    player_id: str
    total: StatValue
    per_90: StatValue
    percentile: StatValue      # within the player's own position; `undefined` outside the pool


class ComparedMetric(BaseModel):
    metric_id: str
    label: str
    unit: str
    values: list[PlayerValue]  # one per player, in the order of `players`
    lower_leads: bool          # the lower value leads (cards, goals conceded, ...)
    leader_total: str | None   # the one player who leads; null for ties, missing values or no meaningful lead
    leader_per_90: str | None


class Flag(BaseModel):
    code: str
    player_ids: list[str]
    message: str


class ComparisonResponse(BaseModel):
    """API_DESIGN 5.9. A leader per named statistic; no overall rating, ranking or similarity score."""
    meta: Meta
    players: list[PlayerSummary]
    period: Period
    metrics: list[ComparedMetric]
    comparability: list[Flag]
    notices: list[Notice]


class PositionOption(BaseModel):
    code: Literal["GKP", "DEF", "MID", "FWD"]
    label: str


class MetricOption(BaseModel):
    metric_id: str
    label: str
    unit: str
    per_90: bool               # whether a per-90 value is meaningful


class ReferenceResponse(BaseModel):
    """API_DESIGN 5.2, V1 subset: only the filter options the client needs (clubs, positions)."""
    meta: Meta
    clubs: list[Club]
    positions: list[PositionOption]
    metrics: list[MetricOption]         # what players can be sorted and ranked by


class LeaderItem(BaseModel):
    place: int                 # tied players share a place
    player: PlayerSummary
    value: StatValue
    minutes: int               # in the period ranked


class LeadersResponse(BaseModel):
    """One statistic, one order. Never a combination of statistics into a rating."""
    meta: Meta
    metric: MetricOption
    basis: Literal["total", "per_90"]
    order: Literal["asc", "desc"]
    period: Period
    min_minutes: int
    ranked: int                # players with a place, before the limit
    items: list[LeaderItem]


class LookupResponse(BaseModel):
    """API_DESIGN 5.5: several players by ID, for browser-local shortlists. Unknown IDs are not an error."""
    meta: Meta
    found: list[PlayerSummary]
    not_found: list[str]
