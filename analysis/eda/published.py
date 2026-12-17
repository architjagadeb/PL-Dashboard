"""Figures published in ANALYTICAL_FEASIBILITY v0.2 (gameweek 15, archive run 20261216T154842Z),
transcribed for comparison only. Sections 3.5 (E1), 2.1 (E2) and 2.3 (E3). NaN = published as "—".
Entries published as ranges or "≈ 0" are not transcribed."""

from __future__ import annotations

import math

import pandas as pd

from analysis.eda.config import EdaConfig

N = math.nan
SOURCE = "ANALYTICAL_FEASIBILITY v0.2"

E1 = {  # position: (players, 1+, 90+, 450+, 900+)
    "GKP": (77, 26, 25, 21, 20), "DEF": (223, 163, 148, 102, 65),
    "MID": (303, 224, 185, 128, 55), "FWD": (80, 54, 40, 25, 13)}

E2_SAMPLE = {"GKP": 20, "DEF": 91, "MID": 97, "FWD": 21}
E2_RHO = {  # statistic: (GKP, DEF, MID, FWD)
    "goals_scored": (N, -0.11, 0.22, 0.17), "expected_goals": (N, 0.12, 0.68, 0.27),
    "assists": (N, 0.10, 0.13, 0.31), "expected_assists": (0.44, 0.31, 0.54, -0.03),
    "expected_goal_involvements": (N, 0.24, 0.68, 0.24), "threat": (N, 0.18, 0.76, 0.28),
    "creativity": (0.21, 0.68, 0.67, -0.08), "influence": (0.31, 0.25, 0.08, 0.27),
    "ict_index": (0.43, 0.13, 0.64, 0.29), "tackles": (0.37, 0.59, 0.47, 0.53),
    "clearances_blocks_interceptions": (0.03, 0.77, 0.64, 0.40), "recoveries": (0.45, 0.19, 0.63, 0.40),
    "defensive_contribution": (N, 0.70, 0.74, 0.48), "saves": (0.37, N, N, N),
    "goals_conceded": (0.37, 0.51, 0.33, 0.16), "expected_goals_conceded": (0.34, 0.43, 0.22, 0.41),
    "clean_sheets": (0.27, 0.35, 0.26, -0.07), "yellow_cards": (0.18, -0.16, 0.20, 0.35),
    "bonus": (0.49, 0.16, 0.30, 0.40), "bps": (0.27, 0.46, 0.34, 0.12)}
E2_ZERO_450 = {  # statistic: share of players at 450+ with a zero season total, % (GKP, DEF, MID, FWD)
    "goals_scored": (100, 65, 36, 0), "expected_goals": (95, 0, 0, 0), "assists": (95, 52, 27, 16),
    "expected_assists": (38, 0, 0, 0), "threat": (95, 0, 0, 0), "creativity": (38, 0, 0, 0),
    "tackles": (81, 0, 0, 4), "defensive_contribution": (100, 0, 0, 0), "saves": (0, 100, 100, 100),
    "clearances_blocks_interceptions": (0, 0, 0, 0), "recoveries": (0, 0, 0, 0), "goals_conceded": (0, 0, 0, 0),
    "expected_goals_conceded": (0, 0, 0, 0), "influence": (0, 0, 0, 0), "ict_index": (0, 0, 0, 0),
    "bps": (0, 0, 0, 0)}
