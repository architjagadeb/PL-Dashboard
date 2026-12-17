"""Small, project-specific migration runner (ADR-0002; not a general framework).

Migration files live in ``migrations/`` and are named ``NNNN_name.sql``. Each pending
file runs in its own ``BEGIN IMMEDIATE`` transaction, together with the row that
records it in ``schema_migration``. A failure rolls that transaction back and stops:
no version is recorded and no later migration runs (requirement 5).

Usage:  python -m backend.database.migrate PATH_TO_DATABASE
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from backend.database.connection import connect

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_FILE_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
# Statements that must not appear in a migration file: transaction control (the runner owns
# the transaction) and statements SQLite cannot run inside one (requirement 4). Only checked
# at the start of a statement, so a trigger's BEGIN … END body is not matched.
_NON_TRANSACTIONAL = re.compile(
    r"(?:^|;)\s*(BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|END\s+TRANSACTION|VACUUM|ATTACH|DETACH"
    r"|PRAGMA\s+(?:foreign_keys|journal_mode|legacy_alter_table))\b",
    re.I,
)


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    path: Path

    def sql(self) -> str:
        return self.path.read_text(encoding="utf-8")


def utc_now() -> str:
    """Fixed-width UTC timestamp (R-3)."""
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        match = _FILE_NAME.match(path.name)
        if not match:
            raise MigrationError(f"badly named migration file: {path.name}")
        migrations.append(Migration(int(match.group(1)), match.group(2), path))
    versions = [m.version for m in migrations]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError(f"migration versions must run 1, 2, 3… without gaps; found {versions}")
    return migrations


def applied(conn: sqlite3.Connection) -> dict[int, str]:
    exists = conn.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'schema_migration'"
    ).fetchone()
    if not exists:
        return {}
    return dict(conn.execute("SELECT version, name FROM schema_migration ORDER BY version"))


def migrate(conn: sqlite3.Connection, directory: Path = MIGRATIONS_DIR) -> list[int]:
    """Apply pending migrations in order. Returns the versions applied."""
    if conn.in_transaction:
        raise MigrationError("migrate() needs a connection with no open transaction")
    available = discover(directory)
    done = applied(conn)
    known = {m.version: m.name for m in available}
    for version, name in done.items():
        if known.get(version) != name:
            raise MigrationError(
                f"database records migration {version:04d}_{name}, which does not match the migration files"
            )
    newly_applied = []
    for migration in available:
        if migration.version in done:
            continue
        sql = migration.sql()
        if _NON_TRANSACTIONAL.search(_strip_comments(sql)):
            raise MigrationError(
                f"{migration.path.name} contains a statement that cannot run inside a transaction; "
                "explicit handling must be added to the runner first (ADR-0002 requirement 4)"
            )
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migration (version, name, applied_at_utc) VALUES (?, ?, ?)",
                (migration.version, migration.name, utc_now()),
            )
            conn.execute("COMMIT")
        except Exception as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise MigrationError(f"migration {migration.path.name} failed and was rolled back: {exc}") from exc
        newly_applied.append(migration.version)
    return newly_applied


def _strip_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m backend.database.migrate PATH_TO_DATABASE", file=sys.stderr)
        return 2
    conn = connect(args[0])
    try:
        versions = migrate(conn)
    finally:
        conn.close()
    print(f"applied: {', '.join(f'{v:04d}' for v in versions) or 'nothing (up to date)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
