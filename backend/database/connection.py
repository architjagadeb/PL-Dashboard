"""Opening C4 connections with the settings in RELATIONAL_SCHEMA.md section 3."""

from __future__ import annotations

import sqlite3
from pathlib import Path

MIN_SQLITE_VERSION = (3, 37, 0)  # STRICT tables


class DatabaseSetupError(RuntimeError):
    """The SQLite library or the connection does not meet C4's requirements."""


def check_sqlite_version(version: str = sqlite3.sqlite_version) -> None:
    found = tuple(int(part) for part in version.split("."))
    if found < MIN_SQLITE_VERSION:
        needed = ".".join(map(str, MIN_SQLITE_VERSION))
        raise DatabaseSetupError(f"SQLite {needed} or later is required; found {version}")


def connect(path: str | Path, *, wal: bool = True) -> sqlite3.Connection:
    """Open a connection with explicit transaction control and checked foreign keys.

    - ``autocommit=True``: the sqlite3 module never begins or commits implicitly;
      callers issue BEGIN IMMEDIATE / COMMIT / ROLLBACK themselves (ADR-0002 req. 1).
    - Foreign-key enforcement is switched on and then verified (req. 6).
    - WAL journal mode for file databases (DATA_FLOW D-5); it persists in the file.
    """
    check_sqlite_version()
    conn = sqlite3.connect(path, autocommit=True)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise DatabaseSetupError("foreign-key enforcement could not be enabled")
        if wal and str(path) != ":memory:":
            mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
            if mode.lower() != "wal":
                raise DatabaseSetupError(f"WAL journal mode could not be enabled (got {mode})")
    except Exception:
        conn.close()
        raise
    return conn
