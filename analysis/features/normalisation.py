"""How each normalisation method behaves on each candidate set, within position (FR-22).

Methods: z-score, min-max, robust (median and IQR) and percentile rank, each computed within one
position and level. All are monotonic per feature, so a player's within-feature order (and the
split-half rank reliability) is unchanged; what differs is how features combine. Measured here:
- defined features: robust is undefined when IQR = 0, min-max when the range is 0, z-score when sd = 0;
- dominance: each feature's share of total variance after transformation, and the effective number of
  features, 1 / sum(share^2) (equal to the number of features when none dominates);
- outlier leverage: the largest share of one feature's sum of squared deviations owed to one player;
- bound: the largest absolute transformed value; ties: share of players tied at a feature's minimum.
Compared, not chosen.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.eda.source import Snapshot
from analysis.features.common import level_rates
from analysis.features.config import FeatureConfig


def transform(x: pd.Series, method: str) -> pd.Series | None:
    if method == "zscore":
        sd = x.std(ddof=0)
        return (x - x.mean()) / sd if sd > 0 else None
    if method == "minmax":
        rng = x.max() - x.min()
        return (x - x.min()) / rng if rng > 0 else None
    if method == "robust":
        iqr = x.quantile(0.75) - x.quantile(0.25)
        return (x - x.median()) / iqr if iqr > 0 else None
    if method == "percentile":
        return x.rank(method="average", pct=True) if x.nunique() > 1 else None
    raise ValueError(method)


def run(snapshot: Snapshot, config: FeatureConfig, sets: dict) -> dict[str, pd.DataFrame]:
    rows, feature_rows = [], []
    for (name, pos, level), features in sorted(sets.items()):
        _, rates = level_rates(snapshot, features, pos, level)
        for method in config.normalisations:
            columns, undefined = {}, []
            for f in features:
                t = transform(rates[f], method)
                (undefined.append(f) if t is None else columns.__setitem__(f, t))
            frame = pd.DataFrame(columns)
            var = frame.var(ddof=0)
            share = var / var.sum() if len(var) and var.sum() > 0 else var
            dev2 = (frame - frame.mean()) ** 2
            leverage = (dev2.max() / dev2.sum()) if len(frame.columns) else pd.Series(dtype=float)
            ties = pd.Series({f: float((rates[f] == rates[f].min()).mean()) for f in columns})
            rows.append({"set": name, "position": pos, "level": level, "method": method, "players": len(rates),
                         "n_features": len(features), "defined_features": len(columns),
                         "undefined": " ".join(undefined), "max_variance_share": share.max() if len(share) else np.nan,
                         "effective_features": float(1 / (share ** 2).sum()) if len(share) else np.nan,
                         "max_leverage": leverage.max() if len(leverage) else np.nan,
                         "median_leverage": leverage.median() if len(leverage) else np.nan,
                         "max_abs_value": float(frame.abs().max().max()) if len(frame.columns) else np.nan,
                         "median_share_tied_at_min": ties.median() if len(ties) else np.nan})
            if name == "B0":
                for f in columns:
                    feature_rows.append({"position": pos, "level": level, "method": method, "statistic": f,
                                         "variance_share": share[f], "leverage": leverage[f]})
    return {"normalisation_by_set": pd.DataFrame(rows), "normalisation_b0_features": pd.DataFrame(feature_rows)}
