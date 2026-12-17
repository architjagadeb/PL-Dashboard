"""Position pools and the Phase 5.2 candidate feature sets (reused, not redefined)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np
import pandas as pd

from analysis.eda.frames import per90, rate_codes, season_totals
from analysis.eda.source import Snapshot
from analysis.features import candidates, catalogue
from analysis.features.config import FeatureConfig
from analysis.similarity import engine


@dataclass
class Data:
    snapshot: Snapshot
    config: object

    @cached_property
    def codes(self) -> list[str]:
        return rate_codes(self.snapshot)

    @cached_property
    def sets(self) -> dict:
        fc = replace(FeatureConfig(), dataset_version=self.config.dataset_version, season_id=self.config.season_id,
                     levels=tuple(sorted(set(self.config.levels) | {self.config.set_level})))
        return candidates.build(catalogue.run(self.snapshot, fc)["catalogue"], fc)

    @cached_property
    def totals(self) -> pd.DataFrame:
        return season_totals(self.snapshot)

    @cached_property
    def _halves(self):
        m = self.snapshot.matches
        return (season_totals(self.snapshot, m[m["gameweek_number"] % 2 == 1]),
                season_totals(self.snapshot, m[m["gameweek_number"] % 2 == 0]))

    # --- missing-feature policy (audit finding F6; approved Stage 2) -------------------------------
    # A player with any missing (NULL) value in a feature the pool can use is EXCLUDED from that pool,
    # never imputed as 0 and never left to sort last. One common eligible pool is used for every
    # configuration of a position and minutes threshold, so configurations stay comparable (paired),
    # and the odd and even halves are filtered together so the same players appear in both. A feature
    # missing for every player of a pool (in either half) is dropped for that pool, not used to
    # exclude players. Every pool is logged (`missing_exclusions`), including pools with no exclusions.

    @cached_property
    def _pool_cache(self) -> dict:
        return {}

    @cached_property
    def _missing_log(self) -> list:
        return []

    def _pool_features(self, position: str, levels: tuple[int, ...], baseline: bool) -> list[str]:
        feats = {f for (s, p, lv), fs in self.sets.items() if p == position and lv in levels for f in fs}
        if baseline:
            feats.add("ict_index")  # the FR-67 ICT baseline must use the same pool
        return [c for c in self.codes if c in feats]

    def _apply_missing_policy(self, frames: list[pd.DataFrame], kind: str, position: str, minutes: int,
                              features: list[str]) -> list[pd.DataFrame]:
        whole = [f for f in features if any(len(fr) and fr[f].isna().all() for fr in frames)]
        usable = [f for f in features if f not in whole]
        bad = pd.Index([])
        counts = {}
        for fr in frames:
            miss = fr[usable].isna()
            bad = bad.union(fr.index[miss.any(axis=1)])
            for f in usable:
                if miss[f].any():
                    counts[f] = counts.get(f, set()) | set(fr.index[miss[f]])
        self._missing_log.append({
            "pool": kind, "position": position, "minutes": minutes, "players_before": len(frames[0]),
            "players_excluded": len(bad), "players_after": len(frames[0]) - len(bad),
            "features_checked": len(features), "features_dropped_whole_pool": " ".join(whole),
            "missing_by_feature": " ".join(f"{f}:{len(v)}" for f, v in counts.items()),
            "reason": ("" if not len(bad) else "excluded: missing value in a usable feature")
                      + ("; " if len(bad) and whole else "") + ("" if not whole else "dropped: feature missing for the whole pool")})
        return [fr.drop(index=bad) for fr in frames]

    def missing_log(self) -> pd.DataFrame:
        return pd.DataFrame(self._missing_log, columns=[
            "pool", "position", "minutes", "players_before", "players_excluded", "players_after", "features_checked",
            "features_dropped_whole_pool", "missing_by_feature", "reason"])

    def halves(self, position: str, half_minutes: int) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Per-90 in odd and even gameweeks for players with >= half_minutes in both halves (FR-67),
        after the missing-feature policy (common pool for both halves and all configurations)."""
        key = ("halves", position, half_minutes)
        if key not in self._pool_cache:
            odd, even = self._halves
            keep = odd.index[(odd["position_code"] == position) & (odd["minutes"] >= half_minutes)
                             & (even["minutes"] >= half_minutes)]
            frames = [per90(odd.loc[keep], self.codes), per90(even.loc[keep], self.codes)]
            feats = self._pool_features(position, (self.config.set_level,), baseline=True)
            self._pool_cache[key] = tuple(self._apply_missing_policy(frames, "halves", position, half_minutes, feats))
        return self._pool_cache[key]

    def season(self, position: str, level: int) -> pd.DataFrame:
        """Full-season per-90 for players with >= level minutes, after the missing-feature policy."""
        key = ("season", position, level)
        if key not in self._pool_cache:
            t = self.totals
            frame = per90(t[(t["position_code"] == position) & (t["minutes"] >= level)], self.codes)
            feats = self._pool_features(position, (level, self.config.set_level), baseline=False)
            self._pool_cache[key] = self._apply_missing_policy([frame], "season", position, level, feats)[0]
        return self._pool_cache[key]

    def features(self, feature_set: str, position: str, level: int | None = None) -> list[str]:
        return self.sets[(feature_set, position, self.config.set_level if level is None else level)]

    @cached_property
    def _reliability(self) -> dict:
        return {}

    def reliability(self, position: str) -> dict[str, float]:
        """Split-half rho at the primary half threshold: the 'reliability' weights (circular with the
        stability test, which uses the same halves; recorded as a limitation)."""
        if position not in self._reliability:
            odd, even = self.halves(position, self.config.primary_half_minutes)
            self._reliability[position] = engine.split_reliability(odd, even, self.codes)
        return self._reliability[position]

    def prepared(self, rates: pd.DataFrame, cfg: tuple, position: str, level: int | None = None,
                 drop: tuple[str, ...] = ()) -> tuple[np.ndarray, np.ndarray, list[str], list[str]]:
        feature_set, norm, _, weighting = cfg
        feats = [f for f in self.features(feature_set, position, level) if f not in drop]
        whole = [f for f in feats if rates[f].isna().all()]  # missing for the whole pool (logged)
        frame, dropped = engine.normalise(rates, [f for f in feats if f not in whole], norm)
        dropped = [f for f in feats if f in whole or f in dropped]
        used = list(frame.columns)
        return frame.to_numpy(float), engine.weights(used, weighting, self.reliability(position)), used, dropped
