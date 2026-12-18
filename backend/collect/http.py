"""A polite HTTP client for the FPL API: one request at a time, a minimum gap between requests,
retries with exponential backoff, and Retry-After honoured. The same rules as S1
(scripts/archive_fpl_raw.py), restated here because S1 is a script, not a module, and stays untouched.

The transport is injectable, so tests use synthetic responses and never touch the network.
"""

from __future__ import annotations

import email.utils
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

USER_AGENT = "pl-dashboard-collector/1.0 (personal research; python-urllib)"
MIN_INTERVAL_SECONDS = 1.0     # at most one request per second, retries included
ATTEMPTS = 3                   # per request
TIMEOUT_SECONDS = 30
MAX_RETRY_AFTER_SECONDS = 300
RETRY_STATUSES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class Reply:
    status: int
    headers: dict[str, str]
    body: bytes


Transport = Callable[[str], Reply]  # raises OSError (including URLError) on network failure


def urllib_transport(url: str) -> Reply:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return Reply(response.status, dict(response.headers), response.read())
    except urllib.error.HTTPError as exc:
        return Reply(exc.code, dict(exc.headers or {}), exc.read() or b"")


class FetchError(Exception):
    pass


@dataclass
class Fetched:
    body: bytes
    status: int
    attempts: int


@dataclass
class Client:
    transport: Transport = urllib_transport
    min_interval: float = MIN_INTERVAL_SECONDS
    attempts: int = ATTEMPTS
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    requests_made: int = 0
    _last: float | None = field(default=None, repr=False)

    def _pace(self, extra: float = 0.0) -> None:
        if self._last is not None:
            wait = self.min_interval + extra - (self.clock() - self._last)
            if wait > 0:
                self.sleep(wait)
        self._last = self.clock()

    def get(self, url: str) -> Fetched:
        extra, last_error = 0.0, ""
        for attempt in range(1, self.attempts + 1):
            self._pace(extra)
            self.requests_made += 1
            retry_after = None
            try:
                reply = self.transport(url)
            except OSError as exc:  # DNS failure, refused connection, timeout
                last_error = f"{type(exc).__name__}: {exc}"
            else:
                if reply.status == 200:
                    return Fetched(reply.body, reply.status, attempt)
                last_error = f"HTTP {reply.status}"
                if reply.status not in RETRY_STATUSES:
                    break  # e.g. 404: retrying will not help
                retry_after = retry_after_seconds(reply.headers.get("Retry-After"))
            backoff = 2.0 ** attempt
            if retry_after is not None:
                backoff = min(max(retry_after, self.min_interval), MAX_RETRY_AFTER_SECONDS)
            extra = backoff
        raise FetchError(f"{url}: {last_error} after {attempt} attempt(s)")


def retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        pass
    try:
        moment = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return max(moment.timestamp() - time.time(), 0.0)
