"""Stage 7 read-only ML endpoints on synthetic data (BR-11): percentiles, forecast, the V1.1 extended
Similar endpoint and its options, and the artifact store's fallback to the previous artifact."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.api.insights import opt_in_minutes
from backend.insights import store
from backend.similarity import read_model
from tests.api.test_players import BASE
from tests.api.test_similar import S, patched
from tests.similarity.test_similarity import db  # noqa: F401

QUALITY_WORDS = ("top", "elite", "good", "best", "rank", "better", "worst", "poor")
SE = replace(S, min_minutes=160, validated_min_minutes=160)      # synthetic minutes are 120–180


@pytest.fixture(scope="module")
def model(db):  # noqa: F811
    return read_model.load(db)


def ids(model, position="MID", active=True):
    p = model.players
    keep = (p["position"] == position) & ((p["lifecycle_status"] == "active") == active)
    return [int(i) for i in sorted(p.index[keep])]


def artifact(model, *, dataset_version=1, created=None, extra_targets=False):
    mids = ids(model)
    a, b = mids[0], mids[1]
    created = created or datetime(2026, 12, 19, 6, 30, tzinfo=UTC)
    players = {str(a): {"minutes": {"value": 210.0, "low": 120.0, "high": 270.0},
                        "expected_goals": {"value": 0.21, "low": 0.05, "high": 0.48},
                        "expected_assists": {"value": 0.11, "low": 0.02, "high": 0.3},
                        "plays": [0.93, 0.9, 0.86]}}
    if extra_targets:
        players[str(a)]["tackles"] = {"value": 2.0, "low": 1.0, "high": 3.0}
    return {"schema": store.SCHEMA, "created_utc": created.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "dataset_version": dataset_version, "season_id": "2026/27", "data_gameweek": 2,
            "percentiles": {"model_version": "1.0", "method": "mid-rank", "min_minutes": 100, "small_pool": 20,
                            "positions": {"MID": {"pool_size": 12, "statistics": ["tackles"],
                                                  "withheld": {"red_cards": "fewer than 50% of the pool have any"}}},
                            "players": {str(a): [{"statistic": "tackles", "per90": 2.5, "percentile": 70.8,
                                                  "pool_size": 12, "lower": 8, "equal": 1,
                                                  "label": "2.50 tackles per 90: more than 8 of the 11 other "
                                                           "midfielders with 100+ minutes (percentile 71 in this "
                                                           "group). Small group (12 players): one place moves "
                                                           "the percentile by 8 points."}]}},
            "forecast": {"model_version": "1.0", "origin_gameweek": 2, "gameweeks": [3, 4, 5], "coverage": 0.8,
                         "targets": ["minutes", "expected_goals", "expected_assists"], "margins": {},
                         "calibration_rows": {}, "players": players}}, a, b


def client_with(db, tmp_path, *artifacts, settings=S):  # noqa: F811
    folder = tmp_path / "insights"
    for art in artifacts:
        store.write(folder, art)
    return TestClient(app_module.create_app(db, similarity_settings=settings, insights_dir=folder), base_url=BASE)


# --- percentiles -------------------------------------------------------------------------------

def test_percentiles_for_a_player_in_the_pool(db, model, tmp_path):  # noqa: F811
    art, a, _ = artifact(model)
    body = client_with(db, tmp_path, art).get(f"/api/v1/players/{a}/percentiles").json()
    assert body["status"] == "ok" and body["model"]["model_version"] == "1.0" and not body["model"]["stale"]
    item = body["items"][0]
    assert item["others"] == 11 and item["lower"] == 8 and item["equal"] == 0 and item["small_pool"]
    assert item["text"].startswith("2.50 tackles per 90: more than 8 of the 11 other midfielders")
    assert body["withheld"] == [{"metric_id": "red_cards", "label": "Red cards",
                                 "reason": "fewer than 50% of the pool have any"}]


def test_percentiles_say_why_a_player_is_not_in_the_pool(db, model, tmp_path):  # noqa: F811
    art, _, b = artifact(model)
    body = client_with(db, tmp_path, art).get(f"/api/v1/players/{b}/percentiles").json()
    assert body["status"] == "not_in_pool" and body["items"] == [] and "100+ minute pool" in body["reason"]


def test_without_any_artifact_the_endpoints_say_unavailable(db, model, tmp_path):  # noqa: F811
    c = client_with(db, tmp_path)
    a = ids(model)[0]
    for path in ("percentiles", "forecast"):
        r = c.get(f"/api/v1/players/{a}/{path}")
        assert r.status_code == 200 and r.json()["status"] == "unavailable" and r.json()["model"] is None


def test_unknown_player_is_404(db, tmp_path):  # noqa: F811
    c = client_with(db, tmp_path)
    for path in ("percentiles", "forecast", "similar/extended"):
        assert c.get(f"/api/v1/players/99999/{path}").json()["code"] == "player_not_found"


# --- forecast ----------------------------------------------------------------------------------

def test_forecast_has_ranges_gameweeks_chance_and_model_version(db, model, tmp_path):  # noqa: F811
    art, a, _ = artifact(model, extra_targets=True)
    body = client_with(db, tmp_path, art).get(f"/api/v1/players/{a}/forecast").json()
    assert body["status"] == "ok" and body["origin_gameweek"] == 2 and body["gameweeks"] == [3, 4, 5]
    assert body["minutes"] == {"value": 210.0, "low": 120.0, "high": 270.0} and body["coverage"] == 0.8
    assert [p["metric_id"] for p in body["per_90"]] == ["expected_goals", "expected_assists"]   # never tackles
    assert [p["gameweek"] for p in body["plays"]] == [3, 4, 5] and body["plays"][0]["probability"] == 0.93
    assert body["model"]["name"] == "forecast" and body["model"]["model_version"] == "1.0"


def test_no_forecast_for_players_who_left_or_have_no_history(db, model, tmp_path):  # noqa: F811
    art, _, b = artifact(model)
    c = client_with(db, tmp_path, art)
    assert c.get(f"/api/v1/players/{b}/forecast").json()["status"] == "not_forecast"
    gone = ids(model, active=False)
    if gone:
        body = c.get(f"/api/v1/players/{gone[0]}/forecast").json()
        assert body["status"] == "not_forecast" and "left the league" in body["reason"]


# --- fallback to the previous artifact ---------------------------------------------------------

def test_a_corrupt_newer_artifact_falls_back_to_the_previous_one(db, model, tmp_path):  # noqa: F811
    old, a, _ = artifact(model)
    c = client_with(db, tmp_path, old)
    (tmp_path / "insights" / store.file_name(2, datetime(2026, 12, 20, tzinfo=UTC))).write_text("{not json")
    newer, _, _ = artifact(model, created=datetime(2026, 12, 21, tzinfo=UTC))
    newer.pop("forecast")                                                    # missing a required key
    (tmp_path / "insights" / store.file_name(2, datetime(2026, 12, 21, tzinfo=UTC))).write_text(json.dumps(newer))
    body = c.get(f"/api/v1/players/{a}/forecast").json()
    assert body["status"] == "ok" and body["model"]["created_utc"].startswith("2026-12-19T06:30")


def test_an_artifact_from_an_older_dataset_is_served_and_marked_stale(db, model, tmp_path):  # noqa: F811
    created = datetime.now(UTC) - timedelta(days=3)
    old, a, _ = artifact(model, dataset_version=0, created=created)
    body = client_with(db, tmp_path, old).get(f"/api/v1/players/{a}/forecast").json()
    assert body["model"]["stale"] and 71 < body["model"]["age_hours"] < 73
    assert any(n["code"] == "insights_stale" and "3 days ago" in n["message"] for n in body["notices"])


def test_newest_valid_artifact_wins_and_old_ones_are_pruned(model, tmp_path):
    folder = tmp_path / "insights"
    for day in range(1, store.KEEP + 4):
        art, _, _ = artifact(model, created=datetime(2026, 12, day, tzinfo=UTC))
        store.write(folder, art)
    assert len(list(folder.glob("*.json"))) == store.KEEP and not list(folder.glob("*.tmp"))
    assert store.InsightStore(folder).current().body["created_utc"].startswith(f"2026-12-{store.KEEP + 3:02d}")


def test_no_quality_words_in_any_insight_text(db, model, tmp_path):  # noqa: F811
    art, a, b = artifact(model)
    c = client_with(db, tmp_path, art)
    text = " ".join(json.dumps(c.get(f"/api/v1/players/{p}/{path}").json())
                    for p in (a, b) for path in ("percentiles", "forecast")).lower()
    for word in QUALITY_WORDS:
        assert f" {word} " not in text and f'"{word}' not in text


# --- V1.1 extended Similar endpoint ------------------------------------------------------------

def test_opt_in_minutes_floor_and_cap():
    assert opt_in_minutes(15, 450, 900) == 450          # 405 → the floor
    assert opt_in_minutes(17, 450, 900) == 459
    assert opt_in_minutes(34, 450, 900) == 900          # 918 → the cap


def test_extended_lists_use_the_larger_pool_and_are_low_confidence(db, model, tmp_path):  # noqa: F811
    c = client_with(db, tmp_path, settings=SE)
    p = model.players
    short = [int(i) for i in p.index[(p["minutes"] < 160) & (p["minutes"] >= 54) & (p["position"] == "MID")]]
    assert short
    assert c.get(f"/api/v1/players/{short[0]}/similar").json()["status"] == "abstained"   # default: no list
    body = c.get(f"/api/v1/players/{short[0]}/similar/extended").json()
    assert body["status"] == "ok" and body["confidence"]["category"] == "low"
    assert body["pool"]["min_minutes"] == 54 and body["pool"]["validated_min_minutes"] == 160
    assert any("minimum minutes set to 54" in r for r in body["confidence"]["reasons"])
    assert body["meta"]["similarity_configuration_version"] == "experimental-b0-v1"
    long = [int(i) for i in p.index[(p["minutes"] >= 160) & (p["position"] == "MID")]]
    ext = c.get(f"/api/v1/players/{long[0]}/similar/extended").json()
    assert ext["confidence"]["category"] == "low"
    assert any(r["below_validated_minutes"] for r in ext["results"])


def test_extended_abstains_below_the_opt_in_threshold(db, model, monkeypatch):  # noqa: F811
    pid = ids(model)[0]

    def change(m):
        m.players.loc[pid, "minutes"] = 30
        return m
    c = patched(monkeypatch, db, change, settings=SE)
    body = c.get(f"/api/v1/players/{pid}/similar/extended").json()
    assert body["status"] == "abstained" and body["abstention_reason"]["code"] == "insufficient_reference_minutes"


def test_similar_options(db, tmp_path):  # noqa: F811
    body = client_with(db, tmp_path, settings=SE).get("/api/v1/similar/options").json()
    assert body["available"] and body["opt_in_min_minutes"] == 54 and body["default_min_minutes"] == 160
    assert body["description"].startswith("Adds players with 54+ minutes")
    capped = client_with(db, tmp_path, settings=replace(S, min_minutes=40, validated_min_minutes=40,
                                                        floor_min_minutes=10)).get("/api/v1/similar/options").json()
    assert not capped["available"] and capped["opt_in_min_minutes"] == 40


def test_server_default_settings_are_the_frozen_ones(db, tmp_path):  # noqa: F811
    body = TestClient(app_module.create_app(db, insights_dir=tmp_path), base_url=BASE).get("/api/v1/similar/options").json()
    assert body["default_min_minutes"] == 900 and body["floor_min_minutes"] == 450 and body["opt_in_min_minutes"] == 450
