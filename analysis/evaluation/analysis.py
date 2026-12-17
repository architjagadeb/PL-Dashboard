"""Pre-registered Phase 5.4 analysis (working design). Unit: the query player; comparisons are paired.

Scores per query player and list:
  score      mean rating of the list's K members, unknowns excluded; defined only if >= ceil(K/2) rated
  bounds     unknown counted as 0 (score_lower) and as 3 (score_upper), over all K members
  sensitivity score without 'unsure' ratings; score without the query's own in-pool nominees (whose
             ratings are not blind)
  recall     share of the expert's in-pool nominees found in the list (queries with none: undefined);
             recall_hm uses high/medium-confidence nominees only. Precision is not used (at most 5
             nominees against K = 10), the number found (hits) is reported instead.
Families (Holm within each; one-sided alpha, two-sided tests at 2 × alpha; no cross-family control):
  F1 configuration > RANDOM (score)  — a gate: if nothing rejects, F2–F5 are descriptive only
  F2 configuration > ICT (score)     F3 configuration > ICT (recall)
  F4 configuration pairs (score, two-sided)   F5 configuration pairs (recall, two-sided)
p-values: exact sign-flip test; intervals: position-stratified bootstrap (descriptive only).
"Supported against both controls" needs F2 and F3; "preferred by the review" needs F4 against every
other configuration. Both are evidence for a later decision, never a selection. Beating RANDOM alone is
not evidence of scouting usefulness.
"""

from __future__ import annotations

import math
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.evaluation import forms, locks, stats
from analysis.evaluation.lists import random_expected_recall

SEED_KEY_BOOTSTRAP = 60
MEASURES = ("score", "score_lower", "score_upper", "score_no_unsure", "score_excluding_own", "recall", "recall_hm")


def unblind(directory: Path, frozen, config, ref_map: dict, nominations: tuple[Path, Path], ratings: tuple[Path, Path]):
    """Verify both locks, rebuild the packet (must match), validate the ratings against it."""
    locks.verify(*nominations)
    locks.verify(*ratings)
    keyed, all_lists = forms.rebuild_for_unblinding(directory, frozen, config, ref_map)
    issued = forms.read_form(Path(directory) / "packet.csv")
    rated = forms.validate_ratings(forms.read_form(ratings[0]), issued)
    return keyed, all_lists, rated


def scores(keyed: pd.DataFrame, rated: pd.DataFrame, all_lists: dict, nominations: pd.DataFrame,
           frozen, config) -> pd.DataFrame:
    k_rows = keyed.merge(rated, on="item", validate="one_to_one")
    main = k_rows[~k_rows["repeat"]]
    lookup = {(r.query_id, r.candidate_id): (r.rating, r.unknown, r.unsure) for r in main.itertuples()}
    rows = []
    for ref, q, position in main[["query_ref", "query_id", "position"]].drop_duplicates().itertuples(index=False):
        n_pool = len(frozen.pool(position))
        noms = nominations[(nominations["query_ref"] == ref) & nominations["nominee_id"].notna()]
        own = set(noms["nominee_id"].astype(int))
        own_hm = set(noms.loc[noms["confidence"].isin(["high", "medium"]), "nominee_id"].astype(int))
        for name, members in all_lists[position][q].items():
            k = len(members)
            need = math.ceil(k / 2)
            r = [lookup[(q, m)] for m in members]
            known = [x[0] for x in r if not x[1]]
            sure = [x[0] for x in r if not x[1] and not x[2]]
            not_own = [lookup[(q, m)][0] for m in members if m not in own and not lookup[(q, m)][1]]
            mean = lambda v: float(np.mean(v)) if len(v) >= need else np.nan  # noqa: E731
            hits = len(own & set(members))
            rows.append({"query_ref": ref, "position": position, "list": name, "k": k, "pool": n_pool,
                         "rated": len(known), "unknown": k - len(known), "zeros": sum(v == 0 for v in known),
                         "score": mean(known),
                         "score_lower": float(np.mean([0.0 if x[1] else x[0] for x in r])),
                         "score_upper": float(np.mean([3.0 if x[1] else x[0] for x in r])),
                         "score_no_unsure": mean(sure), "score_excluding_own": mean(not_own),
                         "nominees_in_pool": len(own), "hits": hits,
                         "recall": hits / len(own) if own else np.nan,
                         "recall_hm": len(own_hm & set(members)) / len(own_hm) if own_hm else np.nan,
                         "random_expected_recall": random_expected_recall(k, n_pool)})
    return pd.DataFrame(rows)


