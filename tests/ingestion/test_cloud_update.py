"""The cloud update's own steps (scripts/cloud_update.py), without any network."""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("cloud_update", Path(__file__).resolve().parents[2] / "scripts/cloud_update.py")
cloud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)

NOW = datetime(2026, 1, 10, 12, tzinfo=UTC)


def events(number, final=True):
    return [{"id": number, "is_current": True, "finished": final, "data_checked": final}]


@pytest.mark.parametrize("evs, have, hours, expected", [
    (events(16), 15, 100, True),            # a new gameweek
    (events(16), 15, 1, True),              # even just after an update
    (events(16, final=False), 15, 100, False),
    (events(16), 16, 24, True),             # prices and player status change daily
    (events(16), 16, 12, False),            # the second run of the day
    ([], 0, 100, False),
])
def test_when_an_update_is_due(evs, have, hours, expected):
    assert cloud.due(evs, have, NOW - timedelta(hours=hours), NOW)[0] is expected


def fake_vercel(monkeypatch, content, uid=None, project="p"):
    uid = uid or hashlib.sha1(content).hexdigest()
    def get(url, headers=None):
        if "/v13/" in url:
            return {"id": "d", "projectId": project, "readyState": "READY"}
        if "/v6/" in url:
            return [{"name": "src", "children": [{"name": "data", "children": [{"name": "pl_dashboard.sqlite", "uid": uid}]}]}]
        return {"data": base64.b64encode(content).decode()}
    monkeypatch.setattr(cloud, "get_json", get)


def test_the_live_database_is_checked(monkeypatch):
    fake_vercel(monkeypatch, b"content")
    assert cloud.live_database("t", "o", "p") == b"content"
    with pytest.raises(RuntimeError, match="project"):
        cloud.live_database("t", "o", "another")
    fake_vercel(monkeypatch, b"content", uid="0" * 40)
    with pytest.raises(RuntimeError, match="checksum"):
        cloud.live_database("t", "o", "p")


def test_an_existing_database_is_never_replaced(tmp_path):
    source, target = tmp_path / "a.sqlite", tmp_path / "data/b.sqlite"
    conn = sqlite3.connect(source)
    conn.execute("CREATE TABLE t (x)")
    conn.close()
    cloud.save(source.read_bytes(), target)
    with pytest.raises(FileExistsError):
        cloud.save(b"", target)
    assert target.read_bytes() == source.read_bytes()
