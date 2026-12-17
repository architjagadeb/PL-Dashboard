"""Post-hoc sensitivity analyses (Stage 4: F7–F9) on synthetic data."""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
import pytest

from analysis.similarity import engine
from analysis.similarity.sensitivity import common
from analysis.similarity.sensitivity.__main__ import run
from analysis.similarity.sensitivity.config import SensitivityConfig
from analysis.similarity.sensitivity.robust import _robust_rows
from tests.similarity.test_similarity import CONFIG, db  # noqa: F401  (module-scoped fixture)

SC = SensitivityConfig(primary=CONFIG, tie_seeds=3)


# --- tie-breaking (F9) ---------------------------------------------------------------------------

TIED = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.0, -1.0], [3.0, 3.0]])  # 4 equidistant


def test_random_ties_are_seeded_and_vary_only_where_tied():
    w = np.ones(2)
    lists = {tuple(common.neighbours_random_ties(TIED, w, "euclidean", 2, np.random.default_rng(s))[0])
             for s in range(30)}
    assert len(lists) > 1                                        # different seeds choose different tied players
    a = common.neighbours_random_ties(TIED, w, "euclidean", 2, np.random.default_rng(5))
    b = common.neighbours_random_ties(TIED, w, "euclidean", 2, np.random.default_rng(5))
    assert (a == b).all()                                        # same seed, same lists
    x = np.random.default_rng(1).normal(size=(12, 3))            # no ties: identical to the primary
    for metric in ("euclidean", "manhattan", "cosine", "hybrid"):
        assert (common.neighbours_random_ties(x, np.ones(3), metric, 4, np.random.default_rng(0))
                == engine.neighbours(x, np.ones(3), metric, 4)).all()
    assert (engine.neighbours(TIED, w, "euclidean", 2)[0] == [1, 2]).all()  # primary still deterministic row order


def test_boundary_ties_counted():
    assert common.boundary_ties(TIED, np.ones(2), "euclidean", 2) >= 1      # query 0: candidates 1–4 tied at K
    x = np.random.default_rng(2).normal(size=(10, 3))
    assert common.boundary_ties(x, np.ones(3), "euclidean", 3) == 0


def test_average_rank_hybrid_matches_primary_without_ties_and_excludes_self():
    x = np.random.default_rng(3).normal(size=(15, 4))
    assert (common.neighbours_average_rank_hybrid(x, np.ones(4), 5) == engine.neighbours(x, np.ones(4), "hybrid", 5)).all()
    nb = common.neighbours_average_rank_hybrid(TIED, np.ones(2), 3)
    assert all(i not in row for i, row in enumerate(nb))


# --- robust scaling (F8) -------------------------------------------------------------------------

def test_small_iqr_dominance_flag_and_undefined_iqr():
    rng = np.random.default_rng(4)
    rates = pd.DataFrame({"wide": rng.normal(0, 1, 40), "wide2": rng.normal(0, 1, 40), "wide3": rng.normal(0, 1, 40),
                          "narrow": np.r_[np.zeros(30), rng.normal(0, 1, 10)] + rng.normal(0, 0.01, 40),
                          "flat": np.r_[np.zeros(35), np.ones(5)]})
    # (the flag needs > 2 defined features: with 2, "share > 2 × 1/2" can never hold)
    rows = {r["statistic"]: r for r in _robust_rows(rates, ["wide", "wide2", "wide3", "narrow", "flat"], SC, {})}
    assert rows["flat"]["defined"] is False                    # IQR = 0: undefined, not silently kept
    assert rows["narrow"]["iqr_to_sd"] < rows["wide"]["iqr_to_sd"]
    assert rows["narrow"]["dominates"] and not rows["wide"]["dominates"]


# --- end to end ----------------------------------------------------------------------------------

def test_sensitivity_run_is_deterministic_separate_and_consistent(db, tmp_path):  # noqa: F811
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    out_a, man_a = run(db, tmp_path / "a", SC)
    _, man_b = run(db, tmp_path / "b", SC)
    assert man_a["outputs_digest"] == man_b["outputs_digest"]
    assert "POST-HOC" in man_a["analysis"] and man_a["configuration"]["tie_seeds"] == 3
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before
    assert out_a["consistency_with_primary"]["identical"].all()   # re-applied rule reproduces the primary
    assert len(out_a["ties_rule_by_seed"]) == 4 * SC.tie_seeds
    text = "".join(p.read_text() for p in (tmp_path / "a" / "dataset-1").glob("*.csv"))
    assert "Syn" not in text


def test_ablation_removes_exactly_the_present_members(db, tmp_path):  # noqa: F811
    out, _ = run(db, tmp_path / "c", SC)
    cov = out["ablation_coverage"]
    assert set(cov["status"]) <= {"complete", "partial", "absent"}
    for r in cov.itertuples():
        present = r.present.split() if r.present else []
        members = dict(SC.groups)[r.group]
        assert set(present) <= set(members)
        assert r.status == ("absent" if not present else "partial" if len(present) < len(members) else "complete")
    lists = out["ablation_lists"]
    assert not lists.empty and lists["list_overlap"].between(0, 1).all()
    stab = out["ablation_stability"]
    assert ((stab["change_ci_low"] <= stab["change"] + 1e-12) & (stab["change"] <= stab["change_ci_high"] + 1e-12)).all()
    assert not set(stab["group"]) - {g for g, _ in SC.groups}
