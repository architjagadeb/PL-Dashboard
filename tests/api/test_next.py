"""GET /api/v1/players/{id}/next (fan mode) on synthetic data (no FPL data)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.api.data import Dataset, DataSource
from backend.similarity import read_model
from tests.api.test_insights import SE, ids
from tests.api.test_players import BASE
from tests.similarity.test_similarity import db  # noqa: F401

URL = "/api/v1/players/{}/next"


@pytest.fixture
def world(monkeypatch, db):  # noqa: F811
    """Every midfielder is 30 except the last four: 19, 20, 22 and no birth date."""
    m = read_model.load(db)
    mids = ids(m)
    p = m.players.copy()
    p["birth_date"] = "1990-01-01"
    for pid, born in zip(mids[-4:], ("2007-01-01", "2006-01-01", "2004-01-01", None)):
        p.at[pid, "birth_date"] = born
    m = replace(m, players=p)
    monkeypatch.setattr(DataSource, "current", lambda self: Dataset(m))
    settings = replace(SE, floor_min_minutes=100, min_minutes=100, validated_min_minutes=100)
    return TestClient(app_module.create_app(db, similarity_settings=settings), base_url=BASE), mids


def test_only_young_players_in_the_order_of_the_extended_list(world):
    client, mids = world
    body = client.get(URL.format(mids[0]), params={"age_max": 23}).json()
    everyone = client.get(f"/api/v1/players/{mids[0]}/similar/extended", params={"limit": 50}).json()["results"]
    order = {r["player"]["player_id"]: r["rank"] for r in everyone}
    got = [(i["player"]["player_id"], i["overall_rank"]) for i in body["items"]]
    assert got == sorted(((str(p), order[str(p)]) for p in mids[-4:-1]), key=lambda x: x[1])
    assert body["others"] == len(everyone) and body["young"] == 3 and body["unknown_age"] == 1
    assert all(i["close"] == (i["overall_rank"] <= body["others"] / 4) for i in body["items"])


def test_age_limit_and_younger_than_the_star(world):
    client, mids = world
    assert len(client.get(URL.format(mids[0]), params={"age_max": 20}).json()["items"]) == 2
    star = mids[-3]                                                      # 20: only the 19-year-old is younger
    assert [i["player"]["player_id"] for i in client.get(URL.format(star)).json()["items"]] == [str(mids[-4])]


def test_says_what_is_alike_and_what_differs(world):
    client, mids = world
    item = client.get(URL.format(mids[0])).json()["items"][0]
    rows = client.get(f"/api/v1/players/{mids[0]}/similar/extended", params={"limit": 50}).json()["results"]
    parts = next(r for r in rows if r["player"]["player_id"] == item["player"]["player_id"])["contributions"]
    assert item["differs_on"] == parts[0]["label"]                       # the largest share of the distance
    assert item["differs_higher"] == (parts[0]["candidate_value"]["value"] > parts[0]["query_value"]["value"])
    assert len(item["alike_on"]) == 3 and item["differs_on"] not in item["alike_on"]


def test_unknown_star_and_star_without_minutes(world, monkeypatch, db):  # noqa: F811
    client, mids = world
    assert client.get(URL.format("nope")).status_code == 404
    strict = TestClient(app_module.create_app(db), base_url=BASE)        # the real 450-minute floor
    body = strict.get(URL.format(mids[0])).json()
    assert body["status"] == "abstained" and "minutes" in body["reason"] and body["items"] == []
