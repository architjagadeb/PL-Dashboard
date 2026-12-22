"""Build the insight artifact the app serves (Stage 7): position percentiles and forecasts.

Run after each successful daily update (backend.ingestion.update) and by hand:

    uv run python -m ml.serve [--database data/pl_dashboard.sqlite] [--archive data/raw/fpl] [--force]

What it contains, and only this (owner rules, 2026-12-19):
- percentiles: every per-statistic position percentile at V1's current threshold
  (ml/profiles/percentiles.py), with the approved label text, and each position's withheld statistics;
- forecasts from the latest final gameweek N, for N+1..N+3, of the targets that beat the baselines:
  - minutes over the 3 gameweeks: the quantile model (decision 6), its 80% range calibrated with one
    conformal margin per target (decision 7);
  - xG and xA per 90, the same way (each only for positions where V1 uses it: no xG for goalkeepers);
  - "chance he plays" in each of the 3 gameweeks: part 1 of the two-part model (decision 8).
  Nothing for CBI, recoveries, tackles, saves, goals or assists.

- player types: a Gaussian mixture per position, only where it passes its checks (ml/profiles/types.py).

The quantile model runs without FPL fixture difficulty: it added nothing in the backtest (identical
MAE without it) and the archived values may have been revised after early gameweeks.

The calibration margin uses the model's own honest forecasts at origins 6..N−3 (each trained only on
windows finished by its origin), all of whose windows had finished by N.

The artifact is skipped when one for the serving dataset already exists (unless --force), and is written
atomically; a failure writes nothing, so the app keeps serving the previous artifact.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from backend.insights import store
from backend.similarity.settings import SimilaritySettings
from ml.data import frames
from ml.forecast import baselines as b
from ml.forecast import calibration as cal
from ml.forecast import features as feat
from ml.forecast import models as m
from ml.forecast import twopart as tp
from ml.profiles import percentiles as pc
from ml.profiles import types as ty

PERCENTILES_VERSION = "1.0"
FORECAST_VERSION = "1.0"
TYPES_VERSION = "1.0"
TARGETS = ("minutes", "expected_goals", "expected_assists")
DROP = ("window_difficulty",)
FIRST_CALIBRATION_ORIGIN = m.FIRST_TRAIN_ORIGIN + b.HORIZON


def _num(x) -> float | None:
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)


def percentiles_section(data: frames.MLData, threshold: int) -> dict:
    rates = frames.per90(data, data.final_gameweeks)
    pools = pc.pools(rates, threshold)
    table = pc.percentiles(rates, threshold)
    players: dict[str, list] = {}
    for _, r in table.iterrows():
        players.setdefault(str(r["player_id"]), []).append({
            "statistic": r["statistic"], "per90": _num(r["per90"]), "percentile": round(float(r["percentile"]), 4),
            "pool_size": int(r["pool_size"]), "lower": int(r["lower"]), "equal": int(r["equal"]),
            "label": pc.label(r, threshold)})
    return {"model_version": PERCENTILES_VERSION, "method": "mid-rank percentile within position pool",
            "min_minutes": threshold, "small_pool": pc.SMALL_POOL,
            "positions": {p: {"pool_size": v.players, "statistics": list(v.stats), "withheld": v.withheld}
                          for p, v in pools.items()},
            "players": players}


def types_section(data: frames.MLData, min_minutes: int) -> dict:
    gws = data.final_gameweeks
    rates, odd, even = (frames.per90(data, w) for w in (gws, [g for g in gws if g % 2], [g for g in gws if g % 2 == 0]))
    return {"model_version": TYPES_VERSION, "method": "Gaussian mixture per position, chosen by BIC",
            "min_minutes": min_minutes,
            "positions": {p: ty.position_types(rates, odd, even, p, min_minutes) for p in pc.POSITIONS}}


def forecast_section(gw: pd.DataFrame, matches: pd.DataFrame, sched: pd.DataFrame, origin: int) -> dict:
    honest, _ = m.evaluate(gw, matches, sched, drop=DROP, first=FIRST_CALIBRATION_ORIGIN, importance=False,
                           targets=list(TARGETS))
    honest = honest[honest["origin"] + b.HORIZON <= origin]
    margins = {}
    for t in TARGETS:
        part = honest[honest["target"] == t]
        margins[t] = cal.margin(part["lo"].to_numpy(), part["hi"].to_numpy(), part["actual"].to_numpy())
    live, _ = m.forecast_origin(gw, matches, sched, origin, targets=list(TARGETS), drop=DROP, importance_on_test=False)
    _, steps = tp.forecast_origin(gw, matches, sched, origin)
    plays = steps.pivot(index="player_id", columns="step", values="p_play")
    players: dict[str, dict] = {}
    for _, r in live.iterrows():
        q = margins[r["target"]]
        entry = {"value": _num(r["forecast"]),
                 "low": None if q is None else _num(max(r["lo"] - q, 0)),
                 "high": None if q is None else _num(max(r["hi"] + q, 0))}
        players.setdefault(str(int(r["player_id"])), {})[r["target"]] = entry
    for pid, row in plays.iterrows():
        players.setdefault(str(int(pid)), {})["plays"] = [_num(row[k]) for k in range(1, b.HORIZON + 1)]
    return {"model_version": FORECAST_VERSION, "origin_gameweek": origin,
            "gameweeks": [origin + k for k in range(1, b.HORIZON + 1)], "coverage": cal.TARGET_COVERAGE,
            "targets": list(TARGETS), "margins": {t: _num(v) for t, v in margins.items()},
            "calibration_rows": {t: int((honest["target"] == t).sum()) for t in TARGETS},
            "players": players}


def build(database: Path, archive: Path | None, now: datetime | None = None) -> dict:
    data = frames.load(database)
    season = data.dataset["latest_final_season_id"]
    origin = int(data.dataset["latest_final_gameweek_number"])
    gw = frames.gameweek_frame(data.matches, data.stat_codes)
    gw = gw[gw["gameweek_number"] <= origin]
    sched = feat.schedule(database, season, archive)
    created = (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return {"schema": store.SCHEMA, "created_utc": created, "dataset_version": int(data.dataset["version"]),
            "season_id": season, "data_gameweek": origin,
            "percentiles": percentiles_section(data, SimilaritySettings().min_minutes),
            "forecast": forecast_section(gw, data.matches, sched, origin),
            "types": types_section(data, SimilaritySettings().floor_min_minutes)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ml.serve", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database", type=Path, default=frames.DEFAULT_DATABASE)
    ap.add_argument("--archive", type=Path, default=frames.DEFAULT_DATABASE.parent / "raw" / "fpl")
    ap.add_argument("--out", type=Path, default=None, help="default: insights/ next to the database")
    ap.add_argument("--force", action="store_true", help="build even if this dataset already has an artifact")
    args = ap.parse_args(argv)
    out = args.out or store.default_dir(args.database)
    version = int(frames.load(args.database).dataset["version"])
    have = store.InsightStore(out).current()
    if have is not None and int(have.body["dataset_version"]) == version and not args.force:
        print(f"insights: dataset {version} already has an artifact ({have.path.name}); nothing to do")
        return 0
    artifact = build(args.database, args.archive if args.archive and args.archive.exists() else None)
    path = store.write(out, artifact)
    f, p = artifact["forecast"], artifact["percentiles"]
    print(f"insights: wrote {path.name}: percentiles for {len(p['players'])} players, forecasts for "
          f"{len(f['players'])} players from gameweek {f['origin_gameweek']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
