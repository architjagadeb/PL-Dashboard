"""Helpers shared by the Phase 5.2 modules."""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.eda.frames import per90, season_totals, spearman
from analysis.eda.reliability import _bootstrap
from analysis.eda.source import Snapshot


def level_rates(snapshot: Snapshot, codes: list[str], position: str, level: int):
    """Season totals and per-90 values for one position at a minutes level (players >= level)."""
    totals = season_totals(snapshot)
    t = totals[(totals["position_code"] == position) & (totals["minutes"] >= level)]
    return t, per90(t, codes)


def split_half(snapshot: Snapshot, codes: list[str], position: str, half_minutes: int, level: int = 0,
               matches: pd.DataFrame | None = None):
    """Odd and even gameweek per-90 values for players with >= half_minutes in both halves and
    >= level minutes in the season (all minutes, or the given subset of match rows)."""
    m = snapshot.matches if matches is None else matches
    season = season_totals(snapshot)
    odd = season_totals(snapshot, m[m["gameweek_number"] % 2 == 1])
    even = season_totals(snapshot, m[m["gameweek_number"] % 2 == 0])
    keep = odd.index[(odd["position_code"] == position) & (odd["minutes"] >= half_minutes)
                     & (even["minutes"] >= half_minutes) & (season["minutes"] >= level)]
    return odd.loc[keep], even.loc[keep], per90(odd.loc[keep], codes), per90(even.loc[keep], codes)


def rho_with_interval(x, y, rng: np.random.Generator, config) -> tuple[float, float, float]:
    x, y = np.asarray(x, float), np.asarray(y, float)
    low, high = _bootstrap(x, y, rng, config)
    return spearman(x, y), low, high


def rng_for(config, *keys: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([config.seed, *keys]))
