"""The public site (backend/api/public.py): the website and the API from one address, on synthetic data."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.api.public import create_public_app
from tests.api.test_players import db  # noqa: F401  (module-scoped synthetic database)

HOST = "fans.example"


@pytest.fixture
def client(db, tmp_path):  # noqa: F811
    (tmp_path / "secret.txt").write_text("outside")
    site = tmp_path / "dist"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<title>app</title>" + " " * 2000)
    (site / "assets/app-abc123.js").write_text("let a = 1")
    return TestClient(create_public_app(db, HOST, site=site), base_url=f"https://{HOST}")


def test_api_and_website_share_one_address(client):
    r = client.get("/api/v1/reference")
    assert r.status_code == 200 and r.json()["clubs"] and r.headers["cache-control"] == "public, max-age=300, s-maxage=3600"
    for path in ("/", "/players/9", "/compare?ids=1,2"):        # the app decides what the address shows
        page = client.get(path)
        assert page.status_code == 200 and "<title>app" in page.text and page.headers["cache-control"] == "no-cache"
        assert page.headers["content-encoding"] == "gzip"
    assert "immutable" in client.get("/assets/app-abc123.js").headers["cache-control"]


def test_missing_things_are_not_cached_or_replaced_by_the_app(client):
    asset = client.get("/assets/old.js")
    assert asset.status_code == 404 and asset.headers["cache-control"] == "no-cache"
    player = client.get("/api/v1/players/999999")
    assert player.status_code == 404 and player.headers["cache-control"] == "no-cache"


def test_only_the_named_host_is_answered_except_for_the_health_check(client):
    for path in ("/", "/api/v1/reference"):
        assert client.get(path, headers={"host": "other.example"}).status_code == 400
    assert client.get("/healthz", headers={"host": "10.0.0.1:8080"}).text == "ok"


def test_api_documentation_is_not_served(client):
    for path in ("/api/v1/docs", "/api/v1/openapi.json"):
        assert client.get(path).status_code == 404


def test_large_requests_are_refused(client):
    r = client.post("/api/v1/comparison", content=b"{" + b" " * 20000, headers={"content-type": "application/json"})
    assert r.status_code == 413
    ids = [p["player_id"] for p in client.get("/api/v1/players").json()["items"][:2]]
    assert client.post("/api/v1/comparison", json={"player_ids": ids}).status_code == 200


def test_files_outside_the_website_cannot_be_read(client):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        assert "outside" not in client.get(path).text


def test_security_headers_are_on_every_page(client):
    for path in ("/", "/api/v1/reference", "/assets/old.js"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in h["content-security-policy"]


def test_a_missing_build_is_explained(db, tmp_path):  # noqa: F811
    with pytest.raises(FileNotFoundError, match="npm run build"):
        create_public_app(db, HOST, site=tmp_path)


def test_several_hosts_can_be_named_but_not_none(db, tmp_path):  # noqa: F811
    (tmp_path / "index.html").write_text("app")
    client = TestClient(create_public_app(db, "a.example", "b.example", site=tmp_path))
    assert [client.get("/api/v1/reference", headers={"host": h}).status_code
            for h in ("a.example", "b.example", "c.example")] == [200, 200, 400]
    with pytest.raises(ValueError):
        create_public_app(db, site=tmp_path)
