"""Phase 5.4 real-data workflow, exercised end to end on synthetic data (no FPL data): stage order,
approval gates, no overwriting, dataset/config pinning, tamper detection and the git-ignore guard."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

from analysis.eda.source import DatasetMismatch
from analysis.evaluation import forms, locks, workflow
from analysis.evaluation import frozen as F
from analysis.evaluation.__main__ import main
from tests.evaluation.test_machinery import EC
from tests.similarity.test_similarity import db  # noqa: F401

REPO = Path(__file__).resolve().parents[2]


def _screen_all(ws):
    while (form := workflow.screening_form(ws, EC)) is not None:
        f = forms.read_form(form)
        f["able_to_assess"] = "yes"
        f.to_csv(ws / "filled-screen.csv", index=False)
        workflow.screening_record(ws, EC, ws / "filled-screen.csv")


def _nominate(ws, fz):
    t = forms.read_form(workflow.nomination_form(ws, EC))
    t["familiarity"] = "well"
    refs = workflow._refs(ws)
    for ref in t["query_ref"].unique():
        q = refs[ref][0]
        pos = fz.people.set_index("player_id").at[q, "position"]
        code = forms.roster(fz, pos).query("player_id != @q")["roster_code"].iloc[0]
        i = t.index[t["query_ref"] == ref][0]
        t.loc[i, ["roster_code", "rationale", "confidence"]] = [code, "similar output", "high"]
    t.to_csv(ws / "filled-nominations.csv", index=False)
    return ws / "filled-nominations.csv"


def _rate(ws):
    p = forms.read_form(ws / "packet" / "packet.csv")
    p["rating"] = [str(i % 4) for i in range(len(p))]
    p.to_csv(ws / "filled-ratings.csv", index=False)
    return ws / "filled-ratings.csv"


def test_full_workflow_in_order_with_every_refusal(db, tmp_path):  # noqa: F811
    ws = tmp_path / "ws"
    with pytest.raises(locks.LockError):                              # nothing before the freeze
        workflow.screening_form(ws, EC)
    workflow.freeze(db, ws, EC)
    with pytest.raises(locks.LockError):
        workflow.freeze(db, ws, EC)                                   # a freeze is never replaced
    fz = F.read_checked(ws / "frozen", EC)
    with pytest.raises(locks.LockError):
        workflow.nomination_form(ws, EC)                              # no selection yet
    with pytest.raises(workflow.WorkflowError):
        workflow.select(ws, EC)                                       # screening incomplete
    _screen_all(ws)
    workflow.select(ws, EC)
    with pytest.raises(workflow.WorkflowError):
        workflow.select(ws, EC)                                       # never overwritten
    filled = _nominate(ws, fz)
    with pytest.raises(locks.LockError):
        workflow.packet(ws, EC)                                       # nominations not locked
    workflow.nominations_lock(ws, EC, filled)
    with pytest.raises(workflow.WorkflowError):
        workflow.nominations_lock(ws, EC, filled)
    with pytest.raises(workflow.WorkflowError):
        workflow.ratings_lock(ws, EC, filled)                         # no packet yet
    workflow.packet(ws, EC)
    with pytest.raises(locks.LockError):
        workflow.packet(ws, EC)
    with pytest.raises(locks.LockError):
        workflow.analyse(ws, EC)                                      # ratings not locked
    workflow.ratings_lock(ws, EC, _rate(ws))
    manifest = workflow.analyse(ws, EC)
    assert "Phase 5.4" in manifest["analysis"] and (ws / "results" / "tests.csv").exists()
    with pytest.raises(workflow.WorkflowError):
        workflow.analyse(ws, EC)
    chain = json.loads((ws / "packet" / "PACKET.json").read_text())["chain"]
    assert set(chain) == {"frozen_digest", "config_digest", "refs_lock", "nominations_lock"}


def test_dataset_and_configuration_are_pinned(db, tmp_path):  # noqa: F811
    with pytest.raises(DatasetMismatch):                              # not the current dataset
        workflow.freeze(db, tmp_path / "a", replace(EC, primary=replace(EC.primary, dataset_version=2)))
    ws = tmp_path / "b"
    workflow.freeze(db, ws, EC)
    with pytest.raises(DatasetMismatch):                              # frozen pool level differs
        workflow.screening_form(ws, replace(EC, level=150))
    with pytest.raises(workflow.WorkflowError):                       # any other configuration change
        workflow.screening_form(ws, replace(EC, seed=1))
    p = ws / "frozen" / "people.csv"
    p.write_text(p.read_text().replace(",", ";", 1))
    with pytest.raises(locks.LockError):                              # tampered frozen input
        workflow.screening_form(ws, EC)


def test_interrupted_freeze_is_not_silently_completed(db, tmp_path):  # noqa: F811
    (tmp_path / "ws" / "frozen").mkdir(parents=True)
    (tmp_path / "ws" / "frozen" / "pools.csv").write_text("partial")
    with pytest.raises(locks.LockError):
        workflow.freeze(db, tmp_path / "ws", EC)


def test_screening_decisions_are_final(db, tmp_path):  # noqa: F811
    ws = tmp_path / "ws"
    workflow.freeze(db, ws, EC)
    form = workflow.screening_form(ws, EC)
    with pytest.raises(workflow.WorkflowError):
        workflow.screening_form(ws, EC)                               # previous round not recorded
    f = forms.read_form(form)
    f["able_to_assess"] = "no"
    f.to_csv(tmp_path / "s.csv", index=False)
    workflow.screening_record(ws, EC, tmp_path / "s.csv")
    with pytest.raises(workflow.WorkflowError):
        workflow.screening_record(ws, EC, tmp_path / "s.csv")         # nothing pending
    nxt = forms.read_form(workflow.screening_form(ws, EC))
    decided = set(pd.read_csv(ws / "screening" / "decisions.csv")["player_id"])
    assert len(nxt) and not set(nxt["name"]) & set(F.read(ws / "frozen").people.set_index("player_id").loc[list(decided), "name"])


def test_review_material_is_refused_inside_the_repository_unless_git_ignored(tmp_path):
    with pytest.raises(workflow.WorkflowError):
        workflow.ensure_private(REPO / "tests" / "evaluation" / "not-ignored-workspace")
    assert not (REPO / "tests" / "evaluation" / "not-ignored-workspace").exists()
    workflow.ensure_private(REPO / "data" / "analysis" / "evaluation" / "dataset-3")   # git-ignored
    workflow.ensure_private(tmp_path / "outside")                                       # not in a repository


def test_default_workspace_is_git_ignored():
    import subprocess
    assert subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q",
                           "data/analysis/evaluation/dataset-3/frozen/people.csv"]).returncode == 0


def test_command_line_gate(tmp_path):
    ws = tmp_path / "ws"
    assert main(["packet", "--confirm", "freeze", "--workspace", str(ws)]) == 3       # wrong confirmation
    with pytest.raises(SystemExit):
        main(["freeze", "--workspace", str(ws)])                                       # no confirmation
    assert not ws.exists()


def test_a_recorded_screening_decision_cannot_be_changed_even_if_resubmitted(db, tmp_path, monkeypatch):  # noqa: F811
    ws = tmp_path / "ws"
    workflow.freeze(db, ws, EC)
    f = forms.read_form(workflow.screening_form(ws, EC))
    f["able_to_assess"] = "yes"
    f.to_csv(tmp_path / "s.csv", index=False)
    first = workflow.screening_record(ws, EC, tmp_path / "s.csv")
    workflow.screening_form(ws, EC)
    monkeypatch.setattr(forms, "parse_screening", lambda *a: {q: False for q in first})   # a forced flip
    with pytest.raises(workflow.WorkflowError):
        workflow.screening_record(ws, EC, tmp_path / "s.csv")


def test_filled_forms_inside_the_repository_must_be_git_ignored(db, tmp_path):  # noqa: F811
    ws = tmp_path / "ws"
    workflow.freeze(db, ws, EC)
    workflow.screening_form(ws, EC)
    with pytest.raises(workflow.WorkflowError):
        workflow.screening_record(ws, EC, REPO / "filled-screening.csv")   # never created: refused first
    assert not (REPO / "filled-screening.csv").exists()


def test_configuration_record_is_hash_locked(db, tmp_path):  # noqa: F811
    ws = tmp_path / "ws"
    workflow.freeze(db, ws, EC)
    rec = ws / "frozen" / workflow.CONFIG_RECORD
    original = rec.read_text()
    rec.write_text(original.replace('"frozen_at_utc"', '"frozen_at_utc" ', 1))   # any edit, even cosmetic
    with pytest.raises(locks.LockError):
        workflow.screening_form(ws, EC)
    rec.write_text(original)
    (ws / "frozen" / workflow.CONFIG_LOCK).unlink()                               # a missing lock is refused
    with pytest.raises(locks.LockError):
        workflow.screening_form(ws, EC)


def test_lock_config_retrofits_only_a_consistent_unlocked_freeze(db, tmp_path):  # noqa: F811
    ws = tmp_path / "ws"
    workflow.freeze(db, ws, EC)
    with pytest.raises(locks.LockError):
        workflow.lock_config(ws, EC)                                              # already locked
    (ws / "frozen" / workflow.CONFIG_LOCK).unlink()                               # as for a pre-lock freeze
    with pytest.raises(workflow.WorkflowError):
        workflow.lock_config(ws, replace(EC, seed=1))                             # another configuration
    before = {p.name: p.read_bytes() for p in (ws / "frozen").iterdir()}
    workflow.lock_config(ws, EC)
    after = {p.name: p.read_bytes() for p in (ws / "frozen").iterdir()}
    assert set(after) - set(before) == {workflow.CONFIG_LOCK} and all(after[k] == v for k, v in before.items())
    workflow.screening_form(ws, EC)                                               # the chain now verifies
