"""The canonical batch (DATA_FLOW 4.7). Immutable dataclasses; no FPL field names (T-5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

# The 26 statistics, in catalogue order (statistic.sort_order).
STATISTICS: tuple[str, ...] = (
    "minutes", "goals_scored", "assists", "clean_sheets", "goals_conceded", "own_goals",
    "penalties_saved", "penalties_missed", "yellow_cards", "red_cards", "saves", "bonus", "bps",
    "influence", "creativity", "threat", "ict_index", "clearances_blocks_interceptions",
    "recoveries", "tackles", "defensive_contribution", "starts", "expected_goals",
    "expected_assists", "expected_goal_involvements", "expected_goals_conceded",
)
DECIMAL_STATISTICS = frozenset({
    "influence", "creativity", "threat", "ict_index", "expected_goals", "expected_assists",
    "expected_goal_involvements", "expected_goals_conceded",
})

StatValue = int | Decimal | None
Stats = tuple[tuple[str, StatValue], ...]  # (statistic_code, value) in STATISTICS order


def stats_dict(stats: Stats) -> dict[str, StatValue]:
    return dict(stats)


@dataclass(frozen=True)
class Gameweek:
    number: int
    deadline_utc: str
    is_finished: bool
    is_data_checked: bool

    @property
    def is_final(self) -> bool:
        return self.is_finished and self.is_data_checked


@dataclass(frozen=True)
class Club:
    provider_club_id: str
    provider_club_code: str | None
    name: str
    short_name: str


@dataclass(frozen=True)
class Player:
    provider_player_id: str
    provider_player_code: str
    first_name: str
    last_name: str
    display_name: str
    birth_date: str | None
    provider_club_id: str
    position_code: str
    provider_status: str
    provider_reports_unavailable: bool  # lifecycle signal (DATA_FLOW 4.4)
    price_tenths: int | None = None     # tenths of a million pounds
    selected_by_percent: float | None = None


@dataclass(frozen=True)
class Fixture:
    provider_fixture_id: str
    provider_fixture_code: str | None
    gameweek_number: int | None
    kickoff_utc: str | None
    home_provider_club_id: str
    away_provider_club_id: str
    home_score: int | None  # accepted result only (D1.5); None otherwise
    away_score: int | None
    # Validation-only (DATA_FLOW 4.6, 6.8): (statistic, provider player id, value); zeros omitted by FPL
    stat_entries: tuple[tuple[str, str, int], ...] = ()


@dataclass(frozen=True)
class MatchRow:
    provider_player_id: str
    provider_fixture_id: str
    gameweek_number: int
    was_home: bool
    opponent_provider_club_id: str
    kickoff_utc: str | None
    home_score: int | None
    away_score: int | None
    stats: Stats


@dataclass(frozen=True)
class PastSeasonRow:
    provider_player_id: str
    season_id: str
    element_code: str | None
    stats: Stats  # not-recorded values already set to None


@dataclass(frozen=True)
class LiveRow:
    """Event-live statistics: validation input only, never stored (D6)."""
    gameweek_number: int
    provider_player_id: str
    stats: Stats


@dataclass(frozen=True)
class CanonicalBatch:
    provider_code: str
    source_run_id: str
    source_run_time_utc: str
    season_id: str
    current_gameweek: int
    gameweeks: tuple[Gameweek, ...]
    clubs: tuple[Club, ...]
    players: tuple[Player, ...]
    fixtures: tuple[Fixture, ...]
    match_rows: tuple[MatchRow, ...]
    past_seasons: tuple[PastSeasonRow, ...]
    live_rows: tuple[LiveRow, ...]
    season_totals: tuple[tuple[str, Stats], ...]  # validation-only (D1.7): provider_player_id → totals
    past_season_ids: tuple[str, ...] = field(default=())
