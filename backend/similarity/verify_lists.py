"""Local check that the default Similar endpoint still returns the reviewed lists (PROPOSAL_FEWER_MINUTES_TOGGLE 5).

    uv run python -m backend.similarity.verify_lists

For every query player in the Phase 5.4 review (data/analysis/similarity-review/dataset-3/diagnostics/
pairs.csv, git-ignored), it calls GET /api/v1/players/{id}/similar in-process on the local database and
compares the ordered candidates and their distances (to 4 decimals, as the API rounds). It prints counts
only, never names or lists (BR-11): "153 of 153 identical".

Meaningful only while the API serves dataset 3, the dataset the lists were reviewed on; on a newer
dataset it says so and compares anyway (differences are then expected).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.similarity.read_model import DEFAULT_DATABASE

PAIRS = Path("data/analysis/similarity-review/dataset-3/diagnostics/pairs.csv")
REVIEWED_DATASET = "3"


def verify(database: Path, pairs: Path) -> tuple[int, int, str]:
    reviewed = pd.read_csv(pairs)
    client = TestClient(create_app(database), base_url="http://localhost:8000")
    same, version = 0, ""
    queries = sorted(reviewed["query_id"].unique())
    for q in queries:
        body = client.get(f"/api/v1/players/{int(q)}/similar").json()
        version = body["meta"]["dataset_version"]
        got = [(int(r["player"]["player_id"]), round(r["score"], 4)) for r in body.get("results", [])]
        want = reviewed[reviewed["query_id"] == q].sort_values("rank")
        expected = [(int(c), round(float(d), 4)) for c, d in zip(want["candidate_id"], want["distance"])]
        same += got == expected
    return same, len(queries), version


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m backend.similarity.verify_lists", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    ap.add_argument("--pairs", type=Path, default=PAIRS)
    args = ap.parse_args(argv)
    if not args.pairs.exists():
        print(f"verify_lists: {args.pairs} not found (the reviewed lists are local only)")
        return 2
    same, total, version = verify(args.database, args.pairs)
    note = "" if version == REVIEWED_DATASET else f" (serving dataset {version}, reviewed on dataset 3: differences expected)"
    print(f"verify_lists: {same} of {total} identical{note}")
    return 0 if same == total else 1


if __name__ == "__main__":
    sys.exit(main())
