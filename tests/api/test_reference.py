"""GET /api/v1/reference (API_DESIGN 5.2, V1 subset) on a synthetic database (no FPL data)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.api.schemas import ReferenceResponse
from tests.api.test_players import BASE, _digest, db  # noqa: F401  (module-scoped synthetic database)

URL = "/api/v1/reference"


def test_shape_clubs_positions_and_metrics(db):  # noqa: F811
    r = TestClient(create_app(db), base_url=BASE).get(URL)
    assert r.status_code == 200
    body = r.json()
    ReferenceResponse.model_validate(body)
    assert set(body) == {"meta", "clubs", "positions", "metrics"}
    assert [m["metric_id"] for m in body["metrics"]][::26] == ["minutes", "goals_minus_expected"]
    assert not body["metrics"][0]["per_90"] and body["metrics"][1]["per_90"]
    assert all(set(c) == {"club_id", "name", "short_name"} for c in body["clubs"])      # no provider fields
    assert body["positions"] == [{"code": "GKP", "label": "Goalkeeper"}, {"code": "DEF", "label": "Defender"},
                                 {"code": "MID", "label": "Midfielder"}, {"code": "FWD", "label": "Forward"}]
    assert body["meta"]["dataset_version"] == "1"


def test_clubs_are_this_seasons_clubs_sorted_by_name(db):  # noqa: F811
    c = TestClient(create_app(db), base_url=BASE)
    clubs = c.get(URL).json()["clubs"]
    assert [x["name"] for x in clubs] == ["Alpha", "Beta"] and [x["short_name"] for x in clubs] == ["ALP", "BET"]
    listed = {(p["club"]["club_id"], p["club"]["name"])
              for p in c.get("/api/v1/players", params={"include_inactive": True, "limit": 200}).json()["items"]}
    assert {(x["club_id"], x["name"]) for x in clubs} == listed                      # same IDs as the directory


def test_club_ids_work_as_directory_filters(db):  # noqa: F811
    c = TestClient(create_app(db), base_url=BASE)
    for club in c.get(URL).json()["clubs"]:
        items = c.get("/api/v1/players", params={"club": club["club_id"]}).json()["items"]
        assert items and all(i["club"]["club_id"] == club["club_id"] for i in items)
    for pos in c.get(URL).json()["positions"]:
        assert c.get("/api/v1/players", params={"position": pos["code"]}).status_code == 200


def test_no_dataset_is_503_and_host_is_checked(db, tmp_path):  # noqa: F811
    from backend.database.connection import connect
    from backend.database.migrate import migrate
    empty = tmp_path / "empty.sqlite"
    conn = connect(empty)
    migrate(conn)
    conn.close()
    assert TestClient(create_app(empty), base_url=BASE).get(URL).json()["code"] == "no_dataset"
    assert TestClient(create_app(db), base_url="http://attacker.example:8000").get(URL).status_code == 400


def test_reference_never_modifies_the_database(db):  # noqa: F811
    before = _digest(db)
    TestClient(create_app(db), base_url=BASE).get(URL)
    assert _digest(db) == before
