"""Product similarity service (backend.similarity) on synthetic data only (no FPL data)."""

from __future__ import annotations

import hashlib
from dataclasses import replace

import numpy as np
import pytest

from backend.similarity import read_model
from backend.similarity.__main__ import main
from backend.similarity.explain import explain
from backend.similarity.service import (EXCLUDED, LOW, NORMAL, RANKED, AmbiguousPlayer, PlayerNotFound, SettingsError,
                                        find_player, similar_players)
from backend.similarity.settings import STATUS, SimilaritySettings
from tests.similarity.test_similarity import db  # noqa: F401  (module-scoped synthetic database)

# Synthetic players have 120–180 minutes over two gameweeks; pools of ~13, so short lists.
S = SimilaritySettings(min_minutes=100, validated_min_minutes=100, floor_min_minutes=50,
                       top_k={"GKP": 3, "DEF": 3, "MID": 3, "FWD": 3})


@pytest.fixture
def model(db):  # noqa: F811
    m = read_model.load(db)
    return replace(m, players=m.players.copy())


def _mid(model, i=0):
    p = model.players
    return int(p[(p["position"] == "MID") & (p["minutes"] >= 100)].index.sort_values()[i])


def test_read_model_is_read_only_and_has_names_and_per90(db):  # noqa: F811
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    m = read_model.load(db)
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before
    p = m.players
    assert {"name", "club", "position", "minutes", "tackles"} <= set(p.columns)
    assert p["name"].notna().all() and p["club"].notna().all()
    played = p[p["minutes"] > 0]
    assert played["tackles"].notna().all()
    assert p.loc[p["minutes"] == 0, "tackles"].isna().all()  # undefined, never zero


def test_missing_database_is_not_created(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_model.load(tmp_path / "absent.sqlite")
    assert not (tmp_path / "absent.sqlite").exists()


def test_find_player_by_id_exact_partial_ambiguous_and_missing(model):
    pid = _mid(model)
    name = model.players.at[pid, "name"]
    assert find_player(model, pid) == pid
    assert find_player(model, str(pid)) == pid
    assert find_player(model, name.upper()) == pid           # exact display name, case-insensitive
    full = f"{model.players.at[pid, 'first_name']} {model.players.at[pid, 'last_name']}"
    assert find_player(model, full) == pid                    # exact full name
    with pytest.raises(AmbiguousPlayer):
        find_player(model, "P1")                              # P1x players: partial, several
    with pytest.raises(PlayerNotFound):
        find_player(model, "Nobody")
    with pytest.raises(PlayerNotFound):
        find_player(model, 999999)


def test_ranked_list_is_labelled_excludes_self_and_is_deterministic(model):
    pid = _mid(model)
    r = similar_players(model, pid, S)
    assert r.configuration_status == STATUS and "not formally approved" in STATUS
    assert r.outcome == RANKED and r.confidence == NORMAL and r.reasons == []
    ids = [c.player_id for c in r.candidates]
    assert pid not in ids and len(ids) == len(set(ids)) == S.top_k["MID"]
    d = [c.distance for c in r.candidates]
    assert d == sorted(d)
    assert ids == [c.player_id for c in similar_players(model, pid, S).candidates]
    for c in r.candidates:
        assert sum(c.contributions.values()) == pytest.approx(1.0)


def test_ranking_matches_an_independent_zscore_euclidean_computation(model):
    pid = _mid(model)
    p = model.players
    pool = p[(p["position"] == "MID") & (p["minutes"] >= 100)]
    feats = [f for f in S.features["MID"] if pool[f].std(ddof=0) > 0]
    z = (pool[feats] - pool[feats].mean()) / pool[feats].std(ddof=0)
    dist = np.sqrt(((z - z.loc[pid]) ** 2).sum(axis=1)).drop(pid)
    expected = list(dist.sort_values(kind="stable").index[:S.top_k["MID"]])
    r = similar_players(model, pid, S)
    assert [c.player_id for c in r.candidates] == expected
    assert [c.distance for c in r.candidates] == pytest.approx(list(dist.loc[expected]))


def test_reference_below_min_minutes_abstains_with_reason(model):
    pid = _mid(model)
    r = similar_players(model, pid, replace(S, min_minutes=10_000))
    assert r.outcome == EXCLUDED and r.confidence is None and not r.candidates
    assert "10000" in r.reasons[0]


def test_candidate_with_missing_value_is_excluded_and_listed_never_zero(model):
    pid, other = _mid(model, 0), _mid(model, 1)
    model.players.loc[other, "tackles"] = np.nan
    r = similar_players(model, pid, replace(S, top_k={**S.top_k, "MID": 50}))
    assert other not in [c.player_id for c in r.candidates]
    excluded = r.pool["excluded_missing_data"]
    assert [e["player_id"] for e in excluded] == [other] and excluded[0]["missing"] == ["Tackles"]


def test_reference_with_missing_value_abstains(model):
    pid = _mid(model)
    model.players.loc[pid, "recoveries"] = np.nan
    r = similar_players(model, pid, S)
    assert r.outcome == EXCLUDED and "Recoveries" in r.reasons[0] and not r.candidates


def test_feature_missing_for_whole_pool_is_dropped_not_used_to_exclude(model):
    pid = _mid(model)
    model.players.loc[model.players["position"] == "MID", "assists"] = np.nan
    r = similar_players(model, pid, S)
    assert r.outcome == RANKED and r.candidates
    assert r.confidence == LOW and any("compared on 6 of 7" in x for x in r.reasons)
    assert "Assists" in r.pool["features_dropped"] and "Assists" not in r.pool["features"]
    assert r.pool["excluded_missing_data"] == []


def test_gkp_and_fwd_are_low_confidence_with_reasons(model):
    p = model.players
    for pos in ("GKP", "FWD"):
        pid = int(p[(p["position"] == pos) & (p["minutes"] >= 100)].index[0])
        r = similar_players(model, pid, S)
        assert r.confidence == LOW and any("unproven" in x for x in r.reasons)


def test_small_pool_is_flagged(model):
    r = similar_players(model, _mid(model), replace(S, top_k={**S.top_k, "MID": 8}))
    assert r.confidence == LOW and any("small pool" in x for x in r.reasons)


def test_explanation_words_and_shares():
    feats = ["goals_scored", "tackles", "recoveries"]
    z_ref, z_cand = np.array([0.0, 0.0, 0.0]), np.array([0.1, 2.0, -0.8])
    terms = (z_cand - z_ref) ** 2
    ref = {"goals_scored": 0.2, "tackles": 1.0, "recoveries": 5.0}
    cand = {"goals_scored": 0.21, "tackles": 3.0, "recoveries": 4.0}
    matches, differs, shares = explain(terms, feats, z_ref, z_cand, ref, cand, {"goals_scored": "Goals scored"})
    assert matches[0].startswith("Goals scored per 90: 0.20 vs 0.21 (almost identical)")
    assert "much higher" in differs[0] and "tackles" in differs[0]
    assert "lower" in differs[1]
    assert sum(shares.values()) == pytest.approx(1.0) and max(shares, key=shares.get) == "tackles"


def test_cli_output_and_exit_codes(db, tmp_path, capsys, monkeypatch):  # noqa: F811
    monkeypatch.setattr("backend.similarity.__main__.SimilaritySettings", lambda: S)
    m = read_model.load(db)
    p = m.players
    pid = int(p[(p["position"] == "MID") & (p["minutes"] >= 100)].index[0])
    assert main([str(pid), "--database", str(db)]) == 0
    out = capsys.readouterr().out
    assert "EXPERIMENTAL" in out and "matches on:" in out and "Result confidence: NORMAL" in out
    assert out.startswith("Configuration status: EXPERIMENTAL")
    assert main(["P1", "--database", str(db)]) == 1
    assert main(["x", "--database", str(tmp_path / "absent.sqlite")]) == 2


def test_shared_zeros_are_shown_last_as_matches():
    feats = ["goals_scored", "tackles", "recoveries"]
    z_ref, z_cand = np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.3, 0.6])
    ref = {"goals_scored": 0.0, "tackles": 1.0, "recoveries": 5.0}
    cand = {"goals_scored": 0.0, "tackles": 1.2, "recoveries": 5.5}
    matches, _, _ = explain((z_cand - z_ref) ** 2, feats, z_ref, z_cand, ref, cand, {})
    assert matches[0].startswith("tackles") and matches[1].startswith("recoveries")


