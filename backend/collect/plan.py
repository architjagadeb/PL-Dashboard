"""Which player summaries and gameweek files must be fetched again, and which can be reused.

A pure function of the previous complete run and the fresh bootstrap-static and fixtures, so it is
tested without any network. A player's element-summary is fetched again when any of these holds
(the first reason found is recorded):

1. new player: he has no summary in the previous run;
2. previous copy not final: the previous file was not labelled final;
3. club changed: his club differs from the previous bootstrap;
4. season totals changed: any of the 26 statistics in bootstrap differs from the previous bootstrap,
   which catches new matches and FPL's later corrections;
5. club fixture changed: a fixture of his club is new or changed (kickoff, gameweek or score), which
   catches a match he did not play in (FPL still adds a 0-minute history row);
6. refresh: the previous file is older than ``max_age_days``, a safety net for any change the rules
   above miss (for example a correction to his past seasons).

Otherwise the previous file is reused: the new run's manifest points at it, so the run stays complete
and ingestible, and nothing is copied or overwritten.

An event/{gw}/live file is reused when the previous run holds it labelled final and the gameweek was
already final then; otherwise it is fetched. bootstrap-static and fixtures are always fetched.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass, field

from backend.transformations.canonical import STATISTICS
from backend.transformations.fpl_archive import parse_run_id

NEW, NOT_FINAL, CLUB, TOTALS, FIXTURE, REFRESH = (
    "new player", "previous copy not final", "club changed", "season totals changed",
    "club fixture changed", "refresh")


@dataclass
class Plan:
    fetch: dict[str, str] = field(default_factory=dict)    # player key -> reason
    reuse: dict[str, dict] = field(default_factory=dict)   # player key -> previous manifest entry
    live_fetch: list[int] = field(default_factory=list)
    live_reuse: dict[int, dict] = field(default_factory=dict)

    def reasons(self) -> dict[str, int]:
        return dict(Counter(self.fetch.values()))


def final_gameweeks(bootstrap: dict) -> list[int]:
    return sorted(e["id"] for e in bootstrap["events"] if e.get("finished") and e.get("data_checked"))


def _fixture_signature(f: dict) -> tuple:
    return (f.get("event"), f.get("kickoff_time"), f.get("team_h"), f.get("team_a"),
            f.get("team_h_score"), f.get("team_a_score"), f.get("finished"))


def changed_clubs(previous: list[dict], current: list[dict]) -> set[int]:
    before = {f["id"]: _fixture_signature(f) for f in previous}
    clubs = set()
    for f in current:
        if before.get(f["id"]) != _fixture_signature(f):
            clubs.update((f["team_h"], f["team_a"]))
    return clubs


def _retrieved_at(entry: dict) -> dt.datetime:
    return parse_run_id(entry["path"].rsplit("/", 1)[-1].removesuffix(".json.gz"))


def make_plan(previous_manifest: dict | None, previous_bootstrap: dict | None, previous_fixtures: list | None,
              bootstrap: dict, fixtures: list, now: dt.datetime, max_age_days: float = 7) -> Plan:
    plan = Plan()
    entries = (previous_manifest or {}).get("files", [])
    summaries = {e["key"]: e for e in entries if e["endpoint"] == "element-summary"}
    lives = {e["key"]: e for e in entries if e["endpoint"] == "event-live"}
    before = {str(e["id"]): e for e in (previous_bootstrap or {}).get("elements", [])}
    clubs = changed_clubs(previous_fixtures or [], fixtures)
    oldest = now - dt.timedelta(days=max_age_days)

    for element in bootstrap["elements"]:
        key = str(element["id"])
        entry, old = summaries.get(key), before.get(key)
        if entry is None or old is None:
            reason = NEW
        elif entry.get("data_finality") != "final":
            reason = NOT_FINAL
        elif old.get("team") != element.get("team"):
            reason = CLUB
        elif any(str(old.get(s)) != str(element.get(s)) for s in STATISTICS):
            reason = TOTALS
        elif element.get("team") in clubs:
            reason = FIXTURE
        elif _retrieved_at(entry) < oldest:
            reason = REFRESH
        else:
            plan.reuse[key] = entry
            continue
        plan.fetch[key] = reason

    was_final = set(final_gameweeks(previous_bootstrap)) if previous_bootstrap else set()
    for gw in final_gameweeks(bootstrap):
        entry = lives.get(str(gw))
        if entry is not None and entry.get("data_finality") == "final" and gw in was_final:
            plan.live_reuse[gw] = entry
        else:
            plan.live_fetch.append(gw)
    return plan
