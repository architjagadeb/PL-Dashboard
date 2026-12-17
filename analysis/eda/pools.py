"""E1 rerun: pool sizes by position and minutes band. Bands are descriptive, not an FR-28 choice."""

from __future__ import annotations

import pandas as pd

from analysis.eda.config import EdaConfig
from analysis.eda.frames import POSITIONS, season_totals
from analysis.eda.source import Snapshot


def run(snapshot: Snapshot, config: EdaConfig) -> dict[str, pd.DataFrame]:
    totals = season_totals(snapshot)
    rows = []
    for pos in POSITIONS:
        t = totals[totals["position_code"] == pos]
        row = {"position": pos, "players": len(t), "active": int((t["lifecycle_status"] == "active").sum())}
        for band in config.minutes_bands:
            row[f"min_{band}_plus"] = int((t["minutes"] >= band).sum())
        rows.append(row)
    return {"e1_pools": pd.DataFrame(rows)}
