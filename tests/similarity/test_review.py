"""Similarity review tooling (backend.similarity.review) on synthetic data only (no FPL data)."""

from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

from backend.similarity import read_model, review
from backend.similarity.settings import STATUS, SimilaritySettings
from tests.similarity.test_similarity import db  # noqa: F401  (module-scoped synthetic database)

S = SimilaritySettings(min_minutes=150, validated_min_minutes=150, floor_min_minutes=100,
                       top_k={"GKP": 3, "DEF": 3, "MID": 3, "FWD": 3})


@pytest.fixture
def model(db):  # noqa: F811
    return read_model.load(db)


def _eligible(model, position, minutes=150):
    p = model.players
    return [int(i) for i in p.index[(p["position"] == position) & (p["minutes"] >= minutes)].sort_values()]


def test_roster_has_tiers_floor_and_leaves_out_previous_review_players(model):
    previous = set(_eligible(model, "MID")[:2])
    r = review.roster(model, S, previous)
    assert not set(r["player_id"]) & previous
    assert (r["minutes"] >= S.floor_min_minutes).all()
    assert set(r["tier"]) <= {"validated (900+)", "experimental (450-899)"}
    assert (r.loc[r["tier"] == "validated (900+)", "minutes"] >= S.validated_min_minutes).all()
    assert {"name", "club", "position", "xg_per90"} <= set(r.columns)


def test_sheet_has_blank_ratings_and_explanations_for_top_three_only(model):
    ids = _eligible(model, "MID")[:2] + _eligible(model, "DEF")[:1]
    s = review.sheet(model, S, ids, set())
    c, q = s["candidates"], s["queries"]
    assert len(q) == 3 and len(c) == 3 * 3
    assert (c["configuration_status"] == STATUS).all() and set(c["confidence"]) <= {"normal", "low"}
    assert (c["rating (useful/plausible/wrong/unsure)"] == "").all()
    expl = c["explanation (sensible/uninformative/misleading/unsure)"]
    assert (expl[c["rank"] <= 3] == "").all() and (expl[c["rank"] > 3] == "n/a").all()
    assert (q["confidence_label (right/wrong/unsure)"] == "").all()
    assert not (c["candidate_id"] == c["query_id"]).any()


def test_sheet_refuses_previous_review_duplicates_and_players_without_a_list(model):
    mid = _eligible(model, "MID")
    with pytest.raises(review.ReviewError, match="Phase 5.4"):
        review.sheet(model, S, mid[:2], {mid[0]})
    with pytest.raises(review.ReviewError, match="twice"):
        review.sheet(model, S, [mid[0], mid[0]], set())
    short = [int(i) for i in model.players.index[(model.players["position"] == "MID")
                                                & (model.players["minutes"].between(100, 149))]]
    if short:
        with pytest.raises(review.ReviewError, match="no list"):
            review.sheet(model, S, short[:1], set())


def test_diagnostics_report_evidence_for_every_position(model):
    d = review.diagnostics(model, S)
    summary, pairs, hubs, ov = d["summary"], d["pairs"], d["hubs"], d["overlap_900_vs_450"]
    assert set(summary["position"]) == {"GKP", "DEF", "MID", "FWD"}
    assert pairs["top_share"].between(0, 1).all()
    for pos, g in pairs.groupby("position"):        # each list member is counted once in the hubs
        assert hubs.loc[hubs["position"] == pos, "appears_in_lists"].sum() == len(g)
    assert ov["jaccard_900_vs_450"].between(0, 1).all()
    assert not {"verdict", "pass", "fail"} & {c.lower() for c in summary.columns}


def test_diagnostics_do_not_change_rankings(model):
    from backend.similarity.service import similar_players
    pid = _eligible(model, "MID")[0]
    before = [c.player_id for c in similar_players(model, pid, S).candidates]
    pairs = review.diagnostics(model, S)["pairs"]
    assert list(pairs.loc[pairs["query_id"] == pid].sort_values("rank")["candidate_id"]) == before


def test_cli_writes_locally_and_never_overwrites(db, tmp_path, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(review, "SimilaritySettings", lambda: S)
    monkeypatch.setattr(review, "previous_review_players", lambda: set())
    args = ["--database", str(db), "--out", str(tmp_path)]
    assert review.main(["roster", *args]) == 0
    assert (tmp_path / "dataset-1" / "roster.csv").exists()
    assert review.main(["roster", *args]) == 2          # exists: nothing overwritten
    m = read_model.load(db)
    ids = ",".join(str(i) for i in _eligible(m, "GKP")[:2])
    assert review.main(["sheet", "--players", ids, *args]) == 0
    assert pd.read_csv(tmp_path / "dataset-1" / "sheets" / "main-candidates.csv").shape[0] == 6
    assert review.main(["sheet", *args]) == 2           # --players required
    assert review.main(["diagnostics", *args]) == 0
    assert "Evidence only" in capsys.readouterr().out


def test_output_inside_the_repository_must_be_git_ignored(db):  # noqa: F811
    assert review.main(["roster", "--database", str(db), "--out", "backend/similarity/_review_probe"]) == 2
