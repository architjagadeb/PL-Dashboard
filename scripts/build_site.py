"""Build .site/, the folder uploaded to Vercel. Nothing is uploaded by this script.

    uv run python scripts/build_site.py [--skip-web]
    vercel deploy --cwd .site            a private preview; add --prod to change the public site

The folder is made apart from the repository because it holds FPL data, which never goes into git:
the built website (public/, served by Vercel's CDN), the API's code, a copy of the current dataset and
the newest insights file. Vercel's project link (.site/.vercel) is kept between builds.
"""

from __future__ import annotations

import argparse
import os
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from backend.api.public import SECURITY  # noqa: E402
from backend.insights.store import InsightStore, default_dir  # noqa: E402
from backend.similarity.read_model import DEFAULT_DATABASE  # noqa: E402

OUT = REPO / ".site"
PACKAGES = ("backend/api", "backend/database", "backend/insights", "backend/similarity", "backend/transformations",
            "analysis/eda", "analysis/features", "analysis/similarity")     # what the API imports; check() proves it
REGION = "lhr1"     # London

APP = '''"""Vercel's entry point (written by scripts/build_site.py)."""
import os
from pathlib import Path

from backend.api.public import create_public_app

HERE = Path(__file__).resolve().parent
NAMES = ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL", "VERCEL_URL")     # set by Vercel, without https://
hosts = [os.environ[n] for n in NAMES if os.environ.get(n)]
app = create_public_app(HERE / "data/pl_dashboard.sqlite", *hosts, site=HERE / "site")
'''


def vercel_config() -> dict:
    """The CDN serves the website's files, so their headers are set here as well as in backend/api/public.py."""
    return {
        "$schema": "https://openapi.vercel.sh/vercel.json",
        "framework": "fastapi",
        "regions": [REGION],
        # A page address without a file gets the app. A missing asset stays a 404.
        "rewrites": [{"source": "/((?!api/|assets/|healthz).*)", "destination": "/index.html"}],
        "headers": [
            {"source": "/(.*)", "headers": [{"key": k, "value": v} for k, v in SECURITY.items()]},
            {"source": "/assets/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
        ],
    }


def copy_database(source: Path, target: Path) -> None:
    """A consistent single file. The live one is in WAL mode, which cannot be opened on a read-only disk."""
    conn = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True, autocommit=True)
    try:
        conn.execute("VACUUM INTO ?", (str(target),))
    finally:
        conn.close()
    conn = sqlite3.connect(target, autocommit=True)
    try:
        mode = conn.execute("PRAGMA journal_mode = DELETE").fetchone()[0]
        check = conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()
    if (mode, check) != ("delete", "ok"):
        raise RuntimeError(f"the database copy is not usable: journal mode {mode}, integrity {check}")


def build(database: Path, dist: Path, out: Path, requirements: str) -> None:
    artifact = InsightStore(default_dir(database)).current()
    if artifact is None:
        raise FileNotFoundError(f"no insights file in {default_dir(database)}")
    if not (dist / "index.html").is_file():
        raise FileNotFoundError(f"no built website in {dist}")
    out.mkdir(exist_ok=True)
    for name in ("analysis", "backend", "data", "public", "site"):
        shutil.rmtree(out / name, ignore_errors=True)
    for top in ("analysis", "backend"):
        (out / top).mkdir()
        shutil.copy2(REPO / top / "__init__.py", out / top)
    for package in PACKAGES:
        for source in (REPO / package).rglob("*.py"):
            target = out / source.relative_to(REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    shutil.copytree(dist, out / "public")
    (out / "site").mkdir()
    shutil.copy2(dist / "index.html", out / "site")
    (out / "data/insights").mkdir(parents=True)
    copy_database(database, out / "data/pl_dashboard.sqlite")
    shutil.copy2(artifact.path, out / "data/insights")
    (out / "app.py").write_text(APP)
    (out / "requirements.txt").write_text(requirements)
    (out / ".python-version").write_text(f"{sys.version_info.major}.{sys.version_info.minor}\n")
    (out / "vercel.json").write_text(json.dumps(vercel_config(), indent=2) + "\n")


CHECK = '''
from fastapi.testclient import TestClient
from app import app
c = TestClient(app, base_url="https://check.example")
def get(path):
    r = c.get(path)
    assert r.status_code == 200, (path, r.status_code, r.text[:200])
    return r
player = get("/api/v1/players?limit=1&sort=minutes").json()["items"][0]["player_id"]
for path in ("", "/similar", "/percentiles", "/forecast", "/gameweeks"):
    get(f"/api/v1/players/{player}{path}")
for path in ("/", f"/players/{player}", "/api/v1/reference", "/api/v1/types?position=MID",
             "/api/v1/leaders?metric=goals_scored"):
    get(path)
'''


def check(out: Path) -> None:
    """Start the folder on its own, without the repository on the path, and ask for one page of each kind."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"VERCEL_URL": "check.example"}
    subprocess.run([sys.executable, "-B", "-c", CHECK], cwd=out, env=env, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--skip-web", action="store_true", help="use web/dist as it is")
    ap.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = ap.parse_args()
    if not args.skip_web:
        subprocess.run(["npm", "run", "build"], cwd=REPO / "web", check=True)
    requirements = subprocess.run(
        ["uv", "export", "--frozen", "--no-default-groups", "--no-hashes", "--no-header", "--no-annotate"],
        cwd=REPO, check=True, capture_output=True, text=True).stdout
    build(args.database, REPO / "web/dist", OUT, requirements)
    check(OUT)
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"{OUT} is ready ({size:.1f} MB). Nothing has been uploaded.")


if __name__ == "__main__":
    main()
