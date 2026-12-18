"""GET /api/v1/players (API_DESIGN 5.3) on a synthetic database (no FPL data)."""

from __future__ import annotations

import hashlib

import pytest
from fastapi.testclient import TestClient

from backend.api import __main__ as api_main
from backend.api.app import create_app, loopback_hosts
from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest
from tests.ingestion.archive_builder import base_data, stats, write_run

RUN = "20261216T154842Z"
URL = "/api/v1/players"
BASE = "http://localhost:8000"

# Extra synthetic players: (fpl id, first, last, web name, team, element_type)
EXTRA = [(20, "Émile", "Zéro", "Zéro", 2, 1), (21, "Dan", "Four", "Four", 1, 2), (22, "Eve", "Five", "Five", 2, 3),
         (23, "Fay", "Six", "Six", 1, 4), (24, "Gus", "Seven", "Seven", 2, 2), (25, "Hal", "Fourie", "Fourie", 2, 3)]


def _data():
    data = base_data()
    for pid, first, last, web, team, etype in EXTRA:
        data["players"][pid] = {"code": 5000 + pid, "first_name": first, "second_name": last, "web_name": web,
                                "team": team, "element_type": etype, "status": "a", "birth_date": "2000-06-30"}
        data["history"][pid] = [(1, stats(minutes=10 * pid, starts=1)), (2, stats(minutes=5))]
    # "Five": a goal and two tackles in 135 minutes, for per-90 checks
    data["history"][22] = [(1, stats(minutes=90, starts=1, goals_scored=1, tackles=2)), (2, stats(minutes=45))]
    return data


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("api")
    path = tmp / "store.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    write_run(tmp / "archive", RUN, _data())
    assert ingest(tmp / "archive", path, RUN, log_path=tmp / "log").outcome == "succeeded"
    return path


@pytest.fixture(scope="module")
def client(db):
    return TestClient(create_app(db), base_url=BASE)


def names(r):
    return [i["display_name"] for i in r.json()["items"]]


# --- response shape ----------------------------------------------------------------------------

def test_default_lists_active_players_by_name_with_meta(client):
    r = client.get(URL)
    assert r.status_code == 200
    j = r.json()
    assert names(r) == ["Five", "Four", "Fourie", "One", "Seven", "Six", "Two", "Zéro"]   # "Three" is inactive
    assert j["total"] == 8 and j["excluded_missing_count"] == 0 and j["empty_reason"] is None
    assert j["meta"]["dataset_version"] == "1" and j["meta"]["latest_final_gameweek"] == 2
    assert j["meta"]["data_as_of"].endswith("Z")


def test_player_summary_fields_and_stat_values(client):
    one = next(i for i in client.get(URL).json()["items"] if i["display_name"] == "One")
    assert one["first_name"] == "Ada" and one["last_name"] == "One" and one["position"] == "MID"
    assert one["club"]["name"] == "Alpha" and one["club"]["short_name"] == "ALP"
    assert isinstance(one["player_id"], str) and isinstance(one["club"]["club_id"], str)   # opaque strings
    assert one["minutes"] == {"value": 165, "state": "recorded"}
    assert one["age"]["state"] == "recorded" and one["age"]["value"] >= 28
    assert one["lifecycle_status"] == "active" and one["availability"] is None
    two = next(i for i in client.get(URL).json()["items"] if i["display_name"] == "Two")
    assert two["age"] == {"value": None, "state": "missing"}                                 # no birth date: not 0


# --- search ------------------------------------------------------------------------------------

def test_name_search_is_partial_and_case_insensitive(client):
    assert names(client.get(URL, params={"q": "FOUR"})) == ["Four", "Fourie"]
    assert names(client.get(URL, params={"q": "our"})) == ["Four", "Fourie"]


def test_name_search_ignores_accents_and_matches_first_and_full_names(client):
    assert names(client.get(URL, params={"q": "zero"})) == ["Zéro"]
    assert names(client.get(URL, params={"q": "émile"})) == ["Zéro"]
    assert names(client.get(URL, params={"q": "ada one"})) == ["One"]


def test_search_includes_inactive_players_marked(client):
    r = client.get(URL, params={"q": "three"})
    assert names(r) == ["Three"]
    assert r.json()["items"][0]["lifecycle_status"] == "inactive"
    assert r.json()["items"][0]["availability"] == "unavailable_to_league"


def test_include_inactive_adds_inactive_players(client):
    assert "Three" in names(client.get(URL, params={"include_inactive": True}))
    assert client.get(URL, params={"include_inactive": True}).json()["total"] == 9


# --- filters -----------------------------------------------------------------------------------

def test_position_filter_single_and_repeated(client):
    assert names(client.get(URL, params={"position": "DEF"})) == ["Four", "Seven", "Two"]
    r = client.get(URL, params=[("position", "GKP"), ("position", "FWD")])
    assert names(r) == ["Six", "Zéro"]
    assert {i["position"] for i in r.json()["items"]} == {"GKP", "FWD"}


