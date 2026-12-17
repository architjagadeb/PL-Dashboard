"""Migration runner behaviour (ADR-0002 requirements 2–5 and 8)."""

import shutil

import pytest

from backend.database.connection import connect
from backend.database.migrate import MIGRATIONS_DIR, MigrationError, discover, migrate


def tables(c):
    return {r[0] for r in c.execute("SELECT name FROM sqlite_schema WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}


def test_fresh_database_gets_every_migration(tmp_path):
    c = connect(tmp_path / "a.sqlite")
    assert migrate(c) == [m.version for m in discover()]
    assert [r[0] for r in c.execute("SELECT version FROM schema_migration ORDER BY version")] == [1, 2, 3]
    assert len(tables(c)) == 21
    c.close()


def test_second_run_applies_nothing(tmp_path):
    c = connect(tmp_path / "a.sqlite")
    migrate(c)
    assert migrate(c) == []
    c.close()


@pytest.fixture
def migration_dir(tmp_path):
    d = tmp_path / "migrations"
    shutil.copytree(MIGRATIONS_DIR, d)
    return d


def test_failed_migration_rolled_back_and_later_ones_not_run(tmp_path, migration_dir):
    (migration_dir / "0004_partial.sql").write_text(
        "CREATE TABLE created_then_rolled_back (x INTEGER) STRICT;\n"
        "INSERT INTO provider VALUES ('X', 'rolled back');\n"
        "INSERT INTO no_such_table VALUES (1);\n"
    )
    (migration_dir / "0005_after.sql").write_text("CREATE TABLE never_created (x INTEGER) STRICT;\n")
    c = connect(tmp_path / "a.sqlite")
    with pytest.raises(MigrationError, match="0004_partial.sql failed and was rolled back"):
        migrate(c, migration_dir)
    assert not c.in_transaction
    assert [r[0] for r in c.execute("SELECT version FROM schema_migration ORDER BY version")] == [1, 2, 3]
    assert {"created_then_rolled_back", "never_created"}.isdisjoint(tables(c))
    assert c.execute("SELECT count(*) FROM provider WHERE provider_code = 'X'").fetchone()[0] == 0
    c.close()


def test_failure_in_first_migration_leaves_empty_database(tmp_path, migration_dir):
    sql = (migration_dir / "0001_initial_schema.sql").read_text()
    (migration_dir / "0001_initial_schema.sql").write_text(sql + "\nSELECT RAISE(ABORT, 'boom');\n")
    c = connect(tmp_path / "a.sqlite")
    with pytest.raises(MigrationError):
        migrate(c, migration_dir)
    assert tables(c) == set()  # DDL rolled back too: no partially migrated schema
    c.close()


def test_recorded_migration_must_match_files(tmp_path, migration_dir):
    c = connect(tmp_path / "a.sqlite")
    migrate(c, migration_dir)
    (migration_dir / "0002_reference_data.sql").rename(migration_dir / "0002_renamed.sql")
    with pytest.raises(MigrationError, match="does not match"):
        migrate(c, migration_dir)
    c.close()


def test_database_newer_than_files_refused(tmp_path, migration_dir):
    c = connect(tmp_path / "a.sqlite")
    migrate(c, migration_dir)
    (migration_dir / "0003_statistic_availability.sql").unlink()
    with pytest.raises(MigrationError, match="does not match"):
        migrate(c, migration_dir)
    c.close()


def test_version_gap_refused(migration_dir):
    (migration_dir / "0005_gap.sql").write_text("SELECT 1;\n")
    with pytest.raises(MigrationError, match="without gaps"):
        discover(migration_dir)


def test_bad_file_name_refused(migration_dir):
    (migration_dir / "3_bad.sql").write_text("SELECT 1;\n")
    with pytest.raises(MigrationError, match="badly named"):
        discover(migration_dir)


@pytest.mark.parametrize(
    "statement",
    ["PRAGMA foreign_keys = OFF;", "COMMIT;", "BEGIN;", "VACUUM;", "ROLLBACK;", "PRAGMA journal_mode = DELETE;"],
)
def test_non_transactional_statements_refused(tmp_path, migration_dir, statement):
    (migration_dir / "0004_unsafe.sql").write_text(f"CREATE TABLE z (x INTEGER) STRICT;\n{statement}\n")
    c = connect(tmp_path / "a.sqlite")
    with pytest.raises(MigrationError, match="cannot run inside a transaction"):
        migrate(c, migration_dir)
    assert "z" not in tables(c)
    c.close()


def test_trigger_bodies_are_not_mistaken_for_transaction_control(tmp_path, migration_dir):
    (migration_dir / "0004_trigger.sql").write_text(
        "CREATE TRIGGER provider_no_delete BEFORE DELETE ON provider\nBEGIN\n"
        "    SELECT RAISE(ABORT, 'no');\nEND;\n"
    )
    c = connect(tmp_path / "a.sqlite")
    assert migrate(c, migration_dir)[-1] == 4
    c.close()


def test_open_transaction_refused(tmp_path):
    c = connect(tmp_path / "a.sqlite")
    c.execute("BEGIN")
    with pytest.raises(MigrationError, match="no open transaction"):
        migrate(c)
    c.execute("ROLLBACK")
    c.close()
