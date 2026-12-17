"""Record-level checks on a canonical batch (DATA_FLOW 6.1–6.8, severities in 6.9)."""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal

from backend.transformations.canonical import CanonicalBatch
from backend.validation.diagnostics import ERROR, WARNING, Diagnostic


def identity(batch: CanonicalBatch) -> list[Diagnostic]:
    """6.1 (reject): unique provider IDs; event-live IDs exist. history.element is checked by C1."""
    found = []
    counts = Counter(p.provider_player_id for p in batch.players)
    for pid, n in counts.items():
        if n > 1:
            found.append(Diagnostic(ERROR, "identity_conflict", f"player ID {pid} appears {n} times in bootstrap",
                                    provider_reference=f"FPL:element:{pid}"))
    codes = Counter(p.provider_player_code for p in batch.players)
    for code, n in codes.items():
        if n > 1:
            found.append(Diagnostic(ERROR, "identity_conflict", f"player code {code} is used by {n} player IDs (D5.4)",
                                    provider_reference=f"FPL:code:{code}"))
    for kind, values in (("ID", Counter(c.provider_club_id for c in batch.clubs)),
                         ("code", Counter(c.provider_club_code for c in batch.clubs if c.provider_club_code is not None))):
        for value, n in values.items():
            if n > 1:  # club codes are identity evidence: a shared code is ambiguous
                found.append(Diagnostic(ERROR, "identity_conflict", f"club {kind} {value} appears {n} times in teams",
                                        provider_reference=f"FPL:team-{kind.lower()}:{value}"))
    known = set(counts)
    for pid in sorted({r.provider_player_id for r in batch.live_rows} - known, key=int):
        found.append(Diagnostic(ERROR, "identity_conflict", f"event-live player {pid} is not in bootstrap",
                                provider_reference=f"FPL:element:{pid}"))
    return found


def structure(batch: CanonicalBatch) -> list[Diagnostic]:
    """6.2 (reject): clubs, positions, fixtures, rounds, opponents and scores agree."""
    found = []
    clubs = {c.provider_club_id for c in batch.clubs}
    gameweeks = {g.number for g in batch.gameweeks}
    fixtures = {f.provider_fixture_id: f for f in batch.fixtures}

    def err(message: str, ref: str) -> None:
        found.append(Diagnostic(ERROR, "structural_failure", message, provider_reference=ref))

    for p in batch.players:
        if p.provider_club_id not in clubs:
            err(f"player {p.provider_player_id}: club {p.provider_club_id} not in teams", f"FPL:element:{p.provider_player_id}")
    for f in batch.fixtures:
        ref = f"FPL:fixture:{f.provider_fixture_id}"
        if f.home_provider_club_id not in clubs or f.away_provider_club_id not in clubs:
            err(f"fixture {f.provider_fixture_id}: club not in teams (D2.5)", ref)
        if f.home_provider_club_id == f.away_provider_club_id:
            err(f"fixture {f.provider_fixture_id}: home and away club are the same", ref)
        if f.gameweek_number is not None and f.gameweek_number not in gameweeks:
            err(f"fixture {f.provider_fixture_id}: gameweek {f.gameweek_number} not in events", ref)
    seen = set()
    for r in batch.match_rows:
        ref = f"FPL:element:{r.provider_player_id}:fixture:{r.provider_fixture_id}"
        if (r.provider_player_id, r.provider_fixture_id) in seen:
            err("duplicate history row for one player and fixture", ref)
        seen.add((r.provider_player_id, r.provider_fixture_id))
        f = fixtures.get(r.provider_fixture_id)
        if f is None:
            err(f"history fixture {r.provider_fixture_id} not in fixtures", ref)
            continue
        if r.gameweek_number != f.gameweek_number:
            err(f"history round {r.gameweek_number} differs from fixture gameweek {f.gameweek_number}", ref)
        other = f.away_provider_club_id if r.was_home else f.home_provider_club_id
        if r.opponent_provider_club_id != other:  # venue contract, RELATIONAL_SCHEMA 8.1
            err(f"opponent {r.opponent_provider_club_id} is not the fixture's other club {other}", ref)
        if (r.home_score, r.away_score) != (f.home_score, f.away_score):
            err(f"history score {r.home_score}-{r.away_score} differs from accepted result {f.home_score}-{f.away_score}", ref)
    return found