def _families(config) -> list[tuple[str, str, str, list[tuple[str, str]]]]:
    pairs = list(combinations(config.sets, 2))
    return [("F1", "score", "greater", [(c, "RANDOM") for c in config.sets]),
            ("F2", "score", "greater", [(c, "ICT") for c in config.sets]),
            ("F3", "recall", "greater", [(c, "ICT") for c in config.sets]),
            ("F4", "score", "two-sided", pairs),
            ("F5", "recall", "two-sided", pairs)]


def tests(score_table: pd.DataFrame, config, substitute: dict[str, str] | None = None) -> pd.DataFrame:
    """Run F1–F5. `substitute` maps a family's measure to a sensitivity measure (e.g. score → score_lower)."""
    substitute = substitute or {}
    out = []
    for f_index, (family, measure, alternative, comparisons) in enumerate(_families(config)):
        measure = substitute.get(measure, measure)
        wide = score_table.pivot(index="query_ref", columns="list", values=measure)
        strata = score_table.drop_duplicates("query_ref").set_index("query_ref")["position"]
        rows = []
        for c_index, (a, b) in enumerate(comparisons):
            d = (wide[a] - wide[b]).dropna()
            rng = np.random.default_rng(np.random.SeedSequence([config.seed, SEED_KEY_BOOTSTRAP, f_index, c_index]))
            lo, hi = stats.stratified_bootstrap_ci(d.to_numpy(), strata.loc[d.index].to_numpy(),
                                                   config.bootstrap_resamples, rng, config.bootstrap_confidence)
            rows.append({"family": family, "measure": measure, "alternative": alternative, "a": a, "b": b,
                         "n": len(d), "mean_difference": float(d.mean()) if len(d) else np.nan,
                         "ci_low": lo, "ci_high": hi,
                         "p": stats.sign_flip_p(d.to_numpy(), alternative, config.max_sign_flip_n)})
        level = config.alpha if alternative == "greater" else 2 * config.alpha
        adjusted, reject = stats.holm([r["p"] for r in rows], level)
        for r, pa, rj in zip(rows, adjusted, reject):
            r.update({"alpha": level, "p_holm": pa, "reject": bool(rj)})
        out += rows
    t = pd.DataFrame(out)
    gate = bool(t.loc[t["family"] == "F1", "reject"].any())
    t["decision"] = np.where(t["family"] == "F1", np.where(t["reject"], "rejected", "not rejected"),
                             np.where(~np.repeat(gate, len(t)), "descriptive only: F1 gate not passed",
                                      np.where(t["reject"], "rejected", "not rejected")))
    return t


def interpretation(test_table: pd.DataFrame, config) -> pd.DataFrame:
    gate = bool(test_table.loc[test_table["family"] == "F1", "reject"].any())
    t = test_table.set_index(["family", "a", "b"])
    rows = []
    for c in config.sets:
        f2, f3 = bool(t.loc[("F2", c, "ICT"), "reject"]), bool(t.loc[("F3", c, "ICT"), "reject"])
        wins = []
        for other in config.sets:
            if other == c:
                continue
            a, b = (c, other) if ("F4", c, other) in t.index else (other, c)
            row = t.loc[("F4", a, b)]
            favours_c = (row["mean_difference"] > 0) == (a == c)
            wins.append(bool(row["reject"]) and favours_c)
        rows.append({"configuration": c, "f1_gate_passed": gate,
                     "beats_random": bool(t.loc[("F1", c, "RANDOM"), "reject"]),
                     "beats_ict_on_ratings": f2, "beats_ict_on_expert_recall": f3,
                     "supported_against_both_controls": gate and f2 and f3,
                     "preferred_by_review": gate and all(wins),
                     "note": "evidence for a later decision; not a selection"})
    return pd.DataFrame(rows)


def by_list(score_table: pd.DataFrame) -> pd.DataFrame:
    g = score_table.groupby("list")
    return pd.DataFrame({"queries_scored": g["score"].count(), "mean_score": g["score"].mean(),
                         "share_rated_zero": g["zeros"].sum() / g["rated"].sum().replace(0, np.nan),
                         "share_unknown": g["unknown"].sum() / g["k"].sum(),
                         "queries_with_nominees": g["recall"].count(), "mean_recall": g["recall"].mean(),
                         "hits": g["hits"].sum()}).reset_index()


