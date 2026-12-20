"""The default /similar endpoint is unchanged by Stage 7 (PROPOSAL_FEWER_MINUTES_TOGGLE section 3.5).

tests/api/snapshots/similar_synthetic.json was written from the endpoint BEFORE the V1.1 extended
endpoint was added (2026-12-19), for every player of the synthetic dataset. Synthetic data only (BR-11).
Regenerate only deliberately: SNAPSHOT_WRITE=1 uv run pytest tests/api/test_similar_snapshot.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.api import app as app_module
from backend.similarity import read_model
from tests.api.test_players import BASE
from tests.api.test_similar import S, URL
from tests.similarity.test_similarity import db  # noqa: F401

SNAPSHOT = Path(__file__).parent / "snapshots" / "similar_synthetic.json"


def responses(db):  # noqa: F811
    client = TestClient(app_module.create_app(db, similarity_settings=S), base_url=BASE)
    out = {}
    for pid in sorted(int(i) for i in read_model.load(db).players.index):
        body = client.get(URL.format(pid)).json()
        body["meta"].pop("data_as_of", None)          # the synthetic ingestion time
        out[str(pid)] = body
    return out


def test_default_similar_is_byte_for_byte_unchanged(db):  # noqa: F811
    now = responses(db)
    if os.environ.get("SNAPSHOT_WRITE") == "1":
        SNAPSHOT.write_text(json.dumps(now, indent=1, sort_keys=True))
        pytest.skip("snapshot written")
    assert json.dumps(now, sort_keys=True) == json.dumps(json.loads(SNAPSHOT.read_text()), sort_keys=True)