# --- confidence: separate from the configuration's experimental status; never changes the ranking ----

def _ids(r):
    return [c.player_id for c in r.candidates]


def test_threshold_below_validated_gives_low_confidence_with_reasons_and_same_ranking(model):
    pid = _mid(model)
    validated = replace(S, min_minutes=120, validated_min_minutes=120)
    lowered = replace(validated, validated_min_minutes=10_000)   # same pool, but threshold now unvalidated
    a, b = similar_players(model, pid, validated), similar_players(model, pid, lowered)
    assert a.confidence == NORMAL and b.confidence == LOW
    assert _ids(a) == _ids(b) and [c.distance for c in a.candidates] == [c.distance for c in b.candidates]
    assert b.configuration_status == a.configuration_status == STATUS
    assert any("only 10000+ was validated" in x for x in b.reasons)
    assert any("under the validated 10000" in x for x in b.reasons)
    assert all(c.below_validated_minutes for c in b.candidates)
    assert any(f"{len(b.candidates)} of {len(b.candidates)} candidates" in x for x in b.reasons)


def test_reference_between_floor_and_threshold_is_excluded_with_a_hint(model):
    pid = _mid(model)
    r = similar_players(model, pid, replace(S, min_minutes=10_000, floor_min_minutes=50))
    assert r.outcome == EXCLUDED and "a lower threshold (down to 50) gives a low-confidence list" in r.reasons[0]


def test_reference_below_floor_is_never_compared(model):
    pid = _mid(model)
    r = similar_players(model, pid, replace(S, min_minutes=10_000, floor_min_minutes=5_000))
    assert r.outcome == EXCLUDED and "under 5000 minutes are not compared" in r.reasons[0]


def test_threshold_below_floor_is_refused(model):
    with pytest.raises(SettingsError):
        similar_players(model, _mid(model), replace(S, min_minutes=40))
    with pytest.raises(SettingsError):
        similar_players(model, _mid(model), SimilaritySettings(min_minutes=449))


def test_default_settings_validated_900_floor_450():
    d = SimilaritySettings()
    assert (d.min_minutes, d.validated_min_minutes, d.floor_min_minutes) == (900, 900, 450)
