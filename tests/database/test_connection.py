import pytest

from backend.database.connection import DatabaseSetupError, check_sqlite_version, connect


def test_foreign_keys_on_and_verified(tmp_path):
    c = connect(tmp_path / "a.sqlite")
    assert c.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    c.close()


def test_wal_mode_for_file_database(tmp_path):
    c = connect(tmp_path / "a.sqlite")
    assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    c.close()


def test_no_implicit_transactions(tmp_path):
    c = connect(tmp_path / "a.sqlite")
    c.execute("CREATE TABLE t (x INTEGER) STRICT")
    c.execute("INSERT INTO t VALUES (1)")
    assert not c.in_transaction  # autocommit=True: the module never opens a transaction itself
    c.close()


@pytest.mark.parametrize("version", ["3.36.9", "3.8.0", "2.99.99"])
def test_old_sqlite_rejected(version):
    with pytest.raises(DatabaseSetupError):
        check_sqlite_version(version)


@pytest.mark.parametrize("version", ["3.37.0", "3.50.4", "4.0.0"])
def test_supported_sqlite_accepted(version):
    check_sqlite_version(version)
