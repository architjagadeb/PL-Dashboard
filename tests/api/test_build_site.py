"""The upload folder (scripts/build_site.py) works on its own, on synthetic data."""

from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.api.test_players import db  # noqa: F401  (module-scoped synthetic database)

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/build_site.py"
spec = importlib.util.spec_from_file_location("build_site", SCRIPT)
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)

INSIGHTS = {"schema": 1, "created_utc": "2026-01-01T00:00:00Z", "dataset_version": 1, "data_gameweek": 1,
            "percentiles": {}, "forecast": {}}


@pytest.fixture
def folder(db, tmp_path):  # noqa: F811
    data = tmp_path / "data"
    (data / "insights").mkdir(parents=True)
    build_site.copy_database(Path(db), data / "pl.sqlite")
    sqlite3.connect(data / "pl.sqlite").execute("PRAGMA journal_mode = WAL")      # as the live file is
    for day in ("20260101", "20260102"):
        (data / f"insights/insights-d1-{day}T000000000000Z.json").write_text(json.dumps(INSIGHTS))
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>app</title>")
    out = tmp_path / "out"
    (out / ".vercel").mkdir(parents=True)
    (out / ".vercel/project.json").write_text("{}")
    (out / "public").mkdir()
    (out / "public/old.js").write_text("from the last build")
    build_site.build(data / "pl.sqlite", dist, out, "fastapi\n")
    return out


def test_only_what_the_site_needs_is_copied(folder):
    assert (folder / ".vercel/project.json").is_file()                   # the project link survives a rebuild
    assert not (folder / "public/old.js").exists()
    assert [p.name for p in (folder / "data/insights").iterdir()] == ["insights-d1-20260102T000000000000Z.json"]
    assert sorted(p.name for p in (folder / "data").iterdir()) == ["insights", "pl_dashboard.sqlite"]
    header = (folder / "data/pl_dashboard.sqlite").read_bytes()[18:20]
    assert header == b"\x01\x01"                                         # not WAL: opens on a read-only disk


def test_the_folder_runs_without_the_repository(folder):
    code = ("from fastapi.testclient import TestClient; from app import app; "
            "c = TestClient(app, base_url='https://site.example'); "
            "print(c.get('/').status_code, c.get('/api/v1/reference').status_code)")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"VERCEL_URL": "site.example"}
    run = subprocess.run([sys.executable, "-B", "-c", code], cwd=folder, env=env, capture_output=True, text=True)
    assert run.stdout.split() == ["200", "200"], run.stderr
