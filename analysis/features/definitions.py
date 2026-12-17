"""One definition per candidate feature (any statistic in any candidate set)."""

from __future__ import annotations

import pandas as pd

from analysis.eda.source import Snapshot
from analysis.features.catalogue import SOURCE, role
from analysis.features.config import FeatureConfig


def run(snapshot: Snapshot, config: FeatureConfig, sets: dict) -> dict[str, pd.DataFrame]:
    cat = snapshot.statistics.set_index("statistic_code")
    first = (snapshot.availability[snapshot.availability["is_recorded"] == 1]
             .groupby("statistic_code")["season_id"].min())
    members = {}
    for (name, pos, level), features in sets.items():
        for f in features:
            members.setdefault(f, set()).add(f"{name}:{pos}@{level}")
    rows = []
    for code in snapshot.stat_codes:
        if code not in members:
            continue
        in_b0 = sorted({m.split(":")[1].split("@")[0] for m in members[code] if m.startswith("B0")})
        sets_ = sorted({m.split(":")[0] for m in members[code]})
        rows.append({"feature": f"{code}_per90", "statistic": code, "label": cat.loc[code, "label"],
                     "unit": f"{cat.loc[code, 'unit']} per 90 minutes",
                     "formula": f"sum({code}) / sum(minutes) * 90 over the player's season-to-date match rows",
                     "source": SOURCE[code], "role": role(code), "first_recorded_season": first.get(code),
                     "b0_positions": " ".join(in_b0), "candidate_sets": " ".join(sets_),
                     "missing": "undefined when minutes = 0 (never zero); not recorded before "
                                f"{first.get(code)} (NULL); past seasons not used (open decision 7)"})
    return {"feature_definitions": pd.DataFrame(rows)}
