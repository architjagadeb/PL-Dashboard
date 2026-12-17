"""Is per-90 justified? Evidence by statistic and position.

- Per-90 of `starts` is near-constant at the levels (a share of starts, not a rate of play).
- Start/substitute mix: Spearman between a player's share of minutes from substitute appearances and
  each per-90 value (EDA found higher per-90 rates in substitute appearances).
- `clean_sheets` is only awarded at 60+ minutes (FPL rule), so its per-90 depends on the mix too.
- Option evaluated, not applied: per-90 from starts only, compared on split-half reliability.
"""

from __future__ import annotations

import pandas as pd

from analysis.eda.frames import POSITIONS, per90, rate_codes, season_totals, spearman
from analysis.eda.source import Snapshot
from analysis.features.common import rng_for, rho_with_interval, split_half
from analysis.features.config import FeatureConfig


def run(snapshot: Snapshot, config: FeatureConfig) -> dict[str, pd.DataFrame]:
    codes = rate_codes(snapshot)
    m = snapshot.matches
    totals = season_totals(snapshot)
    sub_minutes = m[(m["minutes"] > 0) & (m["starts"] == 0)].groupby("player_id")["minutes"].sum()
    totals["sub_minute_share"] = (sub_minutes.reindex(totals.index).fillna(0) / totals["minutes"]).where(totals["minutes"] > 0)
    rates = per90(totals, codes)
    mix, starts = [], []
    for pos in POSITIONS:
        for level in config.levels:
            ids = totals.index[(totals["position_code"] == pos) & (totals["minutes"] >= level)]
            share = totals.loc[ids, "sub_minute_share"]
            s = rates.loc[ids, "starts"]
            starts.append({"position": pos, "level": level, "players": len(ids), "starts_per90_median": s.median(),
                           "starts_per90_sd": s.std(ddof=1), "sub_minute_share_median": share.median(),
                           "sub_minute_share_q90": share.quantile(0.9)})
            for code in codes:
                if code == "starts":
                    continue
                mix.append({"position": pos, "level": level, "statistic": code, "players": len(ids),
                            "spearman_sub_share_vs_per90": spearman(share, rates.loc[ids, code])})
    starts_only = m[m["starts"] == 1]
    rel = []
    for p_index, pos in enumerate(POSITIONS):
        for s_index, code in enumerate(codes):
            if code == "starts":
                continue
            row = {"position": pos, "statistic": code}
            for label, subset in (("all", None), ("starts_only", starts_only)):
                _, _, odd, even = split_half(snapshot, [code], pos, config.half_minutes, matches=subset)
                r, lo, hi = rho_with_interval(odd[code], even[code], rng_for(config, 52, p_index, s_index,
                                                                              0 if label == "all" else 1), config)
                row.update({f"{label}_n": len(odd), f"{label}_rho": r, f"{label}_ci_low": lo, f"{label}_ci_high": hi})
            rel.append(row)
    return {"per90_starts": pd.DataFrame(starts), "per90_sub_mix": pd.DataFrame(mix),
            "per90_starts_only_option": pd.DataFrame(rel)}
