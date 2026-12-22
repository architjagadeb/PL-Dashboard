"""GET /api/v1/players/{player_id} (API_DESIGN 5.4) on a synthetic database (no FPL data)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.api.data import Dataset, DataSource
from backend.api.schemas import ProfileResponse
from backend.similarity import read_model
from tests.api.test_players import BASE, _digest, db  # noqa: F401  (module-scoped synthetic database)

URL = "/api/v1/players"


@pytest.fixture(scope="module")
def client(db):  # noqa: F811
    return TestClient(app_module.create_app(db), base_url=BASE)


def ids(client):
    items = client.get(URL, params={"include_inactive": True}).json()["items"]
    return {i["display_name"]: i["player_id"] for i in items}


def stat(body, metric):
    return next(s for s in body["season_stats"] if s["metric_id"] == metric)


def codes(body):
    return {n["code"] for n in body["notices"]}


# --- valid players -----------------------------------------------------------------------------

def test_profile_matches_the_schema_and_the_directory_summary(client):
    pid = ids(client)["One"]
    r = client.get(f"{URL}/{pid}")
    assert r.status_code == 200
    body = r.json()
    ProfileResponse.model_validate(body)                                     # full response schema
    assert set(body) == {"meta", "player", "period", "appearances", "season_stats", "percentiles", "market",
                         "notices"}
    listed = next(i for i in client.get(URL, params={"q": "one"}).json()["items"] if i["player_id"] == pid)
    assert body["market"] == listed.pop("market") and listed.pop("stats") == []
    assert body["player"] == listed                                          # same PlayerSummary as the directory
    assert body["meta"]["dataset_version"] == "1"
    assert body["period"] == {"kind": "current_season", "season": "2026/27", "from_gameweek": 1, "to_gameweek": 2}


def test_season_totals_per_90_label_and_unit(client):
    body = client.get(f"{URL}/{ids(client)['Five']}").json()     # 135 minutes, 1 goal, 2 tackles
    assert body["appearances"] == {"value": 2, "state": "recorded"}
    assert stat(body, "minutes")["total"] == {"value": 135, "state": "recorded"}
    assert stat(body, "minutes")["per_90"] == {"value": None, "state": "undefined"}   # no per-90 of minutes
    g = stat(body, "goals_scored")
    assert g["label"] == "Goals scored" and g["unit"] == "count"
    assert g["total"] == {"value": 1, "state": "recorded"}
    assert g["per_90"] == {"value": pytest.approx(1 / 135 * 90, abs=1e-4), "state": "recorded"}   # AC-027
    assert stat(body, "tackles")["per_90"]["value"] == pytest.approx(2 / 135 * 90, abs=1e-4)
    a = stat(body, "assists")
    assert a["total"] == {"value": 0, "state": "recorded"} and a["per_90"] == {"value": 0, "state": "recorded"}
    metric_ids = [s["metric_id"] for s in body["season_stats"]]
    assert metric_ids[0] == "minutes" and len(metric_ids) == len(set(metric_ids))      # catalogue order, no repeats


def test_low_minutes_notice(client):
    body = client.get(f"{URL}/{ids(client)['Five']}").json()
    assert "low_minutes" in codes(body) and "percentiles_not_available" not in codes(body)
    assert body["percentiles"] == []


# --- missing data ------------------------------------------------------------------------------

def test_zero_minutes_gives_undefined_per_90_not_zero(client):
    body = client.get(f"{URL}/{ids(client)['Three']}").json()                # inactive, 0 minutes
    assert stat(body, "minutes")["total"] == {"value": 0, "state": "recorded"}
    assert all(s["per_90"] == {"value": None, "state": "undefined"} for s in body["season_stats"])   # AC-028
    assert body["appearances"] == {"value": 0, "state": "recorded"}
    assert {"no_minutes", "inactive_player"} <= codes(body) and "low_minutes" not in codes(body)
    assert body["player"]["lifecycle_status"] == "inactive"


def test_missing_birth_date_is_missing_not_zero(client):
    body = client.get(f"{URL}/{ids(client)['Two']}").json()
    assert body["player"]["age"] == {"value": None, "state": "missing"}


def _patched(monkeypatch, db, change):  # noqa: F811
    """An app whose data source serves a modified COPY of the read model (the database is untouched)."""
    model = change(read_model.load(db))
    monkeypatch.setattr(DataSource, "current", lambda self: Dataset(model))
    return TestClient(app_module.create_app(db), base_url=BASE), model


def test_missing_total_and_missing_minutes(monkeypatch, db, client):  # noqa: F811
    pid = int(ids(client)["Five"])

    def change(m):
        t = m.totals.copy()
        t.loc[pid, "tackles"] = np.nan
        return replace(m, totals=t)
    c, _ = _patched(monkeypatch, db, change)
    body = c.get(f"{URL}/{pid}").json()
    assert stat(body, "tackles")["total"] == {"value": None, "state": "missing"}      # AC-033: not 0
    assert stat(body, "tackles")["per_90"] == {"value": None, "state": "missing"}
    assert stat(body, "goals_scored")["total"]["state"] == "recorded"
    assert "missing_values" in codes(body)

    def no_minutes(m):
        t = m.totals.copy()
        t.loc[pid, "minutes"] = np.nan
        return replace(m, totals=t)
    c, _ = _patched(monkeypatch, db, no_minutes)
    body = c.get(f"{URL}/{pid}").json()
    assert stat(body, "minutes")["total"]["state"] == "missing"
    assert stat(body, "goals_scored")["per_90"] == {"value": None, "state": "undefined"}   # AC-029


def test_statistic_not_recorded_this_season(monkeypatch, db, client):  # noqa: F811
    pid = int(ids(client)["Five"])
    c, _ = _patched(monkeypatch, db, lambda m: replace(m, not_recorded=frozenset({"expected_goals"})))
    body = c.get(f"{URL}/{pid}").json()
    assert stat(body, "expected_goals")["total"] == {"value": None, "state": "not_recorded"}
    assert stat(body, "expected_goals")["per_90"] == {"value": None, "state": "not_recorded"}
    assert "not_recorded" in codes(body)


# --- invalid and unknown IDs -------------------------------------------------------------------

@pytest.mark.parametrize("player_id", ["999999", "abc", "-1", "0", "1e3", "١٢", "9" * 30, "x" * 64])
def test_unknown_or_invalid_ids_are_404_problem_details(client, player_id):
    r = client.get(f"{URL}/{player_id}")
    assert r.status_code == 404 and r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "player_not_found" and "meta" not in r.json()


def test_ids_are_matched_exactly(client):
    pid = ids(client)["One"]
    assert client.get(f"{URL}/{pid}").status_code == 200
    for variant in ("0" + pid, "+" + pid, pid + " ", pid + ".0"):
        assert client.get(f"{URL}/{variant}").json()["code"] == "player_not_found"


def test_overlong_id_is_a_validation_error(client):
    r = client.get(f"{URL}/{'1' * 65}")
    assert r.status_code == 422 and r.json()["errors"][0]["field"] == "player_id"


def test_no_dataset_is_503(tmp_path):
    from backend.database.connection import connect
    from backend.database.migrate import migrate
    empty = tmp_path / "empty.sqlite"
    c = connect(empty)
    migrate(c)
    c.close()
    r = TestClient(app_module.create_app(empty), base_url=BASE).get(f"{URL}/1")
    assert r.status_code == 503 and r.json()["code"] == "no_dataset"


# --- local only, read only ---------------------------------------------------------------------

def test_profile_requires_a_loopback_host(db):  # noqa: F811
    r = TestClient(app_module.create_app(db), base_url="http://attacker.example:8000").get(f"{URL}/1")
    assert r.status_code == 400


def test_profile_requests_never_modify_the_database(db, client):  # noqa: F811
    before = _digest(db)
    for pid in [*ids(client).values(), "abc", "999999"]:
        client.get(f"{URL}/{pid}")
    assert _digest(db) == before