def additive(batch: CanonicalBatch) -> list[Diagnostic]:
    """6.4 (reject): for each player, the sum over match rows equals the bootstrap season total.
    Decimal statistics are summed exactly from the source text (R-4)."""
    found = []
    sums: dict[str, dict[str, int | Decimal]] = defaultdict(lambda: defaultdict(int))
    for r in batch.match_rows:
        for code, value in r.stats:
            sums[r.provider_player_id][code] += value
    for pid, totals in batch.season_totals:
        for code, total in totals:
            matched = sums[pid][code] if pid in sums else 0
            if matched != total:
                found.append(Diagnostic(ERROR, "additive_mismatch",
                                        f"player {pid}: {code} sums to {matched} over matches, bootstrap total {total}",
                                        provider_reference=f"FPL:element:{pid}", statistic_code=code,
                                        expected_value=float(total), observed_value=float(matched)))
    return found


def not_recorded_conflicts(conflicts: list[tuple]) -> list[Diagnostic]:
    """S-g: a non-zero past-season value where statistic_availability says 'not recorded'
    contradicts the provisional boundary; reject rather than drop data. The diagnostic names the
    player, season, statistic and supplied value (expected 0)."""
    return [Diagnostic(ERROR, "structural_failure",
                       f"player {pid}, season {season}: {code} = {value}, but {code} is not recorded for {season}"
                       " (statistic_availability, provisional)",
                       provider_reference=f"FPL:element:{pid}", statistic_code=code,
                       expected_value=0.0, observed_value=float(value), season_id=season)
            for pid, season, code, value in conflicts]


def consistency(batch: CanonicalBatch) -> list[Diagnostic]:
    """6.7–6.8 (warnings only): event-live vs history; element_code; kick-off times."""
    found = []
    history: dict[tuple[str, int], dict[str, int | Decimal]] = defaultdict(lambda: defaultdict(int))
    for r in batch.match_rows:
        for code, value in r.stats:
            history[(r.provider_player_id, r.gameweek_number)][code] += value
    for live in batch.live_rows:
        played = history.get((live.provider_player_id, live.gameweek_number))
        for code, value in live.stats:
            stored = played[code] if played else 0
            if stored != value:
                found.append(Diagnostic(WARNING, "event_live_difference",
                                        f"gameweek {live.gameweek_number}, player {live.provider_player_id}: {code} "
                                        f"event-live {value}, history {stored}",
                                        provider_reference=f"FPL:element:{live.provider_player_id}", statistic_code=code,
                                        expected_value=float(stored), observed_value=float(value)))
    codes = {p.provider_player_id: p.provider_player_code for p in batch.players}
    for row in batch.past_seasons:
        if row.element_code is not None and row.element_code != codes.get(row.provider_player_id):
            found.append(Diagnostic(WARNING, "consistency_difference",
                                    f"player {row.provider_player_id}: history_past {row.season_id} element_code "
                                    f"{row.element_code} differs from code {codes.get(row.provider_player_id)} (Unverified)",
                                    provider_reference=f"FPL:element:{row.provider_player_id}"))
    fixtures = {f.provider_fixture_id: f for f in batch.fixtures}
    for r in batch.match_rows:
        f = fixtures.get(r.provider_fixture_id)
        if f is not None and r.kickoff_utc != f.kickoff_utc:
            found.append(Diagnostic(WARNING, "consistency_difference",
                                    f"player {r.provider_player_id}, fixture {r.provider_fixture_id}: kick-off "
                                    f"{r.kickoff_utc} in history, {f.kickoff_utc} in fixtures",
                                    provider_reference=f"FPL:fixture:{r.provider_fixture_id}"))
    played = {(r.provider_player_id, r.provider_fixture_id): dict(r.stats) for r in batch.match_rows}
    for f in batch.fixtures:
        for code, pid, value in f.stat_entries:
            row = played.get((pid, f.provider_fixture_id))
            stored = None if row is None else row.get(code)
            if stored != value:
                found.append(Diagnostic(WARNING, "consistency_difference",
                                        f"fixture {f.provider_fixture_id}, player {pid}: fixtures.stats {code} {value}, "
                                        f"history {stored}", provider_reference=f"FPL:fixture:{f.provider_fixture_id}",
                                        statistic_code=code if row is not None and code in row else None))
    return found


def validate(batch: CanonicalBatch, conflicts: list[str]) -> list[Diagnostic]:
    """All record checks. Errors reject (the caller decides); warnings are recorded."""
    return identity(batch) + structure(batch) + additive(batch) + not_recorded_conflicts(conflicts) + consistency(batch)


