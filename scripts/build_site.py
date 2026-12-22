"""Build .site/, the folder uploaded to Vercel. Nothing is uploaded by this script.

    uv run python scripts/build_site.py [--skip-web] [--no-accounts]
    vercel deploy --cwd .site            a private preview; add --prod to change the public site

Sign-in settings come from web/.env.production.local (web/.env.example lists them). Without them the build
stops, because scout mode would be open to everyone; --no-accounts says that is what you want.

The folder is made apart from the repository because it holds FPL data, which never goes into git:
the built website (public/, served by Vercel's CDN), the API's code, a copy of the current dataset and
the newest insights file. Vercel's project link (.site/.vercel) is kept between builds.
"""

from __future__ import annotations

import argparse
import os
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from backend.api.account import AccountCheck  # noqa: E402
from backend.api.public import security_headers  # noqa: E402
from backend.insights.store import InsightStore, default_dir  # noqa: E402
from backend.similarity.read_model import DEFAULT_DATABASE  # noqa: E402

OUT = REPO / ".site"
SETTINGS = REPO / "web/.env.production.local"
METHODS = {"google", "x", "email", "password"}
PACKAGES = ("backend/api", "backend/database", "backend/insights", "backend/similarity", "backend/transformations",
            "analysis/eda", "analysis/features", "analysis/similarity")     # what the API imports; check() proves it
REGION = "lhr1"     # London

APP = '''"""Vercel's entry point (written by scripts/build_site.py)."""
import os
from pathlib import Path

from backend.api.account import AccountCheck
from backend.api.public import create_public_app

ACCOUNTS = {accounts!r}
TURNSTILE = {turnstile!r}
HERE = Path(__file__).resolve().parent
NAMES = ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL", "VERCEL_URL")     # set by Vercel, without https://
hosts = [os.environ[n] for n in NAMES if os.environ.get(n)]
app = create_public_app(HERE / "data/pl_dashboard.sqlite", *hosts, site=HERE / "site",
                        account=AccountCheck(ACCOUNTS) if ACCOUNTS else None, turnstile=TURNSTILE)
'''


class SettingsError(ValueError):
    pass


@dataclass(frozen=True)
class Accounts:
    """url None: a site without accounts, where everything is open."""
    url: str | None = None
    turnstile: bool = False

    @property
    def origin(self) -> str | None:
        return self.url and AccountCheck(self.url).origin


def read_accounts(path: Path) -> Accounts:
    """The website's own settings, checked. Everything here ends up in the browser, so a secret is refused."""
    if not path.is_file():
        raise SettingsError(f"no sign-in settings in {path}: copy web/.env.example there and fill it in, or use --no-accounts")
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    values = {k.strip(): v.strip().strip("\"'") for k, _, v in (s.partition("=") for s in lines if s and s[0] != "#")}
    url, key = values.get("VITE_SUPABASE_URL", ""), values.get("VITE_SUPABASE_PUBLISHABLE_KEY", "")
    try:
        url = AccountCheck(url).origin
    except ValueError as e:
        raise SettingsError(f"VITE_SUPABASE_URL: {e}") from e
    if not key.startswith("sb_publishable_"):
        raise SettingsError("VITE_SUPABASE_PUBLISHABLE_KEY must start with sb_publishable_. Never put a secret key here.")
    methods = {m.strip() for m in values.get("VITE_SIGN_IN_METHODS", "").split(",")}
    if not methods <= METHODS:
        raise SettingsError(f"VITE_SIGN_IN_METHODS must name one or more of {', '.join(sorted(METHODS))}")
    turnstile = bool(values.get("VITE_TURNSTILE_KEY"))
    if methods & {"email", "password"} and not turnstile:
        raise SettingsError("email and password sign-in need VITE_TURNSTILE_KEY, so robots cannot send emails from your forms")
    if "@" not in values.get("VITE_CONTACT", ""):
        raise SettingsError("VITE_CONTACT must be the address shown on the privacy page")
    return Accounts(url, turnstile)


