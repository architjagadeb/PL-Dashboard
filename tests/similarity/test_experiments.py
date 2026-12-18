"""Experimental similarity variants (backend.similarity.experiments) on synthetic data only."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.similarity import experiments as ex
from backend.similarity import read_model
from backend.similarity.review import ReviewError
from backend.similarity.service import similar_players
from backend.similarity.settings import B0, SimilaritySettings
from tests.similarity.test_similarity import db  # noqa: F401  (module-scoped synthetic database)

S = SimilaritySettings(min_minutes=100, validated_min_minutes=100, floor_min_minutes=50,
                       top_k={"GKP": 3, "DEF": 3, "MID": 3, "FWD": 3})


@pytest.fixture
def model(db):  # noqa: F811
    return read_model.load(db)


def _mids(model):
    p = model.players
    return [int(i) for i in p.index[(p["position"] == "MID") & (p["minutes"] >= 100)].sort_values()]


def test_ablation_is_a_copy_and_leaves_the_baseline_unchanged(model):
    q = _mids(model)[0]
    before = [c.player_id for c in similar_players(model, q, S).candidates]
    v = ex.ablation_settings(S)
    assert all("goals_scored" not in fs and "assists" not in fs for fs in v.features.values())
    assert all("expected_goals" in v.features[p] for p in ("DEF", "MID", "FWD"))
    assert S.features == SimilaritySettings().features == B0 and "goals_scored" in B0["MID"]
    assert [c.player_id for c in similar_players(model, q, S).candidates] == before
    r = similar_players(model, q, v)
    assert "Goals scored" not in r.pool["features"] and r.settings["name"].startswith("experiment")


def test_compare_identical_settings_gives_full_overlap(model):
    c = ex.compare(model, S, S)
    assert (c["jaccard"] == 1).all() and c["same_top1"].all() and set(c["position"]) == {"GKP", "DEF", "MID", "FWD"}


def test_role_compatibility_and_hybrids():
    assert ex.compatible({"CB"}, {"CB"}) and not ex.compatible({"CB"}, {"FB"})
    assert ex.compatible({"FB"}, {"WB"}) and ex.compatible({"WB"}, {"FB"})
    assert not ex.compatible({"DM"}, {"AM"}) and ex.compatible({"DM", "CM"}, {"AM"})   # hybrid via CM
    assert not ex.compatible({"ST"}, {"WF"}) and ex.compatible({"ST"}, {"SS", "WF"})


def test_role_filter_keeps_baseline_order_skips_untagged_and_incompatible(model):
    mids = _mids(model)
    q = mids[0]
    full = [c.player_id for c in similar_players(model, q, S, k=10_000).candidates]
    tags = {q: {"DM"}}
    tags.update({pid: {"CM"} for pid in full[1::2]})       # every second candidate compatible
    tags[full[0]] = {"AM"}                                 # nearest is incompatible
    r = ex.role_filtered(model, q, S, tags)
    got = [c.player_id for c in r["candidates"]]
    assert got == [pid for pid in full if pid in tags and tags[pid] == {"CM"}][:S.top_k["MID"]]
    assert r["skipped_incompatible"] >= 1 and r["skipped_untagged"] >= 1
    assert ex.role_filtered(model, q, S, {})["status"] == "query not tagged"


def test_role_filter_reports_too_few_compatible(model):
    q = _mids(model)[0]
    full = [c.player_id for c in similar_players(model, q, S, k=10_000).candidates]
    r = ex.role_filtered(model, q, S, {q: {"DM"}, full[3]: {"DM"}})
    assert r["status"] == "only 1 compatible tagged candidates" and len(r["candidates"]) == 1


def test_role_tags_are_validated_against_position(model, tmp_path):
    q = _mids(model)[0]
    path = tmp_path / "tags.csv"
    pd.DataFrame([{"player_id": q, "name": "x", "primary_role": "CB", "secondary_role": ""}]).to_csv(path, index=False)
    with pytest.raises(ReviewError, match="not among"):
        ex.read_tags(path, model)
    pd.DataFrame([{"player_id": q, "name": "x", "primary_role": "DM", "secondary_role": "CM"},
                  {"player_id": _mids(model)[1], "name": "y", "primary_role": "", "secondary_role": ""}]).to_csv(path, index=False)
    assert ex.read_tags(path, model) == {q: {"DM", "CM"}}                # blank rows are untagged, not guessed


def test_role_template_has_blank_roles(model):
    t = ex.role_template(model, S, _mids(model)[:2], depth=3)
    assert (t["primary_role"] == "").all() and (t["position"] == "MID").all()
    assert (t["allowed_roles"] == "DM/CM/AM/WM").all()


def test_distance_thresholds_are_position_relative(model):
    d = ex.nearest_distances(model, S)
    t = ex.thresholds(d)
    assert list(t["position"]) == ["GKP", "DEF", "MID", "FWD"]
    for _, row in t.iterrows():
        g = d[d["position"] == row["position"]]
        assert row["flagged_at_p90"] == int((g["nearest"] > g["nearest"].quantile(0.9)).sum())
    assert d["nearest_pct_in_position"].between(0, 1).all()


def test_cli_distance_writes_locally(db, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ex, "SimilaritySettings", lambda: S)
    assert ex.main(["distance", "--database", str(db), "--out", str(tmp_path)]) == 0
    assert (tmp_path / "dataset-1" / "experiments" / "distance" / "thresholds.csv").exists()
    assert ex.main(["distance", "--database", str(db), "--out", str(tmp_path)]) == 2   # never overwritten
    assert ex.main(["roles", "--database", str(db), "--out", str(tmp_path)]) == 2      # --tags required
