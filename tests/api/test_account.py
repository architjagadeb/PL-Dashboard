"""The sign-in lock on the scout data (backend/api/account.py), with keys made here and synthetic data."""

from __future__ import annotations

import hmac
import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient

from backend.api.account import AccountCheck
from backend.api.app import create_app
from backend.api.public import create_public_app
from tests.api.test_players import db  # noqa: F401  (module-scoped synthetic database)

URL = "https://project.supabase.co"
KEY, OTHER = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
PLAYER = "9"
LOCKED = ("/api/v1/types?position=MID", f"/api/v1/players/{PLAYER}/gameweeks", f"/api/v1/players/{PLAYER}/forecast")


def public(key, kid="k1"):
    return {**json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key())), "kid": kid, "alg": "ES256"}


def token(key=KEY, kid="k1", alg="ES256", **claims):
    body = {"iss": f"{URL}/auth/v1", "aud": "authenticated", "sub": "u1", "exp": time.time() + 600} | claims
    return jwt.encode({k: v for k, v in body.items() if v is not None}, key, algorithm=alg, headers={"kid": kid})


def bearer(value):
    return {"authorization": f"Bearer {value}"}


class Keys:
    def __init__(self, *keys):
        self.keys, self.calls, self.down, self.now = list(keys), [], False, 0.0

    def fetch(self, url):
        self.calls.append(url)
        if self.down:
            raise OSError("down")
        return {"keys": self.keys}


@pytest.fixture
def keys():
    return Keys(public(KEY))


@pytest.fixture
def account(keys):
    return AccountCheck(URL, fetch=keys.fetch, clock=lambda: keys.now)


@pytest.fixture
def client(db, account, tmp_path):  # noqa: F811
    (tmp_path / "index.html").write_text("app")
    return TestClient(create_public_app(db, "fans.example", site=tmp_path, account=account), base_url="https://fans.example")


@pytest.mark.parametrize("path", LOCKED)
def test_scout_data_needs_a_token_and_is_never_shared(client, path):
    refused = client.get(path)
    assert (refused.status_code, refused.json()["code"]) == (401, "sign_in_required")
    assert refused.headers["www-authenticate"] == "Bearer"
    allowed = client.get(path, headers=bearer(token()))
    assert allowed.status_code == 200, allowed.text
    for r in (refused, allowed, client.get(path)):
        assert r.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("path", LOCKED)
def test_everything_is_open_without_accounts(db, path):  # noqa: F811
    client = TestClient(create_app(db, allowed_hosts={"testserver"}))
    assert client.get(path).status_code == 200


def test_fan_data_stays_open_and_shareable(client):
    for path in ("/api/v1/reference", "/api/v1/players", f"/api/v1/players/{PLAYER}/percentiles"):
        r = client.get(path)
        assert r.status_code == 200 and "s-maxage" in r.headers["cache-control"]
        assert client.get(path, headers=bearer("x")).headers["cache-control"] == "private, no-store"


def tokens():
    parts = token().split(".")                                  # the public key used as a shared secret
    head = jwt.utils.base64url_encode(b'{"alg":"HS256","typ":"JWT","kid":"k1"}')
    signed = head + b"." + parts[1].encode()
    pem = KEY.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    hs = (signed + b"." + jwt.utils.base64url_encode(hmac.digest(pem, signed, "sha256"))).decode()
    unsigned = jwt.encode({"iss": f"{URL}/auth/v1", "aud": "authenticated", "sub": "u1", "exp": time.time() + 600},
                          None, algorithm="none", headers={"kid": "k1"})
    return {"expired": token(exp=time.time() - 60), "other project": token(iss="https://evil.supabase.co/auth/v1"),
            "other audience": token(aud="anon"), "no expiry": token(exp=None), "no user": token(sub=None),
            "signed by another key": token(OTHER), "unknown key": token(kid="k9"), "HS256": hs, "unsigned": unsigned,
            "anonymous user": token(is_anonymous=True), "not a token": "abc", "empty": ""}


@pytest.mark.parametrize("name", tokens())
def test_bad_tokens_are_refused(client, name):
    assert client.get(LOCKED[0], headers=bearer(tokens()[name])).status_code == 401


def test_other_authorization_schemes_are_refused(client):
    assert client.get(LOCKED[0], headers={"authorization": f"Basic {token()}"}).status_code == 401


def test_keys_are_fetched_once_and_again_when_they_change(client, keys):
    for _ in range(3):
        assert client.get(LOCKED[0], headers=bearer(token())).status_code == 200
    assert keys.calls == [f"{URL}/auth/v1/.well-known/jwks.json"]
    for i in range(5):                                          # made-up key IDs cannot cause a fetch each
        assert client.get(LOCKED[0], headers=bearer(token(kid=f"x{i}"))).status_code == 401
    assert len(keys.calls) == 1
    keys.keys, keys.now = [public(OTHER, "k2")], 31.0           # the project moved to a new key
    assert client.get(LOCKED[0], headers=bearer(token(OTHER, "k2"))).status_code == 200
    assert client.get(LOCKED[0], headers=bearer(token())).status_code == 401
    assert len(keys.calls) == 2


def test_unreachable_keys_are_a_temporary_error(client, keys):
    keys.down = True
    for _ in range(2):
        r = client.get(LOCKED[0], headers=bearer(token()))
        assert (r.status_code, r.json()["code"], r.headers["cache-control"]) == (503, "sign_in_unavailable", "private, no-store")
    assert len(keys.calls) == 1
    keys.down, keys.now = False, 31.0
    assert client.get(LOCKED[0], headers=bearer(token())).status_code == 200
    keys.down, keys.now = True, 100.0                           # known keys keep working through a short outage
    assert client.get(LOCKED[0], headers=bearer(token())).status_code == 200


def test_the_website_may_only_talk_to_itself_and_supabase(client):
    assert f"connect-src 'self' {URL};" in client.get("/").headers["content-security-policy"]


@pytest.mark.parametrize("url", ["http://project.supabase.co", "project.supabase.co", f"{URL}/rest/v1", "", f"{URL}?a=1"])
def test_the_address_must_be_a_plain_https_origin(url):
    with pytest.raises(ValueError):
        AccountCheck(url)
