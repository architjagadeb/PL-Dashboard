"""The public site: the built website and the API from one process, on one address.

    (cd web && npm run build)
    uv run python -m backend.api --public pl-dashboard.example [--port 8080]

Only the named hosts are answered, over whatever HTTPS proxy the host provides. The API is the same app as
the local one. Around it, this adds the website's files, compression, caching and security headers, and a
limit on request size. The API's own documentation pages are not served.
"""

from __future__ import annotations

from pathlib import Path

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.api.account import AccountCheck
from backend.api.app import PRIVATE, create_app

DEFAULT_SITE = Path(__file__).resolve().parents[2] / "web/dist"
HEALTH = "/healthz"          # for the host's own checks, which do not send the public Host header
MAX_BODY = 16 * 1024         # the one POST, a comparison, is far smaller
HIDDEN = ("/api/v1/docs", "/api/v1/openapi.json")
API_CACHE = "public, max-age=300, s-maxage=3600"        # browsers 5 minutes, a CDN in front 1 hour; data changes daily
ASSET_CACHE = "public, max-age=31536000, immutable"     # Vite puts a hash in these names


TURNSTILE = "https://challenges.cloudflare.com"         # the check on the email sign-in forms


def security_headers(account_origin: str | None = None, *, turnstile: bool = False) -> dict[str, str]:
    """account_origin: the Supabase address, the only other place the website may send anything."""
    extra = f"script-src 'self' {TURNSTILE}; frame-src {TURNSTILE}; " if turnstile else ""
    connect = " ".join(filter(None, ("'self'", account_origin)))
    return {
        "Content-Security-Policy": f"default-src 'self'; connect-src {connect}; {extra}style-src 'self' 'unsafe-inline'; "
                                   "img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; "
                                   "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Strict-Transport-Security": "max-age=31536000",
        "X-Content-Type-Options": "nosniff",
    }


class PublicSite:
    def __init__(self, api: ASGIApp, site: Path, hosts: set[str], security: dict[str, str]):
        if not (site / "index.html").is_file():
            raise FileNotFoundError(f"no built website in {site}: run `npm run build` in web/ first")
        self.api, self.hosts, self.index = api, hosts, site / "index.html"
        self.security = security
        self.files = StaticFiles(directory=site)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.api(scope, receive, send)
        path, headers = scope["path"], Headers(scope=scope)
        if path == HEALTH:
            return await PlainTextResponse("ok")(scope, receive, send)
        is_api = path == "/api" or path.startswith("/api/")

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out.update(self.security)
                if path.startswith("/assets/") and message["status"] in (200, 304):
                    out["Cache-Control"] = ASSET_CACHE
                elif is_api and ("authorization" in headers or out.get("Cache-Control") == PRIVATE):
                    out["Cache-Control"] = PRIVATE      # one user's answer must never reach another visitor
                elif is_api and scope["method"] == "GET" and message["status"] == 200:
                    out["Cache-Control"] = API_CACHE
                else:
                    out["Cache-Control"] = "no-cache"
            await send(message)

        if headers.get("host", "") not in self.hosts:
            return await PlainTextResponse("Unknown host", 400)(scope, receive, with_headers)
        if not is_api:
            return await self.website(scope, receive, with_headers)
        if path in HIDDEN:
            return await JSONResponse({"title": "Not found", "status": 404}, 404)(scope, receive, with_headers)
        if scope["method"] not in ("GET", "HEAD"):
            length = headers.get("content-length", "")
            if not length.isdigit() or int(length) > MAX_BODY:
                return await JSONResponse({"title": "Request too large", "status": 413}, 413)(scope, receive, with_headers)
        await self.api(scope, receive, with_headers)

    async def website(self, scope: Scope, receive: Receive, send: Send) -> None:
        """A file if there is one, otherwise the app, which shows the page for the address."""
        try:
            response = await self.files.get_response(self.files.get_path(scope), scope)
        except HTTPException as e:
            if e.status_code != 404 or scope["path"].startswith("/assets/"):
                response = PlainTextResponse(e.detail, e.status_code)
            else:
                response = FileResponse(self.index)
        await response(scope, receive, send)


def create_public_app(database: Path, *hosts: str, site: Path = DEFAULT_SITE,
                      account: AccountCheck | None = None, turnstile: bool = False, **options) -> ASGIApp:
    if not hosts:
        raise ValueError("name at least one host to answer")
    api = create_app(database, allowed_hosts=set(hosts), frontend_origin=f"https://{hosts[0]}", account=account,
                     **options)
    return GZipMiddleware(PublicSite(api, site, set(hosts), security_headers(account.origin if account else None, turnstile=turnstile)), minimum_size=1000)
