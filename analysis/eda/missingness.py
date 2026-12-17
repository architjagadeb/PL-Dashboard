"""Missing values: what is absent, what is zero, and what is "not recorded".

- Current season: NULLs per statistic (none are expected; ingestion stores complete rows).
- Population coverage: players with no match rows, or no minutes (per-90 undefined, not zero).
- Zero-minute appearances: match rows with 0 minutes that still carry non-zero values (ANALYTICAL_FEASIBILITY 4.3).
- Past seasons: per season and statistic, NULL / zero / non-zero against statistic_availability, so that
  "not recorded" (NULL) is never read as zero (4.5).
"""

from __future__ import annotations

import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, season_totals
from analysis.eda.source import Snapshot


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    codes = snapshot.stat_codes
    m = snapshot.matches
    current_nulls = pd.DataFrame({"statistic": codes, "null_rows": [int(m[c].isna().sum()) for c in codes],
                                  "rows": len(m)})

    totals = season_totals(snapshot)
    coverage = []
    for pos in POSITIONS:
        t = totals[totals["position_code"] == pos]
        coverage.append({"position": pos, "players": len(t), "no_match_rows": int((t["match_rows"] == 0).sum()),
                         "zero_minutes": int((t["minutes"] == 0).sum()),
                         "inactive": int((t["lifecycle_status"] == "inactive").sum()),
                         "inactive_with_minutes": int(((t["lifecycle_status"] == "inactive") & (t["minutes"] > 0)).sum())})

    zero_min = m[m["minutes"] == 0]
    others = [c for c in codes if c != "minutes"]
    zero_minute = pd.DataFrame({"statistic": others,
                                "rows_zero_minutes": len(zero_min),
                                "rows_nonzero_value": [int((zero_min[c].fillna(0) != 0).sum()) for c in others]})

    past = snapshot.past
    recorded = snapshot.availability.set_index(["season_id", "statistic_code"])["is_recorded"]
    past_rows = []
    for season, group in past.groupby("season_id", sort=True):
        for c in codes:
            values = group[c]
            past_rows.append({"season_id": season, "statistic": c,
                              "is_recorded": int(recorded.get((season, c), -1)), "rows": len(values),
                              "null": int(values.isna().sum()), "zero": int((values == 0).sum()),
                              "nonzero": int((values.notna() & (values != 0)).sum())})
    past_table = pd.DataFrame(past_rows)
    past_table["conflict"] = ((past_table["is_recorded"] == 0) & (past_table["null"] < past_table["rows"])) | \
                             ((past_table["is_recorded"] == 1) & (past_table["null"] > 0))
    return {"missing_current_nulls": current_nulls, "missing_coverage": pd.DataFrame(coverage),
            "missing_zero_minute_rows": zero_minute, "missing_past_seasons": past_table}
