"""Read-only store of ML insight artifacts (Stage 7): position percentiles and forecasts.

The batch step (ml/serve, run after each successful daily update) writes one JSON file per build:

    data/insights/insights-d<dataset version>-<created, UTC>.json

written to a temporary name and renamed, so a reader never sees half a file. The API never imports the
ML code or its libraries: it only reads these files.

Which artifact is served: the newest file (by its created time) that parses and has every required
key. A failed or corrupt build therefore leaves the previous artifact in service. Each response says
how old the artifact is and whether it was built from the dataset the API is serving now ("stale").
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = 1
PREFIX = "insights-"
REQUIRED = ("schema", "created_utc", "dataset_version", "data_gameweek", "percentiles", "forecast")
KEEP = 10     # "types" (player types) is optional, so artifacts from before it are still served


def default_dir(database: Path) -> Path:
    """Next to the database: data/insights/ for the real store, a temporary folder in tests."""
    return Path(database).parent / "insights"


def file_name(dataset_version: int, created: datetime) -> str:
    return f"{PREFIX}d{dataset_version}-{created.strftime('%Y%m%dT%H%M%S%fZ')}.json"


def write(directory: Path, artifact: dict) -> Path:
    """Atomic write (temporary file, then rename); keeps the newest KEEP artifacts."""
    directory.mkdir(parents=True, exist_ok=True)
    created = datetime.fromisoformat(artifact["created_utc"].replace("Z", "+00:00"))
    path = directory / file_name(artifact["dataset_version"], created)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(artifact, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)
    for old in sorted(_files(directory), key=lambda p: p.name.split("-", 2)[2])[:-KEEP]:
        old.unlink(missing_ok=True)
    return path


def _files(directory: Path) -> list[Path]:
    return [p for p in Path(directory).glob(f"{PREFIX}*.json") if p.is_file()]


def _valid(body) -> bool:
    return isinstance(body, dict) and body.get("schema") == SCHEMA and all(k in body for k in REQUIRED)


@dataclass(frozen=True)
class Artifact:
    path: Path
    body: dict

    @property
    def created(self) -> datetime:
        return datetime.fromisoformat(self.body["created_utc"].replace("Z", "+00:00"))

    def status(self, serving_dataset_version: int | str, now: datetime | None = None) -> dict:
        now = now or datetime.now(UTC)
        age = now - self.created
        return {"created_utc": self.body["created_utc"], "dataset_version": str(self.body["dataset_version"]),
                "data_gameweek": self.body["data_gameweek"],
                "age_hours": round(age.total_seconds() / 3600, 1),
                "stale": str(self.body["dataset_version"]) != str(serving_dataset_version)}


class InsightStore:
    """Newest valid artifact in ``directory``; re-read only when the folder's files change."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self._lock = threading.Lock()
        self._key: tuple | None = None
        self._current: Artifact | None = None

    def current(self) -> Artifact | None:
        files = _files(self.directory) if self.directory.exists() else []
        key = tuple(sorted((p.name, p.stat().st_mtime_ns) for p in files))
        with self._lock:
            if key != self._key:
                self._current, self._key = self._load(files), key
            return self._current

    @staticmethod
    def _load(files: list[Path]) -> Artifact | None:
        for path in sorted(files, key=lambda p: p.name.split("-", 2)[2], reverse=True):   # newest created first
            try:
                body = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if _valid(body):
                return Artifact(path, body)
        return None
