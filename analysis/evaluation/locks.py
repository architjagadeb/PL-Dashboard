"""Content locks: a file's SHA-256 recorded at a point in time, verified before later steps run."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path


class LockError(Exception):
    """A required lock is missing, or the locked file has changed since it was locked."""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def lock(path: Path, lock_path: Path, *, purpose: str) -> dict:
    """Record the file's hash. Refuses to overwrite an existing lock (a lock is final)."""
    path, lock_path = Path(path), Path(lock_path)
    if lock_path.exists():
        raise LockError(f"{lock_path} already exists: a lock cannot be replaced")
    record = {"file": path.name, "sha256": sha256_file(path), "purpose": purpose,
              "locked_at_utc": dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")}
    lock_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def verify(path: Path, lock_path: Path) -> dict:
    path, lock_path = Path(path), Path(lock_path)
    if not lock_path.exists():
        raise LockError(f"no lock at {lock_path}: lock {path.name} first")
    record = json.loads(lock_path.read_text(encoding="utf-8"))
    if record.get("file") != path.name:
        raise LockError(f"{lock_path} locks {record.get('file')}, not {path.name}")
    if not path.exists() or sha256_file(path) != record["sha256"]:
        raise LockError(f"{path.name} has changed since it was locked")
    return record
