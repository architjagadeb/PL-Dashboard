"""Candidate feature sets by position and level, from transparent rules (no tuning on results).

B0  proposed baseline: individual output statistics (measured or modelled; ANALYTICAL_FEASIBILITY 9.2),
    minus the recommendation 9.4 exclusions, minus statistics rare in that position (catalogue rule)
B1  B0 + the FPL indices `threat`, `creativity` where not rare (open decision 2)
B2  B0 + team-defence statistics where not rare (ANALYTICAL_FEASIBILITY 9.5; open decision 1)
B3  B0 + the recommendation 9.4 exclusions where not rare (what changes if they are included)
Discipline and playing-time statistics are context, not features (ANALYTICAL_FEASIBILITY 2.1, 2.2),
and are in no set. Final selection is Phase 5.3's (approved 5.2 scope).
"""

from __future__ import annotations

import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.features.config import FeatureConfig

SETS = ("B0", "B1", "B2", "B3")


def build(catalogue: pd.DataFrame, config: FeatureConfig) -> dict[tuple[str, str, int], list[str]]:
    sets = {}
    order = list(dict.fromkeys(catalogue["statistic"]))
    for pos in POSITIONS:
        for level in config.levels:
            c = catalogue[(catalogue["position"] == pos) & (catalogue["level"] == level)].set_index("statistic")
            usable = lambda code: not bool(c.loc[code, "rare_in_position"])  # noqa: E731
            b0 = [s for s in order if c.loc[s, "role"] == "individual_output" and s not in config.af_exclusions
                  and usable(s)]
            indices = [s for s in order if s in config.fpl_indices and usable(s)]
            team = [s for s in order if c.loc[s, "role"] == "team_defence" and usable(s)]
            excluded = [s for s in order if s in config.af_exclusions and usable(s)]
            sets[("B0", pos, level)] = b0
            sets[("B1", pos, level)] = [s for s in order if s in b0 + indices]
            sets[("B2", pos, level)] = [s for s in order if s in b0 + team]
            sets[("B3", pos, level)] = [s for s in order if s in b0 + excluded]
    return sets


def run_table(sets: dict) -> pd.DataFrame:
    return pd.DataFrame([{"set": k[0], "position": k[1], "level": k[2], "n_features": len(v),
                          "features": " ".join(v)} for k, v in sorted(sets.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0]))])
