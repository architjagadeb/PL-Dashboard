"""Incremental capture: fetch only what changed, stay ingestible, never duplicate rows. Synthetic only."""

from __future__ import annotations

import copy
import datetime as dt
import json
import sqlite3

import pytest

from backend.collect import plan as P
from backend.collect.capture import capture, latest_complete_run
from backend.collect.http import Client, FetchError, Reply
from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from tests.ingestion.archive_builder import base_data, stats

from .fake_api import Clock, FakeAPI, client

START = dt.datetime(2026, 12, 20, 6, 0, tzinfo=dt.UTC)


@pytest.fixture
def env(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    db = tmp_path / "store.sqlite"
    c = connect(db)
    migrate(c)
    c.close()
    data = base_data()
    api, clock = FakeAPI(data), Clock(START)

    def run(**kwargs):
        api.calls.clear()
        return capture(archive, client(api, clock), now=clock.now, log=lambda *_: None, **kwargs)

    return archive, db, data, api, clock, run


def rows(db) -> int:
    with sqlite3.connect(db) as c:
        return c.execute("SELECT COUNT(*) FROM player_match").fetchone()[0]


def test_first_run_fetches_everything_and_ingests(env):
    archive, db, data, api, _, run = env
    r = run()
    assert r.status == "complete", r.message
    assert (r.fetched, r.reused, r.reasons) == (3, 0, {P.NEW: 3})
    assert r.live_fetched == [1, 2]
    assert ingest(archive, db, r.run_id).outcome == "succeeded"
    assert rows(db) == 6


def test_unchanged_rerun_fetches_no_summaries_and_adds_no_rows(env):
    archive, db, _, api, clock, run = env
    first = run()
    ingest(archive, db, first.run_id)
    clock.advance(days=1)
    second = run()
    assert second.status == "complete", second.message
    assert (second.fetched, second.reused, second.live_fetched) == (0, 3, [])
    assert api.summaries_called() == 0 and len(api.calls) == 2  # bootstrap-static and fixtures only
    manifest = latest_complete_run(archive, "2026-27")
    assert manifest["run_id"] == second.run_id
    assert all(e.get("reused_from") == first.run_id for e in manifest["files"]
               if e["endpoint"] in ("element-summary", "event-live"))
    result = ingest(archive, db, second.run_id)
    assert result.outcome == "succeeded" and result.counts["match_rows_new"] == 0
    assert rows(db) == 6


def test_new_final_gameweek_fetches_both_clubs_and_its_live_file(env):
    archive, db, data, api, clock, run = env
    ingest(archive, db, run().run_id)
    new = copy.deepcopy(data)
    new["events"][1]["is_current"] = False
    new["events"][2].update(finished=True, data_checked=True, is_current=True)
    new["fixtures"][2].update(team_h_score=0, team_a_score=0)
    for pid in new["players"]:
        new["history"].setdefault(pid, []).append((3, stats(minutes=90 if pid == 1 else 0, starts=int(pid == 1))))
    api.set(new)
    clock.advance(days=1)
    r = run()
    assert r.status == "complete", r.message
    assert r.fetched == 3 and r.live_fetched == [3]
    result = ingest(archive, db, r.run_id)
    assert result.outcome == "succeeded", result.message
    assert rows(db) == 9


def test_a_correction_refetches_only_that_player(env):
    archive, db, data, api, clock, run = env
    ingest(archive, db, run().run_id)
    corrected = copy.deepcopy(data)
    corrected["history"][2][0][1]["tackles"] = 3  # FPL corrects one match of player 2; his total changes too
    api.set(corrected)
    clock.advance(hours=12)
    r = run()
    assert r.reasons == {P.TOTALS: 1} and r.reused == 2
    # Ingestion treats final matches as fixed (I-1), so the correction is refused exactly as it would be
    # from an S1 capture; the collector's job is only to fetch it.
    result = ingest(archive, db, r.run_id)
    assert (result.outcome, result.failure_category) == ("failed", "changed_final_match")


def test_old_copies_are_refreshed(env):
    _, _, _, _, clock, run = env
    run()
    clock.advance(days=8)
    assert run(max_age_days=7).reasons == {P.REFRESH: 3}


def test_not_final_writes_nothing(env):
    archive, _, data, api, _, run = env
    live = copy.deepcopy(data)
    live["events"][1]["data_checked"] = False
    api.set(live)
    r = run()
    assert r.status == "not_final" and r.run_id is None
    assert not any(archive.rglob("*.json*"))


def test_a_failed_request_marks_the_run_incomplete(env):
    archive, db, _, api, _, run = env
    url = "https://fantasy.premierleague.com/api/element-summary/2/"
    api.fail[url] = [Reply(503, {}, b"")] * 3
    r = run()
    assert r.status == "incomplete" and "1 request(s) failed" in r.message
    assert latest_complete_run(archive, "2026-27") is None   # never used as the base for reuse
    assert ingest(archive, db, r.run_id).outcome == "failed"
    assert rows(db) == 0


def test_network_down_aborts_before_writing(env):
    archive, _, _, api, _, run = env
    api.fail["https://fantasy.premierleague.com/api/bootstrap-static/"] = [OSError("nodename nor servname")] * 3
    r = run()
    assert r.status == "aborted" and not any(archive.rglob("*.json*"))


def test_files_are_never_overwritten(env):
    archive, _, _, _, clock, run = env
    run()
    before = {p: p.read_bytes() for p in archive.rglob("*") if p.is_file()}
    clock.advance(days=1)
    run()
    after = {p: p.read_bytes() for p in archive.rglob("*") if p.is_file()}
    assert all(after[p] == b for p, b in before.items())
    assert len(after) > len(before)


# --- the HTTP client -------------------------------------------------------------------------------

def make(replies):
    calls = []

    def transport(url):
        calls.append(url)
        item = replies.pop(0)
        if isinstance(item, OSError):
            raise item
        return item
    clock = Clock(START)
    return Client(transport=transport, sleep=clock.sleep, clock=clock.monotonic), calls, clock


def test_retries_with_backoff_then_succeeds():
    c, calls, clock = make([OSError("dns"), Reply(503, {}, b""), Reply(200, {}, b"{}")])
    got = c.get("u")
    assert got.attempts == 3 and len(calls) == 3
    assert clock.slept == [3.0, 5.0]  # 1 s pacing plus 2 s, then plus 4 s backoff


def test_retry_after_is_honoured():
    c, _, clock = make([Reply(429, {"Retry-After": "30"}, b""), Reply(200, {}, b"{}")])
    c.get("u")
    assert clock.slept == [31.0]


def test_404_is_not_retried():
    c, calls, _ = make([Reply(404, {}, b"")])
    with pytest.raises(FetchError):
        c.get("u")
    assert len(calls) == 1


def test_requests_are_paced_one_per_second():
    c, _, clock = make([Reply(200, {}, b"{}")] * 3)
    for _ in range(3):
        c.get("u")
    assert clock.slept == [1.0, 1.0]


def test_plan_reasons_in_order():
    boot = {"events": [{"id": 1, "finished": True, "data_checked": True}],
            "elements": [{"id": 1, "team": 1, "minutes": 90}, {"id": 2, "team": 2, "minutes": 0}]}
    entry = lambda key, stamp="20261219T000000Z": {"endpoint": "element-summary", "key": key,  # noqa: E731
                                                  "data_finality": "final", "path": f"x/{stamp}.json.gz"}
    manifest = {"files": [entry("1"), entry("2")]}
    new = json.loads(json.dumps(boot))
    new["elements"][1]["team"] = 3
    new["elements"].append({"id": 3, "team": 1, "minutes": 0})
    plan = P.make_plan(manifest, boot, [], new, [], START)
    assert plan.fetch == {"2": P.CLUB, "3": P.NEW} and list(plan.reuse) == ["1"]
