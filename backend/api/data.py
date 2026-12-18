"""The committed dataset the API answers from: one dataset per response (API_DESIGN 8).

The read model is loaded read-only and kept until a newer dataset is committed; a cheap version check
on each request decides whether to reload. Readers never see an ingestion in progress (WAL snapshot).
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from backend.similarity import read_model

# C5 metric definitions are not versioned yet (OQ-08 open); the API carries this opaque marker.
METRIC_DEFINITIONS_VERSION = "unversioned"


class NoDataset(RuntimeError):
    """No ingestion has been committed yet (503 no_dataset)."""


class StoreUnavailable(RuntimeError):
    """The database cannot be read (503 store_unavailable)."""


@dataclass(frozen=True)
class Dataset:
    model: read_model.ReadModel

    @property
    def meta(self) -> dict:
        d = self.model.dataset
        as_of = str(d["finished_at_utc"])
        if "." in as_of:                       # 2026-12-17T11:18:12.014942Z -> 2026-12-17T11:18:12Z
            as_of = as_of.split(".")[0] + "Z"
        return {"dataset_version": str(d["version"]), "data_as_of": as_of,
                "latest_final_gameweek": d.get("latest_final_gameweek_number"),
                "metric_definitions_version": METRIC_DEFINITIONS_VERSION}


class DataSource:
    def __init__(self, database: Path):
        self.database = Path(database)
        self._lock = threading.Lock()
        self._current: Dataset | None = None

    def _version(self) -> int | None:
        if not self.database.exists():
            raise StoreUnavailable("database not found")
        try:
            conn = read_model._read_only(self.database)
            try:
                row = conn.execute("SELECT dataset_version FROM current_dataset").fetchone()
            finally:
                conn.close()
        except sqlite3.Error as e:
            raise StoreUnavailable("database cannot be read") from e
        return None if row is None else int(row[0])

    def current(self) -> Dataset:
        version = self._version()
        if version is None:
            raise NoDataset("no dataset has been committed yet")
        with self._lock:
            if self._current is None or self._current.model.dataset["version"] != version:
                try:
                    self._current = Dataset(read_model.load(self.database))
                except read_model.ReadModelError as e:
                    raise StoreUnavailable(str(e)) from e
            return self._current