def check_website(dist: Path, accounts: Accounts) -> None:
    """The website and the API must agree on whether there are accounts, and with whom."""
    code = "".join(p.read_text(encoding="utf-8") for p in dist.rglob("*.js"))
    # Supabase's library names both prefixes to tell keys apart: only a prefix with a key after it counts.
    if re.search(r"sb_secret_[\w-]", code):
        raise SettingsError("the built website holds a Supabase secret key")
    if accounts.url and accounts.url not in code:
        raise SettingsError("the built website does not have these sign-in settings: run again without --skip-web")
    if not accounts.url and re.search(r"sb_publishable_[\w-]", code):
        raise SettingsError("the built website has sign-in settings: run again without --skip-web")


def vercel_config(accounts: Accounts) -> dict:
    """The CDN serves the website's files, so their headers are set here as well as in backend/api/public.py."""
    return {
        "$schema": "https://openapi.vercel.sh/vercel.json",
        "framework": "fastapi",
        "regions": [REGION],
        # A page address without a file gets the app. A missing asset stays a 404.
        "rewrites": [{"source": "/((?!api/|assets/|healthz).*)", "destination": "/index.html"}],
        "headers": [
            {"source": "/(.*)", "headers": [{"key": k, "value": v} 
                for k, v in security_headers(accounts.origin, turnstile=accounts.turnstile).items()]},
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


def build(database: Path, dist: Path, out: Path, requirements: str, accounts: Accounts) -> None:
    artifact = InsightStore(default_dir(database)).current()
    if artifact is None:
        raise FileNotFoundError(f"no insights file in {default_dir(database)}")
    if not (dist / "index.html").is_file():
        raise FileNotFoundError(f"no built website in {dist}")
    check_website(dist, accounts)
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
    (out / "app.py").write_text(APP.replace("{accounts!r}", repr(accounts.url)).replace("{turnstile!r}", repr(accounts.turnstile)))
    (out / "requirements.txt").write_text(requirements)
    (out / ".python-version").write_text(f"{sys.version_info.major}.{sys.version_info.minor}\n")
    (out / "vercel.json").write_text(json.dumps(vercel_config(accounts), indent=2) + "\n")


CHECK = '''
import app as entry
from fastapi.testclient import TestClient
from app import app
c = TestClient(app, base_url="https://check.example")
def get(path, status=200):
    r = c.get(path)
    assert r.status_code == status, (path, r.status_code, r.text[:200])
    return r
player = get("/api/v1/players?limit=1&sort=minutes").json()["items"][0]["player_id"]
scout = 401 if entry.ACCOUNTS else 200
for path in ("", "/similar", "/percentiles"):
    get(f"/api/v1/players/{player}{path}")
for path in (f"/api/v1/players/{player}/forecast", f"/api/v1/players/{player}/gameweeks", "/api/v1/types?position=MID"):
    get(path, scout)
for path in ("/", f"/players/{player}", "/api/v1/reference",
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
    ap.add_argument("--no-accounts", action="store_true", help="publish with scout mode open to everyone")
    ap.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = ap.parse_args()
    try:
        accounts = Accounts() if args.no_accounts else read_accounts(SETTINGS)
    except SettingsError as e:
        sys.exit(f"Not built: {e}")
    if not args.skip_web:
        # An empty value here wins over the settings file, so --no-accounts leaves nothing of it behind.
        off = {"VITE_SUPABASE_URL": "", "VITE_SUPABASE_PUBLISHABLE_KEY": ""} if args.no_accounts else {}
        subprocess.run(["npm", "run", "build"], cwd=REPO / "web", env=os.environ | off, check=True)
    requirements = subprocess.run(
        ["uv", "export", "--frozen", "--no-default-groups", "--no-hashes", "--no-header", "--no-annotate"],
        cwd=REPO, check=True, capture_output=True, text=True).stdout
    build(args.database, REPO / "web/dist", OUT, requirements, accounts)
    check(OUT)
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"{OUT} is ready ({size:.1f} MB). Nothing has been uploaded.")
    print("Scout mode needs an account." if accounts.url else "There are no accounts: scout mode is open to everyone.")


if __name__ == "__main__":
    main()
