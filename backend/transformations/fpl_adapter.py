"""Normalise an archived FPL run into a CanonicalBatch (DATA_FLOW 4.2–4.7)."""

from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

from pydantic import RootModel, ValidationError

from backend.transformations import fpl_models as m
from backend.transformations.canonical import (
    DECIMAL_STATISTICS, STATISTICS, CanonicalBatch, Club, Fixture, Gameweek, LiveRow, MatchRow,
    PastSeasonRow, Player, Stats,
)
from backend.transformations.fpl_archive import ArchiveError, ArchivedRun, fixed_width, parse_run_id

PROVIDER = "FPL"
POSITIONS = {"GKP", "DEF", "MID", "FWD"}
UNAVAILABLE_STATUS = "u"  # provisional FPL mapping (DATA_SOURCE_ANALYSIS 14.1)

# (season_id, statistic_code) → is_recorded, from statistic_availability (C4)
Availability = dict[tuple[str, str], bool]


class _FixtureList(RootModel[list[m.Fixture]]):
    pass


def _parse(model, body, what: str):
    try:
        return model.model_validate(body)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise ArchiveError("unexpected_structure", f"{what}: {where}: {first['msg']}") from exc


def _time(text: str | None) -> str | None:
    if text is None:
        return None
    try:
        moment = dt.datetime.fromisoformat(text)
    except ValueError as exc:
        raise ArchiveError("unexpected_structure", f"not a timestamp: {text!r}") from exc
    if moment.tzinfo is None:
        raise ArchiveError("unexpected_structure", f"timestamp without time zone: {text!r}")
    return fixed_width(moment)


def _stats(model) -> Stats:
    return tuple(
        (s, Decimal(getattr(model, s)) if s in DECIMAL_STATISTICS else getattr(model, s)) for s in STATISTICS
    )


def season_id_from_archive(label: str) -> str:
    """Archive label '2026-27' → season_id '2026/27'."""
    if not re.fullmatch(r"\d{4}-\d{2}", label or ""):
        raise ArchiveError("unexpected_structure", f"unexpected season label {label!r}")
    return label.replace("-", "/")


def adapt(run: ArchivedRun, availability: Availability) -> tuple[CanonicalBatch, list[str]]:
    """Returns the batch and a list of 'not recorded' conflicts: past-season values that are
    non-zero although statistic_availability says the statistic was not recorded."""
    season_id = season_id_from_archive(run.manifest.get("season"))
    (boot_file,) = run.of("bootstrap-static") or [None]
    (fix_file,) = run.of("fixtures") or [None]
    if boot_file is None or fix_file is None:
        raise ArchiveError("incomplete_run", "bootstrap-static or fixtures file missing")
    boot = _parse(m.Bootstrap, boot_file.body, "bootstrap-static")
    fixtures = _parse(_FixtureList, fix_file.body, "fixtures").root

    gameweeks = tuple(Gameweek(e.id, _time(e.deadline_time), e.finished, e.data_checked) for e in boot.events)
    final_gws = {g.number for g in gameweeks if g.is_final}
    current = [e.id for e in boot.events if e.is_current]
    if len(current) != 1:
        raise ArchiveError("unexpected_structure", "bootstrap does not name exactly one current gameweek")

    positions = {}
    for t in boot.element_types:
        if t.singular_name_short not in POSITIONS:
            raise ArchiveError("unexpected_structure", f"unknown position {t.singular_name_short!r}")
        positions[t.id] = t.singular_name_short

    clubs = tuple(Club(str(t.id), None if t.code is None else str(t.code), t.name, t.short_name) for t in boot.teams)
    players = []
    for e in boot.elements:
        if e.element_type not in positions:
            raise ArchiveError("structural_failure", f"element {e.id}: unknown element_type {e.element_type}")
        players.append(Player(
            str(e.id), str(e.code), e.first_name, e.second_name, e.web_name, e.birth_date, str(e.team),
            positions[e.element_type], e.status, e.status == UNAVAILABLE_STATUS,
            e.now_cost, None if e.selected_by_percent is None else float(e.selected_by_percent),
        ))

    fixture_rows = []
    for f in fixtures:
        accepted = f.event in final_gws and f.team_h_score is not None and f.team_a_score is not None
        fixture_rows.append(Fixture(
            str(f.id), None if f.code is None else str(f.code), f.event, _time(f.kickoff_time),
            str(f.team_h), str(f.team_a),
            f.team_h_score if accepted else None, f.team_a_score if accepted else None,
            tuple((s.identifier, str(v.element), v.value) for s in f.stats for v in (*s.h, *s.a)),
        ))

    match_rows, past_rows, conflicts, past_seasons = [], [], [], set()
    for file in run.of("element-summary"):
        summary = _parse(m.ElementSummary, file.body, f"element-summary/{file.key}")
        for h in summary.history:
            match_rows.append(MatchRow(
                file.key, str(h.fixture), h.round, h.was_home, str(h.opponent_team), _time(h.kickoff_time),
                h.team_h_score, h.team_a_score, _stats(h),
            ))
            if str(h.element) != file.key:
                raise ArchiveError("identity_conflict", f"element-summary/{file.key}: history.element is {h.element}")
        for p in summary.history_past:
            past_seasons.add(p.season_name)
            values = []
            for code, value in _stats(p):
                recorded = availability.get((p.season_name, code))
                if recorded is False:
                    if value != 0:
                        conflicts.append((file.key, p.season_name, code, value))
                    value = None
                values.append((code, value))
            past_rows.append(PastSeasonRow(
                file.key, p.season_name, None if p.element_code is None else str(p.element_code), tuple(values),
            ))

    live_rows = []
    for file in run.of("event-live"):
        live = _parse(m.EventLive, file.body, f"event-live/{file.key}")
        live_rows.extend(LiveRow(int(file.key), str(e.id), _stats(e.stats)) for e in live.elements)

    batch = CanonicalBatch(
        provider_code=PROVIDER,
        source_run_id=run.run_id,
        source_run_time_utc=fixed_width(parse_run_id(run.run_id)),
        season_id=season_id,
        current_gameweek=current[0],
        gameweeks=gameweeks,
        clubs=clubs,
        players=tuple(players),
        fixtures=tuple(fixture_rows),
        match_rows=tuple(match_rows),
        past_seasons=tuple(past_rows),
        live_rows=tuple(live_rows),
        season_totals=tuple((str(e.id), _stats(e)) for e in boot.elements),
        past_season_ids=tuple(sorted(past_seasons)),
    )
    return batch, conflicts
