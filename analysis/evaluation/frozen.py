"""Frozen evaluation inputs: the dataset read once, hashed, and used by every later step.

Why: the temporary reader (analysis/eda/source.py) can read only the CURRENT dataset version, and the
daily update advances it. Unblinding must rebuild exactly the lists the reviewer rated, so every step
after the freeze reads these files, never the database. The files contain names and internal player
keys: they belong under data/analysis/ (git-ignored, BR-11) and are never committed.

Pools are the Phase 5.3 full-season pools (analysis.similarity.pools.Data.season, including its
missing-value rule) at `config.level`; feature sets are the Phase 5.2 candidate sets at that level.
Display data (name, club, position) is read here, read-only, because review packets need it; the
temporary reader deliberately reads no names.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from analysis.eda.frames import POSITIONS
from analysis.eda.source import DatasetMismatch, _connect_read_only, read_snapshot
from analysis.evaluation.locks import LockError, sha256_file
from analysis.similarity.pools import Data

FILES = ("dataset.json", "pools.csv", "sets.csv", "people.csv", "missing_log.csv")
LOCK = "FROZEN.json"

_PEOPLE_SQL = ("SELECT ps.player_id, p.display_name AS name, c.short_name AS club, ps.position_code AS position"
               " FROM player_season AS ps JOIN player AS p ON p.player_id = ps.player_id"
               " LEFT JOIN club AS c ON c.club_id = ps.club_id"
               " WHERE ps.season_id = ? AND (? = 1 OR ps.lifecycle_status = 'active') ORDER BY ps.player_id")


@dataclass(frozen=True)
class Frozen:
    dataset: dict              # version, finish time, latest final season and gameweek, level
    pools: pd.DataFrame        # position, player_id, minutes, then every rate code per 90 (pool members only)
    sets: pd.DataFrame         # set, position, order, feature (feature order as in Phase 5.2)
    people: pd.DataFrame       # player_id, name, club, position, minutes (every season player; display only)
    missing_log: pd.DataFrame  # Phase 5.3 missing-value log for the frozen pools

    @property
    def codes(self) -> list[str]:
        return [c for c in self.pools.columns if c not in ("position", "player_id", "minutes")]

    def pool(self, position: str) -> pd.DataFrame:
        """One position's pool, indexed by player_id, in player_id order (the 5.3 row order)."""
        p = self.pools[self.pools["position"] == position].set_index("player_id").sort_index()
        return p.drop(columns="position")

    def features(self, feature_set: str, position: str) -> list[str]:
        s = self.sets[(self.sets["set"] == feature_set) & (self.sets["position"] == position)]
        return list(s.sort_values("order")["feature"])


def _people(database: Path, config, version: int) -> pd.DataFrame:
    conn = _connect_read_only(database)
    try:
        conn.execute("BEGIN")
        row = conn.execute("SELECT dataset_version FROM current_dataset").fetchone()
        if row is None or int(row[0]) != version:
            raise DatasetMismatch("the dataset changed while freezing; run the freeze again")
        return pd.read_sql_query(_PEOPLE_SQL, conn, params=(config.season_id, int(config.include_inactive)))
    finally:
        conn.close()


def freeze_from_db(database: Path, config) -> Frozen:
    snapshot = read_snapshot(Path(database), config.primary)
    data = Data(snapshot, config.primary)
    pools, sets = [], []
    for position in POSITIONS:
        rates = data.season(position, config.level)
        if rates["ict_index"].isna().any():
            # the ICT control needs every pool member's ICT index; never imputed (5.3 missing-value rule)
            raise ValueError(f"missing ict_index in the {position} pool: the ICT control cannot be built")
        frame = rates[data.codes].copy()
        frame.insert(0, "minutes", data.totals.loc[frame.index, "minutes"].astype(float))
        frame.insert(0, "player_id", frame.index.astype(int))
        frame.insert(0, "position", position)
        pools.append(frame.reset_index(drop=True))
        for fs in config.sets:
            for order, feature in enumerate(data.features(fs, position, config.level)):
                sets.append({"set": fs, "position": position, "order": order, "feature": feature})
    people = _people(Path(database), config, snapshot.dataset["version"])
    people["minutes"] = people["player_id"].map(data.totals["minutes"]).fillna(0).astype(float)
    dataset = {**snapshot.dataset, "season_id": config.season_id, "level": config.level}
    return Frozen(dataset, pd.concat(pools, ignore_index=True), pd.DataFrame(sets), people,
                  data.missing_log())


def write(frozen: Frozen, directory: Path) -> dict:
    """Write the frozen inputs and their hashes. Refuses to overwrite an existing freeze."""
    directory = Path(directory)
    if (directory / LOCK).exists():
        raise LockError(f"{directory} already holds frozen inputs; a freeze cannot be replaced")
    if directory.exists() and any(directory.iterdir()):
        raise LockError(f"{directory} is not empty (an interrupted freeze?); inspect it before freezing again")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "dataset.json").write_text(json.dumps(frozen.dataset, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for name in ("pools", "sets", "people", "missing_log"):
        getattr(frozen, name).to_csv(directory / f"{name}.csv", index=False, lineterminator="\n")
    record = {"files": {f: sha256_file(directory / f) for f in FILES}}
    (directory / LOCK).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def read(directory: Path) -> Frozen:
    """Read frozen inputs after checking every file against its recorded hash."""
    directory = Path(directory)
    if not (directory / LOCK).exists():
        raise LockError(f"no frozen inputs at {directory}")
    record = json.loads((directory / LOCK).read_text(encoding="utf-8"))
    for f in FILES:
        if not (directory / f).exists() or sha256_file(directory / f) != record["files"][f]:
            raise LockError(f"frozen input {f} has changed since the freeze")
    dataset = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
    pools = pd.read_csv(directory / "pools.csv")
    people = pd.read_csv(directory / "people.csv", keep_default_na=False, na_values=[""])
    return Frozen(dataset, pools, pd.read_csv(directory / "sets.csv"), people, pd.read_csv(directory / "missing_log.csv"))


def digest(directory: Path) -> str:
    """Identifies one freeze: the hash of its lock file (which holds every file's hash)."""
    return sha256_file(Path(directory) / LOCK)


def read_checked(directory: Path, config) -> Frozen:
    """read(), plus a check that the freeze is the dataset, season and pool level `config` expects."""
    fz = read(directory)
    expected = {"version": config.dataset_version, "season_id": config.season_id, "level": config.level}
    actual = {key: fz.dataset.get(key) for key in expected}
    if actual != expected:
        raise DatasetMismatch(f"frozen inputs are {actual}, but the configuration expects {expected}")
    return fz
