"""GET /api/v1/lookup/players (API_DESIGN 5.5) on a synthetic database (no FPL data)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.api.app import LOOKUP_MAX, create_app
from backend.api.schemas import LookupResponse
from tests.api.test_players import BASE, _digest, db  # noqa: F401  (module-scoped synthetic database)

URL = "/api/v1/lookup/players"


@pytest.fixture(scope="module")
def client(db):  # noqa: F811
    return TestClient(create_app(db), base_url=BASE)


def ids_of(client, name: str) -> str:
    return client.get("/api/v1/players", params={"q": name}).json()["items"][0]["player_id"]


def test_returns_players_in_request_order_with_summaries(client):
    a, b = ids_of(client, "Two"), ids_of(client, "One")
    r = client.get(URL, params=[("player_id", a), ("player_id", b)])
    assert r.status_code == 200
    body = r.json()
    LookupResponse.model_validate(body)
    assert set(body) == {"meta", "found", "not_found"}
    assert [p["player_id"] for p in body["found"]] == [a, b]
    assert [p["display_name"] for p in body["found"]] == ["Two", "One"]
    assert body["not_found"] == []
    directory = {p["player_id"]: p for p in client.get("/api/v1/players", params={"limit": 200}).json()["items"]}
    assert body["found"][0] == {k: v for k, v in directory[a].items() if k not in ("market", "stats")}                       # the same summary as the directory


def test_unknown_ids_are_listed_not_an_error(client):
    a = ids_of(client, "One")
    r = client.get(URL, params=[("player_id", "999999"), ("player_id", a), ("player_id", "abc"), ("player_id", "0" + a)])
    assert r.status_code == 200
    assert [p["player_id"] for p in r.json()["found"]] == [a]
    assert r.json()["not_found"] == ["999999", "abc", "0" + a]   # exact IDs only (A-8)


def test_inactive_players_are_returned_marked(client):
    three = ids_of(client, "Three")
    found = client.get(URL, params={"player_id": three}).json()["found"]
    assert found[0]["lifecycle_status"] == "inactive"


def test_duplicates_are_returned_once(client):
    a = ids_of(client, "One")
    body = client.get(URL, params=[("player_id", a), ("player_id", a)]).json()
    assert [p["player_id"] for p in body["found"]] == [a] and body["not_found"] == []


@pytest.mark.parametrize("params", [
    [],                                                             # no IDs
    [("player_id", str(i)) for i in range(LOOKUP_MAX + 1)],        # too many
    [("player_id", "9" * 65)],                                      # ID too long
])
def test_invalid_requests_are_422_problem_details(client, params):
    r = client.get(URL, params=params)
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"
    assert r.headers["content-type"].startswith("application/problem+json")


def test_maximum_size_is_accepted(client):
    r = client.get(URL, params=[("player_id", str(i)) for i in range(LOOKUP_MAX)])
    assert r.status_code == 200


def test_no_dataset_is_503_and_host_is_checked(db, tmp_path):  # noqa: F811
    from backend.database.connection import connect
    from backend.database.migrate import migrate
    empty = tmp_path / "empty.sqlite"
    conn = connect(empty)
    migrate(conn)
    conn.close()
    assert TestClient(create_app(empty), base_url=BASE).get(URL, params={"player_id": "1"}).json()["code"] == "no_dataset"
    assert TestClient(create_app(db), base_url="http://attacker.example:8000").get(
        URL, params={"player_id": "1"}).status_code == 400


def test_lookup_never_modifies_the_database(db, client):  # noqa: F811
    before = _digest(db)
    client.get(URL, params={"player_id": ids_of(client, "One")})
    assert _digest(db) == before
