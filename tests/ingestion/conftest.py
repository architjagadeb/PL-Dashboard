from __future__ import annotations

from pathlib import Path

import pytest

from backend.database.connection import connect
from backend.database.migrate import migrate
from backend.ingestion.pipeline import ingest

from .archive_builder import base_data, write_run

RUN_1, RUN_2, RUN_0 = "20261216T154842Z", "20261223T101500.123456Z", "20261201T090000Z"


@pytest.fixture
def archive(tmp_path) -> Path:
    root = tmp_path / "archive"
    root.mkdir()
    return root


@pytest.fixture
def db(tmp_path) -> Path:
    path = tmp_path / "store.sqlite"
    c = connect(path)
    migrate(c)
    c.close()
    return path


@pytest.fixture
def data():
    return base_data()


@pytest.fixture
def run(archive, db, tmp_path):
    """Write a run from ``data`` and ingest it."""
    def _run(run_id, data, *, dry_run=False, **write_kwargs):
        write_run(archive, run_id, data, **write_kwargs)
        return ingest(archive, db, run_id, dry_run=dry_run, log_path=tmp_path / "ingestion.log")
    return _run


@pytest.fixture
def query(db):
    def _query(sql, *params):
        c = connect(db)
        try:
            return c.execute(sql, params).fetchall()
        finally:
            c.close()
    return _query
