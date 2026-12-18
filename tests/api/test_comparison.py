"""POST /api/v1/comparison (API_DESIGN 5.9) on a synthetic database (no FPL data)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.api.data import Dataset, DataSource
from backend.api.schemas import ComparisonResponse
from backend.similarity import read_model
from tests.api.test_players import BASE, _digest, db  # noqa: F401  (module-scoped synthetic database)

URL = "/api/v1/comparison"
EVALUATIVE = {"winner", "best", "better", "rating", "rank", "ranking", "score", "similarity", "overall", "verdict"}


@pytest.fixture(scope="module")
def client(db):  # noqa: F811
    return TestClient(app_module.create_app(db), base_url=BASE)


@pytest.fixture(scope="module")
def ids(client):
    items = client.get("/api/v1/players", params={"include_inactive": True}).json()["items"]
    return {i["display_name"]: i["player_id"] for i in items}


def post(client, player_ids, **extra):
    return client.post(URL, json={"player_ids": player_ids, **extra})


def metric(body, code):
    return next(m for m in body["metrics"] if m["metric_id"] == code)


def codes(items):
    return {x["code"] for x in items}


def keys(obj):
    if isinstance(obj, dict):
        return set(obj) | {k for v in obj.values() for k in keys(v)}
    if isinstance(obj, list):
        return {k for v in obj for k in keys(v)}
    return set()


# --- side-by-side values -----------------------------------------------------------------------

def test_two_players_side_by_side_match_their_profiles(client, ids):
    a, b = ids["Five"], ids["Four"]
    r = post(client, [a, b])
    assert r.status_code == 200
    body = r.json()
    ComparisonResponse.model_validate(body)
    assert [p["player_id"] for p in body["players"]] == [a, b]
    for pid in (a, b):
        prof = client.get(f"/api/v1/players/{pid}").json()
        assert next(p for p in body["players"] if p["player_id"] == pid) == prof["player"]   # same summary
        assert body["period"] == prof["period"] and body["meta"] == prof["meta"]          # same season and data
        for s in prof["season_stats"]:
            v = next(v for v in metric(body, s["metric_id"])["values"] if v["player_id"] == pid)
            assert v["total"] == s["total"] and v["per_90"] == s["per_90"]                 # same values


def test_metrics_carry_labels_units_and_one_value_per_player_in_order(client, ids):
    order = [ids["Six"], ids["One"], ids["Two"], ids["Five"]]                          # four players
    body = post(client, order).json()
    assert [p["player_id"] for p in body["players"]] == order
    assert body["metrics"][0]["metric_id"] == "minutes" and len(body["metrics"]) == 26  # full catalogue default
    for m in body["metrics"]:
        assert m["label"] and m["unit"]
        assert [v["player_id"] for v in m["values"]] == order
    g = metric(body, "goals_scored")
    assert g["label"] == "Goals scored" and g["unit"] == "count"
    five = g["values"][3]
    assert five["total"] == {"value": 1, "state": "recorded"}
    assert five["per_90"]["value"] == pytest.approx(1 / 135 * 90, abs=1e-4)          # same formula (AC-066)


def test_requested_metrics_only_in_request_order_deduplicated(client, ids):
    body = post(client, [ids["One"], ids["Two"]], metric_ids=["tackles", "minutes", "tackles"]).json()
    assert [m["metric_id"] for m in body["metrics"]] == ["tackles", "minutes"]


def test_percentiles_are_unavailable_not_invented(client, ids):
    body = post(client, [ids["One"], ids["Two"]]).json()
    assert all(v["percentile"] == {"value": None, "state": "undefined"} for m in body["metrics"] for v in m["values"])
    assert "percentiles_not_available" in codes(body["notices"])


# --- descriptive, not evaluative ---------------------------------------------------------------

def test_response_is_descriptive_with_no_winner_rating_or_score(client, ids):
    body = post(client, [ids["One"], ids["Five"], ids["Six"]]).json()
    assert not keys(body) & EVALUATIVE
    assert set(body) == {"meta", "players", "period", "metrics", "comparability", "notices"}
    assert "descriptive_comparison" in codes(body["notices"])
    text = " ".join(n["message"] for n in body["notices"]).lower()
    assert "does not rate" in text


def test_player_order_follows_the_request_not_any_statistic(client, ids):
    a, b = ids["Five"], ids["Four"]
    assert [p["player_id"] for p in post(client, [a, b]).json()["players"]] == [a, b]
    assert [p["player_id"] for p in post(client, [b, a]).json()["players"]] == [b, a]


# --- missing and unrecorded values -------------------------------------------------------------

def _patched(monkeypatch, db, change):  # noqa: F811
    m = change(read_model.load(db))
    monkeypatch.setattr(DataSource, "current", lambda self: Dataset(m))
    return TestClient(app_module.create_app(db), base_url=BASE)


def test_missing_total_is_missing_not_zero(monkeypatch, db, ids):  # noqa: F811
    five = int(ids["Five"])

    def change(m):
        t = m.totals.copy()
        t.loc[five, "tackles"] = np.nan
        return replace(m, totals=t)
    body = post(_patched(monkeypatch, db, change), [ids["Five"], ids["Four"]]).json()
    v5, v4 = metric(body, "tackles")["values"]
    assert v5["total"] == {"value": None, "state": "missing"} and v5["per_90"] == {"value": None, "state": "missing"}
    assert v4["total"]["state"] == "recorded"
    notice = next(n for n in body["notices"] if n["code"] == "unavailable_values")
    assert "Tackles" in notice["message"] and "never as zero" in notice["message"]


def test_statistic_not_recorded_this_season(monkeypatch, db, ids):  # noqa: F811
    body = post(_patched(monkeypatch, db, lambda m: replace(m, not_recorded=frozenset({"expected_goals"}))),
                [ids["Five"], ids["Four"]]).json()
    assert all(v["total"] == {"value": None, "state": "not_recorded"} for v in metric(body, "expected_goals")["values"])
    assert "unavailable_values" in codes(body["notices"])


def test_zero_minutes_player_has_undefined_per_90_and_is_flagged(client, ids):
    body = post(client, [ids["Three"], ids["One"]]).json()                           # Three: 0 minutes, inactive
    three = [m["values"][0] for m in body["metrics"]]
    assert all(v["per_90"] == {"value": None, "state": "undefined"} for v in three)   # AC-067
    assert metric(body, "goals_scored")["values"][0]["total"] == {"value": 0, "state": "recorded"}   # a real zero
    flags = {f["code"]: f["player_ids"] for f in body["comparability"]}
    assert flags["no_minutes"] == [ids["Three"]] and flags["inactive_player"] == [ids["Three"]]
    assert body["players"][0]["lifecycle_status"] == "inactive"


# --- comparability flags -----------------------------------------------------------------------

def test_different_position_groups_and_low_minutes_are_flagged(client, ids):
    body = post(client, [ids["Zéro"], ids["Five"]]).json()                           # GKP and MID, low minutes
    flags = {f["code"]: f for f in body["comparability"]}
    assert set(flags["different_position_groups"]["player_ids"]) == {ids["Zéro"], ids["Five"]}
    assert "GKP" in flags["different_position_groups"]["message"]
    assert set(flags["low_minutes"]["player_ids"]) == {ids["Zéro"], ids["Five"]}


def test_same_position_group_is_not_flagged(client, ids):
    body = post(client, [ids["Two"], ids["Four"]]).json()                            # both DEF
    assert "different_position_groups" not in codes(body["comparability"])


# --- validation: duplicates, counts, unknown IDs and metrics -----------------------------------

def test_duplicates_are_removed_keeping_first_occurrence(client, ids):
    a, b = ids["One"], ids["Two"]
    body = post(client, [a, b, a]).json()
    assert [p["player_id"] for p in body["players"]] == [a, b]
    assert "duplicates_removed" in codes(body["notices"])
    assert "duplicates_removed" not in codes(post(client, [a, b]).json()["notices"])


@pytest.mark.parametrize("n_distinct,dupes", [(0, 0), (1, 0), (1, 1), (5, 0)])
def test_fewer_than_two_or_more_than_four_distinct_is_422(client, ids, n_distinct, dupes):
    pool = list(ids.values())
    player_ids = pool[:n_distinct] + pool[:1] * dupes
    r = post(client, player_ids)
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["errors"][0]["field"] == "player_ids"


def test_five_ids_with_a_duplicate_are_four_distinct_and_valid(client, ids):
    pool = list(ids.values())[:4]
    assert post(client, pool + pool[:1]).status_code == 200


def test_unknown_ids_are_404_listing_them(client, ids):
    r = post(client, [ids["One"], "999999", "abc", "0" + ids["One"]])
    assert r.status_code == 404 and r.json()["code"] == "player_not_found"
    assert r.json()["unknown_ids"] == ["999999", "abc", "0" + ids["One"]]          # exact opaque IDs only
    assert "meta" not in r.json()


def test_count_is_checked_before_existence(client):
    r = post(client, ["999999", "999999"])                                            # one distinct, unknown
    assert r.status_code == 422                                                       # validation order (5.9)


@pytest.mark.parametrize("body,field", [
    ({"player_ids": ["1", "2"], "metric_ids": ["nope"]}, "metric_ids"),
    ({"player_ids": ["1", "2"], "metric_ids": []}, "metric_ids"),
    ({"player_ids": ["1", "2"], "extra": True}, "extra"),
    ({}, "player_ids"),
    ({"player_ids": "1,2"}, "player_ids"),
    ({"player_ids": [1, 2]}, "player_ids"),
    ({"player_ids": ["1"] * 21}, "player_ids"),
    ({"player_ids": ["1", "x" * 65]}, "player_ids"),
])
def test_invalid_bodies_are_422(client, body, field):
    r = client.post(URL, json=body)
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
    assert r.json()["errors"][0]["field"] == field


def test_malformed_json_is_rejected(client):
    r = client.post(URL, content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 400 and r.json()["code"] == "bad_request"               # API_DESIGN 7


def test_get_is_not_allowed(client):
    assert client.get(URL).status_code == 405


# --- errors, local only, read only -------------------------------------------------------------

def test_no_dataset_is_503(tmp_path):
    from backend.database.connection import connect
    from backend.database.migrate import migrate
    empty = tmp_path / "empty.sqlite"
    c = connect(empty)
    migrate(c)
    c.close()
    r = post(TestClient(app_module.create_app(empty), base_url=BASE), ["1", "2"])
    assert r.status_code == 503 and r.json()["code"] == "no_dataset"


def test_non_loopback_host_is_rejected(db, ids):  # noqa: F811
    r = post(TestClient(app_module.create_app(db), base_url="http://attacker.example:8000"), [ids["One"], ids["Two"]])
    assert r.status_code == 400


def test_comparisons_never_modify_the_database(db, client, ids):  # noqa: F811
    before = _digest(db)
    pool = list(ids.values())
    for i in range(len(pool) - 1):
        post(client, pool[i:i + 2])
    post(client, pool[:4], metric_ids=["minutes"])
    post(client, ["999999", "1"])
    assert _digest(db) == before