def by_position(score_table: pd.DataFrame) -> pd.DataFrame:
    """Descriptive only: no tests or intervals (4 query players per position cannot support them)."""
    g = score_table.groupby(["position", "list"])
    out = pd.DataFrame({"queries": g["query_ref"].nunique(), "mean_score": g["score"].mean(),
                        "min_score": g["score"].min(), "max_score": g["score"].max(),
                        "mean_recall": g["recall"].mean(),
                        "random_expected_recall": g["random_expected_recall"].first()}).reset_index()
    out["note"] = "descriptive only; too few query players for conclusions about a position"
    return out


def nomination_summary(nominations: pd.DataFrame, familiarity: pd.DataFrame, frozen, all_lists: dict,
                       config) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(per-category counts, familiarity counts). Out-of-pool names are matched to the season's players by
    exact, case-insensitive name; ambiguous or unmatched names are reported as such."""
    people = frozen.people
    folded = people["name"].astype(str).str.casefold()
    query_pos = people.set_index("player_id")["position"]
    rows = []
    for r in nominations.itertuples():
        pos = query_pos[r.query_id]
        if pd.notna(r.nominee_id):
            lists = all_lists[pos][r.query_id]
            in_config = any(int(r.nominee_id) in lists[c] for c in config.sets)
            category = "in pool: retrieved by a configuration" if in_config else "in pool: not retrieved by any configuration"
        else:
            match = people[folded == r.out_of_pool_name.casefold()]
            if len(match) == 0:
                category = "out of pool: name not matched"
            elif len(match) > 1:
                category = "out of pool: name ambiguous"
            elif match.iloc[0]["position"] != pos:
                category = "out of pool: other FPL position"
            elif match.iloc[0]["minutes"] < config.level:
                category = "out of pool: below the minutes threshold"
            else:
                category = "out of pool: matched an eligible player (entered by name)"
        rows.append({"category": category, "confidence": r.confidence})
    c = pd.DataFrame(rows, columns=["category", "confidence"])
    counts = c.groupby(["category", "confidence"]).size().rename("nominations").reset_index()
    per_query = nominations.groupby("query_ref").size().reindex(familiarity["query_ref"], fill_value=0)
    fam = familiarity.groupby("familiarity").size().rename("queries").reset_index()
    fam = pd.concat([fam, pd.DataFrame([{"familiarity": f"queries with {n} nominations", "queries": int(v)}
                                        for n, v in per_query.value_counts().sort_index().items()])], ignore_index=True)
    return counts, fam


def consistency(keyed: pd.DataFrame, rated: pd.DataFrame, config) -> pd.DataFrame:
    """Weighted kappa between original and repeated ratings: a small diagnostic, not reliability evidence."""
    k = keyed.merge(rated, on="item")
    k = k[~k["unknown"]]
    first = k[~k["repeat"]].set_index(["query_id", "candidate_id"])["rating"]
    again = k[k["repeat"]].set_index(["query_id", "candidate_id"])["rating"]
    pairs = pd.concat([first, again], axis=1, join="inner", keys=["first", "repeat"]).dropna()
    return pd.DataFrame([{"paired_ratings": len(pairs), "repeat_queries": k.loc[k["repeat"], "query_id"].nunique(),
                          "weighted_kappa_quadratic": stats.weighted_kappa(pairs["first"].astype(int), pairs["repeat"].astype(int),
                                                                           len(config.ratings)),
                          "exact_agreement": float((pairs["first"] == pairs["repeat"]).mean()) if len(pairs) else np.nan,
                          "note": "small diagnostic only; the reviewer may remember earlier ratings"}])


def run(keyed, rated, all_lists, nominations, familiarity, frozen, config) -> dict[str, pd.DataFrame]:
    s = scores(keyed, rated, all_lists, nominations, frozen, config)
    t = tests(s, config)
    sens = pd.concat([tests(s, config, {"score": m}).assign(sensitivity=m)
                      for m in ("score_lower", "score_upper", "score_no_unsure", "score_excluding_own")]
                     + [tests(s, config, {"recall": "recall_hm"}).assign(sensitivity="recall_hm")], ignore_index=True)
    counts, fam = nomination_summary(nominations, familiarity, frozen, all_lists, config)
    return {"scores_by_query": s, "tests": t, "tests_sensitivity": sens, "interpretation": interpretation(t, config),
            "by_list": by_list(s), "by_position": by_position(s), "nominations_by_category": counts,
            "familiarity": fam, "consistency": consistency(keyed, rated, config)}
