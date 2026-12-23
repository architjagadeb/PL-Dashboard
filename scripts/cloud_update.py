"""The parts of the daily cloud update (.github/workflows/update-site.yml) that are not in the normal update.

    python scripts/cloud_update.py restore    # fetch the live site's database; say whether an update is due
    python scripts/cloud_update.py verify     # check that the live site serves the local dataset

The live upload is the job's memory. Player ids are assigned by the database and saved in people's shortlists,
so the database is carried forward from one upload to the next and never rebuilt from nothing. A run that fails
uploads nothing, so the next one starts from the last good dataset.

`restore` never replaces an existing database. It needs VERCEL_TOKEN, VERCEL_ORG_ID and VERCEL_PROJECT_ID.
Nothing here prints FPL data: the repository's logs are public.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import sys
import time
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATABASE = REPO / "data/pl_dashboard.sqlite"
SITE = "https://pl-player-dashboard.vercel.app"
VERCEL = "https://api.vercel.com"
FPL = "https://fantasy.premierleague.com/api/bootstrap-static/"
FPL_AGENT = "pl-dashboard-archiver/1.0 (personal research; python-urllib)"     # as scripts/archive_fpl_raw.py
FRESH = timedelta(hours=20)     # the day's second run does nothing when the first one worked
DATABASE_PATH = ("src", "data", "pl_dashboard.sqlite")


def get_json(url: str, headers: dict[str, str] | None = None):
    request = urllib.request.Request(url, headers={"Accept": "application/json"} | (headers or {}))
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def find_file(tree: list[dict], path: tuple[str, ...]) -> str:
    """The id (SHA-1) of one file in Vercel's file tree."""
    for node in tree:
        if node["name"] == path[0]:
            return node["uid"] if len(path) == 1 else find_file(node.get("children", []), path[1:])
    raise LookupError(f"the live upload has no {path[-1]}")


def live_database(token: str, team: str, project: str) -> bytes:
    auth, query = {"Authorization": f"Bearer {token}"}, f"?teamId={team}"
    live = get_json(f"{VERCEL}/v13/deployments/{SITE.removeprefix('https://')}{query}", auth)
    if live.get("projectId", project) != project or live.get("readyState") != "READY":
        raise RuntimeError("the live address does not point at a finished upload of this project")
    uid = find_file(get_json(f"{VERCEL}/v6/deployments/{live['id']}/files{query}", auth), DATABASE_PATH)
    content = base64.b64decode(get_json(f"{VERCEL}/v8/deployments/{live['id']}/files/{uid}{query}", auth)["data"])
    if hashlib.sha1(content).hexdigest() != uid:
        raise RuntimeError("the downloaded database does not match its checksum")
    return content


def save(content: bytes, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "xb") as f:       # x: never over an existing database
        f.write(content)
    conn = sqlite3.connect(target)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("the downloaded database is damaged")
    finally:
        conn.close()


def dataset(database: Path) -> tuple[int, int, datetime]:
    """Version, latest final gameweek and source time of the dataset being served."""
    conn = sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)
    try:
        row = conn.execute("SELECT run_id, latest_final_gameweek_number, source_run_time_utc FROM ingestion_run "
                           "WHERE outcome = 'succeeded' ORDER BY run_id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    if row is None:
        raise RuntimeError("the database holds no successful run")
    return row[0], row[1] or 0, datetime.fromisoformat(row[2])


def due(events: list[dict], have: int, source_time: datetime, now: datetime) -> tuple[bool, str]:
    current = next((e for e in events if e["is_current"]), None)
    if current is None:
        return False, "no gameweek has started"
    if not (current["finished"] and current["data_checked"]):
        return False, f"gameweek {current['id']} is not confirmed yet; the site keeps gameweek {have}"
    if current["id"] == have and now - source_time < FRESH:
        return False, f"gameweek {have} is live and was updated in the last {FRESH.seconds // 3600} hours"
    return True, f"updating: gameweek {current['id']} is confirmed, the site has {have}"


def restore() -> None:
    save(live_database(*(os.environ[n] for n in ("VERCEL_TOKEN", "VERCEL_ORG_ID", "VERCEL_PROJECT_ID"))), DATABASE)
    _, have, source_time = dataset(DATABASE)
    needed, why = due(get_json(FPL, {"User-Agent": FPL_AGENT})["events"], have, source_time, datetime.now(UTC))
    print(why)
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a") as f:
            f.write(f"due={str(needed).lower()}\n")


def verify(attempts: int = 10, wait: float = 6) -> None:
    version, gameweek, _ = dataset(DATABASE)
    seen = None
    for attempt in range(attempts):
        if attempt:
            time.sleep(wait)
        try:
            meta = get_json(f"{SITE}/api/v1/reference?check={version}-{attempt}")["meta"]
        except OSError as e:
            seen = type(e).__name__
            continue
        seen = (int(meta["dataset_version"]), meta["latest_final_gameweek"])
        if seen == (version, gameweek):
            print(f"live: dataset {version}, gameweek {gameweek}")
            return
    sys.exit(f"the live site does not serve dataset {version}, gameweek {gameweek} (last answer: {seen})")


if __name__ == "__main__":
    commands = {"restore": restore, "verify": verify}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