def test_club_filter_single_and_repeated(client):
    items = client.get(URL).json()["items"]
    alpha = next(i["club"]["club_id"] for i in items if i["club"]["name"] == "Alpha")
    beta = next(i["club"]["club_id"] for i in items if i["club"]["name"] == "Beta")
    assert names(client.get(URL, params={"club": alpha})) == ["Four", "One", "Six"]
    assert client.get(URL, params=[("club", alpha), ("club", beta)]).json()["total"] == 8


def test_filters_and_search_combine_with_and(client):
    assert names(client.get(URL, params={"q": "f", "position": "MID"})) == ["Five", "Fourie"]
    items = client.get(URL).json()["items"]
    beta = next(i["club"]["club_id"] for i in items if i["club"]["name"] == "Beta")
    assert names(client.get(URL, params={"position": "DEF", "club": beta})) == ["Seven", "Two"]


# --- pagination --------------------------------------------------------------------------------

def test_pagination_pages_are_consistent(client):
    full = names(client.get(URL))
    pages = [client.get(URL, params={"limit": 3, "offset": o}) for o in (0, 3, 6)]
    assert [n for p in pages for n in names(p)] == full
    assert all(p.json()["total"] == 8 for p in pages)
    assert len(names(pages[-1])) == 2


def test_offset_past_the_end_is_an_explained_empty_page(client):
    r = client.get(URL, params={"offset": 50})
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 8
    assert r.json()["empty_reason"]["code"] == "offset_beyond_results"


# --- empty results and invalid parameters ------------------------------------------------------

def test_no_match_is_200_with_empty_reason(client):
    r = client.get(URL, params={"q": "nobody"})
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0
    assert r.json()["empty_reason"]["code"] == "no_players_match"
    assert client.get(URL, params={"club": 999}).json()["empty_reason"]["code"] == "no_players_match"


@pytest.mark.parametrize("params,field", [
    ({"position": "CB"}, "position"), ({"position": "def"}, "position"), ({"club": "alpha"}, "club"),
    ({"limit": 0}, "limit"), ({"limit": 201}, "limit"), ({"offset": -1}, "offset"), ({"limit": "ten"}, "limit"),
    ({"q": "x" * 101}, "q"), ({"include_inactive": "maybe"}, "include_inactive"),
])
def test_invalid_parameters_are_problem_details(client, params, field):
    r = client.get(URL, params=params)
    assert r.status_code == 422 and r.headers["content-type"].startswith("application/problem+json")
    j = r.json()
    assert j["code"] == "validation_error" and j["status"] == 422 and j["title"] == "Invalid request"
    assert {(e["location"], e["field"]) for e in j["errors"]} == {("query", field)}


def test_out_of_scope_parameters_are_not_applied(client):
    # age/minutes filters and sorting are not part of this step; unknown parameters are ignored, not guessed
    assert names(client.get(URL, params={"sort": "minutes", "age_min": 99})) == names(client.get(URL))


def test_unknown_path_is_problem_not_found(client):
    r = client.get("/api/v1/nothing")
    assert r.status_code == 404 and r.json()["code"] == "not_found"


# --- local only, read only ---------------------------------------------------------------------

def test_non_loopback_host_is_rejected(db):
    r = TestClient(create_app(db), base_url="http://attacker.example:8000").get(URL)
    assert r.status_code == 400 and r.json()["code"] == "bad_request"
    assert loopback_hosts(8000) == {"localhost:8000", "127.0.0.1:8000", "[::1]:8000"}


def test_cors_allows_only_the_configured_frontend(db):
    c = TestClient(create_app(db), base_url=BASE)
    ok = c.get(URL, headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-credentials" not in ok.headers
    assert "access-control-allow-origin" not in c.get(URL, headers={"Origin": "http://evil.example"}).headers


def test_server_binds_to_loopback_only(monkeypatch, db):
    seen = {}
    monkeypatch.setattr(api_main.uvicorn, "run", lambda app, **kw: seen.update(kw))
    api_main.main(["--database", str(db), "--port", "8123"])
    assert seen["host"] == "127.0.0.1" and seen["port"] == 8123


def test_requests_never_modify_the_database(db):
    before = _digest(db)
    c = TestClient(create_app(db), base_url=BASE)
    for params in ({}, {"q": "four"}, {"position": "DEF", "limit": 1, "offset": 1}, {"club": 1}, {"limit": 0}):
        c.get(URL, params=params)
    assert _digest(db) == before


def test_no_dataset_and_missing_store_are_503(tmp_path):
    empty = tmp_path / "empty.sqlite"
    c = connect(empty)
    migrate(c)
    c.close()
    r = TestClient(create_app(empty), base_url=BASE).get(URL)
    assert r.status_code == 503 and r.json()["code"] == "no_dataset" and "meta" not in r.json()
    r = TestClient(create_app(tmp_path / "absent.sqlite"), base_url=BASE).get(URL)
    assert r.status_code == 503 and r.json()["code"] == "store_unavailable"
    assert str(tmp_path) not in r.text                                   # no internal paths (AC-112)
    assert not (tmp_path / "absent.sqlite").exists()                     # never created
