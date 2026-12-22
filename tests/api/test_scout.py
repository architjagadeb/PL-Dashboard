"""GET /players/{id}/gameweeks and GET /types on synthetic data (no FPL data)."""

from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.api.data import Dataset, DataSource
from backend.insights import store
from backend.similarity import read_model
from tests.api.test_insights import artifact, ids
from tests.api.test_players import BASE
from tests.similarity.test_similarity import db  # noqa: F401


@pytest.fixture(scope="module")
def model(db):  # noqa: F811
    return read_model.load(db)


def client(monkeypatch, model, db):  # noqa: F811
    monkeypatch.setattr(DataSource, "current", lambda self: Dataset(model))
    return TestClient(app_module.create_app(db), base_url=BASE)


def test_gameweeks_add_up_to_the_season_total(monkeypatch, model, db):  # noqa: F811
    c = client(monkeypatch, model, db)
    pid = ids(model)[0]
    body = c.get(f"/api/v1/players/{pid}/gameweeks").json()
    last = int(model.dataset["latest_final_gameweek_number"])
    assert [i["gameweek"] for i in body["items"]] == list(range(1, last + 1))
    for code in ("minutes", "tackles", "expected_goals"):
        assert sum(i["values"].get(code, 0) for i in body["items"]) == pytest.approx(model.totals.at[pid, code], abs=1e-3)
    played = [i for i in body["items"] if i["status"] == "played"]
    assert played and all(m["opponent"] and m["venue"] in ("home", "away") for i in played for m in i["matches"])
    mine = model.snapshot.matches[model.snapshot.matches["player_id"] == pid]
    assert [m["venue"] for i in body["items"] for m in i["matches"]] == list(mine["venue"])
    assert c.get("/api/v1/players/nope/gameweeks").status_code == 404


def test_missing_unused_and_absent_are_told_apart(monkeypatch, model, db):  # noqa: F811
    pid = ids(model)[0]
    m = model.snapshot.matches.copy()
    mine = m["player_id"] == pid
    first, second = sorted(m.loc[mine, "gameweek_number"].unique())[:2]
    m.loc[mine & (m["gameweek_number"] == first), "tackles"] = np.nan
    m.loc[mine & (m["gameweek_number"] == second), "minutes"] = 0
    changed = replace(model, snapshot=replace(model.snapshot, matches=m))
    items = client(monkeypatch, changed, db).get(f"/api/v1/players/{pid}/gameweeks").json()["items"]
    by = {i["gameweek"]: i for i in items}
    assert by[first]["values"]["tackles"] is None and by[first]["values"]["minutes"] > 0
    assert by[second]["status"] == "did_not_play" and by[second]["values"] == {}
    gone = replace(model, snapshot=replace(model.snapshot, matches=m[~mine]))
    items = client(monkeypatch, gone, db).get(f"/api/v1/players/{pid}/gameweeks").json()["items"]
    assert {i["status"] for i in items} == {"no_match"}


def test_types_ok_refused_and_not_built(monkeypatch, model, db, tmp_path):  # noqa: F811
    monkeypatch.setattr(app_module, "default_dir", lambda _: tmp_path)
    c = client(monkeypatch, model, db)
    assert c.get("/api/v1/types", params={"position": "MID"}).json()["status"] == "unavailable"
    body, a, _ = artifact(model)
    none = {"pool_size": 5, "statistics": [], "status": "not_offered", "reason": "Too few.", "checks": None, "types": [],
            "members": {}}
    ok = {**none, "status": "ok", "reason": None, "pool_per_90": {"tackles": 1.0}, "members": {str(a): [0.9, 0.1]},
          "checks": {"refit": 0.9, "halves": 0.5, "halves_players": 30, "min_refit": 0.6, "min_halves": 0.4},
          "types": [{"id": "A", "players": 3, "per_90": {"tackles": 2.0}, "difference": {"tackles": 1.1}}]}
    body["types"] = {"model_version": "1.0", "min_minutes": 450,
                     "positions": {"MID": ok, "DEF": none, "GKP": none, "FWD": none}}
    store.write(tmp_path, json.loads(json.dumps(body)))
    got = c.get("/api/v1/types", params={"position": "MID"}).json()
    assert got["status"] == "ok" and got["members"] == {str(a): [0.9, 0.1]}
    assert got["types"][0]["statistics"][0] == {"metric_id": "tackles", "label": "Tackles", "per_90": 2.0,
                                                "group_per_90": 1.0, "difference": 1.1}
    assert c.get("/api/v1/types", params={"position": "DEF"}).json()["reason"] == "Too few."
    assert c.get("/api/v1/types", params={"position": "XXX"}).status_code == 422
