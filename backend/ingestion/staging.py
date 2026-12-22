"""Compare a validated batch with C4 and classify every record (DATA_FLOW 7.1).

``stage`` is pure: it reads a StoredState and returns a Plan. Rejections:
- a changed stored final match row (I-1);
- interim until OQ-04 is decided (approved 2026-12-17): a changed stored past-season total,
  a changed stored fixture result, a stored match row missing for a player still present;
- identity conflicts (D5).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from backend.database.store import IngestionStore, StoredState
from backend.transformations.canonical import CanonicalBatch, Player, stats_dict
from backend.validation.diagnostics import ERROR, Diagnostic

UNAVAILABLE = "unavailable_to_league"


def target_lifecycle(p: Player) -> tuple[str, str | None]:
    """(lifecycle_status, availability) for a player present in a complete run (AC-125, AC-131)."""
    return ("inactive", UNAVAILABLE) if p.provider_reports_unavailable else ("active", None)


def _same(stored, incoming) -> bool:
    if stored is None or incoming is None:
        return stored is incoming
    if isinstance(incoming, Decimal):
        return float(incoming) == stored
    return stored == incoming


@dataclass
class Plan:
    errors: list[Diagnostic] = field(default_factory=list)
    gameweeks: list[tuple] = field(default_factory=list)          # (Gameweek, new)
    clubs: list[tuple] = field(default_factory=list)              # (Club, club_id | None, needs_update, needs_season, needs_mapping)
    players: list[tuple] = field(default_factory=list)            # (Player, player_id | None, needs_update, needs_mapping)
    player_seasons: list[tuple] = field(default_factory=list)     # (Player, new)
    transitions: list[tuple] = field(default_factory=list)        # (player key, from, to, cause, provider_status)
    absent: list[tuple] = field(default_factory=list)             # (player_id, stored row) → inactive
    fixtures: list[tuple] = field(default_factory=list)           # (Fixture, fixture_id | None)
    match_rows: list = field(default_factory=list)                # new MatchRow
    past_seasons: list = field(default_factory=list)              # new PastSeasonRow
    known_club_ids: dict[str, int] = field(default_factory=dict)     # provider club id → stored club_id
    known_fixture_ids: dict[str, int] = field(default_factory=dict)  # provider fixture id → stored fixture_id
    kept_birth_dates: dict[int, str | None] = field(default_factory=dict)  # player_id → birth date to store

    def counts(self) -> dict[str, int]:
        return {
            "gameweeks_new": sum(1 for _, new in self.gameweeks if new),
            "gameweeks_updated": sum(1 for _, new in self.gameweeks if not new),
            "clubs_new": sum(1 for c in self.clubs if c[1] is None),
            "players_new": sum(1 for p in self.players if p[1] is None),
            "players_updated": sum(1 for p in self.players if p[1] is not None and p[2]),
            "player_seasons_written": len(self.player_seasons),
            "lifecycle_transitions": len(self.transitions) + len(self.absent),
            "fixtures_written": len(self.fixtures),
            "match_rows_new": len(self.match_rows),
            "past_seasons_new": len(self.past_seasons),
        }


def stage(batch: CanonicalBatch, s: StoredState) -> Plan:
    plan = Plan(known_club_ids={k: v[0] for k, v in s.club_mapping.items()},
                known_fixture_ids=dict(s.fixture_mapping))

    def error(kind: str, message: str, ref: str | None = None, **extra) -> None:
        plan.errors.append(Diagnostic(ERROR, kind, message, provider_reference=ref, **extra))

    for g in batch.gameweeks:
        stored = s.gameweeks.get(g.number)
        if stored is None:
            plan.gameweeks.append((g, True))
        elif stored != (g.deadline_utc, int(g.is_finished), int(g.is_data_checked)):
            plan.gameweeks.append((g, False))

    mapped_clubs_this_season = {club_id for club_id, _ in s.club_mapping.values()}
    for c in batch.clubs:
        mapped = s.club_mapping.get(c.provider_club_id)
        if mapped is not None:
            club_id = mapped[0]
            if mapped[1] != c.provider_club_code:
                error("identity_conflict", f"club {c.provider_club_id}: code {c.provider_club_code} differs from mapped {mapped[1]}",
                      f"FPL:team:{c.provider_club_id}")
            changed = s.clubs[club_id] != (c.name, c.short_name)
            if changed:
                plan.clubs.append((c, club_id, True, False, False))
            continue
        candidates = s.club_by_code.get(c.provider_club_code, set()) if c.provider_club_code else set()
        if len(candidates) > 1:
            error("identity_conflict", f"club code {c.provider_club_code} matches {len(candidates)} clubs", f"FPL:team:{c.provider_club_id}")
            continue
        club_id = next(iter(candidates), None)
        if club_id is not None and club_id in mapped_clubs_this_season:
            error("identity_conflict", f"club code {c.provider_club_code} matches a club already mapped this season"
                  " under another provider ID", f"FPL:team:{c.provider_club_id}")
            continue
        needs_update = club_id is not None and s.clubs[club_id] != (c.name, c.short_name)
        plan.clubs.append((c, club_id, needs_update, club_id not in s.club_seasons, True))

    mapped_this_season = {player_id for player_id, _ in s.player_mapping.values()}
    present = set()
    for p in batch.players:
        ref = f"FPL:element:{p.provider_player_id}"
        mapped = s.player_mapping.get(p.provider_player_id)
        if mapped is not None:
            player_id, code = mapped
            if code != p.provider_player_code:
                error("identity_conflict", f"player {p.provider_player_id}: code {p.provider_player_code} differs from mapped {code}", ref)
                continue
        else:  # D5: link only on a unique, uncontradicted code match
            candidates = s.player_by_code.get(p.provider_player_code, set())
            if len(candidates) > 1:
                error("identity_conflict", f"code {p.provider_player_code} matches {len(candidates)} players (D5.4)", ref)
                continue
            player_id = next(iter(candidates), None)
            if player_id is not None and player_id in mapped_this_season:
                error("identity_conflict", f"code {p.provider_player_code} is already mapped to another ID this season (D5.4)", ref)
                continue
        if player_id is not None:
            stored_birth = s.players[player_id][3]
            if stored_birth is not None and p.birth_date is not None and stored_birth != p.birth_date:
                error("identity_conflict", f"recorded birth date {stored_birth} conflicts with {p.birth_date} (D5)", ref)
                continue
            birth = p.birth_date if p.birth_date is not None else stored_birth  # missing is not a conflict
            plan.kept_birth_dates[player_id] = birth
            needs_update = s.players[player_id] != (p.first_name, p.last_name, p.display_name, birth)
            plan.players.append((p, player_id, needs_update, mapped is None))
            present.add(player_id)
        else:
            plan.players.append((p, None, False, True))

        stored_ps = s.player_seasons.get(player_id) if player_id is not None else None
        lifecycle, availability = target_lifecycle(p)
        if stored_ps is None:
            plan.player_seasons.append((p, True))  # first stored state: no transition (approved 2026-12-17)
        else:
            if stored_ps[2] != lifecycle:
                cause = "provider_unavailable" if lifecycle == "inactive" else "returned"
                plan.transitions.append((player_id, stored_ps[2], lifecycle, cause, p.provider_status))
            incoming = (plan.known_club_ids.get(p.provider_club_id), p.position_code, lifecycle, availability,
                        p.provider_status, p.price_tenths, p.selected_by_percent)
            if stored_ps != incoming:  # unchanged rows are not rewritten (FR-64)
                plan.player_seasons.append((p, False))

    for player_id, row in s.player_seasons.items():  # AC-125: absent from a complete run
        if player_id not in present and row[2] == "active":
            plan.absent.append((player_id, row))

    clubs_by_provider = {c.provider_club_id: (s.club_mapping.get(c.provider_club_id) or (None,))[0] for c in batch.clubs}
    for f in batch.fixtures:
        fixture_id = s.fixture_mapping.get(f.provider_fixture_id)
        if fixture_id is None:
            plan.fixtures.append((f, None))
            continue
        gw, kickoff, home, away, hs, as_ = s.fixtures[fixture_id]
        incoming_clubs = (clubs_by_provider.get(f.home_provider_club_id), clubs_by_provider.get(f.away_provider_club_id))
        if hs is not None and ((hs, as_) != (f.home_score, f.away_score) or (home, away) != incoming_clubs):
            error("changed_final_match", f"fixture {f.provider_fixture_id}: stored result {hs}-{as_} changed to "
                  f"{f.home_score}-{f.away_score} (interim rule until OQ-04)", f"FPL:fixture:{f.provider_fixture_id}")
            continue
        if (gw, kickoff, home, away, hs, as_) != (f.gameweek_number, f.kickoff_utc, *incoming_clubs, f.home_score, f.away_score):
            plan.fixtures.append((f, fixture_id))

    player_ids = {p.provider_player_id: pid for p, pid, *_ in plan.players}
    incoming_keys = set()
    for r in batch.match_rows:
        pid, fid = player_ids.get(r.provider_player_id), s.fixture_mapping.get(r.provider_fixture_id)
        key = (pid, fid)
        incoming_keys.add(key)
        stored = s.match_rows.get(key) if pid is not None and fid is not None else None
        if stored is None:
            plan.match_rows.append(r)
            continue
        venue, values = stored
        ref = f"FPL:element:{r.provider_player_id}:fixture:{r.provider_fixture_id}"
        if venue != ("home" if r.was_home else "away"):
            error("changed_final_match", f"stored venue {venue} changed (I-1)", ref)
        for code, value in r.stats:
            if not _same(values[code], value):
                error("changed_final_match", f"stored {code} {values[code]} changed to {value} (I-1)", ref,
                      statistic_code=code, expected_value=values[code], observed_value=float(value))
    for (pid, fid), _ in s.match_rows.items():
        if pid in present and (pid, fid) not in incoming_keys:
            error("changed_final_match", f"stored match row (player {pid}, fixture {fid}) is missing from this complete "
                  "run (interim rule until OQ-04)")

    for row in batch.past_seasons:
        pid = player_ids.get(row.provider_player_id)
        stored = s.past_seasons.get((pid, row.season_id)) if pid is not None else None
        if stored is None:
            plan.past_seasons.append(row)
            continue
        incoming = stats_dict(row.stats)
        for code, value in incoming.items():
            if not _same(stored[code], value):
                error("changed_final_match", f"player {row.provider_player_id}, {row.season_id}: stored {code} "
                      f"{stored[code]} changed to {value} (past-season total; interim rule until OQ-04)",
                      f"FPL:element:{row.provider_player_id}", statistic_code=code)
    return plan


def apply(store: IngestionStore, batch: CanonicalBatch, plan: Plan, run_id: int) -> None:
    """Write the plan in RELATIONAL_SCHEMA section 9 order, inside the open transaction."""
    season = batch.season_id
    for g, new in plan.gameweeks:
        store.upsert_gameweek(season, g.number, g.deadline_utc, g.is_finished, g.is_data_checked, run_id, new=new)

    club_ids = dict(plan.known_club_ids)
    for c, club_id, needs_update, needs_season, needs_mapping in plan.clubs:
        if club_id is None:
            club_id = store.insert_club(c.name, c.short_name, run_id)
        elif needs_update:
            store.update_club(club_id, c.name, c.short_name, run_id)
        if needs_season:
            store.insert_club_season(club_id, season, run_id)
        if needs_mapping:
            store.insert_club_mapping(season, c.provider_club_id, club_id, c.provider_club_code, run_id)
        club_ids[c.provider_club_id] = club_id

    player_ids: dict[str, int] = {}
    for p, player_id, needs_update, needs_mapping in plan.players:
        if player_id is None:
            player_id = store.insert_player(p.first_name, p.last_name, p.display_name, p.birth_date, run_id)
        elif needs_update:
            birth = plan.kept_birth_dates.get(player_id, p.birth_date)
            store.update_player(player_id, p.first_name, p.last_name, p.display_name, birth, run_id)
        if needs_mapping:
            store.insert_player_mapping(season, p.provider_player_id, player_id, p.provider_player_code, run_id)
        player_ids[p.provider_player_id] = player_id

    for p, new in plan.player_seasons:
        lifecycle, availability = target_lifecycle(p)
        store.upsert_player_season(player_ids[p.provider_player_id], season, club_ids[p.provider_club_id],
                                   p.position_code, lifecycle, availability, p.provider_status,
                                   p.price_tenths, p.selected_by_percent, run_id, new=new)
    for player_id, row in plan.absent:
        club_id, position, _, availability, status, price, selected = row  # absent: the last known values stay
        store.upsert_player_season(player_id, season, club_id, position, "inactive", availability, status,
                                   price, selected, run_id, new=False)

    fixture_ids = dict(plan.known_fixture_ids)
    for f, fixture_id in plan.fixtures:
        new = fixture_id is None
        fixture_id = store.upsert_fixture(fixture_id, season, f.gameweek_number, f.kickoff_utc,
                                          club_ids[f.home_provider_club_id], club_ids[f.away_provider_club_id],
                                          f.home_score, f.away_score, run_id)
        if new:
            store.insert_fixture_mapping(season, f.provider_fixture_id, fixture_id, f.provider_fixture_code, run_id)
        fixture_ids[f.provider_fixture_id] = fixture_id

    for player_id, from_status, to_status, cause, status in plan.transitions:
        store.insert_transition(player_id, season, from_status, to_status, cause, status, run_id)
    for player_id, row in plan.absent:
        store.insert_transition(player_id, season, "active", "inactive", "absent_from_complete_run", row[4], run_id)

    store.insert_match_rows([
        (player_ids[r.provider_player_id], fixture_ids[r.provider_fixture_id], season,
         "home" if r.was_home else "away", *[v for _, v in r.stats], run_id)
        for r in plan.match_rows])
    store.insert_past_seasons([
        (player_ids[r.provider_player_id], r.season_id, *[v for _, v in r.stats], run_id)
        for r in plan.past_seasons])
