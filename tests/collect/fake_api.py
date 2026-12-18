"""A fake FPL API for collector tests: serves bodies built from synthetic data by the ingestion tests'
own run builder (tests/ingestion/archive_builder.py), so the shapes match what ingestion accepts.
No network, no real FPL data (BR-11)."""

from __future__ import annotations

import datetime as dt
import json
import tempfile
from pathlib import Path

from backend.collect.http import Client, Reply
from backend.transformations.fpl_archive import read_run
from tests.ingestion.archive_builder import write_run

API = "https://fantasy.premierleague.com/api/"


def bodies(data: dict) -> dict[str, bytes]:
    """URL -> response body for every endpoint the collector calls."""
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), "20000101T000000Z", data, version=2)
        run = read_run(Path(tmp), "20000101T000000Z")
    out = {}
    for f in run.files:
        path = {"bootstrap-static": "bootstrap-static/", "fixtures": "fixtures/",
                "event-live": f"event/{f.key}/live/", "element-summary": f"element-summary/{f.key}/"}[f.endpoint]
        out[API + path] = json.dumps(f.body).encode()
    return out


class FakeAPI:
    def __init__(self, data: dict):
        self.set(data)
        self.calls: list[str] = []
        self.fail: dict[str, list[Reply | OSError]] = {}  # url -> replies to give before the real one

    def set(self, data: dict) -> None:
        self.responses = bodies(data)

    def __call__(self, url: str) -> Reply:
        self.calls.append(url)
        queue = self.fail.get(url)
        if queue:
            item = queue.pop(0) if len(queue) > 1 or not getattr(self, "sticky", False) else queue[0]
            if isinstance(item, OSError):
                raise item
            return item
        if url not in self.responses:
            return Reply(404, {}, b"")
        return Reply(200, {}, self.responses[url])

    def summaries_called(self) -> int:
        return sum("element-summary" in u for u in self.calls)


class Clock:
    """A fake clock: sleeping advances it, so pacing is tested without waiting."""

    def __init__(self, start: dt.datetime):
        self.now_dt = start
        self.mono = 0.0
        self.slept: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.mono += seconds

    def monotonic(self) -> float:
        return self.mono

    def now(self) -> dt.datetime:
        self.now_dt += dt.timedelta(microseconds=1)  # distinct file names
        return self.now_dt

    def advance(self, **delta) -> None:
        self.now_dt += dt.timedelta(**delta)


def client(api: FakeAPI, clock: Clock) -> Client:
    return Client(transport=api, sleep=clock.sleep, clock=clock.monotonic)
