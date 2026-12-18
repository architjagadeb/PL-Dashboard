"""GET /api/v1/players/{player_id}/similar (API_DESIGN 5.7) on synthetic data (no FPL data).

The synthetic players have 120–180 minutes, so the tests inject small-data settings (as the service tests
do). The server itself always uses the frozen default; test_server_uses_the_frozen_default checks that.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.api.data import Dataset, DataSource
from backend.api.schemas import SimilarResponse
from backend.similarity import read_model
from backend.similarity.service import similar_players
from backend.similarity.settings import SimilaritySettings
from tests.api.test_players import BASE, _digest
from tests.similarity.test_similarity import db  # noqa: F401  (module-scoped synthetic database)

S = SimilaritySettings(min_minutes=100, validated_min_minutes=100, floor_min_minutes=50,
                       top_k={"GKP": 3, "DEF": 3, "MID": 3, "FWD": 3})
URL = "/api/v1/players/{}/similar"


@pytest.fixture(scope="module")
def model(db):  # noqa: F811
    return read_model.load(db)


@pytest.fixture(scope="module")
def client(db):  # noqa: F811
    return TestClient(app_module.create_app(db, similarity_settings=S), base_url=BASE)


def eligible(model, position="MID"):
    p = model.players
    return [int(i) for i in p.index[(p["position"] == position) & (p["minutes"] >= S.min_minutes)].sort_values()]


def get(client, pid, **params):
    return client.get(URL.format(pid), params=params)


def notice_codes(body):
    return {n["code"] for n in body["notices"]}


def patched(monkeypatch, db, change, settings=S):  # noqa: F811
    """An app serving a modified COPY of the read model (the database is untouched)."""
    m = change(read_model.load(db))
    monkeypatch.setattr(DataSource, "current", lambda self: Dataset(m))
    return TestClient(app_module.create_app(db, similarity_settings=settings), base_url=BASE)


# --- ranked results ----------------------------------------------------------------------------

@pytest.mark.parametrize("position", ["GKP", "DEF", "MID", "FWD"])
def test_results_equal_the_frozen_service_exactly(client, model, position):
    for q in eligible(model, position):
        body = get(client, q).json()
        expected = similar_players(model, q, S)
        assert [int(r["player"]["player_id"]) for r in body["results"]] == [c.player_id for c in expected.candidates]
        assert [r["score"] for r in body["results"]] == [round(c.distance, 4) for c in expected.candidates]
        assert body["confidence"] == {"category": expected.confidence, "reasons": expected.reasons}


def test_response_schema_and_ranking_rules(client, model):
    q = eligible(model)[0]
    r = get(client, q)
    assert r.status_code == 200
    body = r.json()
    SimilarResponse.model_validate(body)
    assert body["status"] == "ok" and body["abstention_reason"] is None
    assert body["query_player"]["player_id"] == str(q)
    res = body["results"]
    assert [x["rank"] for x in res] == [1, 2, 3]                                   # default K for the position
    assert [x["score"] for x in res] == sorted(x["score"] for x in res)           # lower = closer, ranked
    assert all(x["player"]["position"] == "MID" for x in res)                    # same position group (AC-040)
    assert str(q) not in {x["player"]["player_id"] for x in res}                 # query excluded (AC-038)
    assert len({x["player"]["player_id"] for x in res}) == 3
    assert body["meta"]["similarity_configuration_version"] == S.name
    assert body["configuration_status"].startswith("EXPERIMENTAL")


def test_pool_describes_what_was_compared(client, model):
    body = get(client, eligible(model)[0]).json()
    pool = body["pool"]
    assert pool["position"] == "MID" and pool["min_minutes"] == 100 and pool["validated_min_minutes"] == 100
    assert pool["eligible_candidates"] == len(eligible(model)) - 1
    assert pool["features"] == list(S.features["MID"]) and pool["features_dropped"] == []
    assert pool["excluded_missing_data"] == 0 and pool["filters_applied"] == []


def test_contributions_explain_each_result(client, model):
    q = eligible(model)[0]
    body = get(client, q).json()
    p = model.players
    for x in body["results"]:
        cs = x["contributions"]
        assert {c["metric_id"] for c in cs} == set(body["pool"]["features"])
        assert sum(c["contribution"] for c in cs) == pytest.approx(1, abs=1e-3)   # shares of squared distance
        assert [c["contribution"] for c in cs] == sorted((c["contribution"] for c in cs), reverse=True)
        cid = int(x["player"]["player_id"])
        for c in cs:
            assert c["query_value"] == {"value": pytest.approx(p.at[q, c["metric_id"]], abs=1e-4), "state": "recorded"}
            assert c["candidate_value"]["value"] == pytest.approx(p.at[cid, c["metric_id"]], abs=1e-4)
            assert c["label"]
        assert isinstance(x["explanation"]["matches_on"], list) and isinstance(x["explanation"]["differs_on"], list)
        assert all("per 90" in t for t in x["explanation"]["matches_on"] + x["explanation"]["differs_on"])


def test_notices_always_state_the_limits(client, model):
    body = get(client, eligible(model)[0]).json()
    assert {"statistical_resemblance", "no_role_information", "experimental_configuration",
            "score_is_distance"} <= notice_codes(body)
    text = " ".join(n["message"] for n in body["notices"])
    assert "interchangeable" in text and "not a percentage or a probability" in text


def test_low_confidence_reasons_are_reported(client, model):
    body = get(client, eligible(model, "GKP")[0]).json()                         # GKP: unproven position
    assert body["confidence"]["category"] == "low"
    assert any("GKP similarity is unproven" in r for r in body["confidence"]["reasons"])


# --- limit -------------------------------------------------------------------------------------

def test_limit_changes_list_length_only(client, model):
    q = eligible(model)[0]
    three = get(client, q).json()["results"]
    two = get(client, q, limit=2).json()["results"]
    assert [x["player"]["player_id"] for x in two] == [x["player"]["player_id"] for x in three[:2]]
    capped = get(client, q, limit=50).json()
    assert len(capped["results"]) == len(eligible(model)) - 1                     # capped at the pool


@pytest.mark.parametrize("value", [0, -1, 51, "ten"])
def test_invalid_limit_is_a_validation_error(client, model, value):
    r = get(client, eligible(model)[0], limit=value)
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
    assert r.json()["errors"][0]["field"] == "limit"


# --- abstentions (insufficient data) -----------------------------------------------------------

def test_reference_below_minimum_minutes_abstains(db, model):  # noqa: F811
    q = eligible(model)[0]
    minutes = int(model.players.at[q, "minutes"])
    strict = replace(S, min_minutes=minutes + 1, validated_min_minutes=minutes + 1)
    body = get(TestClient(app_module.create_app(db, similarity_settings=strict), base_url=BASE), q).json()
    assert body["status"] == "abstained" and body["results"] == []
    assert body["abstention_reason"]["code"] == "insufficient_reference_minutes"
    assert f"{minutes} minutes" in body["abstention_reason"]["message"]
    assert body["confidence"] == {"category": None, "reasons": []}
    assert body["pool"]["eligible_candidates"] is None
    assert "statistical_resemblance" in notice_codes(body) and "score_is_distance" not in notice_codes(body)


def test_player_with_no_minutes_abstains(client):
    body = get(client, 3).json()                                                  # base player "Three": 0 minutes
    assert body["status"] == "abstained"
    assert body["abstention_reason"]["code"] == "insufficient_reference_minutes"
    assert body["query_player"]["lifecycle_status"] == "inactive"                 # inactive query allowed, marked


def test_reference_missing_a_feature_abstains(monkeypatch, db, model):  # noqa: F811
    q = eligible(model)[0]

    def change(m):
        p = m.players.copy()
        p.loc[q, "tackles"] = np.nan
        return replace(m, players=p)
    body = get(patched(monkeypatch, db, change), q).json()
    assert body["status"] == "abstained" and body["abstention_reason"]["code"] == "insufficient_features"
    assert "Tackles" in body["abstention_reason"]["message"]


def test_no_eligible_candidates_abstains(monkeypatch, db, model):  # noqa: F811
    q = eligible(model)[0]

    def change(m):                                    # every other midfielder drops below the minimum
        p = m.players.copy()
        others = (p["position"] == "MID") & (p.index != q)
        p.loc[others, "minutes"] = 60
        return replace(m, players=p)
    body = get(patched(monkeypatch, db, change), q).json()
    assert body["status"] == "abstained" and body["abstention_reason"]["code"] == "no_eligible_candidates"
    assert body["results"] == []


def test_unsupported_position_group_abstains(db, model):  # noqa: F811
    no_gkp = replace(S, features={k: v for k, v in S.features.items() if k != "GKP"})
    body = get(TestClient(app_module.create_app(db, similarity_settings=no_gkp), base_url=BASE),
               eligible(model, "GKP")[0]).json()
    assert body["status"] == "abstained" and body["abstention_reason"]["code"] == "unsupported_position_group"
    assert body["pool"] is None


# --- missing candidate data and inactive players -----------------------------------------------

def test_candidate_missing_a_feature_is_excluded_and_noted(monkeypatch, db, model):  # noqa: F811
    q, gap = eligible(model)[0], eligible(model)[1]

    def change(m):
        p = m.players.copy()
        p.loc[gap, "recoveries"] = np.nan
        return replace(m, players=p)
    body = get(patched(monkeypatch, db, change), q, limit=50).json()
    assert body["status"] == "ok" and body["pool"]["excluded_missing_data"] == 1
    assert str(gap) not in {x["player"]["player_id"] for x in body["results"]}   # never imputed as zero
    assert "candidates_missing_features" in notice_codes(body)


def test_inactive_candidates_are_kept_and_marked(monkeypatch, db, model):  # noqa: F811
    q = eligible(model)[0]
    first = similar_players(model, q, S).candidates[0].player_id

    def change(m):
        p = m.players.copy()
        p.loc[first, "lifecycle_status"] = "inactive"
        return replace(m, players=p)
    body = get(patched(monkeypatch, db, change), q).json()
    top = body["results"][0]
    assert top["player"]["player_id"] == str(first)                               # frozen ranking unchanged
    assert top["player"]["lifecycle_status"] == "inactive"
    assert "inactive_candidates" in notice_codes(body)


# --- invalid IDs, errors, local only, read only ------------------------------------------------

@pytest.mark.parametrize("player_id", ["999999", "abc", "-1", "0", "00" + "10", "+10", "1e3"])
def test_unknown_or_invalid_ids_are_404(client, player_id):
    r = client.get(URL.format(player_id))
    assert r.status_code == 404 and r.json()["code"] == "player_not_found"
    assert r.headers["content-type"].startswith("application/problem+json")


def test_no_dataset_is_503(tmp_path):
    from backend.database.connection import connect
    from backend.database.migrate import migrate
    empty = tmp_path / "empty.sqlite"
    c = connect(empty)
    migrate(c)
    c.close()
    r = TestClient(app_module.create_app(empty), base_url=BASE).get(URL.format(1))
    assert r.status_code == 503 and r.json()["code"] == "no_dataset"


def test_non_loopback_host_is_rejected(db):  # noqa: F811
    r = TestClient(app_module.create_app(db), base_url="http://attacker.example:8000").get(URL.format(10))
    assert r.status_code == 400


def test_server_uses_the_frozen_default(db, model):  # noqa: F811
    body = get(TestClient(app_module.create_app(db), base_url=BASE), eligible(model)[0]).json()
    assert body["meta"]["similarity_configuration_version"] == SimilaritySettings().name == "experimental-b0-v1"
    assert body["pool"]["min_minutes"] == 900                                     # synthetic players abstain
    assert body["abstention_reason"]["code"] == "insufficient_reference_minutes"


def test_requests_never_modify_the_database(db, client, model):  # noqa: F811
    before = _digest(db)
    for q in eligible(model) + [3, 999999]:
        get(client, q)
    assert _digest(db) == before