E3_PAIRS = [  # (position, a, b, r) as published, |r| > 0.8
    ("GKP", "expected_goals", "threat", 1.00), ("GKP", "influence", "ict_index", 0.99),
    ("GKP", "influence", "saves", 0.97), ("GKP", "saves", "ict_index", 0.97),
    ("GKP", "expected_goals_conceded", "goals_conceded", 0.85), ("GKP", "bps", "bonus", 0.84),
    ("DEF", "clearances_blocks_interceptions", "defensive_contribution", 0.95),
    ("DEF", "expected_assists", "creativity", 0.84), ("DEF", "bps", "goals_conceded", -0.84),
    ("DEF", "expected_goals_conceded", "goals_conceded", 0.82),
    ("MID", "expected_assists", "creativity", 0.87), ("MID", "influence", "bps", 0.86),
    ("MID", "creativity", "ict_index", 0.84), ("MID", "expected_goals", "threat", 0.83),
    ("MID", "bps", "ict_index", 0.83), ("MID", "threat", "ict_index", 0.82),
    ("FWD", "influence", "bps", 0.93), ("FWD", "influence", "ict_index", 0.93),
    ("FWD", "goals_scored", "influence", 0.92), ("FWD", "goals_scored", "bonus", 0.92),
    ("FWD", "threat", "ict_index", 0.89), ("FWD", "goals_scored", "bps", 0.87)]
POSITIONS = ("GKP", "DEF", "MID", "FWD")


def compare(results: dict[str, pd.DataFrame], config: EdaConfig) -> dict[str, pd.DataFrame]:
    out = {}
    if "e1_pools" in results:
        e1 = results["e1_pools"].set_index("position")
        rows = []
        for pos, values in E1.items():
            for label, col, pub in zip(("players", "1+", "90+", "450+", "900+"),
                                       ("players", "min_1_plus", "min_90_plus", "min_450_plus", "min_900_plus"), values):
                rows.append({"position": pos, "measure": label, "published": pub, "rerun": int(e1.loc[pos, col]),
                             "difference": int(e1.loc[pos, col]) - pub})
        out["compare_e1"] = pd.DataFrame(rows)
    if "e2_reliability" in results:
        e2 = results["e2_reliability"].set_index(["position", "statistic"])
        rows = []
        for stat, values in E2_RHO.items():
            for pos, pub in zip(POSITIONS, values):
                rerun = e2.loc[(pos, stat), "rho"]
                rows.append({"position": pos, "statistic": stat, "published_rho": pub, "rerun_rho": rerun,
                             "difference": rerun - pub, "published_n": E2_SAMPLE[pos],
                             "rerun_n": int(e2.loc[(pos, stat), "n_players"]),
                             "rerun_ci_low": e2.loc[(pos, stat), "ci_low"], "rerun_ci_high": e2.loc[(pos, stat), "ci_high"]})
        out["compare_e2_rho"] = pd.DataFrame(rows)
    if "distributions_per90" in results:
        d = results["distributions_per90"]
        d = d[d["min_minutes"] == config.comparison_minutes].set_index(["position", "statistic"])
        rows = []
        for stat, values in E2_ZERO_450.items():
            for pos, pub in zip(POSITIONS, values):
                share = d.loc[(pos, stat), "share_zero_total"]
                rerun = math.nan if math.isnan(share) else round(100 * share)  # NaN: empty pool
                rows.append({"position": pos, "statistic": stat, "published_pct": pub, "rerun_pct": rerun,
                             "difference": rerun - pub})
        out["compare_e2_zero_share"] = pd.DataFrame(rows)
    if "e3_correlations" in results:
        c = results["e3_correlations"]
        lookup = {}
        for r in c.itertuples():
            lookup[(r.position, r.a, r.b)] = r.pearson
            lookup[(r.position, r.b, r.a)] = r.pearson
        rows = [{"position": p, "a": a, "b": b, "published_r": r, "rerun_r": lookup.get((p, a, b), math.nan),
                 "difference": lookup.get((p, a, b), math.nan) - r} for p, a, b, r in E3_PAIRS]
        published = {(p, a, b) for p, a, b, _ in E3_PAIRS} | {(p, b, a) for p, a, b, _ in E3_PAIRS}
        strong = results["e3_strong_pairs"]
        extra = strong[[(r.position, r.a, r.b) not in published for r in strong.itertuples()]]
        out["compare_e3_pairs"] = pd.DataFrame(rows)
        out["compare_e3_unpublished_strong_pairs"] = extra.reset_index(drop=True)
    return out
