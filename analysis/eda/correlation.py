"""E3 rerun: correlations between per-90 statistics by position, at the published 450+ minutes.

Pearson r (E3's measure) and Spearman rho for every pair, and the pairs above the threshold.
Describes redundancy; it does not drop any statistic (that is Phase 5.2, open decision 1).
"""

from __future__ import annotations

from itertools import combinations

import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, pearson, per90, rate_codes, season_totals, spearman
from analysis.eda.source import Snapshot


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    codes = rate_codes(snapshot)
    rows = []
    for pos in POSITIONS:
        ids = totals.index[(totals["position_code"] == pos) & (totals["minutes"] >= config.comparison_minutes)]
        rates = per90(totals.loc[ids], codes)
        for a, b in combinations(codes, 2):
            rows.append({"position": pos, "a": a, "b": b, "n_players": len(ids),
                         "pearson": pearson(rates[a], rates[b]), "spearman": spearman(rates[a], rates[b])})
    pairs = pd.DataFrame(rows)
    strong = pairs[pairs["pearson"].abs() > config.correlation_threshold]
    strong = strong.assign(abs_r=strong["pearson"].abs()).sort_values(
        ["position", "abs_r", "a", "b"], ascending=[True, False, True, True]).drop(columns="abs_r")
    return {"e3_correlations": pairs, "e3_strong_pairs": strong.reset_index(drop=True)}
