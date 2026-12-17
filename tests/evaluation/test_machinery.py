"""Phase 5.4 evaluation machinery on synthetic data (no FPL data): frozen inputs, lists, query
selection, forms, locks, the blinded packet, unblinding and the analysis."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from analysis.eda.frames import POSITIONS
from analysis.eda.source import read_snapshot
from analysis.evaluation import analysis, forms, locks, queries, stats
from analysis.evaluation import frozen as F
from analysis.evaluation import lists as L
from analysis.evaluation.config import EvaluationConfig
from analysis.similarity.pools import Data
from tests.similarity.test_similarity import CONFIG, db  # noqa: F401

EC = EvaluationConfig(primary=CONFIG, level=90, bootstrap_resamples=200)


@pytest.fixture(scope="module")
def fz(db):  # noqa: F811
    return F.freeze_from_db(db, EC)


@pytest.fixture(scope="module")
def all_lists(fz):
    return L.build_all(fz, EC)


def _selection(fz):
    qm = queries.queues(fz, EC)
    selected, needed, _ = queries.resolve(qm, {q: True for v in qm.values() for q in v}, EC)
    assert not needed
    return selected, queries.refs(selected, queries.repeats(selected, EC), EC)


# --- frozen inputs -------------------------------------------------------------------------------

def test_frozen_round_trip_is_exact_and_tamper_evident(fz, tmp_path, all_lists):
    F.write(fz, tmp_path)
    back = F.read(tmp_path)
    assert back.dataset == fz.dataset
    pd.testing.assert_frame_equal(back.pools, fz.pools)              # floats survive the CSV round trip
    assert L.build_all(back, EC) == all_lists
    with pytest.raises(locks.LockError):
        F.write(fz, tmp_path)                                         # a freeze cannot be replaced
    (tmp_path / "pools.csv").write_text((tmp_path / "pools.csv").read_text().replace("1", "2", 1))
    with pytest.raises(locks.LockError):
        F.read(tmp_path)


# --- candidate lists -----------------------------------------------------------------------------

def test_lists_exclude_the_query_and_have_k_unique_members(fz, all_lists):
    for position in POSITIONS:
        n = len(fz.pool(position))
        for q, ls in all_lists[position].items():
            assert set(ls) == set(EC.lists)
            for members in ls.values():
                assert q not in members and len(members) == len(set(members)) == L.k_for(EC, position, n)


def test_lists_are_deterministic_and_match_the_phase53_path(db, fz, all_lists):  # noqa: F811
    assert L.build_all(fz, EC) == all_lists
    data = Data(read_snapshot(db, EC.primary), EC.primary)
    for position in POSITIONS:
        ref = L.via_phase53(data, EC, position)
        assert all(all_lists[position][q][fs] == ref[q][fs] for q in ref for fs in EC.sets)


def test_random_control_depends_on_seed_and_k_is_capped(fz):
    other = L.build_all(fz, replace(EC, seed=1))
    same = L.build_all(fz, EC)
    assert any(other["MID"][q]["RANDOM"] != same["MID"][q]["RANDOM"] for q in same["MID"])
    assert all(other["MID"][q]["B0"] == same["MID"][q]["B0"] for q in same["MID"])
    big = replace(EC, primary=replace(CONFIG, top_k=(("GKP", 50), ("DEF", 3), ("MID", 3), ("FWD", 3))))
    n = len(fz.pool("GKP"))
    assert all(len(v["B0"]) == n - 1 for v in L.build(fz, big, "GKP").values())


def test_union_counts_each_candidate_once():
    assert L.union({"B0": (3, 1), "B1": (1, 2), "ICT": (2, 3)}) == [1, 2, 3]


# --- query selection -----------------------------------------------------------------------------

def test_strata_split_at_median_minutes_and_selection_is_seeded(fz):
    qm = queries.queues(fz, EC)
    for position in POSITIONS:
        m = fz.pool(position)["minutes"]
        low, up = qm[(position, "lower")], qm[(position, "upper")]
        assert len(low) == len(m) // 2 and m.loc[low].max() <= m.loc[up].min()
    assert queries.queues(fz, EC) == qm
    selected, refs = _selection(fz)
    assert selected.groupby(["position", "stratum"]).size().eq(EC.queries_per_stratum).all()
    assert len(refs) == 4 * len(POSITIONS) + EC.repeat_queries
    rep = [q for q, r in refs.values() if r]
    assert len({fz.people.set_index("player_id").at[q, "position"] for q in rep}) == len(rep)


def test_screening_proceeds_in_order_with_replacements_and_fallback(fz):
    qm = queries.queues(fz, EC)
    sel, needed, _ = queries.resolve(qm, {}, EC)
    assert needed == [qm[(p, s)][0] for p in POSITIONS for s in queries.STRATA]   # first of each queue only
    gkp_low = qm[("GKP", "lower")]
    decisions = {q: True for v in qm.values() for q in v}
    decisions[gkp_low[0]] = False                                     # not assessable → next in queue
    sel, needed, log = queries.resolve(qm, decisions, EC)
    chosen = sel[(sel.position == "GKP") & (sel.stratum == "lower")]["player_id"].tolist()
    assert chosen == gkp_low[1:3] and (log["event"] == "not assessable: replaced").sum() == 1
    for q in gkp_low[:-1]:                                            # only one assessable lower player left
        decisions[q] = False
    sel, _, log = queries.resolve(qm, decisions, EC)
    assert sel[(sel.position == "GKP") & (sel.stratum == "lower")]["from_other_stratum"].sum() == 1
    assert (log["event"] == "filled from other stratum").sum() == 1
    for q in qm[("GKP", "lower")] + qm[("GKP", "upper")]:
        decisions[q] = False
    with pytest.raises(ValueError):
        queries.resolve(qm, decisions, EC)


def test_screening_form_round_trip(fz, tmp_path):
    qm = queries.queues(fz, EC)
    _, needed, _ = queries.resolve(qm, {}, EC)
    form = forms.screening_form(fz, needed)
    assert set(form.columns) == {"screen_no", "name", "club", "position", "able_to_assess"}
    form["able_to_assess"] = ["yes", "no"] * (len(form) // 2)
    form.to_csv(tmp_path / "s.csv", index=False)
    decisions = forms.parse_screening(forms.read_form(tmp_path / "s.csv"), fz, needed)
    assert sum(decisions.values()) == len(form) // 2
    form.loc[0, "name"] = "someone else"
    form.to_csv(tmp_path / "s.csv", index=False)
    with pytest.raises(forms.FormError):
        forms.parse_screening(forms.read_form(tmp_path / "s.csv"), fz, needed)


# --- expert nominations --------------------------------------------------------------------------

def _filled_nominations(fz, refs, tmp_path, mutate=None):
    t = forms.nomination_template(fz, refs, EC)
    t["familiarity"] = "well"
    for ref, (q, rep) in sorted(refs.items()):
        if rep:
            continue
        pos = fz.people.set_index("player_id").at[q, "position"]
        r = forms.roster(fz, pos)
        others = r[r["player_id"] != q]["roster_code"].tolist()
        idx = t.index[t["query_ref"] == ref]
        t.loc[idx[0], ["roster_code", "rationale", "confidence"]] = [others[0], "similar output", "high"]
        t.loc[idx[1], ["roster_code", "rationale", "confidence"]] = [others[1], "similar role", "low"]
        t.loc[idx[2], ["out_of_pool_name", "rationale", "confidence"]] = ["Not A Player", "from memory", "medium"]
    if mutate:
        mutate(t, refs)
    path = tmp_path / "nominations.csv"
    t.to_csv(path, index=False)
    return path


def test_nominations_validate_and_reject_invalid_entries(fz, tmp_path):
    _, refs = _selection(fz)
    noms, fam = forms.validate_nominations(forms.read_form(_filled_nominations(fz, refs, tmp_path)), fz, refs, EC)
    assert len(fam) == 16 and len(noms) == 48 and noms["nominee_id"].notna().sum() == 32
    first = sorted(r for r, (_, rep) in refs.items() if not rep)[0]
    q = refs[first][0]
    pos = fz.people.set_index("player_id").at[q, "position"]
    self_code = forms.roster(fz, pos).set_index("player_id").at[q, "roster_code"]

    def bad(edit):
        path = _filled_nominations(fz, refs, tmp_path, edit)
        with pytest.raises(forms.FormError):
            forms.validate_nominations(forms.read_form(path), fz, refs, EC)

    i = lambda t: t.index[t["query_ref"] == first]  # noqa: E731
    bad(lambda t, r: t.__setitem__("roster_code", t["roster_code"].where(t.index != i(t)[0], self_code)))  # self
    bad(lambda t, r: t.loc.__setitem__((i(t)[1], "roster_code"), t.at[i(t)[0], "roster_code"]))           # duplicate
    bad(lambda t, r: t.loc.__setitem__((i(t)[0], "out_of_pool_name"), "also a name"))                    # both
    bad(lambda t, r: t.loc.__setitem__((i(t)[0], "roster_code"), "XXX-999"))                            # not in roster
    bad(lambda t, r: t.loc.__setitem__((i(t)[0], "rationale"), ""))                                     # no rationale
    bad(lambda t, r: t.loc.__setitem__((i(t)[0], "confidence"), "certain"))                             # bad confidence
    bad(lambda t, r: t.loc.__setitem__((i(t)[0], "familiarity"), "somewhat"))                           # two values
    bad(lambda t, r: t.loc.__setitem__((i(t)[0], "query_name"), "edited"))                              # fixed column


def test_fewer_or_no_nominations_are_allowed(fz, tmp_path):
    _, refs = _selection(fz)
    first = sorted(r for r, (_, rep) in refs.items() if not rep)[0]

    def none_for_first(t, r):
        idx = t.index[t["query_ref"] == first]
        t.loc[idx, ["roster_code", "out_of_pool_name", "rationale", "confidence"]] = ""
        t.loc[idx, "familiarity"] = "not_enough"
    noms, fam = forms.validate_nominations(forms.read_form(_filled_nominations(fz, refs, tmp_path, none_for_first)),
                                           fz, refs, EC)
    assert (noms["query_ref"] == first).sum() == 0
    assert fam.set_index("query_ref").at[first, "familiarity"] == "not_enough"


# --- locks and the blinded packet ----------------------------------------------------------------

def test_packet_requires_locked_unchanged_nominations(fz, tmp_path):
    _, refs = _selection(fz)
    path = _filled_nominations(fz, refs, tmp_path)
    with pytest.raises(locks.LockError):                              # not locked yet
        forms.issue_packet(tmp_path / "packet", fz, EC, refs, path, tmp_path / "nominations.lock")
    locks.lock(path, tmp_path / "nominations.lock", purpose="expert nominations")
    with pytest.raises(locks.LockError):
        locks.lock(path, tmp_path / "nominations.lock", purpose="again")      # a lock is final
    path.write_text(path.read_text() + "\n")                          # edited after the lock
    with pytest.raises(locks.LockError):
        forms.issue_packet(tmp_path / "packet", fz, EC, refs, path, tmp_path / "nominations.lock")


def test_packet_is_blind_deduplicated_and_rebuildable(fz, all_lists, tmp_path):
    _, refs = _selection(fz)
    path = _filled_nominations(fz, refs, tmp_path)
    locks.lock(path, tmp_path / "nominations.lock", purpose="expert nominations")
    display = forms.issue_packet(tmp_path / "packet", fz, EC, refs, path, tmp_path / "nominations.lock")
    assert list(display.columns) == forms.PACKET_COLUMNS              # names only: no keys, ranks or labels
    text = (tmp_path / "packet" / "packet.csv").read_text()
    assert not any(label in text for label in ("B0", "B1", "B2", "B3", "ICT", "RANDOM"))
    with pytest.raises(locks.LockError):
        forms.issue_packet(tmp_path / "packet", fz, EC, refs, path, tmp_path / "nominations.lock")
    keyed, _ = forms.rebuild_for_unblinding(tmp_path / "packet", fz, EC, refs)
    for ref, (q, rep) in refs.items():
        rows = keyed[keyed["query_ref"] == ref]
        pos = fz.people.set_index("player_id").at[q, "position"]
        assert sorted(rows["candidate_id"]) == L.union(all_lists[pos][q])   # each unique candidate once
        assert q not in set(rows["candidate_id"])
    assert keyed["repeat"].sum() > 0 and keyed["item"].tolist() == list(range(1, len(keyed) + 1))
    (tmp_path / "packet" / "packet.csv").write_text(text.replace("\n", "\n", 1) + "x")
    with pytest.raises(locks.LockError):
        forms.rebuild_for_unblinding(tmp_path / "packet", fz, EC, refs)


def test_rating_validation(fz, all_lists):
    _, refs = _selection(fz)
    display, _ = forms.build_packet(fz, all_lists, refs, EC)
    issued = display.astype(str)
    filled = issued.copy()
    filled["rating"] = "2"
    filled.loc[0, ["rating", "unknown"]] = ["", "y"]
    out = forms.validate_ratings(filled, issued)
    assert out["unknown"].sum() == 1 and np.isnan(out.loc[0, "rating"]) and (out["rating"].dropna() == 2).all()
    for col, value in (("rating", "5"), ("unknown", "maybe"), ("candidate_name", "edited")):
        f = filled.copy()
        f.loc[1, col] = value
        with pytest.raises(forms.FormError):
            forms.validate_ratings(f, issued)
    f = filled.copy()
    f.loc[1, "rating"] = ""
    with pytest.raises(forms.FormError):                              # neither rated nor unknown
        forms.validate_ratings(f, issued)


# --- end to end with a simulated reviewer -------------------------------------------------------

def _review(fz, all_lists, tmp_path, rate):
    _, refs = _selection(fz)
    npath = _filled_nominations(fz, refs, tmp_path)
    locks.lock(npath, tmp_path / "nominations.lock", purpose="expert nominations")
    display = forms.issue_packet(tmp_path / "packet", fz, EC, refs, npath, tmp_path / "nominations.lock")
    _, keyed = forms.build_packet(fz, all_lists, refs, EC)            # the simulated reviewer's knowledge only
    filled = display.astype(str)
    filled["rating"] = [rate(r) for r in keyed.itertuples()]
    filled.to_csv(tmp_path / "ratings.csv", index=False)
    locks.lock(tmp_path / "ratings.csv", tmp_path / "ratings.lock", purpose="ratings")
    keyed, lists_, rated = analysis.unblind(tmp_path / "packet", fz, EC, refs,
                                            (npath, tmp_path / "nominations.lock"),
                                            (tmp_path / "ratings.csv", tmp_path / "ratings.lock"))
    noms, fam = forms.validate_nominations(forms.read_form(npath), fz, refs, EC)
    return analysis.run(keyed, rated, lists_, noms, fam, fz, EC), keyed, rated, lists_, noms


def test_end_to_end_scores_and_tests(fz, all_lists, tmp_path):
    def rate(r):                                                      # favours B0 members, deterministic
        pos_lists = all_lists[r.position][r.query_id]
        return "3" if r.candidate_id in pos_lists["B0"] else "0"
    out, keyed, rated, lists_, noms = _review(fz, all_lists, tmp_path, rate)
    s = out["scores_by_query"]
    assert set(s["list"]) == set(EC.lists) and s["query_ref"].nunique() == 16
    assert (s.loc[s["list"] == "B0", "score"] == 3).all()
    row = s[(s["list"] == "RANDOM")].iloc[0]                          # hand-check one score
    q = keyed.loc[keyed["query_ref"] == row["query_ref"], "query_id"].iloc[0]
    members = lists_[row["position"]][q]["RANDOM"]
    assert row["score"] == pytest.approx(np.mean([3 if m in lists_[row["position"]][q]["B0"] else 0 for m in members]))
    own = set(noms.loc[(noms["query_ref"] == row["query_ref"]) & noms["nominee_id"].notna(), "nominee_id"].astype(int))
    assert row["recall"] == pytest.approx(len(own & set(members)) / len(own))
    t = out["tests"]
    assert set(t["family"]) == {"F1", "F2", "F3", "F4", "F5"} and len(t) == 4 + 4 + 4 + 6 + 6
    b0 = t[(t["family"] == "F1") & (t["a"] == "B0")].iloc[0]
    assert b0["reject"] and b0["p"] == pytest.approx(stats.sign_flip_p(
        (s[s["list"] == "B0"].set_index("query_ref")["score"] - s[s["list"] == "RANDOM"].set_index("query_ref")["score"]).dropna().to_numpy()))
    assert (t["p_holm"] >= t["p"] - 1e-15).all()
    c = out["consistency"].iloc[0]                                    # repeats rated identically
    assert c["paired_ratings"] > 0 and c["repeat_queries"] == EC.repeat_queries
    assert c["exact_agreement"] == 1.0 and c["weighted_kappa_quadratic"] == pytest.approx(1.0)
    assert out["interpretation"]["note"].eq("evidence for a later decision; not a selection").all()
    text = "".join(df.to_csv() for df in out.values())
    assert "Syn" not in text and not any(f"P{i}" in text for i in range(10, 58))   # no names in outputs


def test_unknowns_below_half_leave_a_score_undefined_and_gate_blocks(fz, all_lists, tmp_path):
    out, *_ = _review(fz, all_lists, tmp_path, lambda r: "1")         # every list rated the same
    t = out["tests"]
    assert not t.loc[t["family"] == "F1", "reject"].any()
    assert t.loc[t["family"] != "F1", "decision"].eq("descriptive only: F1 gate not passed").all()
    s = analysis.scores(*_unknown_half(fz, all_lists))
    assert s["score"].isna().all() and s["score_lower"].notna().all()


def _unknown_half(fz, all_lists):
    _, refs = _selection(fz)
    _, keyed = forms.build_packet(fz, all_lists, refs, EC)
    rated = pd.DataFrame({"item": keyed["item"], "rating": np.nan, "unknown": True, "unsure": False})
    noms = pd.DataFrame({"query_ref": [], "query_id": [], "nomination_no": [], "nominee_id": pd.array([], dtype="Int64"),
                         "out_of_pool_name": [], "rationale": [], "confidence": []})
    return keyed, rated, all_lists, noms, fz, EC


def test_unblinding_refuses_when_the_rebuild_differs_from_an_intact_packet(fz, tmp_path):
    _, refs = _selection(fz)
    path = _filled_nominations(fz, refs, tmp_path)
    locks.lock(path, tmp_path / "nominations.lock", purpose="expert nominations")
    forms.issue_packet(tmp_path / "packet", fz, EC, refs, path, tmp_path / "nominations.lock")
    with pytest.raises(locks.LockError):                              # e.g. a changed seed or configuration
        forms.rebuild_for_unblinding(tmp_path / "packet", fz, replace(EC, seed=1), refs)


def test_list_guard_rejects_a_list_containing_the_query(fz, monkeypatch):
    from analysis.similarity import engine
    real = engine.neighbours
    monkeypatch.setattr(engine, "neighbours", lambda x, w, m, k: np.c_[np.arange(len(x)), real(x, w, m, k)[:, 1:]])
    with pytest.raises(AssertionError):
        L.build(fz, EC, "MID")


def test_score_needs_at_least_half_of_k_rated(fz, all_lists):
    keyed, rated, lists_, noms, _, _ = _unknown_half(fz, all_lists)
    k = L.k_for(EC, "MID", len(fz.pool("MID")))
    need = -(-k // 2)
    q = keyed.loc[keyed["position"] == "MID", "query_id"].iloc[0]
    members = lists_["MID"][q]["B0"]
    for count, defined in ((need - 1, False), (need, True)):
        r = rated.copy()
        items = keyed[(keyed["query_id"] == q) & ~keyed["repeat"] & keyed["candidate_id"].isin(members[:count])]["item"]
        r.loc[r["item"].isin(items), ["rating", "unknown"]] = [2.0, False]
        s = analysis.scores(keyed, r, lists_, noms, fz, EC)
        ref = keyed.loc[(keyed["query_id"] == q) & ~keyed["repeat"], "query_ref"].iloc[0]
        score = s[(s["query_ref"] == ref) & (s["list"] == "B0")]["score"].iloc[0]
        assert (not np.isnan(score)) == defined
